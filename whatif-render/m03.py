"""m03: What if you touched the window at the bottom of the ocean (photoreal macro, deep-sea sub viewport).
Usage: m03.py test t1 t2 ... | m03.py draft STEP | m03.py F0 F1   Env: RES, SPP, OUT."""
import sys, math, json, random, os
sys.path.insert(0, "/tmp/z")
from lib import *
import lib
from mathutils import Vector, Euler, Matrix
from PIL import Image, ImageDraw
import m02_tex

T = json.load(open("/tmp/z/timing.json"))["m03"]
DUR = T["dur"]; LS = [l[0] for l in T["lines"]] + [T["dur"]]
RES = int(os.environ.get("RES", "540"))
sc = reset(int(os.environ.get("SPP", "24")))
sc.render.resolution_x, sc.render.resolution_y = RES, int(RES * 16 / 9)
sc.cycles.max_bounces = 8; sc.cycles.transmission_bounces = 12
random.seed(5)
world((0.0, 0.004, 0.008), 1.0)
def M(name, col, metal=0, rough=0.5, **kw): return mat(name, col, metal, rough, **kw)
def noisy(m, scale, lo, hi, bump=0.05):
    N = m.node_tree.nodes; L = m.node_tree.links; b = N['Principled BSDF']; tc = N.new('ShaderNodeTexCoord')
    nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = scale; nz.inputs['Detail'].default_value = 10; L.new(tc.outputs['Object'], nz.inputs['Vector'])
    mr = N.new('ShaderNodeMapRange'); mr.inputs[3].default_value = lo; mr.inputs[4].default_value = hi; L.new(nz.outputs['Fac'], mr.inputs[0]); L.new(mr.outputs[0], b.inputs['Roughness'])
    n2 = N.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = scale * 15; L.new(tc.outputs['Object'], n2.inputs['Vector'])
    bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump; L.new(n2.outputs['Fac'], bp.inputs['Height']); L.new(bp.outputs[0], b.inputs['Normal'])
    return m
def glass(name, ior, col=(1, 1, 1), rough=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True; N = m.node_tree.nodes
    for n in list(N):
        if n.type != 'OUTPUT_MATERIAL': N.remove(n)
    g = N.new('ShaderNodeBsdfGlass'); g.inputs['IOR'].default_value = ior; g.inputs['Roughness'].default_value = rough; g.inputs['Color'].default_value = (*col, 1)
    m.node_tree.links.new(g.outputs[0], N['Material Output'].inputs['Surface']); return m
def boolean(o, cutter, op='DIFFERENCE', keep=False):
    md = o.modifiers.new('bo', 'BOOLEAN'); md.object = cutter; md.operation = op; md.solver = 'EXACT'
    bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier='bo')
    if not keep: bpy.data.objects.remove(cutter)
def cone(r_out, r_in, depth, loc):
    bpy.ops.mesh.primitive_cone_add(vertices=128, radius1=r_out, radius2=r_in, depth=depth, location=loc)
    o = bpy.context.object; o.rotation_euler = (math.pi / 2, 0, 0)   # radius1 (outer) toward +y
    bpy.ops.object.transform_apply(rotation=True); bpy.ops.object.shade_smooth()
    try: bpy.ops.object.shade_auto_smooth(angle=0.5)
    except Exception: pass
    return o

steel = noisy(M("steel", (0.42, 0.43, 0.44), 1.0, 0.35), 6, 0.22, 0.45, 0.04)
hullpaint = noisy(M("hullp", (0.16, 0.18, 0.17), 0, 0.5), 3, 0.4, 0.7, 0.08)
acryl = glass("acrylic", 1.49, (0.97, 0.99, 1.0))
glowm = M("glow", (1.0, 0.85, 0.2), 0, 0.3, **{'Emission Color': (1.0, 0.8, 0.15, 1), 'Emission Strength': 4.0, 'Alpha': 0.8})
GLOW = glowm.node_tree.nodes['Principled BSDF'].inputs['Emission Strength']

