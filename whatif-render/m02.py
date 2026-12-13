"""m02: What if you opened the airlock without a suit (photoreal macro, ISS-style airlock).
Usage: m02.py test t1 t2 ... | m02.py draft STEP | m02.py F0 F1   Env: RES, SPP, OUT."""
import sys, math, json, random, os
sys.path.insert(0, "/tmp/z")
from lib import *
import lib
import bmesh
from mathutils import Vector, Euler, Matrix
from phfix import load_ph
import m02_tex

T = json.load(open("/tmp/z/timing.json"))["m02"]
DUR = T["dur"]; LS = [l[0] for l in T["lines"]] + [T["dur"]]
RES = int(os.environ.get("RES", "540"))
sc = reset(int(os.environ.get("SPP", "24")))
sc.render.resolution_x, sc.render.resolution_y = RES, int(RES * 16 / 9)
sc.cycles.max_bounces = 8; sc.cycles.transmission_bounces = 12
random.seed(11)
world((0, 0, 0), 0.0)
def M(name, col, metal=0, rough=0.5, **kw): return mat(name, col, metal, rough, **kw)
PH = "/tmp/z/ph/"
HC = Vector((0, 0, 1.2))     # hatch centre; wall plane y=0, cabin at y<0, space at y>0
HR = 0.42

def pbr_metal(name, scale, tint, metal=0.0, rmul=1.0, nstr=0.6):
    m = bpy.data.materials.new(name); m.use_nodes = True
    N = m.node_tree.nodes; L = m.node_tree.links; b = N['Principled BSDF']
    tc = N.new('ShaderNodeTexCoord'); mp = N.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (scale,) * 3
    L.new(tc.outputs['Object'], mp.inputs[0])
    def tex(f, cs):
        t = N.new('ShaderNodeTexImage'); t.image = img(PH + "metal_plate/" + f, cs); t.projection = 'BOX'; t.projection_blend = 0.2
        L.new(mp.outputs[0], t.inputs[0]); return t
    d = tex("metal_plate_diff_2k.jpg", 'sRGB'); r = tex("metal_plate_rough_2k.jpg", 'Non-Color'); n = tex("metal_plate_nor_gl_2k.jpg", 'Non-Color')
    hsv = N.new('ShaderNodeHueSaturation'); hsv.inputs['Saturation'].default_value = 0.0; hsv.inputs['Value'].default_value = 1.0
    L.new(d.outputs[0], hsv.inputs['Color'])
    mx = N.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs['Factor'].default_value = 1.0
    L.new(hsv.outputs[0], mx.inputs[6]); mx.inputs[7].default_value = (*tint, 1); L.new(mx.outputs[2], b.inputs['Base Color'])
    rm = N.new('ShaderNodeMath'); rm.operation = 'MULTIPLY'; rm.inputs[1].default_value = rmul; L.new(r.outputs[0], rm.inputs[0]); L.new(rm.outputs[0], b.inputs['Roughness'])
    nm = N.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = nstr; L.new(n.outputs[0], nm.inputs['Color']); L.new(nm.outputs[0], b.inputs['Normal'])
    b.inputs['Metallic'].default_value = metal
    return m

paint = M("paint", (0.74, 0.73, 0.7), 0, 0.55)
def _paintfx(m):
    N = m.node_tree.nodes; L = m.node_tree.links; b = N['Principled BSDF']; tc = N.new('ShaderNodeTexCoord')
    nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 60; nz.inputs['Detail'].default_value = 8; L.new(tc.outputs['Object'], nz.inputs['Vector'])
    bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.08; L.new(nz.outputs['Fac'], bp.inputs['Height']); L.new(bp.outputs[0], b.inputs['Normal'])
    n2 = N.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 4; L.new(tc.outputs['Object'], n2.inputs['Vector'])
    mr = N.new('ShaderNodeMapRange'); mr.inputs[3].default_value = 0.35; mr.inputs[4].default_value = 0.7; L.new(n2.outputs['Fac'], mr.inputs[0]); L.new(mr.outputs[0], b.inputs['Roughness'])
    return m
