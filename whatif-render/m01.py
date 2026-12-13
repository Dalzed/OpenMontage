"""m01: What if you flicked a penny off the Empire State Building (photoreal macro, golden hour).
Usage: m01.py test t1 t2 ...   |   m01.py F0 F1  (frames into $OUT or /tmp/z/f/m01)
Env: RES (width, default 540), SPP (samples, default 24)."""
import sys, math, json, random
sys.path.insert(0, "/tmp/z")
from lib import *
import lib

T = json.load(open("/tmp/z/timing.json"))["m01"]
DUR = T["dur"]; LS = [l[0] for l in T["lines"]] + [T["dur"]]
RES = int(os.environ.get("RES", "540"))
sc = reset(int(os.environ.get("SPP", "24")))
sc.render.resolution_x, sc.render.resolution_y = RES, int(RES * 16 / 9)
sc.cycles.max_bounces = 6
random.seed(7)
G = 9.81

# ---------- sky + sun (golden hour, sun low in the west = -y side) ----------
wn = sc.world.node_tree.nodes; wl = sc.world.node_tree.links
env = wn.new('ShaderNodeTexEnvironment'); env.image = bpy.data.images.load("/tmp/z/ph/sunset_jhbcentral.hdr")
wtc = wn.new('ShaderNodeTexCoord'); wmp = wn.new('ShaderNodeMapping'); wmp.inputs['Rotation'].default_value = (0, 0, math.radians(float(os.environ.get("HROT", "-110"))))
wl.new(wtc.outputs['Generated'], wmp.inputs[0]); wl.new(wmp.outputs[0], env.inputs[0]); wl.new(env.outputs[0], wn['Background'].inputs[0])
wn['Background'].inputs[1].default_value = 0.8
bpy.ops.object.light_add(type='SUN'); sun = bpy.context.object
sun.data.energy = 3.6; sun.data.angle = math.radians(0.8); sun.data.color = (1.0, 0.74, 0.5)
sun.rotation_euler = Vector((-0.35, -1.0, 0.36)).normalized().to_track_quat('Z', 'Y').to_euler()  # light travels toward +y

HD = 320.0            # parapet base (86th floor)
LZ = HD + 1.2         # top of parapet ledge
HS = 250.0            # lower setback ledge
PR = 0.0095; PT = 0.00152

def M(name, col, metal=0, rough=0.5, **kw): return mat(name, col, metal, rough, **kw)
def haze(m, dist=1400.0, col=(1.0, 0.78, 0.58), k=1.6):
    N = m.node_tree.nodes; L = m.node_tree.links; out = N['Material Output']; b = N['Principled BSDF']
    cd = N.new('ShaderNodeCameraData'); dv = N.new('ShaderNodeMath'); dv.operation = 'DIVIDE'; dv.inputs[1].default_value = -dist
    L.new(cd.outputs['View Distance'], dv.inputs[0])
    ex = N.new('ShaderNodeMath'); ex.operation = 'EXPONENT'; L.new(dv.outputs[0], ex.inputs[0])
    f = N.new('ShaderNodeMath'); f.operation = 'SUBTRACT'; f.inputs[0].default_value = 1.0; L.new(ex.outputs[0], f.inputs[1])
    em = N.new('ShaderNodeEmission'); em.inputs[0].default_value = (*col, 1); em.inputs[1].default_value = k
    ms = N.new('ShaderNodeMixShader'); L.new(f.outputs[0], ms.inputs[0]); L.new(b.outputs[0], ms.inputs[1]); L.new(em.outputs[0], ms.inputs[2])
    L.new(ms.outputs[0], out.inputs['Surface']); return m