# ---------- hull wall with conical seat, window axis = y, outside at +y ----------
WT = 0.13; RI, RO = 0.055, 0.15            # window inner/outer face radii (cone seat)
def build_viewport(xoff=0.0, half=False):
    objs = []
    hull = box(1.4, WT, 1.4, (xoff, WT / 2, 0), name="hull"); hull.data.materials.append(hullpaint)
    c = cone(RO + 0.001, RI + 0.001, WT + 0.002, (xoff, WT / 2, 0)); boolean(hull, c)
    win = cone(RO, RI, WT, (xoff, WT / 2, 0)); win.name = "win"; win.data.materials.append(acryl)
    # inner retaining ring + bolts
    rg = cyl(RI + 0.05, 0.022, 128, bevel=0.003, loc=(xoff, -0.011, 0), name="retainer"); rg.rotation_euler = (math.pi / 2, 0, 0)
    bpy.context.view_layer.update(); c2 = cyl(RI - 0.004, 0.2, 128, loc=(xoff, -0.011, 0)); c2.rotation_euler = (math.pi / 2, 0, 0); bpy.context.view_layer.update()
    boolean(rg, c2); rg.data.materials.append(steel)
    bolts = []
    for i in range(12):
        a = i / 12 * 2 * math.pi
        b_ = cyl(0.0065, 0.012, 6, bevel=0.001, loc=(xoff + math.cos(a) * (RI + 0.032), -0.026, math.sin(a) * (RI + 0.032)), name="bolt")
        b_.rotation_euler = (math.pi / 2, 0, 0); b_.data.materials.append(steel); bolts.append(b_)
    objs = [hull, win, rg] + bolts
    if half:
        for o in [hull, rg] + bolts:
            cb = box(1.0, 1.0, 1.0, (xoff - 0.5, 0, 0)); boolean(o, cb, 'DIFFERENCE')
        cb = box(1.0, 1.0, 1.0, (xoff - 0.5, 0, 0)); boolean(win, cb, 'DIFFERENCE')
    return hull, win, rg, bolts
hull, win, retainer, bolts = build_viewport(0.0)
WIN0 = Vector(win.location)
# interior dressing: curved panel, depth gauge housing, cable bundle
panel = box(0.16, 0.03, 0.09, (0.25, -0.02, -0.17), bevel=0.006); panel.data.materials.append(M("panelblk", (0.03, 0.03, 0.03), 0.2, 0.4))
for i, (x, z) in enumerate([(-0.24, 0.18), (-0.27, -0.12), (0.27, 0.16)]):
    pp = cyl(0.012, 0.02, 24, bevel=0.002, loc=(x, -0.01, z)); pp.rotation_euler = (math.pi / 2, 0, 0); pp.data.materials.append(steel)
cable = cyl(0.01, 1.2, 24, loc=(-0.33, -0.02, 0.0)); cable.data.materials.append(M("cable", (0.02, 0.02, 0.02), 0, 0.6))
# depth readout (amber 7-seg)
DEP = "/tmp/z/tex/m03_depth.png"
def amber(txt, out):
    W, H = 900, 300; im = Image.new("RGB", (W, H), (8, 4, 2)); d = ImageDraw.Draw(im); x = 40
    for ch in txt:
        if ch in ",.":
            d.polygon([(x + 4, 230), (x + 20, 230), (x + 12, 268), (x, 268)], fill=(255, 140, 20)); x += 34; continue
        if ch == " ": x += 40; continue
        if ch in "FT":
            from PIL import ImageFont
            d.text((x, 150), ch, font=ImageFont.truetype("/usr/share/fonts/opentype/inter/Inter-Bold.otf", 90), fill=(255, 140, 20)); x += 62; continue
        pol = m02_tex.seg_polys(x, 50, 92, 200, 16)
        for k, p in pol.items(): d.polygon(p, fill=(255, 140, 20) if k in m02_tex.SEG[ch] else (30, 14, 6))
        x += 118
    im.save(out)
