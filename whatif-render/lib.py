import bpy, math, os, sys, json, time
import numpy as np
from mathutils import Vector, Matrix, Euler
from bpy_extras.object_utils import world_to_camera_view
TEX = "/tmp/z/tex/"
FPS = 24
RX, RY = 540, 960

def reset(samples=20):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'
    if os.environ.get("GPU"):
        pr = bpy.context.preferences.addons['cycles'].preferences
        for kind in ("OPTIX", "CUDA"):
            try:
                pr.compute_device_type = kind; pr.get_devices()
                devs = [d for d in pr.devices if d.type == kind]
                if devs:
                    for d in pr.devices: d.use = (d.type == kind)
                    sc.cycles.device = 'GPU'; print("GPU", kind, [d.name for d in devs], flush=True); break
            except Exception as e: print("gpu", kind, e)
        if sc.cycles.device != 'GPU': raise SystemExit("GPU requested but no OPTIX/CUDA device found")
        sc.cycles.denoiser = 'OPTIX' if pr.compute_device_type == 'OPTIX' else 'OPENIMAGEDENOISE'
    sc.cycles.samples = samples; sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 4; sc.cycles.transparent_max_bounces = 8
    sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = 0.03
    sc.render.resolution_x, sc.render.resolution_y = RX, RY
    sc.render.use_persistent_data = True
    sc.render.image_settings.file_format = 'PNG'
    try:
        sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
    except Exception as e: print("look", e)
    w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
    return sc

def world(col=(0.06, 0.05, 0.05), strength=1.0):
    bg = bpy.context.scene.world.node_tree.nodes['Background']
    bg.inputs[0].default_value = (*col, 1); bg.inputs[1].default_value = strength

def mat(name, col=(0.8, 0.8, 0.8), metal=0.0, rough=0.5, **kw):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*col, 1)
    b.inputs['Metallic'].default_value = metal; b.inputs['Roughness'].default_value = rough
    for k, v in kw.items(): b.inputs[k].default_value = v
    return m

def _n(m, t, loc=(0, 0)):
    n = m.node_tree.nodes.new(t); n.location = loc; return n

def img(path, cs='sRGB'):
    i = bpy.data.images.load(path, check_existing=True); i.colorspace_settings.name = cs; return i

def obj_coords(m, scale, offset=(0.5, 0.5, 0)):
    tc = _n(m, 'ShaderNodeTexCoord'); mp = _n(m, 'ShaderNodeMapping')
    mp.inputs['Scale'].default_value = scale; mp.inputs['Location'].default_value = offset
    m.node_tree.links.new(tc.outputs['Object'], mp.inputs['Vector']); return mp