def noise_rough(m, scale, lo, hi, col_lo=None, col_hi=None, bump=0.0, bdist=0.002):
    N = m.node_tree.nodes; L = m.node_tree.links; b = N['Principled BSDF']
    tc = N.new('ShaderNodeTexCoord'); nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = scale; nz.inputs['Detail'].default_value = 8
    L.new(tc.outputs['Object'], nz.inputs['Vector'])
    mr = N.new('ShaderNodeMapRange'); mr.inputs[3].default_value = lo; mr.inputs[4].default_value = hi
    L.new(nz.outputs['Fac'], mr.inputs[0]); L.new(mr.outputs[0], b.inputs['Roughness'])
    if col_lo:
        cr = N.new('ShaderNodeValToRGB'); cr.color_ramp.elements[0].color = (*col_lo, 1); cr.color_ramp.elements[1].color = (*col_hi, 1)
        L.new(nz.outputs['Fac'], cr.inputs[0]); L.new(cr.outputs[0], b.inputs['Base Color'])
    if bump:
        n2 = N.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = scale * 12; n2.inputs['Detail'].default_value = 6
        L.new(tc.outputs['Object'], n2.inputs['Vector'])
        bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump; bp.inputs['Distance'].default_value = bdist
        L.new(n2.outputs['Fac'], bp.inputs['Height']); L.new(bp.outputs[0], b.inputs['Normal'])
    return m


PH = "/tmp/z/ph/"
def pbr(name, a, scale, tint=(1, 1, 1), nstr=1.0, rmul=1.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    N = m.node_tree.nodes; L = m.node_tree.links; b = N['Principled BSDF']
    tc = N.new('ShaderNodeTexCoord'); mp = N.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (scale, scale, scale)
    L.new(tc.outputs['Object'], mp.inputs[0])
    def tex(f, cs):
        t = N.new('ShaderNodeTexImage'); t.image = img(PH + f, cs); t.projection = 'BOX'; t.projection_blend = 0.2
        L.new(mp.outputs[0], t.inputs[0]); return t
    d = tex(a + "_diff.jpg", 'sRGB'); r = tex(a + "_rough.jpg", 'Non-Color'); n = tex(a + "_nor.jpg", 'Non-Color')
    mx = N.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs['Factor'].default_value = 1.0
    L.new(d.outputs[0], mx.inputs[6]); mx.inputs[7].default_value = (*tint, 1); L.new(mx.outputs[2], b.inputs['Base Color'])
    rm = N.new('ShaderNodeMath'); rm.operation = 'MULTIPLY'; rm.inputs[1].default_value = rmul; L.new(r.outputs[0], rm.inputs[0]); L.new(rm.outputs[0], b.inputs['Roughness'])
    nm = N.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = nstr; L.new(n.outputs[0], nm.inputs['Color']); L.new(nm.outputs[0], b.inputs['Normal'])
    return m

limestone = noise_rough(M("lime", (0.74, 0.68, 0.58), 0, 0.8), 3.0, 0.65, 0.92, (0.62, 0.56, 0.47), (0.8, 0.74, 0.64), 0.5, 0.004)
ledge_stone = noise_rough(M("ledge", (0.7, 0.64, 0.55), 0, 0.85), 40.0, 0.7, 0.95, (0.5, 0.45, 0.38), (0.78, 0.72, 0.62), 0.8, 0.0006)
limestone = pbr("lime2", "rough_concrete", 1.2, (1.0, 0.93, 0.82), 0.8)
ledge_stone = pbr("ledge2", "rough_concrete", 4.0, (1.0, 0.92, 0.8), 1.2)
alu = noise_rough(M("alu", (0.62, 0.6, 0.58), 1.0, 0.3), 2.0, 0.22, 0.45)

# ---------- building face: real piers + recessed window/spandrel wall ----------
bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0.3, 160)); back = bpy.context.object
back.scale = (90, 340, 1); back.rotation_euler = (math.radians(90), 0, 0)
def facade_mat():
    m = M("bay", (0.1, 0.1, 0.1), 0, 0.3); N = m.node_tree.nodes; L = m.node_tree.links; b = N['Principled BSDF']
    tc = N.new('ShaderNodeTexCoord'); sp = N.new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['Object'], sp.inputs[0])
    mz = N.new('ShaderNodeMath'); mz.operation = 'MULTIPLY'; mz.inputs[1].default_value = 340 / 3.8; L.new(sp.outputs[1], mz.inputs[0])
    fr = N.new('ShaderNodeMath'); fr.operation = 'FRACT'; L.new(mz.outputs[0], fr.inputs[0])
    win = N.new('ShaderNodeMath'); win.operation = 'LESS_THAN'; win.inputs[1].default_value = 0.62; L.new(fr.outputs[0], win.inputs[0])
    mix = N.new('ShaderNodeMix'); mix.data_type = 'RGBA'; L.new(win.outputs[0], mix.inputs['Factor'])
    mix.inputs[6].default_value = (0.52, 0.5, 0.47, 1); mix.inputs[7].default_value = (0.025, 0.03, 0.035, 1)
    L.new(mix.outputs[2], b.inputs['Base Color'])
    mt = N.new('ShaderNodeMath'); mt.operation = 'SUBTRACT'; mt.inputs[0].default_value = 1.0; L.new(win.outputs[0], mt.inputs[1])
    L.new(mt.outputs[0], b.inputs['Metallic'])
    rr = N.new('ShaderNodeMapRange'); L.new(win.outputs[0], rr.inputs[0]); rr.inputs[3].default_value = 0.35; rr.inputs[4].default_value = 0.03
    L.new(rr.outputs[0], b.inputs['Roughness'])
    return m
