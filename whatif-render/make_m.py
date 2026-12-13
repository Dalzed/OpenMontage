"""Stapler-reference style finisher: grade + 2-3 word white captions + voice + designed sound.
Usage: make_m.py m01 [frames_dir] [out.mp4]"""
import sys, os, json, re, math, subprocess, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
sys.path.insert(0, '/tmp/z'); import camfx

W, H, FPS, SR = 1080, 1920, 24, 44100
V = sys.argv[1]
T = json.load(open("/tmp/z/timing.json"))[V]
DUR = T["dur"]; LS = [l[0] for l in T["lines"]] + [DUR]
FR = sys.argv[2] if len(sys.argv) > 2 else f"/tmp/z/f/{V}"
OUTD = "/tmp/z/final"
os.makedirs(OUTD, exist_ok=True)
NAMES = {"m01": "what_if_you_flicked_a_penny_off_the_empire_state_building",
         "m02": "what_if_you_opened_the_airlock_without_a_suit",
         "m03": "what_if_you_touched_the_window_at_the_bottom_of_the_ocean"}
OUT = sys.argv[3] if len(sys.argv) > 3 and not sys.argv[3].startswith("--") else f"{OUTD}/{V}_{NAMES.get(V, V)}.mp4"
FONT = ImageFont.truetype("/tmp/z/fonts/Inter-Bold.otf", 66)

# ---------------- captions ----------------
def word_times(text, start, length):
    words = text.split()
    wts = [len(re.sub(r"[^\w$]", "", w)) + 2 + (2 if w[-1] in ",;" else 4 if w[-1] in ".?!" else 0) for w in words]
    tot = sum(wts); out, t = [], start
    for w, k in zip(words, wts):
        out.append((t, w)); t += length * k / tot
    return out
def chunks():
    res = []
    for (s, ln, txt) in T["lines"]:
        wt = word_times(txt, s, ln); cur = []
        for t, w in wt:
            cur.append((t, w))
            if len(cur) == 3 or w[-1] in ",.?!" or sum(len(x[1]) for x in cur) > 14:
                res.append([cur[0][0], None, " ".join(x[1] for x in cur)]); cur = []
        if cur: res.append([cur[0][0], None, " ".join(x[1] for x in cur)])
        res[-1][1] = s + ln + 0.12
    for a, b in zip(res, res[1:]):
        if a[1] is None or a[1] > b[0]: a[1] = b[0]
    res[-1][1] = res[-1][1] or DUR
    return [(a, b, re.sub(r"[.,;!?]+$", "", t)) for a, b, t in res]
_cc = {}
def cap(text):
    if text in _cc: return _cc[text]
    w = int(FONT.getlength(text)) + 80; h = 140
    im = Image.new("RGBA", (w, h)); d = ImageDraw.Draw(im)
    d.text((40, 30), text, font=FONT, fill=(0, 0, 0, 255))
    sh = im.filter(ImageFilter.GaussianBlur(9)); sh = Image.fromarray((np.array(sh) * [1, 1, 1, 0.85]).astype(np.uint8))
    sh2 = im.filter(ImageFilter.GaussianBlur(2)); sh2 = Image.fromarray((np.array(sh2) * [1, 1, 1, 0.55]).astype(np.uint8))
    out = Image.new("RGBA", (w, h)); out.alpha_composite(sh, (0, 4)); out.alpha_composite(sh2, (0, 2))
    d2 = ImageDraw.Draw(out); d2.text((40, 30), text, font=FONT, fill=(255, 255, 255, 255))
    _cc[text] = out; return out

