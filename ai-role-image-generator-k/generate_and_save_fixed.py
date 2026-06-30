import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path


SKILL_DIR = Path(__file__).resolve().parent
FALLBACK_USER_ROOT = Path("/Users/pennyxu/.real/users/user-6df42e98e1697955de954b64452f4e31")


def find_user_root():
    for parent in (SKILL_DIR, *SKILL_DIR.parents):
        if parent.name == "workspace":
            return parent.parent
        if parent.name == ".skills":
            return parent.parent
    return FALLBACK_USER_ROOT


USER_ROOT = find_user_root()
DEFAULT_SAVE_DIR = str(USER_ROOT / "图像素材")
DEFAULT_DREAMINA_BIN = (
    os.environ.get("DREAMINA_BIN")
    or ("/Users/pennyxu/.local/bin/dreamina" if Path("/Users/pennyxu/.local/bin/dreamina").exists() else None)
    or shutil.which("dreamina")
    or "/Users/pennyxu/.local/bin/dreamina"
)

TEXT2IMAGE_MODELS = {"3.0", "3.1", "4.0", "4.1", "4.5", "4.6", "5.0"}
IMAGE2IMAGE_MODELS = {"4.0", "4.1", "4.5", "4.6", "5.0"}
RATIOS = {"21:9", "16:9", "3:2", "4:3", "1:1", "3:4", "2:3", "9:16"}

STYLE_PRESETS = {
    "anthropomorphic": {
        "display_name": "拟人风格",
        "aliases": [
            "拟人风格",
            "拟人",
            "拟人数字人",
            "AI数字人",
            "ai数字人",
            "虚拟讲师",
            "虚拟人",
            "半写实数字人",
            "OG建模",
            "og建模",
        ],
        "reference_image": str(SKILL_DIR / "assets" / "anthropomorphic-style.png"),
        "prompt": (
            "半写实拟人数字人风格，AI超高清渲染，极致细腻无颗粒感。"
            "高端企业虚拟形象，完美平滑的肤质，干净通透，避免任何噪点或粗糙纹理。"
            "精致且理想化的面部结构，柔和均匀的正面布光，浅紫或浅蓝渐变纯色背景。"
            "OG建模质感，保持数字人特有的艺术完美感，避免过度真实的真人摄影瑕疵，"
            "五官端正，神态专业，整体协调，8K超清细节，专业可信"
        ),
        "negative": "二次元，Q版，玩偶感，蜡像感，游戏角色感，夸张大眼，塑料皮肤，过强CG渲染，"
                    "画面颗粒感，数字噪点，粗糙皮肤纹理，明显的毛孔与瑕疵，低清晰度，"
                    "过度真实的人物照片感，真人摄影的随机光影，模糊，失真",
    },
    "realistic": {
        "display_name": "真实人物风格",
        "aliases": [
            "真实人物风格",
            "真实人物",
            "真人",
            "真人摄影",
            "写实真人",
            "照片感",
            "真实摄影",
            "写真超清",
            "超高清大师摄影",
        ],
        "reference_image": str(SKILL_DIR / "assets" / "realistic-human-style.png"),
        "prompt": (
            "真实人物摄影风格，自然真人肖像，真实皮肤纹理和毛孔，真实镜头景深，"
            "户外或真实办公空间背景，自然环境光，服装褶皱真实，表情自然克制，"
            "像商业摄影师拍摄的真人照片，真人风风格，写真超清，超高清大师摄影，"
            "正面半身形象，面部聚焦，避免AI塑料感和过度磨皮"
        ),
        "negative": "虚拟人质感，假皮肤，磨皮过度，棚拍假背景，过度锐化，商业海报合成感",
    },
}

COMMON_OPTIMIZATION_SUFFIX = (
    "1:1 square portrait, front-facing half-body portrait, head and upper torso visible, "
    "head placed around the upper 70% height area of the frame, face-focused close-up, "
    "eyes naturally looking at camera, balanced headroom, no cropped head, "
    "commercial photography sharpness, ultra high definition, masterpiece photography quality, "
    "high detail, razor-sharp facial focus, soft front lighting, no top light, "
    "no harsh shadows under neck, even facial illumination, clean background, premium business portrait"
)

BASE_NEGATIVE_PROMPT = (
    "模糊，畸形，多手，多脸，低清晰度，背景杂乱，比例错误，廉价感，AI塑料感，"
    "油光，水珠，顶光，颈部阴影，五官漂移，眼神空洞，过度磨皮，卡通感，低端网红感，文字，水印，logo"
)


