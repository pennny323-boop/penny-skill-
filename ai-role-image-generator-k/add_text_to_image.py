import sys
from PIL import Image, ImageDraw, ImageFont
import os

def add_copyright_text(image_path, output_path, main_title, sub_title):
    try:
        img = Image.open(image_path).convert("RGBA")
        width, height = img.size
        
        # 创建透明图层用于绘制文字
        txt_layer = Image.new('RGBA', img.size, (255, 255, 255, 0))
        draw = ImageDraw.Draw(txt_layer)
        
        # 尝试使用系统字体
        font_paths = [
            "/System/Library/Fonts/PingFang.ttc",
            "/System/Library/Fonts/STHeiti Medium.ttc",
            "/Library/Fonts/Arial Unicode.ttf"
        ]
        
        font_main = None
        font_sub = None
        
        for fp in font_paths:
            if os.path.exists(fp):
                try:
                    font_main = ImageFont.truetype(fp, int(height * 0.08))
                    font_sub = ImageFont.truetype(fp, int(height * 0.04))
                    break
                except:
                    continue
        
        if not font_main:
            font_main = ImageFont.load_default()
            font_sub = ImageFont.load_default()

        # 计算文字位置（居中）
        bbox_main = draw.textbbox((0, 0), main_title, font=font_main)
        w_main = bbox_main[2] - bbox_main[0]
        h_main = bbox_main[3] - bbox_main[1]
        
        bbox_sub = draw.textbbox((0, 0), sub_title, font=font_sub)
        w_sub = bbox_sub[2] - bbox_sub[0]
        h_sub = bbox_sub[3] - bbox_sub[1]
        
        x_main = (width - w_main) / 2
        y_main = (height - h_main - h_sub - 20) / 2
        
        x_sub = (width - w_sub) / 2
        y_sub = y_main + h_main + 20
        
        # 绘制文字（深色字 + 白色描边/阴影效果）
        # 主标题
        draw.text((x_main-2, y_main-2), main_title, font=font_main, fill=(255, 255, 255, 200))
        draw.text((x_main+2, y_main+2), main_title, font=font_main, fill=(255, 255, 255, 200))
        draw.text((x_main, y_main), main_title, font=font_main, fill=(30, 30, 30, 255))
        
        # 副标题
        draw.text((x_sub-1, y_sub-1), sub_title, font=font_sub, fill=(255, 255, 255, 180))
        draw.text((x_sub+1, y_sub+1), sub_title, font=font_sub, fill=(255, 255, 255, 180))
        draw.text((x_sub, y_sub), sub_title, font=font_sub, fill=(60, 60, 60, 255))
        
        # 合并图层
        out = Image.alpha_composite(img, txt_layer)
        out = out.convert("RGB")
        
        # 确保输出路径有正确的扩展名
        if not output_path.lower().endswith(('.png', '.jpg', '.jpeg')):
            output_path += ".png"
            
        out.save(output_path, quality=95)
        print(f"✅ 文案合成成功！保存至: {output_path}")
        
    except Exception as e:
        print(f"❌ 文案合成失败: {e}")

if __name__ == "__main__":
    if len(sys.argv) < 5:
        print("Usage: python add_text_to_image.py <image_path> <output_path> <main_title> <sub_title>")
        sys.exit(1)
    
    image_path = sys.argv[1]
    output_path = sys.argv[2]
    main_title = sys.argv[3]
    sub_title = sys.argv[4]
    
    add_copyright_text(image_path, output_path, main_title, sub_title)