# ---------------- grade ----------------
yy, xx = np.mgrid[0:H, 0:W]
VIG = (1 - 0.22 * (((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) ** 1.2).clip(0.6, 1)[..., None].astype(np.float32)
rng = np.random.default_rng(3)
def grade(a):
    x = a.astype(np.float32) / 255
    x = x * np.array([1.03, 1.0, 0.95], np.float32)               # warm
    x = np.clip((x - 0.5) * 1.06 + 0.5, 0, 1)                        # contrast
    x = x * VIG
    g = rng.normal(0, 0.012, (H // 2, W // 2, 1)).astype(np.float32).repeat(2, 0).repeat(2, 1)
    return (np.clip(x + g, 0, 1) * 255).astype(np.uint8)

def video(silent):
    caps = chunks(); n = int(round(DUR * FPS))
    pr = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                           "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-pix_fmt", "yuv420p", silent], stdin=subprocess.PIPE)
    for i in range(n):
        t = i / FPS
        im = Image.open(f"{FR}/{i:04d}.png").convert("RGB")
        if im.size != (W, H): im = im.resize((W, H), Image.LANCZOS).filter(ImageFilter.UnsharpMask(1.6, 50, 2))
        im = camfx.apply_cam(im, V, t)
        fr = Image.fromarray(grade(np.asarray(im))).convert("RGBA")
        fr = camfx.overlay(fr, V, t)
        for c0, c1, txt in caps:
            if c0 <= t < c1:
                c = cap(txt); fr.alpha_composite(c, (W // 2 - c.width // 2, 1282 - c.height // 2))
        pr.stdin.write(fr.convert("RGB").tobytes())
    pr.stdin.close(); pr.wait()

# ---------------- sound ----------------
def lp(x, a):  # one-pole lowpass, a in (0,1)
    from scipy.signal import lfilter
    return lfilter([a], [1, a - 1], x)
def noise(n): return rng.normal(0, 1, n)
def clink(dur=0.6, base=1.0, g=1.0):
    n = int(dur * SR); t = np.arange(n) / SR
    parts = [(2140, 0.18), (3610, 0.12), (5290, 0.08), (7480, 0.05), (9900, 0.03)]
    s = sum(np.sin(2 * np.pi * f * base * t + rng.uniform(0, 6)) * np.exp(-t / d) * (1 / (k + 1)) for k, (f, d) in enumerate(parts))
    s += noise(n) * np.exp(-t / 0.004) * 0.6
    return s * g * 0.35
def scrape(dur=0.6, g=1.0):
    n = int(dur * SR); x = noise(n) * (np.sin(np.linspace(0, np.pi, n)) ** 0.5)
    return (x - lp(x, 0.2)) * 0.08 * g
def whoosh(dur=0.7, g=1.0, up=True):
    n = int(dur * SR); x = noise(n); env_ = np.sin(np.linspace(0, np.pi, n)) ** 2
    a = np.linspace(0.02, 0.25, n) if up else np.linspace(0.25, 0.02, n)
    y = np.zeros(n); s = 0
    for i in range(n): s += a[i] * (x[i] - s); y[i] = s
    return y * env_ * 0.5 * g
def wind(dur, g_curve):
    n = int(dur * SR); x = noise(n); y = lp(x, 0.015); y2 = lp(x, 0.08) - lp(x, 0.02)
    m = 0.6 + 0.4 * np.sin(np.arange(n) / SR * 0.7) * np.sin(np.arange(n) / SR * 0.23 + 1)
    return (y * 3.0 + y2 * 0.5) * m * g_curve(np.arange(n) / SR)
def music(dur):
    """Calm, warm underscore: soft keys + pad, 76 bpm, Am - F - C - G."""
    n = int(dur * SR); out = np.zeros(n); beat = 60 / 76
    chords = [[220, 261.6, 329.6], [174.6, 220, 261.6], [130.8, 196, 261.6], [196, 246.9, 293.7]]
    mel = [659.3, 587.3, 523.3, 493.9, 523.3, 440, 392, 440]
    t_ = 0.0; k = 0
    while t_ < dur:
        ch = chords[k % 4]; m = int(t_ * SR); L = int(beat * 4 * SR)
        tt = np.arange(min(L + SR, n - m)) / SR
        for f in ch:
            pad = np.sin(2 * np.pi * f * tt) * 0.5 + np.sin(2 * np.pi * f * 2.003 * tt) * 0.15
            e = np.minimum(tt / 0.8, 1) * np.exp(-np.maximum(tt - beat * 4, 0) / 0.5)
            out[m:m + len(tt)] += pad * e * 0.05
        for j in range(2):
            f = mel[(2 * k + j) % len(mel)]; m2 = int((t_ + j * beat * 2) * SR)
            tt2 = np.arange(min(int(2.5 * SR), n - m2)) / SR
            if len(tt2) <= 0: continue
            key = (np.sin(2 * np.pi * f * tt2) + 0.3 * np.sin(2 * np.pi * 2 * f * tt2) + 0.1 * np.sin(2 * np.pi * 3 * f * tt2)) * np.exp(-tt2 / 0.9) * np.minimum(tt2 / 0.005, 1)
            out[m2:m2 + len(tt2)] += key * 0.07
        t_ += beat * 4; k += 1
    return out
def put(buf, t, s, g=1.0):
    i = int(t * SR)
    if i >= len(buf): return
    s = s[:len(buf) - i]; buf[i:i + len(s)] += s * g

def sound_m01(n):
    fx = np.zeros(n); d = n / SR
    def wc(t):
        g = np.full_like(t, 0.15)
        g += 0.6 * ((t > LS[0] + 2.4) & (t < LS[4] - 0.1))
        g += 0.35 * ((t > LS[5]) & (t < LS[6]))
        return np.convolve(g, np.ones(4410) / 4410, mode='same') * 0.5
    fx += wind(d, wc)
    put(fx, 1.75, scrape(0.55, 1.2)); put(fx, 2.45, clink(0.3, 1.1, 0.35))
    for c in LS[1:-1]: put(fx, c - 0.32, whoosh(0.6, 0.8))
    h = LS[4] + 1.4
    put(fx, h, clink(0.9, 1.0, 1.0)); put(fx, h + 0.42, clink(0.6, 1.03, 0.55)); put(fx, h + 0.62, clink(0.4, 1.06, 0.3))
    put(fx, h + 0.7, scrape(2.0, 0.35))
    put(fx, LS[5] + 0.2, whoosh(1.6, 1.2))
    put(fx, LS[6] - 0.75, clink(0.6, 0.97, 0.6))
    return fx

def music_space(dur):
    """Cold, slow ambient: detuned saw-ish pad through lowpass + sparse glassy arpeggio, Dm - Bb - F - C, 64 bpm."""
    n = int(dur * SR); out = np.zeros(n); beat = 60 / 64
    chords = [[146.8, 174.6, 220], [116.5, 146.8, 174.6], [174.6, 220, 261.6], [130.8, 164.8, 196]]
    t_ = 0.0; k = 0
    while t_ < dur:
        ch = chords[k % 4]; m = int(t_ * SR); L = int(beat * 4 * SR)
        tt = np.arange(min(L + SR, n - m)) / SR
        e = np.minimum(tt / 1.5, 1) * np.exp(-np.maximum(tt - beat * 4, 0) / 0.6)
        for f in ch:
            for det in (0.997, 1.003):
                ph = 2 * np.pi * f * det * tt
                out[m:m + len(tt)] += (np.sin(ph) + 0.33 * np.sin(3 * ph) + 0.2 * np.sin(5 * ph)) * e * 0.022
        for j in range(4):
            f = ch[j % 3] * 4; m2 = int((t_ + j * beat) * SR)
            tt2 = np.arange(min(int(1.8 * SR), n - m2)) / SR
            if len(tt2) <= 0: continue
            out[m2:m2 + len(tt2)] += np.sin(2 * np.pi * f * tt2) * np.exp(-tt2 / 0.6) * np.minimum(tt2 / 0.004, 1) * 0.025
        t_ += beat * 4; k += 1
    out = lp(out, 0.25)
    sub = np.sin(2 * np.pi * 36.7 * np.arange(n) / SR) * 0.04
    return out + sub
def hiss(dur, g=1.0, a=0.35, att=0.05, rel=0.4):
    n = int(dur * SR); x = lp(noise(n), a); t = np.arange(n) / SR
    return x * np.minimum(t / att, 1) * np.minimum((dur - t) / rel, 1).clip(0, 1) * g * 0.25
def beep(f=4096, dur=0.07, g=1.0):
    t = np.arange(int(dur * SR)) / SR; return np.sign(np.sin(2 * np.pi * f * t)) * 0.12 * g * np.minimum(t / 0.002, 1) * np.minimum((dur - t) / 0.004, 1)
def thump(g=1.0, f=55):
    t = np.arange(int(0.35 * SR)) / SR; return np.sin(2 * np.pi * f * t * (1 - 0.3 * t)) * np.exp(-t / 0.09) * 0.5 * g
def clunk(g=1.0):
    a = thump(g, 70); b = clink(0.25, 0.6, 0.5 * g); a[:len(b)] += b; return a
def sound_m02(n):
    fx = np.zeros(n)
    put(fx, LS[0] + 0.3, clunk(0.7)); put(fx, LS[0] + 1.6, clunk(1.0))          # wheel turns, latch releases
    put(fx, LS[0] + 1.8, hiss(2.4, 0.8, 0.5, 0.6, 0.4))                         # seal cracks
    put(fx, LS[1] - 0.3, hiss(4.3, 2.2, 0.3, 0.15, 1.6))                        # air rushes out
    put(fx, LS[1] - 0.3, whoosh(1.2, 1.2))
    for i in range(70):                                                         # boiling: tiny pops
        tp = LS[2] + 1.6 + rng.uniform(0, LS[3] - LS[2] - 1.7) * (rng.uniform(0, 1) ** 0.5)
        put(fx, tp, clink(0.05, rng.uniform(2.5, 4.0), 0.12))
    put(fx, LS[3] + 0.1, hiss(1.8, 0.5, 0.15, 0.3, 0.5))                        # pouch crinkles and swells
    put(fx, LS[3] + 1.75, thump(0.6, 90))
    for i in range(3): put(fx, LS[4] + 2.2 + i * 0.12, beep())                  # 15 s chime
    for i in range(4): put(fx, LS[4] + 0.4 + i * 0.95 * (1 + i * 0.12), thump(0.9 - 0.15 * i, 48))   # heartbeat slowing
    put(fx, LS[5] + 2.85, clunk(1.4)); put(fx, LS[5] + 2.85, whoosh(1.0, 0.8, False))   # hatch slams
    put(fx, LS[5] + 2.4, hiss(2.6, 1.6, 0.35, 0.2, 1.2))                        # air rushes back
    put(fx, LS[6] + 0.6, clunk(0.6))
    put(fx, LS[6] - 0.32, whoosh(0.6, 0.6))
    return fx

def music_deep(dur):
    """Deep, slow and heavy: sub drone, low felt-piano fifths, sonar-like sine pings. E minor, 56 bpm."""
    n = int(dur * SR); t = np.arange(n) / SR; beat = 60 / 56
    out = (np.sin(2 * np.pi * 41.2 * t) * 0.05 + np.sin(2 * np.pi * 82.4 * t + 0.3 * np.sin(2 * np.pi * 0.07 * t)) * 0.02) * np.minimum(t / 3, 1)
    roots = [82.4, 65.4, 73.4, 61.7]
    k = 0; t_ = 0.0
    while t_ < dur:
        r = roots[k % 4]
        for f, g in ((r * 2, 0.08), (r * 3, 0.05), (r * 4, 0.03)):
            m = int(t_ * SR); tt = np.arange(min(int(4.5 * SR), n - m)) / SR
            if len(tt) <= 0: continue
            out[m:m + len(tt)] += (np.sin(2 * np.pi * f * tt) + 0.2 * np.sin(4 * np.pi * f * tt)) * np.exp(-tt / 1.6) * np.minimum(tt / 0.01, 1) * g
        t_ += beat * 4; k += 1
    return lp(out, 0.3)
def sonar(g=1.0):
    t = np.arange(int(2.5 * SR)) / SR
    return np.sin(2 * np.pi * 1180 * t) * np.exp(-t / 0.5) * np.minimum(t / 0.01, 1) * 0.12 * g
def groan(dur=1.5, g=1.0, f0=60):
    n = int(dur * SR); t = np.arange(n) / SR; f = f0 * (1 + 0.15 * np.sin(2 * np.pi * 0.8 * t))
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * (1 + 0.4 * lp(noise(n), 0.01) * 20)
    return x * np.sin(np.linspace(0, np.pi, n)) ** 2 * 0.18 * g
def crack(g=1.0):
    x = noise(int(0.5 * SR)); t = np.arange(len(x)) / SR
    return (x - lp(x, 0.3)) * np.exp(-t / 0.06) * 0.6 * g
def sound_m03(n):
    fx = np.zeros(n)
    put(fx, 0.6, sonar(0.8)); put(fx, 9.0, sonar(0.6)); put(fx, 31.9, sonar(0.8))
    put(fx, LS[0] + 4.1, groan(2.2, 1.0, 55))                                   # pressure presses in
    for i in range(10): put(fx, LS[1] + 0.2 + i * 0.3, beep(2400, 0.03, 0.5))   # depth counter ticks
    put(fx, LS[2] - 0.3, whoosh(1.4, 1.2, False)); put(fx, LS[2] + 2.0, thump(1.3, 38))   # Everest drops and lands
    put(fx, LS[3] + 1.8, clunk(1.0)); put(fx, LS[3] + 1.85, hiss(0.4, 0.4, 0.2, 0.01, 0.3))  # floodlights cut
    put(fx, LS[4] + 1.4, groan(3.2, 1.1, 48))                                   # cone squeezes into its seat
    put(fx, LS[5] + 0.9, crack(1.0)); put(fx, LS[5] + 1.15, crack(0.7)); put(fx, LS[5] + 1.4, crack(0.5))
    put(fx, LS[5] + 2.3, hiss(1.2, 3.0, 0.6, 0.05, 0.6)); put(fx, LS[5] + 2.3, whoosh(0.9, 1.6))
    for c in (LS[1], LS[3], LS[6]): put(fx, c - 0.32, whoosh(0.6, 0.5))
    return fx
MUSIC = {"m02": music_space, "m03": music_deep}
SFX = {"m01": sound_m01, "m02": sound_m02, "m03": sound_m03}

def fx_limit(fx, v, speech_db=-7.0, gap_db=-3.0):
    """Keep sound effects under the voice: RMS of fx never exceeds voice level minus speech_db while talking (gap_db in pauses)."""
    win = int(0.05 * SR); k = np.ones(win) / win
    rv = np.sqrt(np.convolve(v * v, k, mode='same')); rf = np.sqrt(np.convolve(fx * fx, k, mode='same')) + 1e-9
    talk = np.convolve((rv > 0.02).astype(float), np.ones(int(0.3 * SR)) / int(0.3 * SR), mode='same') > 0.05
    vm = np.median(rv[rv > 0.02])
    cap = np.where(talk, np.maximum(rv, vm * 0.6) * 10 ** (speech_db / 20), vm * 10 ** (gap_db / 20))
    gain = np.minimum(1.0, cap / rf)
    # smooth: fast attack, slow release
    from scipy.ndimage import minimum_filter1d
    gain = minimum_filter1d(gain, int(0.03 * SR))
    gain = np.convolve(gain, np.ones(int(0.08 * SR)) / int(0.08 * SR), mode='same')
    return fx * 0.8 * np.clip(gain, 0, 1)

def audio(out_wav):
    v, sr = None, None
    with wave.open(f"/tmp/z/voice_{V}.wav") as w:
        sr = w.getframerate(); v = np.frombuffer(w.readframes(w.getnframes()), np.int16 if w.getsampwidth() == 2 else np.int32).astype(np.float64)
        v /= 32768 if w.getsampwidth() == 2 else 2 ** 31
    n = int(DUR * SR); v = np.pad(v, (0, max(0, n - len(v))))[:n]
    mu = MUSIC.get(V, music)(DUR)
    if V == "m03":
        tt_ = np.arange(len(mu)) / SR; mu *= 1 - 0.9 * np.clip((tt_ - (LS[5] + 2.3)) / 0.1, 0, 1) * np.clip((LS[6] - tt_) / 0.3, 0, 1)
    if V == "m02":
        tt_ = np.arange(len(mu)) / SR; mu *= 1 - 0.85 * np.clip((tt_ - (LS[4] + 3.4)) / 1.5, 0, 1) * np.clip((LS[5] + 0.8 - tt_) / 0.6, 0, 1)
    env_ = np.convolve(np.abs(v), np.ones(4410) / 4410, mode='same'); duck = 1 - 0.55 * np.clip(env_ / (env_.max() * 0.3), 0, 1)
    fx = SFX.get(V, lambda n: np.zeros(n))(n)
    fx = fx_limit(fx, v) if not os.environ.get("NOFX") else fx * 0
    mix = v * 1.0 + mu * duck * 0.55 + fx
    fade = np.ones(n); f = int(0.25 * SR); fade[:f] = np.linspace(0, 1, f); fade[-f:] = np.linspace(1, 0, f)
    mix *= fade; mix /= max(1e-6, np.abs(mix).max() / 0.9)
    with wave.open(out_wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix * 32767).astype(np.int16).tobytes())

if __name__ == "__main__" and "--mux" in sys.argv:
    import shutil
    try: FF = shutil.which("ffmpeg") or __import__("imageio_ffmpeg").get_ffmpeg_exe()
    except Exception: raise SystemExit("ffmpeg not found: pip install imageio-ffmpeg")
    _P = subprocess.Popen
    def _popen(cmd, *a, **k):
        if cmd and cmd[0] == "ffmpeg": cmd = [FF] + cmd[1:]
        return _P(cmd, *a, **k)
    subprocess.Popen = _popen
    aud = sys.argv[sys.argv.index("--mux") + 1]
    silent = f"/tmp/z/{V}_silent.mp4"; video(silent)
    subprocess.run([FF, "-y", "-loglevel", "error", "-i", silent, "-i", aud, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", OUT], check=True)
    print("OUT", OUT); sys.exit(0)

if __name__ == "__main__":
    silent = f"/tmp/z/{V}_silent.mp4"; wav = f"/tmp/z/{V}_mix.wav"
    audio(wav)
    if "--audio-only" not in sys.argv: video(silent)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", wav, "-af", "highpass=f=60,acompressor=threshold=-20dB:ratio=2.5:attack=8:release=120,loudnorm=I=-14:TP=-1.5:LRA=9",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", OUT], check=True)
    print("OUT", OUT)