amber("35,876 FT", DEP)
dm = M("depth", (1, 1, 1), 0, 0.3); dn = dm.node_tree.nodes; dt = dn.new('ShaderNodeTexImage'); DIMG = img(DEP); dt.image = DIMG
dm.node_tree.links.new(dt.outputs[0], dn['Principled BSDF'].inputs['Base Color']); dm.node_tree.links.new(dt.outputs[0], dn['Principled BSDF'].inputs['Emission Color'])
dn['Principled BSDF'].inputs['Emission Strength'].default_value = 3.0
bpy.ops.mesh.primitive_plane_add(size=1, location=(0.25, -0.036, -0.17)); disp = bpy.context.object; disp.rotation_euler = (math.pi / 2, 0, 0); disp.scale = (0.13, 0.043, 1)
disp.data.materials.append(dm)
bpy.ops.mesh.primitive_plane_add(size=1, location=(0.25, -0.038, -0.17)); dg = bpy.context.object; dg.rotation_euler = (math.pi / 2, 0, 0); dg.scale = (0.14, 0.05, 1)
dg.data.materials.append(glass("dispglass", 1.5, (0.9, 0.9, 0.9), 0.05))
def set_depth(v):
    global DIMG
    s = f"{int(v):,} FT"; p = f"/tmp/z/tex/m03_d_{os.getpid()}_{int(v)}.png"; amber(s, p)
    old = DIMG; DIMG = bpy.data.images.load(p); dt.image = DIMG
    if old.users == 0: bpy.data.images.remove(old)

# ---------- outside: dark water, marine snow, floodlights ----------
snowm = M("snow", (0.8, 0.82, 0.8), 0, 0.6, **{"Emission Color": (0.7, 0.85, 0.9, 1), "Emission Strength": 0.25})
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1.0); snow_src = bpy.context.object; snow_src.data.materials.append(snowm); snow_src.hide_render = True
SN = []
for i in range(1400):
    yy = 0.16 + 2.8 * random.random() ** 2.2
    SN.append(Vector((random.uniform(-1, 1) * (0.2 + yy * 0.5), yy, random.uniform(-1, 1) * (0.2 + yy * 0.5))))
snow_scl = [random.uniform(0.0006, 0.0022) for _ in SN]
snow = instancer("snow", SN, [(random.uniform(0, 3), random.uniform(0, 3), 0) for _ in SN], [(s, s, s) for s in snow_scl], snow_src)
bpy.ops.object.light_add(type='SPOT', location=(0.45, 0.35, 0.35)); f1 = bpy.context.object; f1.data.energy = 400; f1.data.spot_size = math.radians(50); f1.data.color = (0.75, 0.9, 1.0)
aim(f1, (0.0, 2.2, -0.2))
bpy.ops.object.light_add(type='SPOT', location=(-0.45, 0.35, 0.35)); f2 = bpy.context.object; f2.data.energy = 400; f2.data.spot_size = math.radians(50); f2.data.color = (0.75, 0.9, 1.0)
aim(f2, (0.0, 2.2, -0.2))
# volumetric water haze outside (cheap homogeneous scatter)
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 1.75, 0)); vol = bpy.context.object; vol.scale = (4, 3.2, 4)
vm = bpy.data.materials.new("water_vol"); vm.use_nodes = True; vn = vm.node_tree.nodes; vn.remove(vn['Principled BSDF'])
pv = vn.new('ShaderNodeVolumePrincipled'); pv.inputs['Density'].default_value = 0.07; pv.inputs['Color'].default_value = (0.12, 0.3, 0.36, 1); pv.inputs['Absorption Color'].default_value = (0.05, 0.3, 0.4, 1)
vm.node_tree.links.new(pv.outputs[0], vn['Material Output'].inputs['Volume']); vol.data.materials.append(vm)
# seafloor far outside
bpy.ops.mesh.primitive_plane_add(size=8, location=(0, 3.0, -1.1)); floor_ = bpy.context.object
floor_.data.materials.append(noisy(M("ooze", (0.25, 0.22, 0.18), 0, 0.9), 3, 0.8, 1.0, 0.4))
# cabin light (warm instrument glow) to keep the reference's warm interior
k1 = area((0.35, -0.45, 0.3), 3, 0.3, (1.0, 0.72, 0.45), (0, 0, 0), "key")
k2 = area((-0.4, -0.5, -0.25), 1.6, 0.5, (1.0, 0.8, 0.6), (0, 0, 0), "fill")
for L_ in (k1, k2): L_.visible_transmission = False; L_.visible_camera = False

