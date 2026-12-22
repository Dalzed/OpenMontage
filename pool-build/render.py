import sys,time,os; H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,H)
exec(open(H+'/scene.py',encoding='utf-8').read())
mode,res,spp,out=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),sys.argv[4]
if os.environ.get('TEX'):   # keep video memory low: big maps down to 2k, except the ground close to the lens
    for im in bpy.data.images:
        if im.is_float or im.size[0]<=int(os.environ['TEX']) or any(k in im.filepath for k in('brown_mud_dry','farm_soil','rough_concrete')): continue
        im.scale(int(os.environ['TEX']),max(1,im.size[1]*int(os.environ['TEX'])//im.size[0])); im.update(); print('scaled',im.name,im.size[:])
setup(res,spp); os.makedirs(out,exist_ok=True); sc.cycles.use_adaptive_sampling=False; sc.cycles.denoising_prefilter='FAST'
if os.environ.get('GPU'):
    p=bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type='OPTIX'; p.get_devices()
    for d in p.devices: d.use=d.type=='OPTIX'
    print('DEVICES',[(d.name,d.type) for d in p.devices if d.use],flush=True); sc.cycles.device='GPU'; sc.cycles.denoising_use_gpu=True; sc.cycles.denoising_prefilter='ACCURATE'
fs=[float(a) for a in sys.argv[5:]] if mode=='t' else [i/FPS for i in range(int(sys.argv[5]),int(sys.argv[6]),int(sys.argv[7]) if len(sys.argv)>7 else 1)]
for t in fs:
    f=os.path.abspath(f'{out}/{round(t*FPS):04d}.png')
    if os.path.exists(f): continue
    a=time.time(); frame(t) if 'frame' in globals() else update(t); sc.cycles.seed=round(t*FPS); sc.render.filepath=f+'.tmp.png'; bpy.ops.render.render(write_still=True); os.replace(f+'.tmp.png',f); print('OK',round(t,2),round(time.time()-a,1),flush=True)