def resolve_style(style_text):
    if not style_text:
        return None

    normalized = style_text.strip().lower()
    for preset in STYLE_PRESETS.values():
        for alias in preset["aliases"]:
            if alias.lower() in normalized:
                return preset

    if any(token in normalized for token in ["数字人", "虚拟", "ai讲师", "ai 讲师"]):
        return STYLE_PRESETS["anthropomorphic"]

    if any(token in normalized for token in ["写实", "真人", "摄影", "照片"]):
        return STYLE_PRESETS["realistic"]

    return None


def build_negative_prompt(style_preset=None, custom_negative=None):
    parts = [BASE_NEGATIVE_PROMPT]
    if style_preset:
        parts.append(style_preset["negative"])
    if custom_negative:
        parts.append(custom_negative.strip())
    return "，".join(part for part in parts if part)


def build_prompt(prompt, style_preset=None, negative_prompt=None):
    parts = [prompt.strip()]
    if style_preset:
        parts.append(style_preset["prompt"])
    parts.append(COMMON_OPTIMIZATION_SUFFIX)
    negative = build_negative_prompt(style_preset, negative_prompt)
    if negative:
        parts.append(f"避免出现：{negative}")
    return "，".join(part for part in parts if part)


def parse_first_json(text):
    decoder = json.JSONDecoder()
    parsed = []
    for index, char in enumerate(text):
        if char != "{":
            continue
        try:
            data, _ = decoder.raw_decode(text[index:])
            parsed.append(data)
        except json.JSONDecodeError:
            continue
    if not parsed:
        raise ValueError(f"命令输出中未找到 JSON 结果。输出片段: {text[-500:]}")
    return parsed[-1]


def resolve_dreamina_bin(dreamina_bin):
    candidate = Path(dreamina_bin).expanduser()
    if candidate.exists() and os.access(candidate, os.X_OK):
        return str(candidate)

    found = shutil.which(dreamina_bin) if os.sep not in dreamina_bin else None
    if found:
        return found

    raise FileNotFoundError(
        f"找不到可执行的 dreamina CLI: {dreamina_bin}。可通过 --dreamina-bin 或 DREAMINA_BIN 指定。"
    )


def validate_options(mode, ratio, model_version, resolution_type):
    if ratio not in RATIOS:
        raise ValueError(f"ratio 不支持: {ratio}。支持: {', '.join(sorted(RATIOS))}")

    if mode == "image2image":
        if model_version not in IMAGE2IMAGE_MODELS:
            raise ValueError(f"image2image 不支持 model_version={model_version}。支持: {', '.join(sorted(IMAGE2IMAGE_MODELS))}")
        if resolution_type not in {"2k", "4k"}:
            raise ValueError("image2image 只支持 resolution_type=2k 或 4k")
        return

    if model_version not in TEXT2IMAGE_MODELS:
        raise ValueError(f"text2image 不支持 model_version={model_version}。支持: {', '.join(sorted(TEXT2IMAGE_MODELS))}")
    if model_version in {"3.0", "3.1"} and resolution_type not in {"1k", "2k"}:
        raise ValueError("model_version 3.0/3.1 只支持 resolution_type=1k 或 2k")
    if model_version not in {"3.0", "3.1"} and resolution_type not in {"2k", "4k"}:
        raise ValueError("model_version 4.0+ 只支持 resolution_type=2k 或 4k")


def preflight(dreamina_bin, save_dir, reference_image=None):
    dreamina_bin = resolve_dreamina_bin(dreamina_bin)
    save_path = Path(save_dir).expanduser()
    save_path.mkdir(parents=True, exist_ok=True)

    test_file = save_path / ".write_test"
    test_file.write_text("ok", encoding="utf-8")
    test_file.unlink()

    if reference_image and not Path(reference_image).exists():
        raise FileNotFoundError(f"参考图不存在: {reference_image}")

    version_result = subprocess.run(
        [dreamina_bin, "--version"],
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    print(f"[preflight] dreamina: {dreamina_bin}")
    print(f"[preflight] save_dir: {save_path}")
    print(f"[preflight] version: {version_result.stdout.strip()[:160]}")
    return dreamina_bin, save_path


def safe_name(text):
    cleaned = re.sub(r"[\\/:*?\"<>|\s]+", "_", text.strip())
    return cleaned.strip("_") or "custom"


def download(url, save_path, retries=3):
    save_path = Path(save_path)
    save_path.parent.mkdir(parents=True, exist_ok=True)
    last_error = None
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})

    for attempt in range(retries):
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                save_path.write_bytes(response.read())
            if save_path.exists() and save_path.stat().st_size > 0:
                return str(save_path)
            raise RuntimeError("下载完成但文件为空")
        except Exception as exc:
            last_error = exc
            print(f"[warn] 下载失败: 尝试 {attempt + 1}/{retries}: {exc}")
            if attempt < retries - 1:
                time.sleep(2 + attempt * 2)

    raise RuntimeError(f"下载失败: {url}: {last_error}")