paint = _paintfx(paint)
doorpaint = _paintfx(M("doorp", (0.8, 0.79, 0.76), 0, 0.45))
alum = M("alum", (0.72, 0.72, 0.74), 1.0, 0.28)
_n2 = alum.node_tree.nodes; _tc = _n2.new('ShaderNodeTexCoord'); _wv = _n2.new('ShaderNodeTexNoise'); _wv.inputs['Scale'].default_value = 300; _wv.inputs['Detail'].default_value = 4
_mp = _n2.new('ShaderNodeMapping'); _mp.inputs['Scale'].default_value = (1, 1, 40); alum.node_tree.links.new(_tc.outputs['Object'], _mp.inputs[0]); alum.node_tree.links.new(_mp.outputs[0], _wv.inputs['Vector'])
_mr = _n2.new('ShaderNodeMapRange'); _mr.inputs[3].default_value = 0.18; _mr.inputs[4].default_value = 0.38; alum.node_tree.links.new(_wv.outputs['Fac'], _mr.inputs[0]); alum.node_tree.links.new(_mr.outputs[0], _n2['Principled BSDF'].inputs['Roughness'])
dark = M("dark", (0.04, 0.04, 0.045), 0.6, 0.35)
yellow = M("rail", (0.85, 0.62, 0.08), 0.0, 0.32)
blue = M("bluecloth", (0.12, 0.2, 0.42), 0.0, 0.9)

def boolean(o, cutter, op='DIFFERENCE'):
    md = o.modifiers.new('bo', 'BOOLEAN'); md.object = cutter; md.operation = op; md.solver = 'EXACT'
    bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier='bo')
    bpy.data.objects.remove(cutter)

# ---------- bulkhead wall with round opening ----------
wall = box(3.2, 0.06, 2.8, (0, 0.03, 1.2), name="wall"); wall.data.materials.append(paint)
cut = cyl(HR + 0.03, 0.5, 96, loc=HC); cut.rotation_euler = (math.pi / 2, 0, 0); bpy.context.view_layer.update()
boolean(wall, cut)
# raised frame ring
ring = cyl(HR + 0.09, 0.09, 128, loc=(0, -0.03, HC.z), name="frame"); ring.rotation_euler = (math.pi / 2, 0, 0)
c2 = cyl(HR, 0.3, 128, loc=(0, -0.03, HC.z)); c2.rotation_euler = (math.pi / 2, 0, 0); bpy.context.view_layer.update()
boolean(ring, c2); ring.data.materials.append(alum)
bv = ring.modifiers.new('b', 'BEVEL'); bv.width = 0.006; bv.segments = 3
for i in range(28):
    a = i / 28 * 2 * math.pi
    b_ = cyl(0.009, 0.014, 6, loc=(math.cos(a) * (HR + 0.055), -0.08, HC.z + math.sin(a) * (HR + 0.055)), name="bolt")
    b_.rotation_euler = (math.pi / 2, 0, a); b_.data.materials.append(alum)
# tunnel behind opening (wall thickness) so we see a real throat
tun = cyl(HR + 0.002, 0.32, 128, loc=(0, 0.13, HC.z), name="throat"); tun.rotation_euler = (math.pi / 2, 0, 0)
t2 = cyl(HR - 0.02, 0.5, 128, loc=(0, 0.13, HC.z)); t2.rotation_euler = (math.pi / 2, 0, 0); bpy.context.view_layer.update()
boolean(tun, t2); tun.data.materials.append(alum)

# ---------- hatch door (hinged at -x) ----------
hinge = bpy.data.objects.new("hinge", None); sc.collection.objects.link(hinge); hinge.location = (-(HR + 0.06), -0.09, HC.z)
door = cyl(HR - 0.004, 0.05, 128, bevel=0.008, loc=(0, 0, 0), name="door"); door.rotation_euler = (math.pi / 2, 0, 0)
bpy.context.view_layer.objects.active = door; door.select_set(True); bpy.ops.object.transform_apply(rotation=True)
door.data.materials.append(doorpaint); door.parent = hinge; door.location = (HR + 0.06, 0.0, 0)
def child(o, loc, rot=(math.pi / 2, 0, 0)):
    o.parent = door; o.location = loc; o.rotation_euler = rot; return o
for rr in (0.3, 0.36):
    bpy.ops.mesh.primitive_torus_add(major_radius=rr, minor_radius=0.008, major_segments=128, minor_segments=12)
    t = bpy.context.object; t.data.materials.append(doorpaint); t.parent = door; t.location = (0, -0.026, 0); t.rotation_euler = (math.pi / 2, 0, 0)
bpy.ops.object.shade_smooth()
# handle wheel (rotates about door axis)
wheel = bpy.data.objects.new("wheel", None); sc.collection.objects.link(wheel); wheel.parent = door; wheel.location = (0, -0.075, 0)
bpy.ops.mesh.primitive_torus_add(major_radius=0.15, minor_radius=0.014, major_segments=96, minor_segments=16)
wt = bpy.context.object; wt.data.materials.append(alum); wt.parent = wheel; wt.rotation_euler = (math.pi / 2, 0, 0); bpy.ops.object.shade_smooth()
hub = cyl(0.035, 0.05, 48, bevel=0.004); hub.parent = wheel; hub.location = (0, 0.03, 0); hub.rotation_euler = (math.pi / 2, 0, 0); hub.data.materials.append(alum)
for k in range(4):
    sp = cyl(0.008, 0.15, 16); sp.parent = wheel; a = k * math.pi / 2
    sp.location = (math.cos(a) * 0.075, 0, math.sin(a) * 0.075); sp.rotation_euler = (0, -a + math.pi / 2, 0); sp.data.materials.append(alum)
