import bpy,bmesh,math,os,glob,random
import numpy as np
from mathutils import Vector,Matrix
A='/tmp/pool/a'
def link(o,col=None): (col or bpy.context.scene.collection).objects.link(o); return o
# ---------- node helper
class NT:
    def __init__(s,name,world=False):
        s.m=(bpy.data.worlds if world else bpy.data.materials).new(name); s.m.use_nodes=True
        s.t=s.m.node_tree; s.t.nodes.clear()
    def n(s,ty,ins=None,**kw):
        x=s.t.nodes.new(ty)
        for k,v in kw.items(): setattr(x,k,v)
        for k,v in (ins or {}).items():
            sk=x.inputs[k]
            s.set(sk,v)
        return x
    def set(s,sk,v):
        if isinstance(v,bpy.types.NodeSocket): s.t.links.new(v,sk)
        elif isinstance(v,bpy.types.Node): s.t.links.new([o for o in v.outputs if o.enabled][0],sk)
        else: sk.default_value=v
    def math(s,op,a,b=0,c=0,clamp=False):
        x=s.t.nodes.new('ShaderNodeMath'); x.operation=op; x.use_clamp=clamp
        for i,v in enumerate((a,b,c)):
            if i<len(x.inputs): s.set(x.inputs[i],v)
        return x.outputs[0]
    def ss(s,v,a,b,lo=0.,hi=1.):
        x=s.t.nodes.new('ShaderNodeMapRange'); x.interpolation_type='SMOOTHSTEP'
        for i,q in enumerate((v,a,b,lo,hi)): s.set(x.inputs[i],q)
        return x.outputs[0]
    def mix(s,f,a,b,mode='MIX'):
        x=s.t.nodes.new('ShaderNodeMix'); x.data_type='RGBA'; x.blend_type=mode
        s.set(x.inputs[0],f); s.set(x.inputs[6],a); s.set(x.inputs[7],b); return x.outputs[2]
    def noise(s,vec,scale,detail=3,rough=.5,w=None):
        x=s.t.nodes.new('ShaderNodeTexNoise')
        if w is not None: x.noise_dimensions='4D'; s.set(x.inputs['W'],w)
        s.set(x.inputs['Vector'],vec); x.inputs['Scale'].default_value=scale; x.inputs['Detail'].default_value=detail; x.inputs['Roughness'].default_value=rough
        return x.outputs[0]
    def value(s,name,v=0.):
        x=s.t.nodes.new('ShaderNodeValue'); x.name=name; x.outputs[0].default_value=v; return x.outputs[0]
    def img(s,path,vec,scale,noncolor=False,box=True):
        x=s.t.nodes.new('ShaderNodeTexImage'); x.image=bpy.data.images.load(path,check_existing=True)
        if noncolor: x.image.colorspace_settings.name='Non-Color'
        if box: x.projection='BOX'; x.projection_blend=.25
        mp=s.t.nodes.new('ShaderNodeVectorMath'); mp.operation='SCALE'; s.set(mp.inputs[0],vec); mp.inputs['Scale'].default_value=scale
        s.t.links.new(mp.outputs[0],x.inputs[0]); return x.outputs[0]
    def pos(s): return s.n('ShaderNodeNewGeometry').outputs['Position']
    def attr(s,name): 
        x=s.n('ShaderNodeAttribute'); x.attribute_name=name; return x
    def sep(s,v): 
        x=s.n('ShaderNodeSeparateXYZ',{0:v}); return x.outputs
    def out(s,sh): 
        o=s.n('ShaderNodeOutputMaterial'); s.set(o.inputs[0],sh); return s.m
    def bsdf(s,**k):
        x=s.t.nodes.new('ShaderNodeBsdfPrincipled')
        for a,v in k.items(): s.set(x.inputs[a.replace('_',' ')],v)
        return x
    def bump(s,h,strength,dist): return s.n('ShaderNodeBump',{'Height':h,'Strength':strength,'Distance':dist}).outputs[0]