# ---------- glow pressure arrows (outside, pointing at the window) ----------
arrows = []
for i in range(9):
    a = i / 9 * 2 * math.pi; r = 0.07 if i else 0.0
    root = bpy.data.objects.new("arrow", None); sc.collection.objects.link(root)
    sh = cyl(0.0035, 0.08, 24, loc=(0, 0, 0)); sh.parent = root; sh.location = (0, 0, 0.055); sh.data.materials.append(glowm)
    bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=0.01, radius2=0.0, depth=0.02, location=(0, 0, 0)); hd = bpy.context.object
    hd.parent = root; hd.location = (0, 0, 0.01); hd.rotation_euler = (math.pi, 0, 0); hd.data.materials.append(glowm)
    root.rotation_euler = (-math.pi / 2, 0, 0)                 # local +z -> +y (arrow points toward -y)
    arrows.append((root, Vector((math.cos(a) * r, 0, math.sin(a) * r)), [sh, hd]))
def set_arrows(k, push):
    for root, off, parts in arrows:
        for p in parts: p.hide_render = k <= 0
        root.location = Vector((0, WT + 0.01 + 0.05 * (1 - push), 0)) + off * 1.4
        root.scale = (1, 1, 1)
    GLOW.default_value = 4.0 * k

# ---------- cutaway set (offset in x) ----------
CX = 5.0
sect = M("sect", (0.7, 0.28, 0.16), 0.2, 0.55)
hullC, winC, retC, boltsC = build_viewport(CX, half=True)
for o in [hullC, winC, retC] + boltsC: o.hide_render = True
winC.data.materials.clear(); winC.data.materials.append(glass("acrylC", 1.49, (0.75, 0.9, 1.0), 0.12))
for o in [hullC, retC]:
    o.data.materials.append(sect); idx = len(o.data.materials) - 1
    for p in o.data.polygons:
        if p.normal.x < -0.95: p.material_index = idx
arrowsC = []
for i in range(5):
    z = (i - 2) * 0.05
    root = bpy.data.objects.new("arrowC", None); sc.collection.objects.link(root)
    sh = cyl(0.006, 0.1, 24); sh.parent = root; sh.location = (0, 0, 0.075); sh.data.materials.append(glowm)
    bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=0.017, radius2=0.0, depth=0.03); hd = bpy.context.object; hd.parent = root; hd.location = (0, 0, 0.015); hd.rotation_euler = (math.pi, 0, 0); hd.data.materials.append(glowm)
    root.rotation_euler = (-math.pi / 2, 0, 0); root.location = (CX + 0.0, WT + 0.01, z); arrowsC.append((root, z, [sh, hd]))
    for p in [sh, hd]: p.hide_render = True
# side arrows on the cone seat (squeeze), drawn as short glow strokes normal to the cone face
seatg = []
for i in range(4):
    z = 0.06 + i * 0.022; s = 1 if i % 2 == 0 else -1
    for sgn in (1, -1):
        yy = 0.03 + i * 0.028; rr = RI + (RO - RI) * (yy / WT)
        o = cyl(0.004, 0.035, 16, loc=(CX, yy, sgn * (rr + 0.03))); o.rotation_euler = (0, 0, 0); o.data.materials.append(glowm); o.hide_render = True
        seatg.append(o)