grip = cyl(0.012, 0.06, 24, bevel=0.003); grip.parent = wheel; grip.location = (0.15, -0.03, 0); grip.rotation_euler = (math.pi / 2, 0, 0); grip.data.materials.append(dark)
# decal on door
dm = M("decal", (1, 1, 1), 0, 0.5); dn = dm.node_tree.nodes; dt = dn.new('ShaderNodeTexImage'); dt.image = img("/tmp/z/tex/m02/decal.png")
dm.node_tree.links.new(dt.outputs[0], dn['Principled BSDF'].inputs['Base Color']); dm.node_tree.links.new(dt.outputs[1], dn['Principled BSDF'].inputs['Alpha'])
bpy.ops.mesh.primitive_plane_add(size=1); dec = bpy.context.object; dec.data.materials.append(dm)
dec.parent = door; dec.location = (0.0, -0.0262, 0.25); dec.rotation_euler = (math.pi / 2, 0, 0); dec.scale = (0.22, 0.22, 1)
# hazard stripes ring around frame
hz = M("hazard", (1, 1, 1), 0, 0.55); hn = hz.node_tree.nodes; hl = hz.node_tree.links
gc = hn.new('ShaderNodeTexCoord'); sep = hn.new('ShaderNodeSeparateXYZ'); hl.new(gc.outputs['Object'], sep.inputs[0])
at = hn.new('ShaderNodeMath'); at.operation = 'ARCTAN2'; hl.new(sep.outputs[2], at.inputs[0]); hl.new(sep.outputs[0], at.inputs[1])
mu = hn.new('ShaderNodeMath'); mu.operation = 'MULTIPLY'; mu.inputs[1].default_value = 18 / math.pi; hl.new(at.outputs[0], mu.inputs[0])
ad = hn.new('ShaderNodeMath'); ad.operation = 'ADD'; hl.new(mu.outputs[0], ad.inputs[0]); hl.new(sep.outputs[1], ad.inputs[1])
fr = hn.new('ShaderNodeMath'); fr.operation = 'PINGPONG'; fr.inputs[1].default_value = 1.0; hl.new(ad.outputs[0], fr.inputs[0])
gt = hn.new('ShaderNodeMath'); gt.operation = 'GREATER_THAN'; gt.inputs[1].default_value = 0.5; hl.new(fr.outputs[0], gt.inputs[0])
mx = hn.new('ShaderNodeMix'); mx.data_type = 'RGBA'; hl.new(gt.outputs[0], mx.inputs['Factor']); mx.inputs[6].default_value = (0.03, 0.03, 0.03, 1); mx.inputs[7].default_value = (0.85, 0.6, 0.05, 1)
hl.new(mx.outputs[2], hn['Principled BSDF'].inputs['Base Color'])
hzr = cyl(HR + 0.2, 0.004, 128, loc=(0, -0.001, HC.z), name="haz"); hzr.rotation_euler = (math.pi / 2, 0, 0)
h2 = cyl(HR + 0.12, 0.1, 128, loc=(0, -0.001, HC.z)); h2.rotation_euler = (math.pi / 2, 0, 0); bpy.context.view_layer.update()
boolean(hzr, h2); hzr.data.materials.append(hz)

# ---------- cabin dressing ----------
rail = cyl(0.016, 0.9, 32, loc=(0.82, -0.08, 1.25), name="rail"); rail.data.materials.append(yellow)
for zz in (0.83, 1.67):
    st = cyl(0.012, 0.07, 16, loc=(0.82, -0.04, zz)); st.rotation_euler = (math.pi / 2, 0, 0); st.data.materials.append(alum)
inst = load_ph("vintage_spacecraft_instrument", sc.collection)
for o in inst:
    if o.parent is None: o.location = (-0.92, -0.12, 1.3); o.rotation_euler = (0, 0, 0); o.scale = (1, 1, 1)
# velcro patches on the wall (right of hatch)
velc = M("velcro", (0.1, 0.1, 0.11), 0, 0.95)
def patch(x, z, w, h):
    p = box(w, 0.004, h, (x, -0.003, z), bevel=0.001); p.data.materials.append(velc); return p