def T(n,k): return f'{A}/tex/{n}_{k}.jpg'
def pbr(name,tex,m_per_tile,coord='uvw',tint=(1,1,1,1),bump=.6,dist=.01,rough=1.,var=.25,sat=1.,val=1.,spec=.4,dirt=0):
    s=NT(name); v=s.attr('uvw').outputs['Vector'] if coord=='uvw' else s.pos()
    c=s.img(T(tex,'diff'),v,1/m_per_tile)
    hs=s.n('ShaderNodeHueSaturation',{'Color':c,'Saturation':sat,'Value':val}).outputs[0]
    c=s.mix(1.,hs,tint,'MULTIPLY')
    if var and coord=='uvw':
        r=s.attr('rnd').outputs['Fac']; k=s.ss(r,0,1,1-var,1+var*.4)
        x=s.n('ShaderNodeVectorMath',operation='SCALE'); s.set(x.inputs[0],c); s.set(x.inputs['Scale'],k); c=x.outputs[0]
    if dirt:
        d=s.noise(s.pos(),1.3,5,.65); c=s.mix(s.ss(d,.45,.8,0,dirt),c,(.12,.09,.06,1))
    ro=s.math('MULTIPLY',s.img(T(tex,'rough'),v,1/m_per_tile,True),rough,clamp=True)
    h=s.img(T(tex,'disp'),v,1/m_per_tile,True)
    b=s.bsdf(Base_Color=c,Roughness=ro,Normal=s.bump(h,bump,dist)); b.inputs['Specular IOR Level'].default_value=spec
    return s.out(b)
def plain(name,col,rough=.5,metal=0.,bump=0,coat=0,emis=None,es=0.):
    s=NT(name); b=s.bsdf(Base_Color=(*col,1),Roughness=rough,Metallic=metal); b.inputs['Coat Weight'].default_value=coat
    if bump: s.set(b.inputs['Normal'],s.bump(s.noise(s.pos(),60,4),bump,.004))
    if emis: b.inputs['Emission Color'].default_value=(*emis,1); s.set(b.inputs['Emission Strength'],s.value('E',es))
    return s.out(b)
# ---------- geometry
_bm=bmesh.new(); bmesh.ops.create_cube(_bm,size=2); bmesh.ops.bevel(_bm,geom=_bm.edges[:],offset=.3,segments=1,affect='EDGES'); _bm.verts.ensure_lookup_table()
BV=np.array([v.co[:] for v in _bm.verts]); BF=[[v.index for v in f.verts] for f in _bm.faces]; BFULL=np.abs(BV)>.99; BS=np.sign(BV)
def box(c,d,bev=.01,rz=0,R=None):
    h=np.array(d)/2; b=min(bev,h.min()*.9); v=BS*np.where(BFULL,h,h-b); loc=v.copy()
    if rz: ca,sa=math.cos(rz),math.sin(rz); v=v@np.array([[ca,sa,0],[-sa,ca,0],[0,0,1]])
    if R is not None: v=v@np.array(R).T
    return v+np.array(c),BF,loc
def cyl(a,b,r,n=8,r2=None):
    a,b=np.array(a,float),np.array(b,float); d=b-a; L=np.linalg.norm(d); d/=L; u=np.cross(d,[0,0,1] if abs(d[2])<.9 else [1,0,0]); u/=np.linalg.norm(u); w=np.cross(d,u)
    an=np.arange(n)*2*math.pi/n; ring=np.outer(np.cos(an),u)+np.outer(np.sin(an),w); r2=r if r2 is None else r2
    v=np.vstack([a+ring*r,b+ring*r2]); f=[[i,(i+1)%n,n+(i+1)%n,n+i] for i in range(n)]+[list(range(n))[::-1],list(range(n,2*n))]
    return v,f,v-a
def prism(poly,w,axis='y'):  # poly in (x,z), extruded along y
    p=np.array(poly,float); n=len(p); v=np.vstack([np.c_[p[:,0],np.full(n,-w/2),p[:,1]],np.c_[p[:,0],np.full(n,w/2),p[:,1]]])
    f=[[i,(i+1)%n,n+(i+1)%n,n+i] for i in range(n)]+[list(range(n))[::-1],list(range(n,2*n))]; return v,f,v