back.data.materials.append(facade_mat())
pier_src = box(0.62, 0.32, 1.0, name="pier"); pier_src.data.materials.append(limestone)
pts = [(x, 0.14, HD / 2) for x in [i * 2.0 - 40 for i in range(41)]]
piers = instancer("piers", pts, [(0, 0, 0)] * len(pts), [(1, 1, HD)] * len(pts), pier_src)
band_src = box(1.38, 0.06, 0.06, name="band"); band_src.data.materials.append(alu)
bp = []
for f in range(0, 88):
    for i in range(40):
        z = f * 3.8 + 3.8 * 0.62
        if abs(z - HD) < 30 or abs(z - HS) < 30 or z < 12 or (120 < z < 230):
            bp.append((i * 2.0 - 39.0, 0.27, z))
bands = instancer("bands", bp, [(0, 0, 0)] * len(bp), [(1, 1, 1)] * len(bp), band_src)

par = box(40, 0.45, 1.12, (0, -0.225, HD + 0.56), 0.01, "parapet"); par.data.materials.append(limestone)
capb = box(40, 0.55, 0.08, (0, -0.225, LZ - 0.04), 0.012, "ledgecap"); capb.data.materials.append(ledge_stone)
EDGE = -0.5
rail = M("rail", (0.08, 0.08, 0.08), 1, 0.4)
for i in range(30):
    o = cyl(0.012, 2.6, 12, loc=(-15 + i * 1.0, 0.25, LZ + 1.3)); o.data.materials.append(rail)
sb = box(40, 3.0, 0.5, (0, -1.5, HS - 0.25), 0.02, "setback"); sb.data.materials.append(ledge_stone)
sbw = box(40, 0.3, 1.0, (0, -2.85, HS + 0.5), 0.02, "setbackwall"); sbw.data.materials.append(limestone)

# ---------- street ----------
conc = noise_rough(M("conc", (0.55, 0.53, 0.5), 0, 0.85), 1.5, 0.75, 0.95, (0.45, 0.43, 0.4), (0.62, 0.6, 0.56), 0.4, 0.002)
asph = noise_rough(M("asph", (0.08, 0.08, 0.085), 0, 0.9), 4.0, 0.7, 0.95, (0.06, 0.06, 0.065), (0.14, 0.14, 0.14), 0.4, 0.002)
conc = pbr("conc2", "concrete_pavement", 0.6)
swk = box(120, 6.0, 0.15, (0, -4.0, 0.075), 0, "sidewalk"); swk.data.materials.append(conc)
road = plane(1, asph, (0, -40, 0)); road.scale = (400, 60, 1)
jm = M("joint", (0.2, 0.19, 0.18), 0, 0.9)
for i in range(-20, 21):
    j = box(0.02, 6.0, 0.005, (i * 1.5, -4.0, 0.151), 0, "j"); j.data.materials.append(jm)