patch(0.68, 1.05, 0.08, 0.06); patch(0.68, 1.48, 0.12, 0.16)
# ceiling / side panels to frame the room
side = box(0.06, 2.0, 2.8, (1.55, -1.0, 1.2)); side.data.materials.append(paint)
side2 = box(0.06, 2.0, 2.8, (-1.55, -1.0, 1.2)); side2.data.materials.append(paint)
ceil = box(3.2, 2.0, 0.06, (0, -1.0, 2.6)); ceil.data.materials.append(paint)
flo = box(3.2, 2.0, 0.06, (0, -1.0, -0.2)); flo.data.materials.append(paint)
bag = box(0.3, 0.18, 0.35, (-1.25, -0.4, 0.6), bevel=0.04); bag.data.materials.append(blue)
# beacon lamp above hatch
bcm = M("beacon", (1.0, 0.45, 0.05), 0, 0.2, **{'Emission Color': (1.0, 0.42, 0.04, 1), 'Emission Strength': 0.0})
BEAC = bcm.node_tree.nodes['Principled BSDF'].inputs['Emission Strength']
bc = cyl(0.03, 0.04, 32, bevel=0.01, loc=(0, -0.04, HC.z + HR + 0.22)); bc.rotation_euler = (math.pi / 2, 0, 0); bc.data.materials.append(bcm)
bpy.ops.object.light_add(type='POINT', location=(0, -0.12, HC.z + HR + 0.22)); bl = bpy.context.object; bl.data.color = (1, 0.45, 0.08); bl.data.shadow_soft_size = 0.03

# ---------- space: Earth + sun ----------
EC = Vector((200, 1400, -1000)); ER = 1100
def earth_mat():
    m = M("earth", (0.01, 0.03, 0.09), 0, 0.35); N = m.node_tree.nodes; L = m.node_tree.links; b = N['Principled BSDF']
    tc = N.new('ShaderNodeTexCoord')
    n1 = N.new('ShaderNodeTexNoise'); n1.inputs['Scale'].default_value = 2.2; n1.inputs['Detail'].default_value = 10; n1.inputs['Roughness'].default_value = 0.62
    L.new(tc.outputs['Object'], n1.inputs['Vector'])
    land = N.new('ShaderNodeValToRGB'); land.color_ramp.elements[0].position = 0.56; land.color_ramp.elements[0].color = (0.006, 0.03, 0.085, 1)
    land.color_ramp.elements[1].position = 0.58; land.color_ramp.elements[1].color = (0.11, 0.1, 0.05, 1); L.new(n1.outputs['Fac'], land.inputs[0])
    n2 = N.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 7.0; n2.inputs['Detail'].default_value = 12; n2.inputs['Roughness'].default_value = 0.66; n2.inputs['Distortion'].default_value = 1.6
    L.new(tc.outputs['Object'], n2.inputs['Vector'])
    cl = N.new('ShaderNodeValToRGB'); cl.color_ramp.elements[0].position = 0.5; cl.color_ramp.elements[1].position = 0.68; L.new(n2.outputs['Fac'], cl.inputs[0])
    mx = N.new('ShaderNodeMix'); mx.data_type = 'RGBA'; L.new(cl.outputs[0], mx.inputs['Factor']); L.new(land.outputs[0], mx.inputs[6]); mx.inputs[7].default_value = (0.9, 0.92, 0.95, 1)
    L.new(mx.outputs[2], b.inputs['Base Color'])
    rr = N.new('ShaderNodeMapRange'); rr.inputs[3].default_value = 0.25; rr.inputs[4].default_value = 0.9; L.new(cl.outputs[0], rr.inputs[0]); L.new(rr.outputs[0], b.inputs['Roughness'])
    return m
bpy.ops.mesh.primitive_uv_sphere_add(segments=256, ring_count=128, radius=ER, location=EC); earth = bpy.context.object
bpy.ops.object.shade_smooth(); earth.data.materials.append(earth_mat())
atm = M("atm", (0, 0, 0), 0, 1.0); an = atm.node_tree.nodes; al = atm.node_tree.links
lw = an.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.12
pw = an.new('ShaderNodeMath'); pw.operation = 'POWER'; pw.inputs[1].default_value = 3.0; al.new(lw.outputs['Facing'], pw.inputs[0])
em = an.new('ShaderNodeEmission'); em.inputs[0].default_value = (0.25, 0.55, 1.0, 1); em.inputs[1].default_value = 4.0
tr = an.new('ShaderNodeBsdfTransparent'); ms = an.new('ShaderNodeMixShader'); al.new(pw.outputs[0], ms.inputs[0]); al.new(tr.outputs[0], ms.inputs[1]); al.new(em.outputs[0], ms.inputs[2])
al.new(ms.outputs[0], an['Material Output'].inputs['Surface'])
bpy.ops.mesh.primitive_uv_sphere_add(segments=256, ring_count=128, radius=ER * 1.012, location=EC); atmo = bpy.context.object
bpy.ops.object.shade_smooth(); atmo.data.materials.append(atm)
bpy.ops.object.light_add(type='SUN'); sun = bpy.context.object; sun.data.energy = 6.0; sun.data.angle = math.radians(0.53); sun.data.color = (1.0, 0.97, 0.93)
sun.rotation_euler = Vector((0.75, -0.35, 0.55)).normalized().to_track_quat('Z', 'Y').to_euler()   # from upper-left/behind toward +y
# star-free black: we never show stars (exposure), like real photos