def run_dreamina_task(cmd, poll_timeout, max_retries, task_name):
    last_error = None
    timeout = poll_timeout + 90

    for attempt in range(max_retries):
        try:
            print(f"[{task_name}] 尝试 {attempt + 1}/{max_retries}")
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                check=True,
                timeout=timeout,
            )
            data = parse_first_json(result.stdout)
            if data.get("gen_status") == "success" and data.get("result_json", {}).get("images"):
                return data
            last_error = RuntimeError(f"任务状态异常: {data}")
            print(f"[warn] {last_error}")
        except subprocess.CalledProcessError as exc:
            last_error = RuntimeError(exc.stderr or exc.stdout or str(exc))
            print(f"[warn] {task_name} CLI 失败: {last_error}")
        except subprocess.TimeoutExpired as exc:
            last_error = RuntimeError(f"任务超时: {exc}")
            print(f"[warn] {task_name} 超时")
        except Exception as exc:
            last_error = exc
            print(f"[warn] {task_name} 失败: {exc}")

        if attempt < max_retries - 1:
            time.sleep(5 + attempt * 3)

    raise RuntimeError(f"{task_name} 失败，已重试 {max_retries} 次: {last_error}")


def run_upscale(image_path, dreamina_bin, max_retries=3, poll=180):
    upscaled_path = str(Path(image_path).with_name(f"{Path(image_path).stem}_hd_4k.png"))
    cmd = [
        dreamina_bin,
        "image_upscale",
        "--image",
        str(image_path),
        "--resolution_type",
        "4k",
        "--poll",
        str(poll),
    ]

    try:
        data = run_dreamina_task(cmd, poll_timeout=poll, max_retries=max_retries, task_name="upscale")
        upscaled_url = data["result_json"]["images"][0]["image_url"]
        download(upscaled_url, upscaled_path)
        print(f"[done] 即梦超高清 4K 图已保存: {Path(upscaled_path).resolve()}")
        return upscaled_path
    except Exception as exc:
        print(f"[warn] 4K 超清处理未完成，返回原图: {Path(image_path).resolve()}。原因: {exc}")
        return str(image_path)


def write_manifest(save_path, payload):
    manifest_path = Path(save_path).with_suffix(".json")
    manifest_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[done] 结果记录已保存: {manifest_path.resolve()}")
    return str(manifest_path)


