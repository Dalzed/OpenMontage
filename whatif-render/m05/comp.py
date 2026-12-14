"""m05 compositor (runs on the PC): rendered frames + HUD labels + word captions + final audio -> mp4.
Usage: python comp.py FRAMES_DIR OUT.mp4   (frames: 0001.png.. at 30 fps, 1080x1920; audio audio/m05.m4a)
Paths resolve relative to this file, so the folder can live anywhere."""
import sys, os, json, math, subprocess, numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(HERE, "fonts", "Fredoka.ttf")
T = json.load(open(os.path.join(HERE, "m05_timing.json"))); WORDS = json.load(open(os.path.join(HERE, "m05_words.json")))
FPS = 30; W, H = 1080, 1920; DUR = T["dur"]
_fc = {}
def font(sz, wt="Bold"):
    if (sz, wt) not in _fc:
        f = ImageFont.truetype(FONT, sz); f.set_variation_by_name(wt); _fc[(sz, wt)] = f
    return _fc[(sz, wt)]
def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def ease(u): u = clamp(u); return u * u * (3 - 2 * u)
def spr(u): u = clamp(u); return 1 - math.exp(-6 * u) * math.cos(9 * u) if u < 1 else 1.0
NIGHT = (29, 32, 82); SUN = (255, 200, 74); CREAM = (255, 244, 226); MIST = (146, 152, 212)

# (start, end, tag, line, x, y)  -- every number here is in the script and fact-checked
LABELS = [
    (2.6, 5.9, "SATURN", "no solid surface", 80, 300),
    (12.9, 16.3, "AMMONIA ICE CLOUDS", "winds 1,000+ mph", 80, 300),
    (19.8, 21.8, "PRESSURE", "beyond the deepest ocean", 80, 300),
    (22.6, 25.2, "DIAMOND RAIN", "a real scientific theory", 80, 300),
    (26.2, 29.6, "METALLIC HYDROGEN", "liquid metal, deep inside", 80, 300),
    (35.8, 39.7, "SATURN'S DENSITY", "0.69 g/cm3 (water is 1.0)", 80, 300),
]
SPEED = (7.0, 8.8, 79000)          # roll to 'almost 80,000 mph' (Saturn escape velocity 35.5 km/s)

def chunks():
    out, cur = [], []
    for w in WORDS:
        cur.append(w)
        if len(cur) >= 3 or w["w"].rstrip().endswith((".", "?", "!", ",")) or (len(cur) == 2 and len(w["w"]) > 7):
            out.append(cur); cur = []
    if cur: out.append(cur)
    res = []
    for i, c in enumerate(out):
        s = c[0]["s"]; e = out[i + 1][0]["s"] if i + 1 < len(out) else c[-1]["e"] + 0.5
        res.append((s, min(e, c[-1]["e"] + 0.6), " ".join(x["w"].strip() for x in c)))
    return res
CH = chunks()
HOT = {"SATURN", "SATURN?", "GROUND", "GAS", "80,000", "METEOR", "SUIT", "AMMONIA", "ICE", "1,000", "DARK", "HOT", "PRESSURE",
       "DIAMONDS", "LIQUID", "METAL", "FLOOR", "FLOAT", "WATER", "BATHTUB", "PLANET"}

def txt(d, xy, s, sz, fill, wt="Bold", anchor="la", stroke=0):
    d.text(xy, s, font=font(sz, wt), fill=fill, anchor=anchor, stroke_width=stroke, stroke_fill=NIGHT)

def overlay(img, t):
    d = ImageDraw.Draw(img)
    for s, e, tag, line, x, y in LABELS:
        if s <= t < e:
            a = ease((t - s) / 0.25) * (1 - ease((t - (e - 0.2)) / 0.2))
            wpx = int(560 * a)
            if wpx > 4:
                pl = Image.new("RGB", (560, 120), NIGHT); pd = ImageDraw.Draw(pl)
                pd.rectangle((0, 0, 8, 120), fill=SUN)
                txt(pd, (30, 16), tag, 32, SUN, "SemiBold"); txt(pd, (30, 58), line, 38, CREAM)
                img.paste(pl.crop((0, 0, wpx, 120)), (x, y))
    s0, s1, v = SPEED
    if s0 - 0.2 <= t < 11.8:
        k = ease((t - s0) / (s1 - s0)); val = int(v * k / 100) * 100
        d.rounded_rectangle((80, 300, 600, 470), 30, fill=NIGHT)
        txt(d, (110, 318), "ENTRY SPEED", 30, MIST, "SemiBold")
        txt(d, (110, 358), f"{val:,} MPH", 76, (255, 107, 94) if k > 0.98 else SUN)
    for s, e, words in CH:
        if s <= t < e:
            up = words.upper(); a = spr((t - s) / 0.18)
            hot = any(w.strip(",.?!") in HOT or w in HOT for w in up.split())
            txt(d, (540, 1410 + int(14 * (1 - a))), up.rstrip(",."), 78, SUN if hot else (255, 255, 255), anchor="ma", stroke=9)
    return img

if __name__ == "__main__":
    fr, out = sys.argv[1], sys.argv[2]
    names = sorted(f for f in os.listdir(fr) if f.endswith(".png"))
    n = int(round(DUR * FPS))
    tmp = out + ".video.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                          "-i", "-", "-c:v", "libx264", "-crf", "17", "-preset", "slow", "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    for i in range(n):
        f = names[min(int(i * len(names) / n), len(names) - 1)]
        img = Image.open(os.path.join(fr, f)).convert("RGB").resize((W, H))
        p.stdin.write(np.asarray(overlay(img, i / FPS)).tobytes())
    p.stdin.close(); p.wait()
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-i", os.path.join(HERE, "audio", "m05.m4a"), "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-shortest", out], check=True)
    os.remove(tmp); print("wrote", out)