def coin_mat(r=0.1, col=(0.93, 0.42, 0.22)):
    m = mat("copper", col, 1.0, 0.22)
    L = m.node_tree.links; b = m.node_tree.nodes['Principled BSDF']
    mp = obj_coords(m, (1 / (2 * r), 1 / (2 * r), 1))
    t = _n(m, 'ShaderNodeTexImage'); t.image = img(TEX + "coin_h.png", 'Non-Color'); t.extension = 'CLIP'
    L.new(mp.outputs[0], t.inputs[0])
    bp = _n(m, 'ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.6; bp.inputs['Distance'].default_value = 0.004
    L.new(t.outputs['Color'], bp.inputs['Height']); L.new(bp.outputs[0], b.inputs['Normal'])
    # slight tarnish variation
    nz = _n(m, 'ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 40
    mr = _n(m, 'ShaderNodeMapRange'); mr.inputs[3].default_value = 0.15; mr.inputs[4].default_value = 0.4
    L.new(nz.outputs[0], mr.inputs[0]); L.new(mr.outputs[0], b.inputs['Roughness'])
    return m

def brick_mat(name, bill_png, band_png, L_=1.64, Wd=0.70):
    """Bill-stack brick: bill art on top, paper edges on sides, paper band across the middle."""
    m = mat(name, (0.8, 0.8, 0.8), 0, 0.6)
    Lk = m.node_tree.links; b = m.node_tree.nodes['Principled BSDF']
    mp = obj_coords(m, (1 / L_, 1 / Wd, 1))
    top = _n(m, 'ShaderNodeTexImage'); top.image = img(TEX + bill_png); Lk.new(mp.outputs[0], top.inputs[0])
    mpe = obj_coords(m, (4, 4, 40), (0, 0, 0))
    # side: edges use z coordinate -> map (x, z) onto edge texture
    sep = _n(m, 'ShaderNodeSeparateXYZ'); Lk.new(mpe.outputs[0], sep.inputs[0])
    cmb = _n(m, 'ShaderNodeCombineXYZ'); Lk.new(sep.outputs[0], cmb.inputs[0]); Lk.new(sep.outputs[2], cmb.inputs[1])
    edge = _n(m, 'ShaderNodeTexImage'); edge.image = img(TEX + "edge.png"); Lk.new(cmb.outputs[0], edge.inputs[0])
    geo = _n(m, 'ShaderNodeNewGeometry'); sn = _n(m, 'ShaderNodeSeparateXYZ'); Lk.new(geo.outputs['Normal'], sn.inputs[0])
    ab = _n(m, 'ShaderNodeMath'); ab.operation = 'ABSOLUTE'; Lk.new(sn.outputs[2], ab.inputs[0])
    gt = _n(m, 'ShaderNodeMath'); gt.operation = 'GREATER_THAN'; gt.inputs[1].default_value = 0.5; Lk.new(ab.outputs[0], gt.inputs[0])
    mix = _n(m, 'ShaderNodeMix'); mix.data_type = 'RGBA'
    Lk.new(gt.outputs[0], mix.inputs['Factor']); Lk.new(edge.outputs[0], mix.inputs[6]); Lk.new(top.outputs[0], mix.inputs[7])
    # band: |x| < 0.09*L in object space
    tc = _n(m, 'ShaderNodeTexCoord'); so = _n(m, 'ShaderNodeSeparateXYZ'); Lk.new(tc.outputs['Object'], so.inputs[0])
    ax = _n(m, 'ShaderNodeMath'); ax.operation = 'ABSOLUTE'; Lk.new(so.outputs[0], ax.inputs[0])
    lt = _n(m, 'ShaderNodeMath'); lt.operation = 'LESS_THAN'; lt.inputs[1].default_value = 0.09 * L_; Lk.new(ax.outputs[0], lt.inputs[0])
    bmp = _n(m, 'ShaderNodeMapping'); bmp.inputs['Scale'].default_value = (1 / (0.18 * L_), 1 / Wd, 1); bmp.inputs['Location'].default_value = (0.5, 0.5, 0)
    Lk.new(tc.outputs['Object'], bmp.inputs[0])
    # rotate band text 90deg so it reads along the short side
    bmp.inputs['Rotation'].default_value = (0, 0, 0)
    band = _n(m, 'ShaderNodeTexImage'); band.image = img(TEX + band_png); Lk.new(bmp.outputs[0], band.inputs[0])
    mix2 = _n(m, 'ShaderNodeMix'); mix2.data_type = 'RGBA'
    Lk.new(lt.outputs[0], mix2.inputs['Factor']); Lk.new(mix.outputs[2], mix2.inputs[6]); Lk.new(band.outputs[0], mix2.inputs[7])
    Lk.new(mix2.outputs[2], b.inputs['Base Color'])
    return m

def table_mat():
    m = mat("table", (0.42, 0.36, 0.31), 0, 0.38)
    L = m.node_tree.links; b = m.node_tree.nodes['Principled BSDF']
    nz = _n(m, 'ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 3; nz.inputs['Detail'].default_value = 6
    cr = _n(m, 'ShaderNodeValToRGB'); cr.color_ramp.elements[0].color = (0.30, 0.25, 0.21, 1); cr.color_ramp.elements[1].color = (0.40, 0.34, 0.29, 1)
    L.new(nz.outputs['Fac'], cr.inputs[0]); L.new(cr.outputs[0], b.inputs['Base Color'])
    return m

def wood_mat(scale=0.6):
    m = mat("wood", (0.3, 0.16, 0.08), 0, 0.45)
    L = m.node_tree.links; b = m.node_tree.nodes['Principled BSDF']
    tc = _n(m, 'ShaderNodeTexCoord'); mp = _n(m, 'ShaderNodeMapping'); mp.inputs['Scale'].default_value = (scale * 0.25, scale * 3, scale)
    L.new(tc.outputs['Object'], mp.inputs[0])
    wv = _n(m, 'ShaderNodeTexWave'); wv.inputs['Scale'].default_value = 2.0; wv.inputs['Distortion'].default_value = 8; wv.inputs['Detail'].default_value = 3
    L.new(mp.outputs[0], wv.inputs[0])
    cr = _n(m, 'ShaderNodeValToRGB'); cr.color_ramp.elements[0].color = (0.16, 0.07, 0.03, 1); cr.color_ramp.elements[1].color = (0.42, 0.22, 0.11, 1)
    L.new(wv.outputs['Fac'], cr.inputs[0]); L.new(cr.outputs[0], b.inputs['Base Color'])
    return m

def add(o, m=None):
    if m: o.data.materials.append(m)
    return o

def cyl(r, h, verts=64, bevel=0.0, loc=(0, 0, 0), name="cyl"):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=h, location=loc)
    o = bpy.context.object; o.name = name
    if bevel:
        bv = o.modifiers.new('b', 'BEVEL'); bv.width = bevel; bv.segments = 2
    bpy.ops.object.shade_smooth()
    try: bpy.ops.object.shade_auto_smooth(angle=0.6)
    except Exception: pass
    return o

def box(sx, sy, sz, loc=(0, 0, 0), bevel=0.0, name="box"):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object; o.name = name; o.scale = (sx, sy, sz)
    bpy.ops.object.transform_apply(scale=True)
    if bevel:
        bv = o.modifiers.new('b', 'BEVEL'); bv.width = bevel; bv.segments = 2
    return o

def plane(size, m, loc=(0, 0, 0)):
    bpy.ops.mesh.primitive_plane_add(size=size, location=loc); return add(bpy.context.object, m)

def area(loc, energy, size, col=(1, 1, 1), target=(0, 0, 0), name="L"):
    bpy.ops.object.light_add(type='AREA', location=loc); l = bpy.context.object; l.name = name
    l.data.energy = energy; l.data.size = size; l.data.color = col
    aim(l, target); return l

def aim(o, target):
    d = Vector(target) - o.location
    o.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()

def camera(lens=40):
    bpy.ops.object.camera_add(); c = bpy.context.object
    bpy.context.scene.camera = c; c.data.lens = lens; c.data.sensor_fit = 'VERTICAL'; c.data.sensor_height = 24
    c.data.dof.use_dof = True; c.data.clip_end = 2000; c.data.clip_start = 0.02
    return c

def set_cam(c, loc, tgt, lens=40, fstop=2.8, focus=None):
    c.location = Vector(loc); aim(c, tgt); c.data.lens = lens
    c.data.dof.focus_distance = (Vector(focus or tgt) - Vector(loc)).length
    c.data.dof.aperture_fstop = fstop

def instancer(name, pts, rot, scl, src, order=None):
    """Points mesh + GN: instances of src at pts*R, first `Count` points only."""
    me = bpy.data.meshes.new(name); me.vertices.add(len(pts)); me.vertices.foreach_set('co', np.asarray(pts, np.float32).ravel())
    for an, arr in (('rot', rot), ('scl', scl)):
        a = me.attributes.new(an, 'FLOAT_VECTOR', 'POINT'); a.data.foreach_set('vector', np.asarray(arr, np.float32).ravel())
    me.update()
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    ng = bpy.data.node_groups.new(name + "GN", 'GeometryNodeTree')
    ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N, L = ng.nodes, ng.links
    gi = N.new('NodeGroupInput'); go = N.new('NodeGroupOutput')
    cn = N.new('FunctionNodeInputInt'); cn.name = 'CountN'; rn = N.new('ShaderNodeValue'); rn.name = 'RN'
    pos = N.new('GeometryNodeInputPosition'); vm = N.new('ShaderNodeVectorMath'); vm.operation = 'SCALE'
    L.new(pos.outputs[0], vm.inputs[0]); L.new(rn.outputs[0], vm.inputs['Scale'])
    sp = N.new('GeometryNodeSetPosition'); L.new(gi.outputs['Geometry'], sp.inputs['Geometry']); L.new(vm.outputs[0], sp.inputs['Position'])
    m2p = N.new('GeometryNodeMeshToPoints'); L.new(sp.outputs[0], m2p.inputs['Mesh'])
    idx = N.new('GeometryNodeInputIndex'); cmp = N.new('FunctionNodeCompare'); cmp.data_type = 'INT'; cmp.operation = 'LESS_THAN'
    L.new(idx.outputs[0], cmp.inputs[0]); L.new(cn.outputs[0], cmp.inputs[1])
    oi = N.new('GeometryNodeObjectInfo'); oi.inputs['Object'].default_value = src
    ip = N.new('GeometryNodeInstanceOnPoints')
    L.new(m2p.outputs[0], ip.inputs['Points']); L.new(cmp.outputs[0], ip.inputs['Selection']); L.new(oi.outputs['Geometry'], ip.inputs['Instance'])
    for an, sock in (('rot', 'Rotation'), ('scl', 'Scale')):
        na = N.new('GeometryNodeInputNamedAttribute'); na.data_type = 'FLOAT_VECTOR'; na.inputs['Name'].default_value = an
        L.new(na.outputs[0], ip.inputs[sock])
    L.new(ip.outputs[0], go.inputs[0])
    md = o.modifiers.new("GN", 'NODES'); md.node_group = ng
    setinst(o, len(pts), 1.0)
    src.hide_render = True; src.hide_viewport = False
    return o

def setinst(o, count=None, R=None):
    ng = o.modifiers["GN"].node_group
    if count is not None: ng.nodes['CountN'].integer = int(count)
    if R is not None: ng.nodes['RN'].outputs[0].default_value = float(R)
    o.update_tag()

def ease(x):
    x = min(max(x, 0.0), 1.0); return x * x * (3 - 2 * x)

def lerp(a, b, k): return [ai + (bi - ai) * k for ai, bi in zip(a, b)]

def keys(t, kf):
    """kf: [(t, value-list)] eased piecewise interpolation."""
    if t <= kf[0][0]: return list(kf[0][1])
    for (a, va), (b, vb) in zip(kf, kf[1:]):
        if a <= t <= b: return lerp(va, vb, ease((t - a) / (b - a)))
    return list(kf[-1][1])

def screen(o_or_pt):
    sc = bpy.context.scene; p = o_or_pt.matrix_world.translation if hasattr(o_or_pt, 'matrix_world') else Vector(o_or_pt)
    v = world_to_camera_view(sc, sc.camera, p); return [v.x, 1 - v.y, v.z]

def run(state, dur, outdir, f0=0, f1=None):
    os.makedirs(outdir, exist_ok=True)
    n = int(round(dur * FPS)); f1 = n if f1 is None else min(f1, n)
    sc = bpy.context.scene; meta = {}
    for f in range(f0, f1):
        t = f / FPS; info = state(t) or {}
        bpy.context.view_layer.update()
        meta[f] = {k: screen(v) for k, v in info.items()}
        p = f"{outdir}/{f:04d}.png"
        if os.path.exists(p):
            continue
        sc.render.filepath = p; t0 = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"frame {f}/{n} {time.time() - t0:.1f}s", flush=True)
    json.dump(meta, open(f"{outdir}/meta_{f0}_{f1}.json", "w"))

def boxtex_mat(name, png, size=1.0, rough=0.4):
    m = mat(name, (1, 1, 1), 0, rough)
    L = m.node_tree.links; b = m.node_tree.nodes['Principled BSDF']
    mp = obj_coords(m, (1 / size, 1 / size, 1 / size), (0.5, 0.5, 0.5))
    t = _n(m, 'ShaderNodeTexImage'); t.image = img(TEX + png); t.projection = 'BOX'; t.projection_blend = 0.05
    L.new(mp.outputs[0], t.inputs[0]); L.new(t.outputs[0], b.inputs['Base Color'])
    return m

def disc_mat(name, png, r, rough=0.3):
    m = mat(name, (1, 1, 1), 0, rough)
    L = m.node_tree.links; b = m.node_tree.nodes['Principled BSDF']
    mp = obj_coords(m, (1 / (2 * r), 1 / (2 * r), 1))
    t = _n(m, 'ShaderNodeTexImage'); t.image = img(TEX + png); t.extension = 'CLIP'
    L.new(mp.outputs[0], t.inputs[0]); L.new(t.outputs[0], b.inputs['Base Color'])
    return m

def mannequin(x, y, s=1.0, rotz=0.0):
    clay = bpy.data.materials.get("clay") or mat("clay", (0.85, 0.83, 0.8), 0, 0.55)
    bpy.ops.object.empty_add(location=(x, y, 0)); root = bpy.context.object
    def p(o):
        o.parent = root; o.location = Vector(o.location) - Vector((x, y, 0)); add(o, clay)
    for dx in (-1.25, 1.25): p(cyl(1.0, 9.0, 24, loc=(x + dx, y, 4.5), name="leg"))
    p(cyl(2.6, 7.2, 32, 0.9, loc=(x, y, 12.4), name="torso"))
    for dx in (-3.3, 3.3): p(cyl(0.75, 7.0, 16, loc=(x + dx, y, 11.8), name="arm"))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.65, location=(x, y, 17.6)); o = bpy.context.object; bpy.ops.object.shade_smooth(); p(o)
    root.scale = (s, s, s); root.rotation_euler = (0, 0, rotz)
    return root