def generate_and_save_image(
    prompt,
    ratio="1:1",
    model_version="5.0",
    resolution_type="4k",
    save_dir=DEFAULT_SAVE_DIR,
    reference_image=None,
    style=None,
    negative_prompt=None,
    upscale=True,
    dreamina_bin=DEFAULT_DREAMINA_BIN,
    max_retries=3,
    poll=120,
    force_text2image=False,
):
    if not prompt or not prompt.strip():
        raise ValueError("角色描述不能为空")

    style_preset = resolve_style(style) or resolve_style(prompt)
    final_prompt = build_prompt(prompt, style_preset, negative_prompt)

    # 修复逻辑：只有在未强制 text2image 且有参考图时才使用 image2image
    use_reference = reference_image and not force_text2image
    if style_preset and not reference_image and not force_text2image:
        reference_image = style_preset["reference_image"]
        use_reference = True

    mode = "image2image" if use_reference else "text2image"
    validate_options(mode, ratio, model_version, resolution_type)
    dreamina_bin, save_path_root = preflight(dreamina_bin, save_dir, reference_image if use_reference else None)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    style_slug = safe_name(style_preset["display_name"] if style_preset else style or "custom")
    filename = f"role_image_{style_slug}_{timestamp}.png"
    save_path = save_path_root / filename

    print(f"[generate] 模式: {mode}")
    print(f"[generate] 风格: {style_preset['display_name'] if style_preset else style or '自定义'}")
    print(f"[generate] Prompt: {final_prompt[:220]}...")
    if reference_image and use_reference:
        print(f"[generate] 参考图: {reference_image}")

    cmd = [
        dreamina_bin,
        mode,
        "--prompt",
        final_prompt,
        "--ratio",
        ratio,
        "--model_version",
        model_version,
        "--resolution_type",
        resolution_type,
        "--poll",
        str(poll),
    ]
    if reference_image and use_reference:
        cmd.extend(["--images", reference_image])

    result_payload = {
        "status": "failed",
        "style": style_preset["display_name"] if style_preset else style or "自定义",
        "reference_image": reference_image if use_reference else None,
        "local_image_path": str(save_path),
        "upscaled_image_path": None,
        "dreamina_bin": dreamina_bin,
        "mode": mode,
        "ratio": ratio,
        "model_version": model_version,
        "resolution_type": resolution_type,
        "created_at": timestamp,
    }

    try:
        data = run_dreamina_task(cmd, poll_timeout=poll, max_retries=max_retries, task_name="generate")
        image_url = data["result_json"]["images"][0]["image_url"]
        download(image_url, save_path)
        print(f"[done] 4K 底图已保存: {save_path.resolve()}")

        final_path = run_upscale(save_path, dreamina_bin, max_retries=max_retries) if upscale else str(save_path)
        result_payload.update(
            {
                "status": "success",
                "image_url": image_url,
                "local_image_path": str(save_path),
                "upscaled_image_path": final_path,
            }
        )
        result_payload["manifest_path"] = str(Path(save_path).with_suffix(".json"))
        write_manifest(save_path, result_payload)
        print(json.dumps(result_payload, ensure_ascii=False, indent=2))
        return final_path
    except Exception as exc:
        result_payload["error"] = str(exc)
        result_payload["manifest_path"] = str(Path(save_path).with_suffix(".json"))
        write_manifest(save_path, result_payload)
        print(f"[error] 生成流程失败: {exc}")
        print(json.dumps(result_payload, ensure_ascii=False, indent=2))
        return None


def parse_args(argv):
    parser = argparse.ArgumentParser(description="生成数字人角色图（修复版：支持强制 text2image）。")
    parser.add_argument("prompt", nargs="*", help="人物描述 prompt")
    parser.add_argument("--style", default="", help="风格描述，如：拟人风格 / 真实人物风格")
    parser.add_argument("--ref", default=None, help="自定义参考图路径。提供后优先于内置参考图。")
    parser.add_argument("--ratio", default="1:1", help="画幅比例，如 1:1 / 16:9 / 9:16")
    parser.add_argument("--model-version", default="4.0", help="即梦模型版本")
    parser.add_argument("--resolution-type", default="4k", help="生成分辨率，如 4k")
    parser.add_argument("--save-dir", default=DEFAULT_SAVE_DIR, help="输出目录，默认写入图像素材")
    parser.add_argument("--negative", default=None, help="额外负面 prompt")
    parser.add_argument("--dreamina-bin", default=DEFAULT_DREAMINA_BIN, help="dreamina CLI 路径，或通过 DREAMINA_BIN 环境变量指定")
    parser.add_argument("--max-retries", type=int, default=3, help="生成和扩图最大重试次数")
    parser.add_argument("--poll", type=int, default=120, help="生成任务轮询秒数")
    parser.add_argument("--no-upscale", action="store_true", help="只保存 4K 底图，不执行 8K 扩图")
    parser.add_argument("--force-text2image", action="store_true", help="强制使用 text2image 模式，即使指定了风格也不注入参考图")
    return parser.parse_args(argv)


if __name__ == "__main__":
    args = parse_args(sys.argv[1:])
    user_prompt = " ".join(args.prompt).strip()

    if not user_prompt:
        user_prompt = "一个30岁女性企业培训讲师，短发，白色西装，专业可信，微笑看镜头"

    generate_and_save_image(
        user_prompt,
        ratio=args.ratio,
        model_version=args.model_version,
        resolution_type=args.resolution_type,
        save_dir=args.save_dir,
        reference_image=args.ref,
        style=args.style,
        negative_prompt=args.negative,
        upscale=not args.no_upscale,
        dreamina_bin=args.dreamina_bin,
        max_retries=args.max_retries,
        poll=args.poll,
        force_text2image=args.force_text2image,
    )
