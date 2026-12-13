"""Post camera moves and glowing data readouts for the what-if reels (no re-render needed)."""
import math, numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
W, H = 1080, 1920
FB = "/tmp/z/fonts/Inter-Bold.otf"
F_LAB = ImageFont.truetype(FB, 36); F_VAL = ImageFont.truetype(FB, 104)
YEL = (255, 210, 74)
def sm(x): x = min(max(x, 0.0), 1.0); return x * x * (3 - 2 * x)
def cnt(a, b, t0, d, fmt):
    return lambda t: fmt(a + (b - a) * sm((t - t0) / d))
# events: shake (t, px, decay_s) ; rumble (t0, t1, px) ; punch (t, zoom, dur) ; readout (t0, t1, label, value_fn)
FX = {
 "m01": dict(
   shake=[(1.92, 4, 0.15), (24.30, 16, 0.28), (24.72, 5, 0.15), (33.55, 6, 0.2)],
   rumble=[(13.0, 22.8, 1.6), (29.3, 33.4, 2.2)],
   punch=[(2.55, 1.06, 0.9), (15.3, 1.04, 1.2), (24.30, 1.08, 0.7)],
   readout=[(12.55, 15.05, "SPEED STOPS RISING", lambda t: "~50 FT"),
            (15.30, 18.75, "TOP SPEED", cnt(0, 1, 15.3, 0.6, lambda k: "30–50 MPH" if k > 0.99 else f"{int(30 * k)} MPH")),
            (29.45, 33.30, "UPDRAFT", lambda t: "↑ PUSHES IT BACK")]),
 "m02": dict(
   shake=[(1.75, 7, 0.2), (26.96, 16, 0.3), (24.75, 4, 0.2)],
   rumble=[(4.0, 7.2, 3.2), (26.4, 27.0, 2.5)],
   punch=[(4.30, 1.05, 1.0), (18.80, 1.04, 1.4), (26.96, 1.07, 0.6)],
   readout=[(4.45, 8.60, "CABIN PRESSURE", cnt(14.7, 0.0, 4.6, 2.2, lambda v: f"{v:.1f} PSI")),
            (24.25, 28.85, "TIME TO GET BACK IN", lambda t: "~90 SECONDS")]),
 "m03": dict(
   shake=[(14.03, 14, 0.3), (19.03, 4, 0.15), (28.61, 10, 0.25), (28.86, 6, 0.2), (30.0, 18, 0.35)],
   rumble=[(4.2, 6.6, 2.0), (23.3, 26.9, 1.6)],
   punch=[(4.25, 1.05, 1.2), (14.03, 1.06, 0.7), (28.61, 1.06, 0.9)],
   readout=[(2.40, 6.95, "PRESSURE ON YOUR HAND", cnt(0, 8, 2.5, 1.4, lambda v: f"{int(round(v))} TONS / SQ IN")),
            (12.20, 16.95, "EVEREST, 29,032 FT", lambda t: "PEAK STILL" if t < 14.6 else "6,800 FT UNDER", 40),
            (17.40, 21.70, "SUNLIGHT ENDS", lambda t: "~3,000 FT DOWN")]),
}
def xform(v, t):
    e = FX.get(v, {}); z = 1.0; dx = dy = 0.0
    for t0, zz, d in e.get("punch", []):
        u = (t - t0) / d
        if 0 <= u <= 1: z *= 1 + (zz - 1) * (sm(u / 0.25) if u < 0.25 else 1 - sm((u - 0.25) / 0.75))
    for t0, px, dc in e.get("shake", []):
        if t >= t0 and t < t0 + dc * 6:
            a = px * math.exp(-(t - t0) / dc); dx += a * math.sin(t * 91.0 + t0); dy += a * math.cos(t * 77.0 + 2 * t0)
    for t0, t1, px in e.get("rumble", []):
        if t0 <= t <= t1:
            k = min(1, (t - t0) / 0.4, (t1 - t) / 0.4)
            dx += px * k * (math.sin(t * 53) + 0.5 * math.sin(t * 131)); dy += px * k * (math.cos(t * 61) + 0.5 * math.sin(t * 117))
    return z, dx, dy
def apply_cam(im, v, t):
    z, dx, dy = xform(v, t)
    if z == 1.0 and dx == 0 and dy == 0: return im
    z = max(z, 1.0 + (abs(dx) + abs(dy)) * 2.2 / W + 0.004)   # never show the border
    a = 1 / z; cx, cy = W / 2, H / 2
    return im.transform((W, H), Image.AFFINE, (a, 0, cx - a * cx + dx, 0, a, cy - a * cy + dy), resample=Image.BICUBIC)
_cache = {}
def readout_img(label, value):
    key = (label, value)
    if key in _cache: return _cache[key]
    w, h = 1000, 260; im = Image.new("RGBA", (w, h)); d = ImageDraw.Draw(im)
    lab = " ".join(label)  # letter-spaced
    d.text((w / 2, 56), lab, font=F_LAB, fill=(255, 255, 255, 215), anchor="mm")
    d.text((w / 2, 158), value, font=F_VAL, fill=YEL + (255,), anchor="mm")
    glow = Image.new("RGBA", (w, h)); dg = ImageDraw.Draw(glow)
    dg.text((w / 2, 158), value, font=F_VAL, fill=(255, 170, 30, 255), anchor="mm")
    glow = glow.filter(ImageFilter.GaussianBlur(18))
    sh = im.filter(ImageFilter.GaussianBlur(8)); sh = Image.fromarray((np.array(sh) * [0, 0, 0, 0.6]).astype(np.uint8))
    out = Image.new("RGBA", (w, h)); out.alpha_composite(sh, (0, 4)); out.alpha_composite(glow); out.alpha_composite(glow); out.alpha_composite(im)
    _cache[key] = out; return out
def overlay(fr, v, t):
    for r in FX.get(v, {}).get("readout", []):
        t0, t1, lab, fn = r[:4]; y0 = r[4] if len(r) > 4 else 300
        if t0 <= t < t1:
            a = min(sm((t - t0) / 0.25), sm((t1 - t) / 0.2)); rise = int(24 * (1 - sm((t - t0) / 0.3)))
            img = readout_img(lab, fn(t))
            if a < 1:
                arr = np.array(img); arr[..., 3] = (arr[..., 3] * a).astype(np.uint8); img = Image.fromarray(arr)
            fr.alpha_composite(img, (W // 2 - img.width // 2, y0 + rise))
    return fr