def light_rig(spec):
    """spec: list of (name, offset, energy, size, color). Returns scaler(s, tgt)."""
    ls = [(area(off, e, sz, col, name=n), off, e, sz) for n, off, e, sz, col in spec]
    def scale(s, tgt=(0, 0, 0)):
        tgt = Vector(tgt)
        for l, off, e, sz in ls:
            l.location = tgt + Vector(off) * s; l.data.size = sz * s; l.data.energy = e * s * s; aim(l, tgt)
    return scale

STUDIO = [("key", (4, -5, 7), 900, 6, (1, 0.93, 0.85)), ("rim", (-5, 6, 4), 500, 4, (0.7, 0.8, 1.0)), ("fill", (-6, -6, 3), 150, 6, (1, 0.9, 0.8))]

def bricks(BL=1.64, BW=0.70, BH=0.112, nx=2, ny=5, nz=10, gap=0.02, rng=None, origin=(0, 0)):
    cp = []
    for k in range(nz):
        for i in range(nx):
            for j in range(ny):
                cp.append(((i - (nx - 1) / 2) * (BL + gap) + origin[0], (j - (ny - 1) / 2) * (BW + gap) + origin[1], BH / 2 + k * (BH + 0.004)))
    cp = np.array(cp); rot = np.zeros_like(cp)
    if rng is not None: rot[:, 2] = rng.normal(0, 0.012, len(cp))
    return cp, rot