# ---------- city below ----------
def city_mat():
    m = M("city", (0.5, 0.45, 0.4), 0, 0.6); N = m.node_tree.nodes; L = m.node_tree.links; b = N['Principled BSDF']
    oi = N.new('ShaderNodeObjectInfo'); cr = N.new('ShaderNodeValToRGB')
    cr.color_ramp.elements[0].color = (0.32, 0.27, 0.23, 1); cr.color_ramp.elements[1].color = (0.75, 0.68, 0.58, 1)
    L.new(oi.outputs['Random'], cr.inputs[0])
    tc = N.new('ShaderNodeTexCoord'); sp = N.new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['Object'], sp.inputs[0])
    mz = N.new('ShaderNodeMath'); mz.operation = 'MULTIPLY'; mz.inputs[1].default_value = 40; L.new(sp.outputs[2], mz.inputs[0])
    fr = N.new('ShaderNodeMath'); fr.operation = 'FRACT'; L.new(mz.outputs[0], fr.inputs[0])
    w = N.new('ShaderNodeMath'); w.operation = 'LESS_THAN'; w.inputs[1].default_value = 0.5; L.new(fr.outputs[0], w.inputs[0])
    mix = N.new('ShaderNodeMix'); mix.data_type = 'RGBA'; L.new(w.outputs[0], mix.inputs['Factor'])
    L.new(cr.outputs[0], mix.inputs[6]); mix.inputs[7].default_value = (0.05, 0.06, 0.07, 1)
    L.new(mix.outputs[2], b.inputs['Base Color'])
    return m
cb = box(1, 1, 1, (0, 0, 0.5), 0, "citybox"); cb.data.materials.append(haze(city_mat()))
cpts, crot, cscl = [], [], []
for gx in range(-30, 31):
    for gy in range(-60, -1):
        x = gx * 28 + random.uniform(-3, 3); y = gy * 22 - 45
        if abs(x) < 70 and y > -90: continue
        if random.random() < 0.18: continue
        h = random.choice([15, 25, 35, 45, 60, 80]) * random.uniform(0.8, 1.3)
        if random.random() < 0.05: h *= 3
        cpts.append((x, y, 0)); crot.append((0, 0, 0)); cscl.append((random.uniform(14, 22), random.uniform(12, 18), h))
city = instancer("city", cpts, crot, cscl, cb)
gm = haze(noise_rough(M("gnd", (0.12, 0.11, 0.1), 0, 0.9), 0.02, 0.7, 0.95, (0.08, 0.08, 0.08), (0.25, 0.22, 0.2)))
ground = plane(1, gm, (0, -700, -0.05)); ground.scale = (2400, 1400, 1)
fillL = area((0.3, -1.2, LZ + 0.8), 30.0, 0.8, (1.0, 0.8, 0.62), (0, -0.27, LZ), "ledgefill")

# ---------- the penny ----------
def penny_mat():
    m = M("copper", (0.86, 0.43, 0.25), 1.0, 0.28); N = m.node_tree.nodes; L = m.node_tree.links; b = N['Principled BSDF']
    tc = N.new('ShaderNodeTexCoord'); sp = N.new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['Object'], sp.inputs[0])
    mp = N.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (1 / (2 * PR), -1 / (2 * PR), 1); mp.inputs['Location'].default_value = (0.5, 0.5, 0)
    L.new(tc.outputs['Object'], mp.inputs[0])
    mp2 = N.new('ShaderNodeMapping'); mp2.inputs['Scale'].default_value = (-1 / (2 * PR), -1 / (2 * PR), 1); mp2.inputs['Location'].default_value = (0.5, 0.5, 0)
    L.new(tc.outputs['Object'], mp2.inputs[0])
    tr = N.new('ShaderNodeTexImage'); tr.image = img(TEX + "penny_rev.png", 'Non-Color'); tr.extension = 'CLIP'; L.new(mp.outputs[0], tr.inputs[0])
    to = N.new('ShaderNodeTexImage'); to.image = img(TEX + "penny_obv.png", 'Non-Color'); to.extension = 'CLIP'; L.new(mp2.outputs[0], to.inputs[0])
    side = N.new('ShaderNodeMath'); side.operation = 'GREATER_THAN'; side.inputs[1].default_value = 0; L.new(sp.outputs[2], side.inputs[0])
    hm = N.new('ShaderNodeMix'); hm.data_type = 'FLOAT'; L.new(side.outputs[0], hm.inputs['Factor']); L.new(to.outputs[0], hm.inputs[2]); L.new(tr.outputs[0], hm.inputs[3])
    bp_ = N.new('ShaderNodeBump'); bp_.inputs['Strength'].default_value = 0.75; bp_.inputs['Distance'].default_value = 0.00012
    L.new(hm.outputs[0], bp_.inputs['Height']); L.new(bp_.outputs[0], b.inputs['Normal'])
    nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 300; nz.inputs['Detail'].default_value = 8; L.new(tc.outputs['Object'], nz.inputs['Vector'])
    inv = N.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0; L.new(hm.outputs[0], inv.inputs[1])
    tar = N.new('ShaderNodeMath'); tar.operation = 'MULTIPLY_ADD'; L.new(inv.outputs[0], tar.inputs[0]); tar.inputs[1].default_value = 0.6; L.new(nz.outputs['Fac'], tar.inputs[2])
    cr = N.new('ShaderNodeValToRGB'); cr.color_ramp.elements[0].position = 0.45; cr.color_ramp.elements[1].position = 1.0
    cr.color_ramp.elements[0].color = (0.88, 0.47, 0.28, 1); cr.color_ramp.elements[1].color = (0.32, 0.15, 0.08, 1)
    L.new(tar.outputs[0], cr.inputs[0]); L.new(cr.outputs[0], b.inputs['Base Color'])
    rr = N.new('ShaderNodeMapRange'); rr.inputs[1].default_value = 0.4; rr.inputs[3].default_value = 0.2; rr.inputs[4].default_value = 0.55
    L.new(tar.outputs[0], rr.inputs[0]); L.new(rr.outputs[0], b.inputs['Roughness'])
    return m