# ---------- cabin lights (warm) + earthlight through hatch ----------
k1 = area((-0.9, -1.4, 2.4), 60, 0.8, (1.0, 0.82, 0.62), (0, 0, 1.2), "key")
k2 = area((1.2, -1.6, 0.6), 18, 1.0, (1.0, 0.86, 0.7), (0, 0, 1.2), "fill")
eL = area((0, 0.25, HC.z), 0.0, 0.8, (0.6, 0.78, 1.0), (0, -1.5, HC.z), "earthlight"); eL.visible_camera = False; eL.visible_glossy = False; eL.visible_transmission = False

# ---------- glow streams (air leaving) ----------
glowm = M("glow", (1.0, 0.85, 0.2), 0, 0.3, **{'Emission Color': (1.0, 0.8, 0.15, 1), 'Emission Strength': 4.0, 'Alpha': 0.75})
GLOW = glowm.node_tree.nodes['Principled BSDF'].inputs['Emission Strength']
def curve(pts, bev):
    cu = bpy.data.curves.new("c", 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = bev; cu.bevel_resolution = 3; cu.use_fill_caps = True
    sp = cu.splines.new('NURBS'); sp.points.add(len(pts) - 1)
    for p, q in zip(sp.points, pts): p.co = (*q, 1)
    sp.order_u = 4; sp.use_endpoint_u = True
    o = bpy.data.objects.new("stream", cu); sc.collection.objects.link(o); o.data.materials.append(glowm); return o
streams = []
for i in range(30):
    an_ = random.uniform(0, 2 * math.pi); r0 = random.uniform(0.35, 1.0); y0 = random.uniform(-1.3, -0.6); sw = random.uniform(-0.5, 0.5)
    rin = random.uniform(0.08, HR - 0.08); pts = []
    for k in range(9):
        u = k / 8; y = y0 + (1.6 - y0) * u
        r = rin + (r0 - rin) * max(0.0, -y / -y0) ** 1.6 if y < 0 else rin * (1 + 0.6 * y)
        a2 = an_ + sw * u
        pts.append(Vector((math.cos(a2) * r, y, HC.z + math.sin(a2) * r * 0.85)))
    o = curve(pts, 0.0022); streams.append((o, random.random())); o.hide_render = True

# ---------- watch on velcro patch ----------
wobj = load_ph("digital_wrist_watch", sc.collection)
watch = bpy.data.objects.new("watchroot", None); sc.collection.objects.link(watch)
for o in wobj:
    if o.parent is None: o.parent = watch
watch.location = (0.68, -0.012, 1.48); watch.rotation_euler = (math.pi / 2, 0, 0)   # face toward -y
LCDP = "/tmp/z/tex/m02/_lcd.png"; m02_tex.lcd("0:00", "00", ("ST", "  "), LCDP)
lm = M("lcdm", (1, 1, 1), 0, 0.35); ln_ = lm.node_tree.nodes; lt = ln_.new('ShaderNodeTexImage'); LCDIMG = img(LCDP); lt.image = LCDIMG
lm.node_tree.links.new(lt.outputs[0], ln_['Principled BSDF'].inputs['Base Color'])
lm.node_tree.links.new(lt.outputs[0], ln_['Principled BSDF'].inputs['Emission Color'])
LCDEM = ln_['Principled BSDF'].inputs['Emission Strength']; LCDEM.default_value = 0.0
bpy.ops.mesh.primitive_plane_add(size=1); lcdp = bpy.context.object; lcdp.data.materials.append(lm)
lcdp.parent = watch; lcdp.location = (0.0, 0.0, 0.0052); lcdp.scale = (0.0196, 0.0093, 1); lcdp.rotation_euler = (0, 0, 0)
lcdp.location.y = 0.00015

# ---------- food pouch on lower velcro patch (inflates) ----------
lab = M("pouch", (0.8, 0.8, 0.82), 1.0, 0.22); pn = lab.node_tree.nodes; pl_ = lab.node_tree.links; pb = pn['Principled BSDF']
ltx = pn.new('ShaderNodeTexImage'); ltx.image = img("/tmp/z/tex/m02/label.png")
fm = pn.new('ShaderNodeMix'); fm.data_type = 'RGBA'; pl_.new(ltx.outputs[1], fm.inputs['Factor']); fm.inputs[6].default_value = (0.78, 0.78, 0.8, 1); pl_.new(ltx.outputs[0], fm.inputs[7])
pl_.new(fm.outputs[2], pb.inputs['Base Color'])
inv = pn.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0; pl_.new(ltx.outputs[1], inv.inputs[1]); pl_.new(inv.outputs[0], pb.inputs['Metallic'])
rmap = pn.new('ShaderNodeMapRange'); rmap.inputs[3].default_value = 0.2; rmap.inputs[4].default_value = 0.45; pl_.new(ltx.outputs[1], rmap.inputs[0]); pl_.new(rmap.outputs[0], pb.inputs['Roughness'])
PW, PH_, PS = 0.11, 0.165, 0.009
NX, NY = 44, 66
pme = bpy.data.meshes.new("pouch"); pouch = bpy.data.objects.new("pouch", pme); sc.collection.objects.link(pouch); pme.materials.append(lab)
def build_pouch():
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new()
    for side in (1, -1):
        vs = [[bm.verts.new((0, 0, 0)) for i in range(NX + 1)] for j in range(NY + 1)]
        for j in range(NY):
            for i in range(NX):
                q = [vs[j][i], vs[j][i + 1], vs[j + 1][i + 1], vs[j + 1][i]]
                f = bm.faces.new(q if side == 1 else q[::-1])
                for lp in f.loops:
                    v = lp.vert; jj, ii = [(a, b) for a in range(NY + 1) for b in range(NX + 1) if vs[a][b] is v][0] if False else (None, None)
    bm.to_mesh(pme); bm.free()
# simpler: generate with explicit arrays
def pouch_mesh():
    verts, faces, uvs = [], [], []
    for side in (1, -1):
        base = len(verts)
        for j in range(NY + 1):
            for i in range(NX + 1):
                verts.append((0, 0, 0))
        for j in range(NY):
            for i in range(NX):
                a = base + j * (NX + 1) + i; q = [a, a + 1, a + NX + 2, a + NX + 1]
                faces.append(q if side == 1 else q[::-1])
                uvs.append([((ii % (NX + 1)) / NX if side == 1 else 1 - (ii % (NX + 1)) / NX, ((ii - base) // (NX + 1)) / NY) for ii in (q if side == 1 else q[::-1])])
    pme.from_pydata(verts, [], faces)
    uv = pme.uv_layers.new(name="UV")
    k = 0
    for f, fu in zip(pme.polygons, uvs):
        for li, u in zip(f.loop_indices, fu): uv.data[li].uv = u
    for p in pme.polygons: p.use_smooth = True
pouch_mesh()
rnd_w = [(random.uniform(0, 6.28), random.uniform(3, 9), random.uniform(3, 9)) for _ in range(6)]
def set_pouch(a):
    """a: inflation 0..1"""
    amp = 0.004 + 0.022 * a; wr = 0.0022 * (1 - a) ** 1.5
    co = []
    for side in (1, -1):
        for j in range(NY + 1):
            for i in range(NX + 1):
                x = (i / NX - 0.5) * PW; y = (j / NY - 0.5) * PH_
                ux = max(0.0, 1 - (abs(x) / (PW / 2 - PS)) ** 3) if abs(x) < PW / 2 - PS else 0.0
                uy = max(0.0, 1 - (abs(y) / (PH_ / 2 - PS)) ** 3) if abs(y) < PH_ / 2 - PS else 0.0
                f = (ux * uy) ** 0.55
                w = sum(math.sin(x * fx * 40 + y * fy * 40 + ph) for ph, fx, fy in rnd_w) / 6
                z = side * (amp * f + wr * w * f) + side * 0.0001
                co.extend((x, y, z))
    pme.vertices.foreach_set("co", co); pme.update()
set_pouch(0.0)
pouch.location = (0.68, -0.006 - 0.004, 1.02); pouch.rotation_euler = (math.pi / 2, 0, 0)
# seam glow (yellow outline around seal)
seam_pts = [(-(PW / 2 - PS * 0.5), -(PH_ / 2 - PS * 0.5)), ((PW / 2 - PS * 0.5), -(PH_ / 2 - PS * 0.5)), ((PW / 2 - PS * 0.5), (PH_ / 2 - PS * 0.5)), (-(PW / 2 - PS * 0.5), (PH_ / 2 - PS * 0.5))]
cu = bpy.data.curves.new("seam", 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = 0.0009; sp = cu.splines.new('POLY'); sp.points.add(4)
for p, q in zip(sp.points, seam_pts + [seam_pts[0]]): p.co = (q[0], q[1], 0.0016, 1)
seam = bpy.data.objects.new("seam", cu); sc.collection.objects.link(seam); seam.data.materials.append(glowm); seam.parent = pouch; seam.hide_render = True

# ---------- water droplet + bubbles ----------
def glass(name, ior):
    m = bpy.data.materials.new(name); m.use_nodes = True; N = m.node_tree.nodes
    for n in list(N):
        if n.type != 'OUTPUT_MATERIAL': N.remove(n)
    g = N.new('ShaderNodeBsdfGlass'); g.inputs['IOR'].default_value = ior; g.inputs['Roughness'].default_value = 0.0; g.inputs['Color'].default_value = (1, 1, 1, 1)
    m.node_tree.links.new(g.outputs[0], N['Material Output'].inputs['Surface']); return m
wat = glass("water", 1.333); air = glass("air", 1 / 1.333)
DP = Vector((-0.05, -0.18, 1.14)); DR = 0.006
bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=48, radius=DR, location=DP); drop = bpy.context.object; bpy.ops.object.shade_smooth(); drop.data.materials.append(wat)
bubbles = []
for i in range(46):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=1.0); b_ = bpy.context.object; bpy.ops.object.shade_smooth(); b_.data.materials.append(air)
    d = Vector((random.gauss(0, 1), random.gauss(0, 1), random.gauss(0, 1))).normalized()
    bubbles.append((b_, d, random.uniform(0.0, 1.0), random.uniform(0.25, 0.9), random.uniform(0.25, 1.0))); b_.hide_render = True
def set_drop(t, on):
    drop.hide_render = not on
    for b_, d, t0, life, r0 in bubbles: b_.hide_render = True
    if not on: return
    tt = t - LS[2]; boil = ease((tt - 1.6) / 2.2)        # boiling ramps in on "starts to boil"
    w = 1 + 0.05 * boil * math.sin(tt * 23) ; w2 = 1 + 0.05 * boil * math.cos(tt * 19)
    drop.scale = (w, 1 / (w * w2) ** 0.5, w2); drop.location = DP + Vector((0, 0, 0.0006 * math.sin(tt * 1.3)))
    for idx, (b_, d, t0, life, r0) in enumerate(bubbles):
        if idx / len(bubbles) > boil: continue
        ph = ((tt * 1.6 / life) + t0) % 1.0
        r = DR * (0.025 + 0.065 * r0) * math.sin(ph * math.pi) ** 0.6
        pos = DP + d * DR * (0.15 + 0.75 * ph)
        b_.hide_render = False; b_.location = pos; b_.scale = (r, r, r)

# ---------- camera + state ----------
cam = camera(50)
def stream_anim(t, k_on, dirn=1):
    for o, ph in streams:
        o.hide_render = k_on <= 0
        f = (ph + dirn * t * 0.55) % 1.0
        o.data.bevel_factor_start = f * 0.7; o.data.bevel_factor_end = f * 0.7 + 0.3
    GLOW.default_value = 4.0 * k_on
def door_open(k):
    hinge.rotation_euler = (0, 0, -math.radians(105) * k)
    eL.data.energy = 20 * k
def lcd_show(sec, light=0.0, mode="ST"):
    m_, s_ = int(sec // 60), sec % 60
    global LCDIMG
    p = f"/tmp/z/tex/m02/_lcd_{os.getpid()}_{int(sec * 1000)}_{int(light * 10)}.png"
    m02_tex.lcd(f"{m_}:{int(s_):02d}", f"{int((s_ % 1) * 100):02d}", (mode, "  "), p, light)
    old = LCDIMG; LCDIMG = bpy.data.images.load(p); lt.image = LCDIMG
    if old.users == 0: bpy.data.images.remove(old)
def state(t):
    sc.view_settings.exposure = 0.0
    BEAC.default_value = 0; bl.data.energy = 0
    seam.hide_render = True; set_drop(t, False); stream_anim(t, 0)
    wheel.rotation_euler = (0, 0, 0); door_open(0); set_pouch(0.0); LCDEM.default_value = 0
    earth.rotation_euler = (0, 0, t * 0.0012); atmo.rotation_euler = earth.rotation_euler
    if t < LS[1] - 0.1:                                       # 1: hand-wheel turns, hatch swings in, Earth appears
        tt = t - LS[0]
        wheel.rotation_euler = (0, -math.radians(120) * ease(tt / 1.6), 0)
        k = ease((tt - 1.5) / 2.4); door_open(k * 0.16)
        BEAC.default_value = 30 * (0.5 + 0.5 * math.sin(t * 9)); bl.data.energy = 3 * (0.5 + 0.5 * math.sin(t * 9))
        set_cam(cam, lerp([0.42, -0.85, 1.02], [0.36, -0.98, 1.06], ease(t / LS[1])), (0.0, -0.1, 1.2), 40, 3.2, focus=(0.06, -0.2, 1.2))
    elif t < LS[2] - 0.1:                                     # 2: air rushes out through the hatch
        tt = t - LS[1]; door_open(1.0)
        BEAC.default_value = 30 * (0.5 + 0.5 * math.sin(t * 9)); bl.data.energy = 3 * (0.5 + 0.5 * math.sin(t * 9))
        stream_anim(t, 1 - ease((tt - 3.6) / 0.6))
        set_cam(cam, lerp([-0.55, -1.9, 1.35], [-0.42, -1.6, 1.3], ease(tt / (LS[2] - LS[1]))), (0.05, 0.0, 1.18), 32, 5.0, focus=(0, -0.3, 1.2))
    elif t < LS[3] - 0.1:                                     # 3: a drop of water starts to boil
        door_open(1.0); set_drop(t, True); tt = t - LS[2]
        set_cam(cam, DP + Vector(lerp([0.02, -0.12, -0.022], [0.014, -0.095, -0.016], ease(tt / (LS[3] - LS[2])))), DP + Vector((0, 0, 0.0005)), 100, 22.0, focus=DP)
    elif t < LS[4] - 0.1:                                     # 4: pouch swells but the seams hold
        door_open(1.0); tt = t - LS[3]
        a = ease(tt / 1.8); set_pouch(a)
        seam.hide_render = tt < 1.6; GLOW.default_value = 3.0 * ease((tt - 1.6) / 0.4)
        pc = Vector(pouch.location)
        set_cam(cam, pc + Vector(lerp([-0.2, -0.4, 0.08], [-0.16, -0.34, 0.06], ease(tt / (LS[4] - LS[3])))), pc + Vector((0, 0, 0.005)), 55, 5.6, focus=pc + Vector((0, -0.02, 0)))
    elif t < LS[5] - 0.1:                                     # 5: stopwatch reaches 15 s, backlight flicks on, everything goes dark
        door_open(1.0); tt = t - LS[4]
        sec = 12.6 + tt; lit = 1.0 if 2.2 < tt < 3.4 else 0.0
        lcd_show(sec, lit * 0.8); LCDEM.default_value = 2.5 * lit
        sc.view_settings.exposure = -7.0 * ease((tt - 3.2) / 1.8) ** 1.4
        wc = Vector(watch.location)
        set_cam(cam, wc + Vector(lerp([0.03, -0.12, 0.035], [0.02, -0.095, 0.025], ease(tt / (LS[5] - LS[4])))), wc + Vector((0, 0, 0.0)), 70, 3.2 + 2 * ease((tt - 3.0) / 1.5), focus=wc + Vector((0, -0.006, 0)))
    elif t < LS[6] - 0.1:                                     # 6: hatch swings shut, air rushes back in
        tt = t - LS[5]; d = LS[6] - LS[5]
        k = 1 - ease((tt - 0.3) / 2.6); door_open(k)
        sc.view_settings.exposure = -7.0 * (1 - ease(tt / 1.0))
        stream_anim(t, ease((tt - 2.4) / 0.5) * (1 - ease((tt - 4.0) / 0.5)), dirn=-1)
        set_cam(cam, lerp([0.7, -1.7, 1.45], [0.55, -1.5, 1.38], ease(tt / d)), (0.0, 0.0, 1.2), 30, 5.0, focus=(0, -0.1, 1.2))
    else:                                                     # 7: back on the hand-wheel, ends on the opening frame
        tt = t - LS[6]; d = DUR - LS[6]
        set_cam(cam, lerp([0.5, -0.72, 0.98], [0.42, -0.85, 1.02], ease(tt / d)), (0.0, -0.1, 1.2), 40, 3.2, focus=(0.06, -0.2, 1.2))
    return {}

if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    if a and a[0] == "test":
        for tt in a[1:]:
            t = float(tt); state(t); bpy.context.view_layer.update()
            sc.render.filepath = f"/tmp/z/test_m02_{t:05.2f}.png"; t0 = time.time()
            bpy.ops.render.render(write_still=True); print("TIME", t, time.time() - t0, flush=True)
    elif a and a[0] == "draft":
        import shutil
        step = int(a[1]); od = os.environ.get("OUT", "/tmp/z/f/m02_draft"); os.makedirs(od, exist_ok=True)
        n = int(round(DUR * FPS))
        for f in range(0, n, step):
            p = f"{od}/{f:04d}.png"
            if not os.path.exists(p):
                state(f / FPS); bpy.context.view_layer.update()
                sc.render.filepath = p; bpy.ops.render.render(write_still=True); print("draft", f, n, flush=True)
            for g in range(f + 1, min(f + step, n)): shutil.copy(p, f"{od}/{g:04d}.png")
    else:
        run(state, DUR, os.environ.get("OUT", "/tmp/z/f/m02"), int(a[0]), int(a[1]))
