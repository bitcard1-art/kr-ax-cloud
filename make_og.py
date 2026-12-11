#!/usr/bin/env python3
"""KR AX Cloud OG image (1200x630) — dark navy · gold · white."""
from PIL import Image, ImageDraw, ImageFont
import os

W, H = 1200, 630
FONT_DIR = os.path.join(os.path.dirname(__file__), "..", "b2b-aidodo", "fonts")
BOLD = os.path.join(FONT_DIR, "NanumGothic-Bold.ttf")
REG = os.path.join(FONT_DIR, "NanumGothic-Regular.ttf")

img = Image.new("RGB", (W, H), (15, 23, 42))
d = ImageDraw.Draw(img)

# vertical gradient + radial-ish glow
for y in range(H):
    t = y / H
    r = int(15 + (19 - 15) * t)
    g = int(23 + (31 - 23) * t)
    b = int(42 + (56 - 42) * t)
    d.line([(0, y), (W, y)], fill=(r, g, b))
glow = Image.new("RGB", (W, H), (0, 0, 0))
gd = ImageDraw.Draw(glow)
gd.ellipse([W * 0.55, -260, W * 1.25, 260], fill=(40, 58, 96))
gd.ellipse([-220, H - 230, 320, H + 210], fill=(58, 42, 20))
img = Image.blend(img, glow, 0.42)
d = ImageDraw.Draw(img)

# grid lines
for x in range(0, W, 64):
    d.line([(x, 0), (x, H)], fill=(24, 33, 53), width=1)
for y in range(0, H, 64):
    d.line([(0, y), (W, y)], fill=(24, 33, 53), width=1)

def f(path, size):
    return ImageFont.truetype(path, size)

# brand mark
d.rounded_rectangle([72, 64, 130, 122], radius=14, fill=(15, 23, 42), outline=(60, 78, 110))
d.line([(84, 110), (101, 76), (118, 110)], fill=(255, 255, 255), width=5)
d.rectangle([114, 106, 122, 114], fill=(176, 131, 68))

brand = f(BOLD, 26)
d.text((148, 74), "KR AX CLOUD", font=brand, fill=(255, 255, 255))
d.text((148, 106), "KRSYS Inc. · Cloud AX SaaS", font=f(REG, 17), fill=(150, 165, 185))

# eyebrow
d.rounded_rectangle([72, 176, 430, 214], radius=19, fill=(30, 30, 34), outline=(120, 90, 50))
d.text((92, 185), "중소기업용 클라우드 AX SaaS", font=f(BOLD, 18), fill=(232, 213, 183))

# headline — three lines, measured so nothing collides
h1a = f(BOLD, 50)
h1b = f(BOLD, 40)
h1c = f(BOLD, 50)
d.text((72, 246), "직원을 줄이지 않고,", font=h1a, fill=(255, 255, 255))
d.text((72, 312), "반복 업무·거래·콜센터가", font=h1b, fill=(255, 255, 255))
d.text((72, 372), "스스로 돌아갑니다", font=h1c, fill=(201, 154, 85))

# gold rule + sub
d.rectangle([72, 456, 152, 460], fill=(176, 131, 68))
d.text((72, 478), "AI가 실행하고, 사람이 승인합니다", font=f(BOLD, 24), fill=(222, 230, 240))
d.text((72, 514), "KR OFFICE · PANCK(판크) · Multi-PPR · TRACE 결합", font=f(REG, 18), fill=(160, 174, 192))

# bottom facts
facts = [("1호 자사 실증", "b2b.aidodo.kr 가동 중"), ("출원특허", "2건"), ("창업자·의장", "이영도")]
x = 72
for k, v in facts:
    d.text((x, 566), k, font=f(REG, 13), fill=(140, 154, 174))
    d.text((x, 585), v, font=f(BOLD, 17), fill=(226, 232, 240))
    x += 300

d.text((1030, 590), "krsys.net", font=f(REG, 17), fill=(176, 131, 68))

out = os.path.join(os.path.dirname(__file__), "assets", "og-ax.jpg")
img.save(out, "JPEG", quality=90, optimize=True)
print("wrote", out, os.path.getsize(out))
