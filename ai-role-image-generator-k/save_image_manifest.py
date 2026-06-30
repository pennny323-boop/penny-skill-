import argparse
import json
import re
import shutil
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
DEFAULT_SAVE_DIR = USER_ROOT / "图像素材"


def safe_name(text):
    cleaned = re.sub(r"[\\/:*?\"<>|\s]+", "_", text.strip())
    return cleaned.strip("_") or "custom"


def parse_args():
    parser = argparse.ArgumentParser(description="保存内置 image_gen 生成的数字人图片并写入结果记录。")
    parser.add_argument("--source", required=True, help="image_gen 已生成图片路径")
    parser.add_argument("--style", default="卡通数字人风格", help="风格名称")
    parser.add_argument("--prompt", required=True, help="最终使用的生成 prompt")
    parser.add_argument("--role-id", default=None, help="角色 ID")
    parser.add_argument("--task-type", default="image", help="image / video / poster / banner")
    parser.add_argument("--reference-image", default=None, help="参考图路径，没有则留空")
    parser.add_argument("--base-score", type=float, required=True, help="基础质量评分")
    parser.add_argument("--director-score", type=float, required=True, help="总监审美评分")
    parser.add_argument("--final-score", type=float, required=True, help="最终评分")
    parser.add_argument("--comment", default="", help="评审说明")
    parser.add_argument("--save-dir", default=str(DEFAULT_SAVE_DIR), help="输出目录")
    parser.add_argument("--filename-stem", default=None, help="自定义文件名前缀，不含扩展名")
    parser.add_argument("--upscaled-image-path", default=None, help="高清增强后的图片路径；没有则等于最终图片路径")
    return parser.parse_args()


def main():
    args = parse_args()
    source = Path(args.source).expanduser()
    if not source.exists() or not source.is_file():
        raise FileNotFoundError(f"source 不存在或不是文件: {source}")

    save_dir = Path(args.save_dir).expanduser()
    save_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    stem = args.filename_stem or f"role_image_{safe_name(args.style)}_{timestamp}"
    suffix = source.suffix.lower() if source.suffix else ".png"
    local_image_path = save_dir / f"{safe_name(stem)}{suffix}"
    shutil.copy2(source, local_image_path)

    upscaled_image_path = args.upscaled_image_path or str(local_image_path)
    manifest_path = local_image_path.with_suffix(".json")
    payload = {
        "status": "success",
        "role_id": args.role_id,
        "task_type": args.task_type,
        "style": args.style,
        "generation_engine": "built-in image_gen / image2",
        "reference_image": args.reference_image,
        "prompt": args.prompt,
        "local_image_path": str(local_image_path),
        "upscaled_image_path": upscaled_image_path,
        "manifest_path": str(manifest_path),
        "base_score": args.base_score,
        "director_score": args.director_score,
        "final_score": args.final_score,
        "comment": args.comment,
        "created_at": timestamp,
    }
    manifest_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