rs=np.random.RandomState(4)
def ease(p): p=np.clip(p,0,1); return p*p*(3-2*p)
class Staged:
    """many pieces in one mesh, each with its own arrival time"""
    def __init__(s,name,mat): s.name,s.mat=name,mat; s.V=[];s.F=[];s.U=[];s.R=[];s.C=[];s.T=[];s.D=[];s.H=[];s.n=0;s.last=None
    def add(s,piece,t0=-9,dur=.3,drop=0.,center=None,uv=True,rnd=None):
        v,f,l=piece; k=len(v); s.V.append(v); s.F+= [[i+s.n for i in q] for q in f]; s.n+=k
        s.U.append(l+(rs.rand(3)*20 if uv else 0)); s.R.append(np.full(k,rs.rand() if rnd is None else rnd))
        c=np.array(center if center is not None else v.mean(0)); s.C.append(np.tile(c,(k,1))); s.T.append(np.full(k,t0)); s.D.append(np.full(k,dur)); s.H.append(np.full(k,drop)); return s
    def build(s,smooth=False):
        me=bpy.data.meshes.new(s.name); s.V=np.vstack(s.V); me.from_pydata(s.V.tolist(),[],s.F); 
        a=me.attributes.new('uvw','FLOAT_VECTOR','POINT'); a.data.foreach_set('vector',np.vstack(s.U).astype('f').ravel())
        a=me.attributes.new('rnd','FLOAT','POINT'); a.data.foreach_set('value',np.concatenate(s.R).astype('f'))
        s.C=np.vstack(s.C); s.T=np.concatenate(s.T); s.D=np.concatenate(s.D); s.H=np.concatenate(s.H)
        me.materials.append(s.mat)
        if smooth: me.shade_smooth()
        s.o=link(bpy.data.objects.new(s.name,me)); s.F=None; return s
    def update(s,t):
        p=np.clip((t-s.T)/s.D,0,1); key=(p.sum(),)
        if key==s.last: return
        s.last=key; s.o.hide_render=bool(p.max()<=0)
        e=ease(p); grow=s.H<0
        sc=np.where(p<=0,0,np.where(grow,e,1.)); co=s.C+(s.V-s.C)*sc[:,None]; co[:,2]+=np.where(grow,0,s.H*(1-e)**1.0)*(p>0); co[p<=0]=s.C[p<=0]
        s.o.data.vertices.foreach_set('co',co.astype('f').ravel()); s.o.data.update()
def mesh(name,v,f,mat,smooth=False,uvw=None):
    me=bpy.data.meshes.new(name); me.from_pydata([list(map(float,x)) for x in v],[],f); me.materials.append(mat)
    if smooth: me.shade_smooth()
    a=me.attributes.new('uvw','FLOAT_VECTOR','POINT'); a.data.foreach_set('vector',np.array(v if uvw is None else uvw,'f').ravel())
    return link(bpy.data.objects.new(name,me))
def grid(x0,x1,y0,y1,st):
    X=np.linspace(x0,x1,int(round((x1-x0)/st))+1); Y=np.linspace(y0,y1,int(round((y1-y0)/st))+1); nx=len(X)
    G=np.stack(np.meshgrid(X,Y),-1).reshape(-1,2); i=np.arange((len(Y)-1)*nx).reshape(-1,nx)[:,:-1].ravel()
    return G,np.stack([i,i+1,i+nx+1,i+nx],1)
def fastmesh(name,v,q,mat,smooth=True):
    me=bpy.data.meshes.new(name); me.vertices.add(len(v)); me.vertices.foreach_set('co',np.asarray(v,'f').ravel())
    me.loops.add(q.size); me.loops.foreach_set('vertex_index',q.astype('i').ravel()); me.polygons.add(len(q)); me.polygons.foreach_set('loop_start',np.arange(0,q.size,4,dtype='i'))
    me.update(); me.validate(); me.materials.append(mat)
    if smooth: me.shade_smooth()
    return link(bpy.data.objects.new(name,me))
# ---------- poly haven
_c={}
def ph(asset,want):
    if (asset,want) in _c: return _c[asset,want]
    with bpy.data.libraries.load(f'{A}/{asset}/{asset}.blend') as (s,d): d.objects=[want]
    o=d.objects[0]
    for i in bpy.data.images:
        if i.source=='FILE' and not i.get('ok'):
            b=os.path.basename(i.filepath.replace('\\','/')); h=glob.glob(f'{A}/{asset}/**/{b}',recursive=True)
            if h: i.filepath=h[0]; i['ok']=1
    o.modifiers.clear() if False else None
    _c[asset,want]=o; return o
def put(asset,want,loc,s=1,rz=0,parts=None):
    r=[]
    for w in ([want] if isinstance(want,str) else want):
        src=ph(asset,w); o=bpy.data.objects.new(w,src.data); o.location=loc; o.scale=(s,)*3; o.rotation_euler=(0,0,rz); link(o); r.append(o)
    return r