pen = cyl(PR, PT, 128, bevel=0.00025, name="penny"); pen.data.materials.append(penny_mat())

# ---------- glowing air streamlines ----------
glowm = M("glow", (1.0, 0.85, 0.2), 0, 0.3, **{'Emission Color': (1.0, 0.8, 0.15, 1), 'Emission Strength': 4.0, 'Alpha': 0.75})
GLOW = glowm.node_tree.nodes['Principled BSDF'].inputs['Emission Strength']
def stream(points, w):
    cu = bpy.data.curves.new("s", 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = w; cu.bevel_resolution = 2
    sp = cu.splines.new('POLY'); sp.points.add(len(points) - 1)
    for p, q in zip(sp.points, points): p.co = (*q, 1)
    o = bpy.data.objects.new("stream", cu); sc.collection.objects.link(o); o.data.materials.append(glowm); return o
flow = bpy.data.objects.new("flow", None); sc.collection.objects.link(flow)
streams = []
for i in range(22):
    phi = 2 * math.pi * i / 22 + random.uniform(-0.08, 0.08); r0 = random.uniform(0.003, 0.011)
    pts_ = []
    for k in range(40):
        z = -0.07 + 0.14 * k / 39
        r = r0 + 0.012 * math.exp(-(z / 0.012) ** 2) + 0.004
        pts_.append((r * math.cos(phi), r * math.sin(phi), z))
    o = stream(pts_, 0.00012); o.parent = flow; streams.append((o, random.uniform(0, 1)))
updraft = []
for i in range(34):
    x = random.uniform(-3, 3); y0 = random.uniform(-6.5, -2.2)
    pts_ = []
    for k in range(60):
        z = HS - 18 + 40 * k / 59
        y = y0 + 0.5 * math.sin(k * 0.25 + i)
        if z > HS + 2: y += 1.6 * min(1, (z - HS - 2) / 8)
        pts_.append((x + 0.3 * math.sin(k * 0.18 + i * 2), y, z))
    updraft.append((stream(pts_, 0.012), random.uniform(0, 1)))
bpy.ops.mesh.primitive_torus_add(major_radius=1, minor_radius=0.04); ring = bpy.context.object; ring.data.materials.append(glowm)

cam = camera(50); cam.data.clip_start = 0.004; cam.data.clip_end = 5000

def fall_drop(tt, vt=20.0): return vt * vt / G * math.log(math.cosh(G * tt / vt))
REST = Vector((0.0, -0.27, LZ + PT / 2))
CA = [0.012, -0.105, LZ + 0.05]; CB = [0.008, -0.13, LZ + 0.045]; CZ = [0.07, -0.02, LZ + 0.1]; CT = [-0.01, -0.6, LZ - 0.03]
def tumble(t, rate=1.0, wob=0.6):
    return Euler((t * 5.1 * rate + 0.4, math.sin(t * 2.3) * wob + t * 1.7 * rate, t * 2.9 * rate))
def put_streams(on, t, speed=1.0):
    for o, ph in streams:
        if on <= 0.001: o.hide_render = True; continue
        o.hide_render = False
        f = (ph + t * 0.9 * speed) % 1.0
        o.data.bevel_factor_start = f * 0.7; o.data.bevel_factor_end = min(1.0, f * 0.7 + 0.3 * on)
    GLOW.default_value = 4.0 * max(on, 0.0)

def state(t):
    for o, ph in updraft: o.hide_render = True
    ring.hide_render = True
    if t < LS[1] - 0.15:                                    # 1: on the ledge, flicked, drops away
        t0 = 1.9
        if t < t0:
            pen.location = REST; pen.rotation_euler = (0, 0, 0.6)
            set_cam(cam, lerp(CA, CB, ease(t / t0)), CT, 55, 6.3, focus=REST)
        elif t < 2.55:
            u = (t - t0) / (2.55 - t0)
            y = REST.y - 0.35 * u * u - 0.05 * u
            z = REST.z if y > EDGE else REST.z - 0.5 * G * ((t - t0) * 0.7) ** 2
            pen.location = (0.0, y, z); pen.rotation_euler = (-max(0, (EDGE - y)) * 30, 0, 0.6 + u * 0.8)
            set_cam(cam, CB, CT, 55, 6.3, focus=pen.location)
        else:
            tt = t - 2.55
            z = LZ - 0.02 - fall_drop(tt * 1.6)
            pen.location = (0.0, EDGE - 0.35, z); pen.rotation_euler = tumble(tt, 1.0)
            cpos = Vector((0.05, EDGE - 0.42, z + 0.12 + 1.4 * ease(tt / 3.6)))
            set_cam(cam, cpos, (0.0, EDGE - 0.35, z - 2.0), 40, 8, focus=pen.location)
        put_streams(0, t)
    elif t < LS[2] - 0.12:                                  # 2: tumbling close-up, air pushes back
        tt = t - LS[1]; z = 300 - tt * 14
        pen.location = (0.4, -2.0, z); pen.rotation_euler = tumble(tt + 3, 1.0, 0.9)
        flow.location = pen.location
        a = 0.6 + tt * 0.1
        set_cam(cam, (0.4 + 0.3 * math.sin(a), -2.0 - 0.3 * math.cos(a), z + 0.06), pen.location, 90, 8)
        put_streams(ease((t - (LS[1] + 2.6)) / 0.7), t, 1.6)
    elif t < LS[3] - 0.18:                                  # 3: tracking along the floors, speed tops out
        tt = t - LS[2]; z = 280 - tt * 14
        pen.location = (0.0, -1.3, z); pen.rotation_euler = tumble(tt + 9, 1.0, 0.7)
        flow.location = pen.location
        set_cam(cam, (0.5, -1.6, z + 0.06 - 0.02 * tt / 6), (0.0, -1.3, z), 70, 7, focus=pen.location)
        put_streams(0.8 + 0.2 * math.sin(t * 6), t, 1.4)
    elif t < LS[4] - 0.12:                                  # 4: looking down past the penny to the street
        tt = t - LS[3]; z = 210 - tt * 14
        pen.location = (0.3, -1.6, z); pen.rotation_euler = tumble(tt + 15, 0.8, 0.8)
        set_cam(cam, (0.3, -1.645, z + 0.13), (0.3, -1.75, z - 60), 24, 11, focus=pen.location)
        put_streams(0, t)
    elif t < LS[5] - 0.15:                                  # 5: hits the sidewalk, bounces, rolls
        tt = t - LS[4]; th = 1.4
        P0 = Vector((0.6, -3.0, 0.15 + PR))
        for o, ph in streams: o.hide_render = True
        GLOW.default_value = 0
        if tt < th:
            k = tt / th
            pen.location = P0 + Vector((-0.02 * (1 - k), 0.03 * (1 - k), 1.4 * (1 - k) ** 1.6))
            pen.rotation_euler = Euler((math.pi / 2 + 0.3 * math.sin(tt * 9), 0, 0.4 + tt * 3))
        else:
            u = tt - th
            hop = max(0.0, 0.09 * math.sin(min(u, 0.42) / 0.42 * math.pi)) if u < 0.42 else max(0.0, 0.025 * math.sin(min(u - 0.42, 0.2) / 0.2 * math.pi)) if u < 0.62 else 0.0
            roll = 0.06 * (1 - math.exp(-u * 1.3))
            fl = ease((u - 1.6) / 0.7)
            pen.location = P0 + Vector((-roll, 0.5 * roll, hop - (PR - PT / 2) * fl))
            from mathutils import Matrix
            R = Matrix.Rotation(0.16 + 0.5 * fl, 3, 'Z') @ Matrix.Rotation(math.pi / 2 * (1 - fl), 3, 'X') @ Matrix.Rotation(roll / PR, 3, 'Z')
            pen.rotation_euler = R.to_euler('XYZ')
            ring.hide_render = False; ring.location = Vector((0.6, -3.0, 0.152)); rs = 0.004 + 0.06 * ease(u / 0.6)
            ring.scale = (rs, rs, rs * 0.3); ring.hide_render = u > 0.95
            GLOW.default_value = 6.0 * (1 - ease(u / 0.9))
        kk = ease(tt / (LS[5] - LS[4]))
        set_cam(cam, P0 + Vector(lerp([0.32, -0.24, 0.085], [0.25, -0.19, 0.06], kk)), P0 + Vector((-0.02, 0.01, 0.004)), 50, 7.0, focus=Vector(pen.location))
    elif t < LS[6] - 0.15:                                  # 6: updraft carries it onto the setback ledge
        tt = t - LS[5]; d = LS[6] - LS[5]
        k = ease(tt / (d - 0.6))
        y = -4.2 + 2.8 * k; z = HS + 6 - 6 * k + 1.2 * math.sin(k * math.pi) + PT / 2
        pen.location = (0.0, y, z)
        pen.rotation_euler = tumble(tt * (1 - k) + 30, 0.8, 0.5)
        if k >= 0.98: pen.location = (0.0, -1.4, HS + PT / 2); pen.rotation_euler = (0, 0, 1.2)
        for o, ph in updraft:
            o.hide_render = False
            f = (ph + t * 0.35) % 1.0
            o.data.bevel_factor_start = f * 0.6; o.data.bevel_factor_end = f * 0.6 + 0.4
        for o, ph in streams: o.hide_render = True
        GLOW.default_value = 3.0 * (1 - ease((tt - (d - 1.0)) / 0.8))
        pl = Vector(pen.location); set_cam(cam, pl + Vector((0.27, -0.1, 0.035 + 0.03 * (1 - k))), pl + Vector((-0.3, 0.12, -0.045)), 55, 5.6, focus=pl)
    else:                                                   # 7: back on top, ends on the opening frame
        tt = t - LS[6]; d = DUR - LS[6]
        pen.location = REST; pen.rotation_euler = (0, 0, 0.6)
        set_cam(cam, lerp([0.03, -0.075, LZ + 0.065], CA, ease(tt / d)), CT, 55, 6.3, focus=REST)
        put_streams(0, t)
    return {"penny": pen}

if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    if a and a[0] == "test":
        for tt in a[1:]:
            t = float(tt); state(t); bpy.context.view_layer.update()
            sc.render.filepath = f"/tmp/z/test_m01_{t:05.2f}.png"; t0 = time.time()
            bpy.ops.render.render(write_still=True); print("TIME", t, time.time() - t0, flush=True)
    elif a and a[0] == "draft":
        import shutil
        step = int(a[1]); od = os.environ.get("OUT", "/tmp/z/f/m01_draft"); os.makedirs(od, exist_ok=True)
        n = int(round(DUR * FPS))
        for f in range(0, n, step):
            state(f / FPS); bpy.context.view_layer.update()
            p = f"{od}/{f:04d}.png"
            if not os.path.exists(p):
                sc.render.filepath = p; bpy.ops.render.render(write_still=True); print("draft", f, n, flush=True)
            for g in range(f + 1, min(f + step, n)): shutil.copy(p, f"{od}/{g:04d}.png")
    else:
        run(state, DUR, os.environ.get("OUT", "/tmp/z/f/m01"), int(a[0]), int(a[1]))
