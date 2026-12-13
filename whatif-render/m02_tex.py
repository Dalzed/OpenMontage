from PIL import Image, ImageDraw, ImageFont
import math
O = "/tmp/z/tex/m02/"
F = lambda w, s: ImageFont.truetype(f"/usr/share/fonts/opentype/inter/Inter-{w}.otf", s)
# ---- 7-seg LCD ----
SEG = {'0':'abcdef','1':'bc','2':'abged','3':'abgcd','4':'fgbc','5':'afgcd','6':'afgedc','7':'abc','8':'abcdefg','9':'abcdfg','-':'g',' ':''}
def seg_polys(x, y, w, h, t):
    sk = 0.10 * w; g = t * 0.18
    def H_(x1, x2, yy): return [(x1, yy), (x1 + t / 2, yy - t / 2), (x2 - t / 2, yy - t / 2), (x2, yy), (x2 - t / 2, yy + t / 2), (x1 + t / 2, yy + t / 2)]
    def V_(xx, y1, y2): return [(xx, y1), (xx + t / 2, y1 + t / 2), (xx + t / 2, y2 - t / 2), (xx, y2), (xx - t / 2, y2 - t / 2), (xx - t / 2, y1 + t / 2)]
    L, R, T, M, B = x + t / 2, x + w - t / 2, y + t / 2, y + h / 2, y + h - t / 2
    s = {'a': H_(L + g, R - g, T), 'g': H_(L + g, R - g, M), 'd': H_(L + g, R - g, B),
         'f': V_(L, T + g, M - g), 'b': V_(R, T + g, M - g), 'e': V_(L, M + g, B - g), 'c': V_(R, M + g, B - g)}
    return {k: [(px + sk * (1 - (py - y) / h), py) for px, py in v] for k, v in s.items()}
BG = (150, 160, 132); ON = (28, 32, 26); GHOST = (140, 150, 123)
def lcd(txt_big, txt_small, top, out, light=0.0):
    W, H = 780, 370
    bg = tuple(int(c + (l - c) * light) for c, l in zip(BG, (110, 205, 190)))
    ghost = tuple(int(c + (l - c) * light) for c, l in zip(GHOST, (100, 190, 176)))
    im = Image.new("RGB", (W, H), bg); d = ImageDraw.Draw(im)
    def draw_num(s, x, y, w, h, t, gap):
        for ch in s:
            if ch == ':':
                for cy in (y + h * 0.3, y + h * 0.7): d.ellipse([x + 4, cy - t * 0.6, x + 4 + t * 1.2, cy + t * 0.6], fill=ON)
                x += t * 2 + gap; continue
            pol = seg_polys(x, y, w, h, t)
            for k, p in pol.items(): d.polygon(p, fill=ON if k in SEG[ch] else ghost)
            x += w + gap
    draw_num(txt_big, 70, 130, 105, 175, 17, 22)
    draw_num(txt_small, 590, 200, 62, 105, 11, 14)
    d.text((90, 40), top[0], font=F("Bold", 50), fill=ON); draw_num(top[1], 470, 35, 56, 80, 10, 12)
    im.save(out)

def label(out):
    W, H = 1024, 1536
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    x0, y0, x1, y1 = 120, 330, 904, 1200
    d.rectangle([x0, y0, x1, y1], fill=(240, 238, 230, 255))
    d.rectangle([x0, y0, x1, y0 + 120], fill=(196, 52, 38, 255))
    d.text((x0 + 40, y0 + 25), "SPACE FOOD", font=F("Black", 70), fill=(255, 255, 255, 255))
    d.text((x0 + 40, y0 + 170), "MACARONI", font=F("Bold", 92), fill=(30, 30, 30, 255))
    d.text((x0 + 40, y0 + 275), "& CHEESE", font=F("Bold", 92), fill=(30, 30, 30, 255))
    d.text((x0 + 40, y0 + 410), "REHYDRATABLE", font=F("SemiBold", 40), fill=(80, 80, 80, 255))
    for i, ln in enumerate(["ADD 75 mL HOT WATER", "KNEAD 30 SEC, WAIT 5 MIN", "NET WT 62 g"]):
        d.text((x0 + 40, y0 + 490 + i * 56), ln, font=F("Medium", 38), fill=(60, 60, 60, 255))
    import random; random.seed(3); x = x0 + 40
    while x < x0 + 420:
        w = random.choice([3, 3, 6, 9]); d.rectangle([x, y1 - 160, x + w, y1 - 50], fill=(20, 20, 20, 255)); x += w + random.choice([3, 5, 7])
    d.text((x0 + 470, y1 - 140), "ISS MENU\nB-14 / 0627", font=F("Medium", 34), fill=(60, 60, 60, 255))
    im.save(out)
def decal(out):
    W, H = 1024, 1024
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.text((40, 40), "HATCH 1", font=F("Black", 120), fill=(25, 25, 25, 255))
    d.text((44, 190), "EV AIRLOCK - OUTER", font=F("Bold", 54), fill=(25, 25, 25, 255))
    d.rectangle([40, 300, 980, 470], outline=(25, 25, 25, 255), width=8)
    d.text((70, 320), "WARNING", font=F("Black", 60), fill=(190, 40, 30, 255))
    d.text((70, 395), "VERIFY ΔP = 0 BEFORE OPENING", font=F("Bold", 44), fill=(25, 25, 25, 255))
    im.save(out)
if __name__ == "__main__":
    label(O + "label.png"); decal(O + "decal.png")
    lcd("0:15", "00", ("ST", "  "), O + "lcd_test.png", 0.0)