# ---------- Everest-in-the-trench set (scale model, units = km) ----------
EX = 100.0
bpy.ops.mesh.primitive_grid_add(x_subdivisions=260, y_subdivisions=260, size=16, location=(EX, 0, 0)); mt = bpy.context.object
import bmesh
bm = bmesh.new(); bm.from_mesh(mt.data)
rnd = [(random.uniform(-2, 2), random.uniform(-2, 2), random.uniform(0.5, 1.2), random.uniform(0.2, 0.5)) for _ in range(9)]
for v in bm.verts:
    x, y = v.co.x, v.co.y; r = math.hypot(x, y * 1.2)
    h = 8.85 * math.exp(-(r / 1.9) ** 1.3)
    h += sum(aa * math.exp(-((x - cx) ** 2 + (y - cy) ** 2) / (2 * s ** 2)) for cx, cy, s, aa in rnd) * (h / 8.85)
    h += 0.25 * math.sin(x * 2.3 + y * 1.7) * math.sin(y * 3.1 - x) * (h / 8.85)
    v.co.z = max(0.0, h)
mz = max(v.co.z for v in bm.verts)
for v in bm.verts: v.co.z *= 8.85 / mz
bm.to_mesh(mt.data); bm.free(); bpy.ops.object.shade_smooth()
mtm = bpy.data.materials.new("mtglow"); mtm.use_nodes = True; mn = mtm.node_tree.nodes; ml = mtm.node_tree.links
mn.remove(mn['Principled BSDF'])
lw = mn.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.2
em = mn.new('ShaderNodeEmission'); em.inputs[0].default_value = (1.0, 0.8, 0.15, 1); MTE = em.inputs[1]; MTE.default_value = 3.0
tr = mn.new('ShaderNodeBsdfTransparent'); dif = mn.new('ShaderNodeBsdfDiffuse'); dif.inputs[0].default_value = (0.08, 0.07, 0.05, 1)
m1 = mn.new('ShaderNodeMixShader'); m1.inputs[0].default_value = 0.0; ml.new(dif.outputs[0], m1.inputs[1]); ml.new(tr.outputs[0], m1.inputs[2])
m2 = mn.new('ShaderNodeMixShader'); ml.new(lw.outputs['Fresnel'], m2.inputs[0]); ml.new(m1.outputs[0], m2.inputs[1]); ml.new(em.outputs[0], m2.inputs[2])
ml.new(m2.outputs[0], mn['Material Output'].inputs['Surface']); mt.data.materials.append(mtm)
# trench floor, walls, surface, gradient backdrop
bpy.ops.mesh.primitive_plane_add(size=60, location=(EX, 0, -0.02)); tf = bpy.context.object; tf.data.materials.append(noisy(M("tf", (0.05, 0.05, 0.05), 0, 0.9), 0.4, 0.8, 1, 0.3))
bpy.ops.mesh.primitive_plane_add(size=1, location=(EX, 15.8, 10.93)); surf = bpy.context.object; surf.scale = (90, 0.1, 1); surf.rotation_euler = (math.pi / 2, 0, 0)
sm = M("surf", (0.3, 0.6, 0.9), 0, 0.1, **{'Emission Color': (0.35, 0.65, 1.0, 1), 'Emission Strength': 5.0})
surf.data.materials.append(sm)
bpy.ops.mesh.primitive_plane_add(size=1, location=(EX, 16, 5.45)); bd = bpy.context.object; bd.scale = (80, 10.9, 1); bd.rotation_euler = (math.pi / 2, 0, 0)
bdm = bpy.data.materials.new("bd"); bdm.use_nodes = True; bn = bdm.node_tree.nodes; bl_ = bdm.node_tree.links; bn.remove(bn['Principled BSDF'])
gtc = bn.new('ShaderNodeTexCoord'); gsep = bn.new('ShaderNodeSeparateXYZ'); bl_.new(gtc.outputs['Generated'], gsep.inputs[0])
gr = bn.new('ShaderNodeValToRGB'); gr.color_ramp.elements[0].position = 0.1; gr.color_ramp.elements[0].color = (0, 0, 0, 1); gr.color_ramp.elements[1].position = 1.0; gr.color_ramp.elements[1].color = (0.03, 0.12, 0.24, 1)
bl_.new(gsep.outputs['Y'], gr.inputs[0]); bem = bn.new('ShaderNodeEmission'); bl_.new(gr.outputs[0], bem.inputs[0]); bem.inputs[1].default_value = 1.0
bl_.new(bem.outputs[0], bn['Material Output'].inputs['Surface']); bd.data.materials.append(bdm)
EVEREST = [mt, tf, surf, bd]
kc = area((CX - 0.5, -0.3, 0.4), 0.0, 0.5, (1.0, 0.8, 0.6), (CX, 0.06, 0), 'kc'); kc2 = area((CX - 0.4, 0.5, -0.3), 0.0, 0.6, (0.5, 0.75, 1.0), (CX, 0.06, 0), 'kc2')
for L_ in (kc, kc2): L_.visible_camera = False
for o in EVEREST: o.hide_render = True

