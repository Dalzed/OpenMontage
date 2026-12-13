import bpy, os
def load_ph(a, link_to=None):
    d0 = f"/tmp/z/ph/models/{a}"
    with bpy.data.libraries.load(f"{d0}/{a}.blend", link=False) as (s, d): d.objects = s.objects
    files = os.listdir(f"{d0}/textures")
    for im in bpy.data.images:
        stem = os.path.splitext(os.path.basename(im.filepath or im.name))[0]
        if not stem.startswith(a): continue
        stem = stem.replace("_2k", "")
        c = [f for f in files if f.startswith(stem + "_2k")]
        if c: im.filepath = f"{d0}/textures/{c[0]}"; im.reload()
    objs = [o for o in d.objects if o]
    if link_to is not None:
        for o in objs: link_to.objects.link(o)
    return objs