# ---------- crack lines on the outer window face ----------
def crack_curve(pts):
    cu = bpy.data.curves.new("cr", 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = 0.00022; sp = cu.splines.new('POLY'); sp.points.add(len(pts) - 1)
    for p, q in zip(sp.points, pts): p.co = (*q, 1)
    o = bpy.data.objects.new("crack", cu); sc.collection.objects.link(o); o.data.materials.append(glowm); o.hide_render = True; return o
cracks = []
for i in range(6):
    a = i / 6 * 2 * math.pi + random.uniform(-0.3, 0.3); pts = []; r = 0.0; aa = a; zc = Vector((0.02, 0, -0.015))
    for k in range(40):
        r += random.uniform(0.003, 0.006); aa += random.uniform(-0.22, 0.22)
        if r > RI * 0.98: break
        pts.append((zc.x + math.cos(aa) * r, -0.004, zc.z + math.sin(aa) * r))
    if len(pts) > 2: cracks.append(crack_curve([(zc.x, -0.004, zc.z)] + pts))
flash = area((0, -0.05, 0), 0.0, 0.2, (0.85, 0.95, 1.0), (0, -1, 0), "flash")

# ---------- camera + state ----------
cam = camera(50)
def show_main(on):
    for o in [hull, win, retainer, panel, disp, dg, cable, snow, vol, floor_] + bolts: o.hide_render = not on
def state(t):
    sc.view_settings.exposure = 0.0; cam.data.type = 'PERSP'; cam.data.dof.use_dof = True
    show_main(True)
    for o in EVEREST: o.hide_render = True
    for o in [hullC, winC, retC] + boltsC + seatg: o.hide_render = True
    for root, z, parts in arrowsC:
        for p in parts: p.hide_render = True
    for c in cracks: c.hide_render = True
    kc.data.energy = kc2.data.energy = 0; set_arrows(0, 0); f1.data.energy = f2.data.energy = 400; flash.data.energy = 0
    win.location = WIN0
    drift = Vector((0.002 * t, 0, -0.004 * t))
    snow.location = drift
    if t < LS[1] - 0.1:                                       # 1: the viewport, pressure arrows press in
        tt = t - LS[0]
        k = ease((tt - 4.2) / 0.6); set_arrows(k, ease((tt - 4.2) / 1.5))
        set_cam(cam, lerp([0.12, -0.33, 0.07], [0.09, -0.27, 0.05], ease(t / LS[1])), (0.0, 0.03, 0.0), 50, 6.0, focus=(0.0, 0.06, 0.0))
    elif t < LS[2] - 0.1:                                     # 2: the depth readout counts up
        tt = t - LS[1]; set_depth(35140 + 736 * ease(tt / 3.0))
        pc = Vector((0.25, -0.036, -0.17))
        set_cam(cam, pc + Vector(lerp([-0.1, -0.42, 0.07], [-0.07, -0.36, 0.05], ease(tt / (LS[2] - LS[1])))), pc + Vector((0, 0, 0.03)), 35, 4.0, focus=pc)
    elif t < LS[3] - 0.1:                                     # 3: Everest dropped into the trench
        tt = t - LS[2]; show_main(False)
        for o in EVEREST: o.hide_render = False
        k = ease(tt / 2.2); mt.location = (EX, 0, 14.0 * (1 - k))
        MTE.default_value = 3.0
        cam.data.type = 'ORTHO'; cam.data.ortho_scale = lerp([15.5], [14.0], ease(tt / (LS[3] - LS[2])))[0]; cam.data.dof.use_dof = False
        cam.location = Vector((EX, -40, 6.2)); cam.rotation_euler = (math.pi / 2, 0, 0)
    elif t < LS[4] - 0.1:                                     # 4: floodlights cut, pitch black
        tt = t - LS[3]
        off = 1 - ease((tt - 1.8) / 0.25); f1.data.energy = f2.data.energy = 400 * off
        set_cam(cam, lerp([0.0, -0.22, 0.0], [0.0, -0.16, 0.0], ease(tt / (LS[4] - LS[3]))), (0.0, 1.0, 0.0), 30, 2.8, focus=(0, 1.2, 0))
    elif t < LS[5] - 0.1:                                     # 5: cutaway of the acrylic cone squeezing into its seat
        tt = t - LS[4]; show_main(False)
        for o in [hullC, winC, retC] + boltsC: o.hide_render = False
        push = ease((tt - 1.5) / 2.5)
        winC.location = Vector((0, -0.008 * push, 0))
        for root, z, parts in arrowsC:
            for p in parts: p.hide_render = tt < 1.0
            root.location = (CX, WT + 0.01 + 0.05 * (1 - push), z)
        pass
        GLOW.default_value = 4.0 * ease((tt - 1.0) / 0.4)
        f1.data.energy = f2.data.energy = 0; kc.data.energy = 30; kc2.data.energy = 20
        set_cam(cam, lerp([CX - 0.62, -0.2, 0.16], [CX - 0.55, -0.16, 0.12], ease(tt / (LS[5] - LS[4]))), (CX, 0.07, 0.0), 50, 8.0, focus=(CX, 0.07, 0.0))
    elif t < LS[6] - 0.1:                                     # 6: one crack
        tt = t - LS[5]
        for i, c in enumerate(cracks):
            c.hide_render = tt < 0.9 + i * 0.05
            c.data.bevel_factor_end = ease((tt - 0.9 - i * 0.05) / 0.5)
        GLOW.default_value = 5.0
        fl = ease((tt - 2.4) / 0.25); flash.data.energy = 400 * fl; sc.view_settings.exposure = 4.0 * fl
        set_cam(cam, lerp([0.06, -0.2, 0.04], [0.035, -0.13, 0.025], ease(tt / (LS[6] - LS[5]))), (0.01, 0.0, -0.008), 60, 5.0, focus=(0.01, 0.0, -0.008))
    else:                                                     # 7: back to the window, ends on the opening frame
        tt = t - LS[6]; d = DUR - LS[6]
        set_cam(cam, lerp([0.16, -0.4, 0.09], [0.12, -0.33, 0.07], ease(tt / d)), (0.0, 0.03, 0.0), 50, 4.0, focus=(0.0, 0.0, 0.0))
    return {}

if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    if a and a[0] == "test":
        for tt in a[1:]:
            t = float(tt); state(t); bpy.context.view_layer.update()
            sc.render.filepath = f"/tmp/z/test_m03_{t:05.2f}.png"; t0 = time.time()
            bpy.ops.render.render(write_still=True); print("TIME", t, time.time() - t0, flush=True)
    elif a and a[0] == "draft":
        import shutil
        step = int(a[1]); od = os.environ.get("OUT", "/tmp/z/f/m03_draft"); os.makedirs(od, exist_ok=True)
        n = int(round(DUR * FPS))
        for f in range(0, n, step):
            p = f"{od}/{f:04d}.png"
            if not os.path.exists(p):
                state(f / FPS); bpy.context.view_layer.update()
                sc.render.filepath = p; bpy.ops.render.render(write_still=True); print("draft", f, n, flush=True)
            for g in range(f + 1, min(f + step, n)): shutil.copy(p, f"{od}/{g:04d}.png")
    else:
        run(state, DUR, os.environ.get("OUT", "/tmp/z/f/m03"), int(a[0]), int(a[1]))
