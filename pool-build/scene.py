from lib import *
import sys
from scipy.interpolate import PchipInterpolator, CubicSpline
sc=bpy.context.scene
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
FPS=24; DUR=15.0
PX,PY0,PY1=2.4,-5.0,4.2      # pool half width, near end, far end
WATER=-.11
random.seed(3)
D={}
def drv(nt,key,v=0.): D.setdefault(key,[]).append(nt.value(key+str(len(D.get(key,[]))),v)); return D[key][-1]
def setv(key,v):
    for s in D.get(key,[]): s.default_value=v
def lerp(a,b,p): return a+(b-a)*p
def S(t,a,b): return float(ease((t-a)/(b-a)))
def floorz(y): return np.interp(y,[PY0,-1.5,1.5,PY1],[-1.95,-1.8,-1.25,-1.2])
# ================= MATERIALS
def m_soil():
    s=NT('soil'); p=s.pos(); z=s.sep(p)[2]
    a=s.img(T('brown_mud_dry','diff'),p,1/2.2); b=s.img(T('farm_soil','diff'),p,1/1.7)
    n=s.noise(p,.9,5,.6); c=s.mix(s.ss(n,.35,.65),a,b)
    c=s.mix(1.,c,(.80,.66,.52,1),'MULTIPLY')
    zz=s.math('ADD',z,s.math('MULTIPLY',s.math('SUBTRACT',n,.5),.35))
    c=s.mix(s.ss(zz,-.55,-.15),s.mix(1.,c,(1.25,.98,.74,1),'MULTIPLY'),c)       # clay below topsoil
    g=s.img(T('leafy_grass','diff'),p,1/1.6); g=s.mix(1.,g,(.20,.33,.10,1),'MULTIPLY')
    c=s.mix(s.attr('soil').outputs['Fac'],g,c)
    h=s.math('ADD',s.img(T('brown_mud_dry','disp'),p,1/2.2,True),s.math('MULTIPLY',s.noise(p,9,6,.65),.8))
    return s.out(s.bsdf(Base_Color=c,Roughness=.95,Normal=s.bump(h,.9,.05)))
def m_grass():
    s=NT('grass'); p=s.pos(); x,y,z=[q for q in s.sep(p)][:3]
    r=s.n('ShaderNodeObjectInfo').outputs['Random']; big=s.noise(p,.35,3); fine=s.attr('rnd').outputs['Fac']
    c=s.mix(big,(.070,.140,.022,1),(.145,.215,.042,1)); c=s.mix(s.ss(fine,.0,1.,0,.55),c,(.21,.28,.07,1))
    c=s.mix(s.ss(fine,.93,.96,0,.8),c,(.30,.26,.11,1))
    st=s.math('SINE',s.math('MULTIPLY',x,5.2)); c=s.mix(s.ss(st,-.25,.25,0,.20),c,(.17,.25,.07,1))   # mower stripes
    root=s.ss(z,0,.045,.35,1.); v=s.n('ShaderNodeVectorMath',operation='SCALE'); s.set(v.inputs[0],c); s.set(v.inputs['Scale'],root); c=v.outputs[0]
    # sprayed layout line around the pool footprint
    def outline(hx,y0,y1):
        cy=(y0+y1)/2; hy=(y1-y0)/2
        dx=s.math('SUBTRACT',s.math('ABSOLUTE',x),hx); dy=s.math('SUBTRACT',s.math('ABSOLUTE',s.math('SUBTRACT',y,cy)),hy)
        return s.math('ABSOLUTE',s.math('MAXIMUM',dx,dy))
    d=s.math('ADD',outline(2.75,PY0-.35,PY1+.35),s.math('MULTIPLY',s.math('SUBTRACT',s.noise(p,14,3),.5),.05))
    ang=s.math('ADD',s.math('DIVIDE',s.math('ARCTAN2',x,s.math('ADD',y,.4)),2*math.pi),.5)
    on=s.math('LESS_THAN',ang,drv(s,'line')); m=s.math('MULTIPLY',s.ss(d,.05,.085,1.,0.),on)
    c=s.mix(s.math('MULTIPLY',m,.93),c,(.86,.86,.84,1))
    b=s.bsdf(Base_Color=c,Roughness=.5); b.inputs['Specular IOR Level'].default_value=.3
    tr=s.n('ShaderNodeBsdfTranslucent',{0:c}); return s.out(s.n('ShaderNodeMixShader',{0:.32,1:b,2:tr}))
def m_shell():
    s=NT('shell'); p=s.pos(); x,y,z=[q for q in s.sep(p)][:3]
    n=s.noise(p,2.2,5,.6); f=s.math('ADD',y,s.math('MULTIPLY',s.math('SUBTRACT',n,.5),1.6))
    conc=s.img(T('concrete_floor_02','diff'),p,1/2.5); conc=s.mix(.55,conc,(.33,.325,.31,1))
    wet=s.ss(f,drv(s,'conc'),s.math('ADD',D['conc'][-1],3.2)); conc=s.mix(wet,s.mix(1.,conc,(.50,.49,.47,1),'MULTIPLY'),conc)
    # pebble plaster, tinted by the water above it
    pl=s.mix(s.noise(p,160,2,.7),(.42,.55,.58,1),(.60,.72,.73,1)); pl=s.mix(s.ss(n,.3,.7,0,.18),pl,(.45,.58,.62,1))
    w=drv(s,'water',-3.); d=s.math('MAXIMUM',s.math('SUBTRACT',w,z),0)
    def ab(k): return s.math('EXPONENT',s.math('MULTIPLY',d,-k))
    att=s.n('ShaderNodeCombineColor',{0:ab(1.05),1:ab(.20),2:ab(.09)}).outputs[0]
    ti=drv(s,'time')
    wv=s.n('ShaderNodeVectorMath',operation='ADD'); s.set(wv.inputs[0],p)
    nn=s.n('ShaderNodeTexNoise',{'Vector':p,'Scale':1.6,'Detail':2.,'W':ti},noise_dimensions='4D'); sv=s.n('ShaderNodeVectorMath',operation='SCALE'); s.set(sv.inputs[0],nn.outputs[1]); sv.inputs['Scale'].default_value=.55; s.set(wv.inputs[1],sv.outputs[0])
    def ca(sca,wo):
        q=s.sep(wv.outputs[0]); vv=s.n('ShaderNodeCombineXYZ',{0:q[0],1:s.math('ADD',q[1],s.math('MULTIPLY',q[2],.6)),2:s.math('ADD',s.math('MULTIPLY',ti,.5),wo)}).outputs[0]
        v=s.n('ShaderNodeTexVoronoi',{'Vector':vv,'Scale':sca},voronoi_dimensions='3D',feature='DISTANCE_TO_EDGE')
        return s.math('EXPONENT',s.math('MULTIPLY',v.outputs['Distance'],-13.))
    cs=s.math('MULTIPLY',s.math('ADD',ca(1.5,0),s.math('MULTIPLY',ca(2.7,5),.7)),1.0)
    k=s.math('ADD',1.,s.math('MULTIPLY',s.math('SUBTRACT',cs,.30),s.math('MULTIPLY',s.ss(d,.0,.4),drv(s,'caust',.6))))
    pw=s.mix(1.,pl,att,'MULTIPLY'); v=s.n('ShaderNodeVectorMath',operation='SCALE'); s.set(v.inputs[0],pw); s.set(v.inputs['Scale'],s.math('MINIMUM',s.math('MAXIMUM',k,.80),1.9)); pw=v.outputs[0]
    pf=s.ss(f,s.math('SUBTRACT',drv(s,'plast',99.),.25),D['plast'][-1]); c=s.mix(pf,conc,pw)
    h=s.math('ADD',s.noise(p,30,5,.7),s.math('MULTIPLY',s.noise(p,5,3),1.4)); bs=s.math('SUBTRACT',.75,s.math('MULTIPLY',pf,.65))
    b=s.bsdf(Base_Color=c,Roughness=s.mix(s.math('MULTIPLY',wet,s.math('SUBTRACT',1,pf)),(.42,)*3+(1,),(.85,)*3+(1,)),Normal=s.bump(h,bs,.03))
    vis=s.math('GREATER_THAN',f,s.math('ADD',D['conc'][-1],0.)); return s.out(s.n('ShaderNodeMixShader',{0:vis,1:s.n('ShaderNodeBsdfTransparent'),2:b}))
def m_water(name='water',tint=(.93,.985,1,1),sc_=1.,foam=False):
    s=NT(name); p=s.pos(); ti=drv(s,'time'); w=s.math('MULTIPLY',ti,.55)
    h=s.math('ADD',s.noise(p,1.5*sc_,3,.5,w),s.math('MULTIPLY',s.noise(p,6.5*sc_,3,.55,s.math('MULTIPLY',ti,1.1)),.42))
    dist=drv(s,'wdist',.05); nb=s.n('ShaderNodeBump',{'Height':h,'Strength':1.,'Distance':dist}).outputs[0]
    fr=s.n('ShaderNodeFresnel',{'IOR':1.33,'Normal':nb}); rf=s.n('ShaderNodeBsdfRefraction',{'Color':tint,'Roughness':0.,'IOR':1.33,'Normal':nb}); gl=s.n('ShaderNodeBsdfAnisotropic',{'Color':(1,1,1,1),'Roughness':.015,'Normal':nb})
    m=s.n('ShaderNodeMixShader',{0:fr,1:rf,2:gl}); lp=s.n('ShaderNodeLightPath'); k=s.math('MAXIMUM',lp.outputs['Is Shadow Ray'],lp.outputs['Is Diffuse Ray'])
    return s.out(s.n('ShaderNodeMixShader',{0:k,1:m.outputs[0],2:s.n('ShaderNodeBsdfTransparent',{0:(.95,.98,1,1)})}))
def m_fall():
    s=NT('fall'); p=s.pos(); x,y,z=[q for q in s.sep(p)][:3]; ti=drv(s,'time')
    v=s.n('ShaderNodeCombineXYZ',{0:s.math('MULTIPLY',x,14.),1:s.math('MULTIPLY',y,14.),2:s.math('ADD',s.math('MULTIPLY',z,1.4),s.math('MULTIPLY',ti,5.))}).outputs[0]
    n=s.noise(v,1.6,4,.6); on=drv(s,'fall'); low=s.ss(z,-.1,.6,.34,.06)
    a=s.math('MULTIPLY',s.math('ADD',s.math('MULTIPLY',s.ss(n,.46,.70),.62),low),on,clamp=True)
    wh=s.mix(.5,(.9,.95,1,1),(.8,.9,.97,1)); d=s.n('ShaderNodeAddShader',{0:s.n('ShaderNodeBsdfDiffuse',{0:(.42,.46,.48,1)}),1:s.n('ShaderNodeBsdfTranslucent',{0:(.42,.46,.48,1)})})
    g=s.n('ShaderNodeBsdfAnisotropic',{'Roughness':.08,'Normal':s.bump(n,.7,.03)}); body=s.n('ShaderNodeMixShader',{0:.35,1:d.outputs[0],2:g})
    return s.out(s.n('ShaderNodeMixShader',{0:a,1:s.n('ShaderNodeBsdfTransparent'),2:body.outputs[0]}))
def m_foam():
    s=NT('foam'); u=s.attr('uvw').outputs['Vector']; r=s.sep(u)[0]; ti=drv(s,'time'); n=s.noise(s.pos(),22,5,.7,s.math('MULTIPLY',ti,4))
    a=s.math('MULTIPLY',s.math('MULTIPLY',s.ss(n,.42,.62),s.ss(r,.25,1.,1.,0.)),s.math('MULTIPLY',drv(s,'fall'),.8))
    return s.out(s.n('ShaderNodeMixShader',{0:a,1:s.n('ShaderNodeBsdfTransparent'),2:s.n('ShaderNodeBsdfDiffuse',{0:(.85,.9,.92,1)})}))
def m_mosaic():
    s=NT('mosaic'); p=s.pos(); x,y,z=[q for q in s.sep(p)][:3]
    u=s.n('ShaderNodeCombineXYZ',{0:s.math('ADD',x,y),1:z}).outputs[0]
    b=s.n('ShaderNodeTexBrick',{'Vector':u,'Color1':(.03,.12,.19,1),'Color2':(.10,.27,.34,1),'Mortar':(.45,.47,.46,1),'Scale':1.,'Mortar Size':.0022,'Brick Width':.048,'Row Height':.048,'Bias':-.1}); b.offset=0
    return s.out(s.bsdf(Base_Color=b.outputs[0],Roughness=.12,Normal=s.bump(b.outputs[1],-.4,.003)))
def m_glass():
    s=NT('pane'); f=s.n('ShaderNodeFresnel',{'IOR':1.5}); return s.out(s.n('ShaderNodeMixShader',{0:s.math('ADD',f,.03),1:s.n('ShaderNodeBsdfTransparent',{0:(.86,.9,.9,1)}),2:s.n('ShaderNodeBsdfAnisotropic',{'Roughness':0.})}))
M=dict(soil=m_soil(),grass=m_grass(),shell=m_shell(),water=m_water(),fall=m_fall(),foam=m_foam(),mosaic=m_mosaic(),glass=m_glass(),
 paver=pbr('paver','rough_concrete',2.4,tint=(1,.93,.83,1),bump=.35,dist=.006,var=.16,sat=.7,val=.86,rough=.85),
 coping=pbr('coping','rough_concrete',1.6,tint=(1,.97,.92,1),bump=.3,dist=.004,var=.08,sat=.5,val=1.02,rough=.8),
 ledger=pbr('ledger','stone_tiles_02',1.3,tint=(1.0,.93,.84,1),bump=.8,dist=.02,var=.5,sat=.9,val=1.15),
 cap=pbr('cap','concrete_floor_02',2.,tint=(.8,.8,.8,1),bump=.3,var=.1,val=.8),
 stucco=pbr('stucco','white_stucco',2.,coord='pos',bump=.5,dist=.006,val=.96),
 fence=pbr('fence','weathered_brown_planks',2.2,tint=(1,.86,.74,1),bump=.6,var=.35,val=1.0),
 clad=pbr('clad','raw_wooden_floor_01',2.6,tint=(.62,.47,.35,1),bump=.3,var=.3,sat=.55,val=.8),
 teak=pbr('teak','raw_wooden_floor_01',1.6,tint=(.72,.48,.31,1),bump=.25,var=.2,val=.85),
 mulch=pbr('mulch','brown_mud_dry',.9,coord='pos',tint=(.42,.30,.24,1),bump=1.,dist=.05),
 frame=plain('frame',(.018,.018,.02),.35,.6),roof=plain('roof',(.05,.05,.052),.7),rebar=plain('rebar',(.20,.085,.04),.75,.5,.6),
 pvc=plain('pvc',(.78,.78,.76),.35),fabric=pbr('fabric','fabric_pattern_05',.35,tint=(1.,.99,.96,1),bump=.25,dist=.002,sat=0,val=1.05,var=.05),
 yellow=None,rubber=plain('rubber',(.022,.021,.02),.8,0,.8),steel=plain('steel',(.42,.41,.40),.35,.9,.3),chrome=plain('chrome',(.8,.8,.8),.12,1.),
 lamp=plain('lamp',(1,1,1),.4,emis=(1,.72,.42)),plight=plain('plight',(.9,.95,1),.3,emis=(.75,.93,1)),inwall=plain('inwall',(.62,.55,.47),.8),infloor=plain('infloor',(.30,.19,.11),.35),sofa=plain('sofa',(.35,.34,.33),.9),art=plain('art',(.12,.20,.24),.6),
 curtain=plain('curtain',(.75,.72,.67),.9))
s=NT('yellow'); d=s.noise(s.pos(),3,6,.7); z=s.sep(s.pos())[2]; dd=s.math('MULTIPLY',s.ss(d,.42,.7),s.ss(z,.3,2.2,.85,.25)); b=s.bsdf(Base_Color=s.mix(dd,(.80,.36,.018,1),(.20,.13,.07,1)),Roughness=s.mix(dd,(.32,)*3+(1,),(.9,)*3+(1,))); b.inputs['Coat Weight'].default_value=.3; M['yellow']=s.out(b)
D['lamp']=[M['lamp'].node_tree.nodes['E'].outputs[0]]; D['plight']=[M['plight'].node_tree.nodes['E'].outputs[0]]
st=[]
def staged(n,m): x=Staged(n,M[m]); st.append(x); return x
# ================= GROUND + EXCAVATION
G,Q=grid(-7.6,7.6,-9,12.7,.065)
gx,gy=G[:,0],G[:,1]
def vnoise(x,y,f,seed):
    r=np.random.RandomState(seed); o=0;a=1
    for k in range(4):
        for j in range(3):
            th=r.rand()*6.28; o=o+a*np.sin((x*np.cos(th)+y*np.sin(th))*f*(1+.35*r.rand())+r.rand()*6.28+1.3*np.sin((x*np.sin(th)-y*np.cos(th))*f*.7+r.rand()*6))
        f*=2.1;a*=.5
    return o/4.5
N1=vnoise(gx,gy,1.3,1);N2=vnoise(gx,gy,4.5,2);N3=vnoise(gx,gy,1.0,3)
gnd=fastmesh('ground',np.c_[G,np.zeros(len(G))],Q,M['soil']); so=gnd.data.attributes.new('soil','FLOAT','POINT')
deck=(gx>-5.45)&(gx<2.9)&(gy>-6.85)&(gy<10.0); bed=(gx>=2.9)&(gx<5.0)&(gy>-6.85)&(gy<10.0); site=deck|bed
hole=(np.abs(gx)<PX+.26)&(gy>PY0-.26)&(gy<PY1+.26)
hx=np.clip((PX+.26-np.abs(gx))/.10,0,1)*np.clip((gy-PY0+.26)/.10,0,1)*np.clip((PY1+.26-gy)/.10,0,1)
target=(floorz(gy)-.24)
T_STRIP=lambda y: 2.05+(9-y)/16*.75
def ground(t):
    s=ease((t-T_STRIP(gy)-N3*.12)/.18)*site
    z=-.075*s+ s*(.022*N2+.03*N1)
    p=np.clip((t-2.95-(PY1-gy)/9.7*1.35-N1*.10)/.75,0,1); p=np.floor(p*4+N2*.35)/4*.45+p*.55; p=np.clip(p,0,1)
    rough=(1-np.clip((t-4.6)/.5,0,1))*.75+.25
    z=z+hx*p*(target)+hole*(p>0)*N2*.11*rough
    # crumbled rim
    rim=np.exp(-((np.maximum(np.abs(gx)-PX-.3,np.maximum(PY0-.3-gy,gy-PY1-.3)))/.16)**2)*(~hole)
    z=z+rim*np.clip(p*3,0,1)*(.05+.05*N2)*(1-S(t,7.2,7.9))
    # spoil berm along the left fence
    v=S(t,3.0,4.9)*(1-S(t,5.1,6.2)); front=lerp(5.5,-3.8,float(np.clip((t-3.0)/1.9,0,1)))
    b=np.exp(-((gx+6.45)/.62)**2)*ease((gy-front)/1.6)*ease((7.2-gy)/1.4)*1.35*(1+.22*N1+.12*N2)*v
    z=np.where(b>.03,np.maximum(z,b),z)
    soil=np.clip(s+(b>.03),0,1)
    # finished: backfill under paving, planting bed raised with mulch
    f=S(t,7.8,8.5); z=np.where(deck&~hole,z*(1-f)-.115*f,z); z=np.where(bed,z+.05*S(t,9.6,10.2),z)
    gnd.data.vertices.foreach_set('co',np.c_[G,z].astype('f').ravel()); so.data.foreach_set('value',soil.astype('f')); gnd.data.update()
    return z
bx=mesh('outer',[(-60,-60,-.0008),(60,-60,-.0008),(60,-9,-.0008),(-60,-9,-.0008),(-60,12.7,-.0008),(60,12.7,-.0008),(60,90,-.0008),(-60,90,-.0008),(-7.6,-9,-.0008),(-7.6,12.7,-.0008),(7.6,-9,-.0008),(7.6,12.7,-.0008)],[(0,1,2,10,8,3),(4,9,11,5,6,7),(3,8,9,4),(10,2,5,11)],M['soil'])
# mulch sheet
mulch=fastmesh('mulch',*(lambda g:(np.c_[g[0],.02+.02*vnoise(g[0][:,0],g[0][:,1],7,5)],g[1]))(grid(3.0,5.15,-6.8,9.9,.08)),M['mulch'])
# ================= LAWN
gcol=bpy.data.collections.new('gt')
for k in range(8):
    r=np.random.RandomState(50+k); n=950; bxy=r.rand(n,2)*.30-.15; V=[];F=[];Rr=[]
    for i in range(n):
        h=r.uniform(.028,.058); a=r.rand()*6.28; ln=r.uniform(.004,.034); w=r.uniform(.0016,.0028); d=np.array([math.cos(a),math.sin(a)]); q=np.array([-d[1],d[0]])*w
        b0=bxy[i]; m_=b0+d*ln*.35; e_=b0+d*ln; j=len(V)
        V+=[(*(b0-q),0),(*(b0+q),0),(*(m_-q*.8),h*.6),(*(m_+q*.8),h*.6),(*e_,h)]; F+=[(j,j+1,j+3,j+2),(j+2,j+3,j+4)]; Rr+=[r.rand()]*5
    me=bpy.data.meshes.new(f'g{k}'); me.from_pydata(V,[],F); me.materials.append(M['grass']); a=me.attributes.new('rnd','FLOAT','POINT'); a.data.foreach_set('value',np.array(Rr,'f')); gcol.objects.link(bpy.data.objects.new(f'g{k}',me))
def lawn_obj(name,P):
    me=bpy.data.meshes.new(name); me.from_pydata(P.tolist(),[],[]); n=len(P)
    r=np.random.RandomState(7); a=me.attributes.new('rz','FLOAT_VECTOR','POINT'); a.data.foreach_set('vector',np.c_[np.zeros((n,2)),r.randint(0,4,n)*math.pi/2].astype('f').ravel())
    a=me.attributes.new('sz','FLOAT','POINT'); a.data.foreach_set('value',np.ones(n,'f'))
    ng=bpy.data.node_groups.new(name,'GeometryNodeTree'); ng.interface.new_socket('Geometry',in_out='INPUT',socket_type='NodeSocketGeometry'); ng.interface.new_socket('Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    N=ng.nodes; L=ng.links; i=N.new('NodeGroupInput');o=N.new('NodeGroupOutput'); ip=N.new('GeometryNodeInstanceOnPoints'); ci=N.new('GeometryNodeCollectionInfo'); ci.inputs[0].default_value=gcol; ci.inputs[1].default_value=True; ip.inputs['Pick Instance'].default_value=True
    def na(k,ty): q=N.new('GeometryNodeInputNamedAttribute'); q.data_type=ty; q.inputs[0].default_value=k; return next(x for x in q.outputs if x.enabled and x.name=='Attribute')
    ex=N.new('FunctionNodeEulerToRotation'); L.new(na('rz','FLOAT_VECTOR'),ex.inputs[0]); L.new(ex.outputs[0],ip.inputs['Rotation'])
    L.new(na('sz','FLOAT'),ip.inputs['Scale']); L.new(i.outputs[0],ip.inputs['Points']); L.new(ci.outputs[0],ip.inputs['Instance']); L.new(ip.outputs[0],o.inputs[0])
    ob=link(bpy.data.objects.new(name,me)); ob.modifiers.new('g','NODES').node_group=ng; return ob
st_=.30; X,Y=np.meshgrid(np.arange(-7.45,7.46,st_),np.arange(-17.5,12.51,st_)); LP=np.c_[X.ravel(),Y.ravel()]; LP=LP[~((LP[:,1]>9.9)&(LP[:,0]>-5.4)&(LP[:,0]<3.5))]
lx,ly=LP[:,0],LP[:,1]; dyn=(ly>-6.85)&(lx<5.3)&(ly<9.95); keep=~((lx>-5.4)&(lx<5.0))   # keep = lawn that comes back as sod
lawnS=lawn_obj('lawnS',np.c_[LP[~dyn],np.zeros((~dyn).sum())]); LD=LP[dyn]; lawnD=lawn_obj('lawnD',np.c_[LD,np.zeros(len(LD))]); kd=keep[dyn]
from scipy.spatial import cKDTree
gi=cKDTree(G).query(LD)[1]; ln3=N3[gi]
def lawn(t,gz):
    ts=T_STRIP(LD[:,1])+ln3*.12; s=np.where(kd,1.,(t<ts)*1.); s=np.where(kd&(gz[gi]>.05),0,s)
    lost=kd&(LD[:,0]<-5.3)&(t>3.3)&(LD[:,1]>-4.2)&(LD[:,1]<7.4); back=t-(10.5+(7.4-LD[:,1])/11.6*1.0); s=np.where(lost,np.where(back>0,ease(back/.12),0),s)
    lawnD.data.attributes['sz'].data.foreach_set('value',s.astype('f')); lawnD.data.update()
# ================= REBAR / PLUMBING
rb=staged('rebar','rebar'); W=PX+.12
def tb(y): return 5.05+(PY1-y)/9.4*.95
for y in np.arange(PY0-.1,PY1+.12,.27):
    z=floorz(y)-.10; a=tb(y)+rs.rand()*.08
    rb.add(cyl((-W,y,z),(W,y,z),.013,5),a,.25,-1,(-W,y,z)); 
    for sx in(-1,1): rb.add(cyl((sx*W,y,z),(sx*W,y,-.02),.013,5),a+.25,.22,-1,(sx*W,y,z))
for x in np.arange(-W,W+.01,.27):
    ys=[PY0-.1,-1.5,1.5,PY1+.1]
    for a,b in zip(ys[::-1][:-1],ys[::-1][1:]): rb.add(cyl((x,a,floorz(a)-.075),(x,b,floorz(b)-.075),.013,5),tb(a)+.12+rs.rand()*.1,.3,-1,(x,a,floorz(a)-.075))
    for y in(PY0-.12,PY1+.12): rb.add(cyl((x,y,floorz(y)-.1),(x,y,-.02),.013,5),tb(y)+.25,.22,-1,(x,y,floorz(y)-.1))
for z in np.arange(-1.75,0,.27):
    for sx in(-1,1):
        yy=np.linspace(PY1+.1,PY0-.1,9)
        for a,b in zip(yy[:-1],yy[1:]):
            if z>floorz((a+b)/2)-.08: rb.add(cyl((sx*W,a,z),(sx*W,b,z),.013,5),tb(a)+.35+rs.rand()*.08,.2,-1,(sx*W,a,z))
    for y in(PY0-.12,PY1+.12):
        if z>floorz(y)-.08: rb.add(cyl((-W,y,z),(W,y,z),.013,5),tb(y)+.4,.25,-1,(-W,y,z))
rb.build(); pv=staged('pvc','pvc')
for x,z in((-3.0,-.02),(-3.12,-.02)):
    pv.add(cyl((x,PY1+3,z),(x,PY0+1,z),.032,10),5.3+(abs(x)-3)*2,.5,-1,(x,PY1+3,z))
for y in(-3,0,3): pv.add(cyl((-3.0,y,-.02),(-2.5,y,-.02),.03,10),5.8,.2,-1,(-3,y,-.02)); pv.add(cyl((-2.5,y,-.02),(-2.5,y,-.5),.03,10),5.95,.2,-1,(-2.5,y,0))
pv.build(True)
# ================= SHELL
def quad(o,u,v,st=.12):
    o,u,v=map(np.array,(o,u,v)); nu=max(1,int(np.linalg.norm(u)/st)); nv=max(1,int(np.linalg.norm(v)/st)); a,b=np.meshgrid(np.linspace(0,1,nu+1),np.linspace(0,1,nv+1)); P=o+a.reshape(-1,1)*u+b.reshape(-1,1)*v
    i=np.arange(nv*(nu+1)).reshape(-1,nu+1)[:,:-1].ravel(); return P,np.stack([i,i+1,i+nu+2,i+nu+1],1)
SV=[];SQ=[];nv=0
def aq(*a):
    global nv
    P,q=quad(*a); SV.append(P); SQ.append(q+nv); nv+=len(P)
ys=[PY0,-1.5,1.5,PY1]
for a,b in zip(ys[:-1],ys[1:]): aq((-PX,a,floorz(a)),(2*PX,0,0),(0,b-a,floorz(b)-floorz(a)))
aq((PX,PY0,-2),(0,PY1-PY0,0),(0,0,1.97)); aq((-PX,PY1,-2),(0,PY0-PY1,0),(0,0,1.97)); aq((-PX,PY0,-2),(2*PX,0,0),(0,0,1.97)); aq((PX,PY1,-2),(-2*PX,0,0),(0,0,1.97))
def bench(x0,x1,y0,y1,z):
    aq((x0,y0,z),(x1-x0,0,0),(0,y1-y0,0)); aq((x1,y0,-1.6),(0,y1-y0,0),(0,0,z+1.6)); aq((x0,y0,-1.6),(x1-x0,0,0),(0,0,z+1.6))
bench(-PX,-.75,1.3,PY1,-.36); bench(-PX,-.35,.9,PY1,-.66); bench(-PX,.05,.5,PY1,-.95)     # sun shelf and steps
for a,b in(((-PX-.36,PY0-.36,-.03),(2*PX+.72,.36)),((-PX-.36,PY1,-.03),(2*PX+.72,.36)),((-PX-.36,PY0,-.03),(.36,PY1-PY0)),((PX,PY0,-.03),(.36,PY1-PY0))): aq(a,(b[0],0,0),(0,b[1],0))
shell=fastmesh('shell',np.vstack(SV),np.vstack(SQ),M['shell'],False)
# waterline tile (thin plates)
tl=staged('tile','mosaic')
for i in range(31):
    y=PY1-(i+.5)*.297
    for sx in(-1,1): tl.add(box((sx*(PX-.006),y,-.13),(.014,.297,.2),.001),8.35+i*.018,.15,.12)
for (x1_,y0_,z_) in((-.75,1.3,-.36),(-.35,.9,-.66),(.05,.5,-.95)):
    tl.add(box((x1_-.03,(y0_+PY1)/2,z_+.003),(.075,PY1-y0_,.012),.001),9.0,.2,.1); tl.add(box(((x1_-PX)/2,y0_+.03,z_+.003),(x1_+PX,.075,.012),.001),9.0,.2,.1)
for i in range(16):
    x=-PX+(i+.5)*.3
    for y in(PY1-.006,PY0+.006): tl.add(box((x,y,-.13),(.3,.014,.2),.001),8.35+(0 if y>0 else .5)+i*.012,.15,.12)
# ================= COPING, SPA, WALL, DECK
cp=staged('coping','coping'); cw=.36
for i in range(16):
    y=PY1-(i+.5)*(PY1-PY0+cw)/16; cp.add(box((-PX-cw/2+.03,y,-.005),(cw,(PY1-PY0+cw)/16-.005,.055),.014),7.75+i*.05,.22,.35)
for i in range(8): cp.add(box((-PX+(i+.5)*2*PX/8,PY0-cw/2+.03,-.005),(2*PX/8-.005,cw,.055),.014),8.45+i*.05,.22,.35)
for i in range(4): cp.add(box((-PX+(i+.5)*.55,PY1+cw/2-.03,-.005),(.545,cw,.055),.014),7.7+i*.05,.22,.35)
lg=staged('ledger','ledger'); ca_=staged('caps','cap')
def ledge_wall(x0,x1,y0,y1,z0,z1,t0,span,skip=None):
    """stack real stone pieces course by course around a rectangular core"""
    z=z0; nC=int(round((z1-z0)/.095)); h=(z1-z0)/nC
    for c in range(nC):
        zc=z0+(c+.5)*h
        for side in range(4):
            L=(y1-y0) if side<2 else (x1-x0); u=0
            while u<L-.01:
                l=min(rs.uniform(.16,.48),L-u); 
                if L-u-l<.1: l=L-u
                j=rs.uniform(-.012,.02); m=u+l/2; hh=h-.004
                if side==0: c_,d_=(x0+.06-j,y0+m,zc),(.14,l-.004,hh)
                if side==1: c_,d_=(x1-.06+j,y0+m,zc),(.14,l-.004,hh)
                if side==2: c_,d_=(x0+m,y0+.06-j,zc),(l-.004,.14,hh)
                if side==3: c_,d_=(x0+m,y1-.06+j,zc),(l-.004,.14,hh)
                if not(skip and skip(c_)): lg.add(box(c_,d_,.007),t0+span*(c/nC)+(1-u/L if side<2 else u/L)*span*.5+rs.rand()*.05,.18,.3)
                u+=l
core=staged('core','cap')
# water wall on the right edge
WX0,WX1,WY0,WY1,WH=PX,PX+.5,-3.4,3.2,.86
ledge_wall(WX0,WX1,WY0,WY1,-.06,WH,7.6,1.0); core.add(box(((WX0+WX1)/2,(WY0+WY1)/2,.35),(WX1-WX0-.2,WY1-WY0-.2,.9)),7.9,.8,-1,((WX0+WX1)/2,0,-.1))
for i in range(6): ca_.add(box(((WX0+WX1)/2,WY1-(i+.5)*1.1,WH+.03),(WX1-WX0+.1,1.094,.06),.012),9.0+i*.05,.22,.35)
for i in range(3): cp.add(box((PX+.18-.03,PY0+(i+.5)*.533,-.005),(cw,.528,.055),.014),8.4+i*.06,.22,.35)
cp.add(box((PX+.18-.03,WY1+.5,-.005),(cw,.995,.055),.014),7.8,.22,.35)
FY=[-2.2,-.1,2.0]
for y in FY: ca_.add(box((WX0-.02,y,.66),(.12,1.0,.035),.004),9.2,.2,-1)     # sheer descent lips
# raised spa at the far end, spilling toward camera
SX0,SX1,SY0,SY1,SH=-.15,2.4,PY1,PY1+2.45,.50
ledge_wall(SX0,SX1,SY0,SY1,-.06 ,SH,7.9,.8,skip=lambda c:False)
core.add(box(((SX0+SX1)/2,(SY0+SY1)/2,.0),(SX1-SX0-.2,SY1-SY0-.2,.3)),8.0,.6,-1,(1.1,5.4,-.1))
for (c,d) in [(((SX0+SX1)/2,SY1-.17,SH+.03),(SX1-SX0+.08,.40,.06)),((SX0+.16,(SY0+SY1)/2+.0,SH+.03),(.40,SY1-SY0-.72,.06)),((SX1-.16,(SY0+SY1)/2,SH+.03),(.40,SY1-SY0-.72,.06)),((SX0+.3,SY0+.17,SH+.03),(.68,.40,.06)),((SX1-.3,SY0+.17,SH+.03),(.68,.40,.06))]: ca_.add(box(c,d,.012),9.0+rs.rand()*.3,.22,.35)
ca_.add(box(((SX0+SX1)/2,SY0+.13,SH-.035),(SX1-SX0-1.24,.40,.03),.004),9.1,.2,.2)
for s_ in(core,ca_,cp,lg): s_.build()
tl.add(box(((SX0+SX1)/2,SY1-.32,.35),(SX1-SX0-.5,.02,.3),.001),9.1,.2,-1); tl.build()
# deck pavers
dk=staged('deck','paver'); pw,pl=.6,.9; row=0
yy=9.95
while yy>-6.8:
    off=(row%2)*pl/2; h=pw
    for xx in np.arange(-5.4-off,2.9,pl):
        x0,x1=max(xx,-5.4),min(xx+pl,2.9); y1=yy; y0=max(yy-h,-6.8)
        if x1-x0<.05: continue
        # clip against pool+coping / spa / wall
        rects=[(x0,x1,y0,y1)]
        for (a,b,c,d) in [(-PX-cw+.03,PX+cw-.03,PY0-cw+.03,PY1+cw-.03),(SX0-.0,SX1+.02,SY0,SY1),(WX0,WX1+.02,WY0,WY1)]:
            nr=[]
            for (p,q,r,s2) in rects:
                if q<=a or p>=b or s2<=c or r>=d: nr.append((p,q,r,s2)); continue
                if p<a: nr.append((p,a,r,s2))
                if q>b: nr.append((b,q,r,s2))
                mp,mq=max(p,a),min(q,b)
                if r<c: nr.append((mp,mq,r,c))
                if s2>d: nr.append((mp,mq,d,s2))
            rects=nr
        t0=8.75+(9.95-yy)/16.7*1.45+(xx+5.4)/8.3*.22+rs.rand()*.05
        for (p,q,r,s2) in rects:
            if q-p>.03 and s2-r>.03: dk.add(box(((p+q)/2,(r+s2)/2,-.025),(q-p-.006,s2-r-.006,.05),.004),t0,.2,.28)
    yy-=h; row+=1
dk.build()
sand=mesh('sandbed',[(-5.4,-6.8,-.062),(-PX-.2,-6.8,-.062),(-PX-.2,9.9,-.062),(-5.4,9.9,-.062),(2.9,-6.8,-.062),(2.9,PY0-.2,-.062),(-PX-.2,PY0-.2,-.062),(2.9,9.9,-.062),(2.9,PY1+.2,-.062),(-PX-.2,PY1+.2,-.062)],[(0,1,2,3),(1,4,5,6),(9,8,7,2)],pbr('sand','gravel_floor',1.2,coord='pos',val=.62,sat=.55,bump=.9,dist=.02))
# gravel is spread from the house towards the lawn with a ragged, scattered edge
def spread(m,op='GREATER_THAN'):
    t=m.node_tree; N=t.nodes.new; o=next(n for n in t.nodes if n.type=='OUTPUT_MATERIAL'); sh=o.inputs[0].links[0].from_socket
    def M(op,a,b):
        x=N('ShaderNodeMath'); x.operation=op
        for i,v in enumerate((a,b)):
            if isinstance(v,(int,float)): x.inputs[i].default_value=v
            else: t.links.new(v,x.inputs[i])
        return x.outputs[0]
    P=N('ShaderNodeNewGeometry').outputs['Position']; y=N('ShaderNodeSeparateXYZ'); t.links.new(P,y.inputs[0])
    def nz(sc,d):
        n=N('ShaderNodeTexNoise'); t.links.new(P,n.inputs['Vector']); n.inputs['Scale'].default_value=sc; n.inputs['Detail'].default_value=d; return M('SUBTRACT',n.outputs[0],.5)
    f=N('ShaderNodeValue'); f.outputs[0].default_value=-9
    e=M('ADD',y.outputs[1],M('ADD',M('MULTIPLY',nz(.9,3),3.2),M('MULTIPLY',nz(45,2),2.6)))
    mx=N('ShaderNodeMixShader'); t.links.new(M(op,e,f.outputs[0]),mx.inputs[0]); t.links.new(N('ShaderNodeBsdfTransparent').outputs[0],mx.inputs[1]); t.links.new(sh,mx.inputs[2]); t.links.new(mx.outputs[0],o.inputs[0]); return f
SANDF=spread(sand.data.materials[0]); PIPEF=spread(pv.o.data.materials[0],'LESS_THAN')  # pipes vanish under the gravel as it reaches them
pt=staged('patio','cap'); [pt.add(box((-5.4+(i+.5)*2.2,10.0+(j+.5)*1.3,-.005),(2.194,1.294,.07),.006)) for i in range(4) for j in range(2)]; pt.build()
# pallets of stone and pavers waiting on the lawn edge
pal=staged('pallet','fence'); 
stack=staged('stack','paver'); 
PALS=[(-5.0,-5.6,8.9,.2),(-4.95,-3.9,8.9,-.1)]
for (x,y,_,rz) in PALS:
    for k in range(5): pal.add(box((x,y-.45+k*.225,.0),(1.1,.1,.03),.003),7.3,.2,.8)
    for k in(-.45,0,.45): pal.add(box((x+k,y,-.055),(.09,1.0,.08),.003),7.3,.2,.8)
pal.build()
for (x,y,_,rz) in PALS:
    for k in range(11): stack.add(box((x+rs.normal(0,.006),y+rs.normal(0,.006),.045+k*.054),(.9,.9 if k%2 else .895,.05),.004),7.35,.2,.8)
stack.build(); STN=len(BV)
# ================= WATER
def wplane(name,x0,x1,y0,y1): 
    g=grid(x0,x1,y0,y1,.4); return fastmesh(name,np.c_[g[0],np.zeros(len(g[0]))],g[1],M['water'])
wat=wplane('water',-PX-.02,PX+.02,PY0-.02,PY1+.02); spaw=wplane('spaw',SX0+.12,SX1-.12,SY0+.1,SY1-.2); spaw.location.z=SH-.012
def sheet(name,y0,y1,x0,z0,z1,axis):
    V=[];F=[];n=14;m=10
    for i in range(n+1):
        for j in range(m+1):
            u=i/n; w=y0+(y1-y0)*(j/m); w=(y0+y1)/2+(w-(y0+y1)/2)*(1-.10*u); f=z0-(z0-z1)*u**1.0; out=.05+.17*math.sqrt(u)+.008*math.sin(j*2.1+i)
            V.append((x0-out,w,f) if axis=='x' else (w,x0-out,f))
    for i in range(n):
        for j in range(m): a=i*(m+1)+j; F.append((a,a+1,a+m+2,a+m+1))
    return mesh(name,V,F,M['fall'],True)
falls=[sheet(f'f{i}',y-.46,y+.46,WX0-.04,.65,WATER,'x') for i,y in enumerate(FY)]+[sheet('fs',SX0+.66,SX1-.66,SY0-.02,SH-.02,WATER,'y')]
def foam(cx,cy,lx_,ly_):
    V=[];U=[];F=[];n=28
    for r in(0,.35,.7,1):
        for k in range(n): a=k/n*6.283; V.append((cx+math.copysign(abs(math.cos(a))**.6,math.cos(a))*lx_*r,cy+math.copysign(abs(math.sin(a))**.6,math.sin(a))*ly_*r,WATER+.006)); U.append((r,0,0))
    for q in range(3):
        for k in range(n): F.append((q*n+k,q*n+(k+1)%n,(q+1)*n+(k+1)%n,(q+1)*n+k))
    falls.append(mesh('foam',V,F,M['foam'],uvw=U))
for y in FY: foam(WX0-.26,y,.24,.55)
foam((SX0+SX1)/2,SY0-.24,.72,.24)
# pool lights
PLT=[];PLO=[]
for (x,y,z,r) in [(-PX+.02,-3.,-.75,1),(-PX+.02,0,-.7,1),(PX-.02,-3.,-.75,-1),(PX-.02,.3,-.7,-1),(PX-.02,3.,-.65,-1)]:
    v,f,_=cyl((x,y,z),(x+.012*r,y,z),.085,20); PLO.append(mesh('pl',v,f,M['plight']))
    l=bpy.data.lights.new('pl','AREA'); l.shape='DISK'; l.size=.16; l.color=(.55,.85,1.); o=link(bpy.data.objects.new('pl',l)); o.location=(x+.03*r,y,z); o.rotation_euler=(0,-math.pi/2*r,0); o.visible_camera=False; PLT.append(l)
# ================= HOUSE
hs=staged('house','stucco'); fr=staged('frames','frame'); cl=staged('clad','clad'); rf=staged('roof','roof'); lm=staged('lamps','lamp'); iw=staged('inwall','inwall'); ifl=staged('infloor','infloor'); sf=staged('sofa','sofa'); cu=staged('curtain','curtain'); ar=staged('art','art')
B=lambda s_,x0,x1,y0,y1,z0,z1,b=.008: s_.add(box(((x0+x1)/2,(y0+y1)/2,(z0+z1)/2),(x1-x0,y1-y0,z1-z0),b),uv=True)
HY=12.6; gl=[]
# ground floor: glass opening x -4.6..2.6, side walls
B(hs,-9.5,-4.7,HY,HY+.3,-.1,3.05); B(hs,2.7,3.6,HY,HY+.3,-.1,3.05); B(hs,-4.7,2.7,HY,HY+.3,2.62,3.05)
for i in range(24): B(cl,3.6+i*.145,3.6+i*.145+.138,HY-.02,HY+.2,-.05,3.05,.004)
B(hs,7.08,9.5,HY,HY+.3,-.1,3.05)
def window(x0,x1,z0,z1,n,y=HY+.1):
    f=.055
    B(fr,x0,x1,y,y+.12,z1-f,z1);B(fr,x0,x1,y,y+.12,z0,z0+f)
    for i in range(n+1): x=x0+(x1-x0)*i/n; B(fr,x-f/2-.01,x+f/2+.01,y,y+.12,z0,z1)
    gl.append(((x0,y+.06,z0),(x1,y+.06,z0),(x1,y+.06,z1),(x0,y+.06,z1)))
window(-4.7,2.7,.0,2.62,4)
# roof overhang/patio cover with wood soffit and posts
B(rf,-9.9,9.9,HY-.15,HY+9,3.05,3.36); B(rf,-5.4,3.4,HY-2.75,HY-.1,2.86,3.12)
for i in range(18): B(cl,-5.35+i*.483,-5.35+i*.483+.475,HY-2.7,HY-.02,2.835,2.858,.002)
for x in(-5.2,3.2): B(fr,x-.075,x+.075,HY-2.62,HY-2.47,0,2.86)
for x in np.linspace(-4.6,2.6,5):
    for y in(HY-2.0,HY-.8): v=cyl((x,y,2.822),(x,y,2.834),.05,16); lm.add(v)
# upper storey
B(hs,-4.2,6.6,HY+.9,HY+1.2,3.3,4.0); B(hs,-4.2,6.6,HY+.9,HY+1.2,5.55,6.25); B(hs,-4.2,-3.2,HY+.9,HY+1.2,4.0,5.55); B(hs,-.4,1.2,HY+.9,HY+1.2,4.0,5.55); B(hs,4.6,6.6,HY+.9,HY+1.2,4.0,5.55); B(hs,-4.2,-3.9,HY+1.2,HY+8,3.3,6.25); B(hs,6.3,6.6,HY+1.2,HY+8,3.3,6.25)
B(rf,-4.7,7.1,HY+.4,HY+8.4,6.25,6.5); window(-3.2,-.4,4.,5.55,2,HY+1.); window(1.2,4.6,4.,5.55,3,HY+1.)
B(iw,-4.,6.4,HY+4,HY+4.1,3.3,6.2); B(cu,-3.1,-2.5,HY+1.4,HY+1.5,3.9,5.6);B(cu,3.9,4.5,HY+1.4,HY+1.5,3.9,5.6)
# room behind the sliders
B(iw,-6,4,HY+5.6,HY+5.7,0,2.9);B(iw,-6,-5.9,HY+.3,HY+5.6,0,2.9);B(iw,3.9,4,HY+.3,HY+5.6,0,2.9);B(iw,-6,4,HY+.3,HY+5.7,2.7,2.8);B(ifl,-6,4,HY+.0,HY+5.7,-.05,.0)
B(sf,-2.6,.2,HY+2.6,HY+3.5,.12,.45,.08);B(sf,-2.6,.2,HY+2.5,HY+2.75,.4,.82,.08);B(sf,-2.7,-2.45,HY+2.6,HY+3.5,.12,.62,.08);B(sf,.05,.3,HY+2.6,HY+3.5,.12,.62,.08)
B(ar,-2.2,-.4,HY+5.55,HY+5.6,1.1,2.1);B(cl,1.2,3.2,HY+4.9,HY+5.5,0,.95)
for k in range(9): B(cu,-4.6+k*.07,-4.6+k*.07+.06,HY+.35+.04*(k%2),HY+.42+.04*(k%2),.03,2.6,.02); B(cu,2.05+k*.07,2.05+k*.07+.06,HY+.35+.04*(k%2),HY+.42+.04*(k%2),.03,2.6,.02)
for x in(1.7,2.2,2.7): lm.add(cyl((x,HY+4.3,1.75),(x,HY+4.3,1.95),.10,16)); fr.add(cyl((x,HY+4.3,1.95),(x,HY+4.3,2.7),.006,5))
for x in(-6.2,3.15,8.2): B(fr,x-.06,x+.06,HY-.1,HY,1.75,2.1); B(lm,x-.045,x+.045,HY-.105,HY-.02,1.72,1.752); B(lm,x-.045,x+.045,HY-.105,HY-.02,2.098,2.13)
B(fr,-9.95,9.95,HY-.24,HY-.15,3.22,3.36)
window(-8.4,-6.9,.9,2.3,2,HY-.02)
for i,g in enumerate(gl): mesh(f'gl{i}',g,[(0,1,2,3)],M['glass'])
LIN=[]
def alight(loc,size,col,rot=(0,0,0)): l=bpy.data.lights.new('a','AREA'); l.size=size; l.color=col; o=link(bpy.data.objects.new('a',l)); o.location=loc; o.rotation_euler=rot; o.visible_camera=False; o.visible_transmission=False; o.visible_glossy=False; LIN.append(l); return l
alight((-1,HY+3,2.65),4,(1,.74,.48)); alight((-1,HY-1.4,2.8),3.5,(1,.74,.48)); alight((1,HY+2.6,6.0),3,(1,.74,.48))
# ================= FENCE
fe=staged('fence','fence')
for sx in(-1,1):
    for k in range(int(28/2.0)):
        y0=-17.8+k*2.0
        for r_ in range(13): fe.add(box((sx*7.62+rs.normal(0,.002),y0+1,.10+r_*.142),(.022,1.985,.134),.003))
        fe.add(box((sx*7.67,y0,.95),(.09,.09,1.95),.006))
    fe.add(box((sx*7.62,-3.8,1.95),(.12,28,.03),.004))
fe.build()
for s_ in(hs,fr,cl,rf,lm,iw,ifl,sf,cu,ar): s_.build()
# ================= TREES (always there, beyond the fence)
R=random.Random(8)
for (a,w,x,y,s_,r_) in [('island_tree_01','island_tree_01_LOD1',-10.4,3,1.35,0),('island_tree_01','island_tree_01_LOD1',10.6,-1,1.3,2),('island_tree_01','island_tree_01_LOD1',10.2,7,1.55,4),('tree_small_02','tree_small_02_LOD1',9.7,-7.5,1.25,2.5),('jacaranda_tree','jacaranda_tree_LOD1',-9.5,27,.62,1),('jacaranda_tree','jacaranda_tree_LOD1',8.5,29,.70,3.5),('island_tree_01','island_tree_01_LOD1',-10.8,9.5,1.6,5),('jacaranda_tree','jacaranda_tree_LOD1',0,36,.75,5.2),('jacaranda_tree','jacaranda_tree_LOD1',19,14,.5,2),('jacaranda_tree','jacaranda_tree_LOD1',-19,12,.5,2.2)]+[('island_tree_01','island_tree_01_LOD1',sx*(12.6+(k%2)*1.7),-14+k*3.1,1.25+.12*(k%3),k*1.3+sx) for k in range(9) for sx in(-1,1) if sx>0 or k>4]+[('tree_small_02','tree_small_02_LOD1',9.6,13.5,1.3,1.)]: put(a,w,(x,y,-.05),s_,r_)
# ================= PLANTING (arrives late)
GROW=[]
def grow(objs,t0,d=.45):
    for o in objs: GROW.append((o,t0,d,o.scale[0],o.location.z)); 
for i in range(17):
    y=9.2-i*.98; tt=10.2+i*.075
    grow(put('shrub_02',['shrub_02_d_LOD0','shrub_02_b_LOD0','shrub_02_c_LOD0'][i%3],(4.55+R.uniform(-.2,.2),y,.03),R.uniform(.95,1.35),R.uniform(0,6.3)),tt)
for i in range(34):
    y=9.4-i*.475; tt=10.35+i*.037; k=R.choice(['a','b','c','d']) ; w=R.random()
    if w<.45: ob=put('grass_medium_02',f'grass_medium_02_{R.choice("cde")}',(3.45+R.uniform(-.15,.35),y,.03),R.uniform(1.,1.6),R.uniform(0,6.3))
    elif w<.75: ob=put('fern_02',f'fern_02_{k}',(3.5+R.uniform(-.1,.3),y,.03),R.uniform(.7,1.),R.uniform(0,6.3))
    else: ob=put('flower_empodium',f'flower_empodium_{R.choice("cde")}_LOD0',(3.35+R.uniform(-.1,.3),y,.03),R.uniform(1.8,2.5),R.uniform(0,6.3))
    grow(ob,tt)
for (x,y,s_) in((4.0,6.6,1.15),(4.05,1.0,1.0),(4.0,-4.6,1.1)): grow(put('tree_small_02','tree_small_02_LOD1',(x+.1,y,0),s_*.72,y),10.5+(7-y)*.05,.55)
for i in range(12): grow(put('shrub_02',['shrub_02_d_LOD0','shrub_02_b_LOD0'][i%2],(-6.95+R.uniform(-.1,.1),8.6-i*1.25,0),R.uniform(.9,1.25),R.uniform(0,6)),10.3+i*.09)
def pot(x,y,s_,t0):
    v,f,l=cyl((x,y,0),(x,y,.55*s_),.19*s_,28,.27*s_); q=staged('pot','frame'); q.add((v,f,l),t0,.25,.4); q.build()
    grow(put('pachira_aquatica_01',['pachira_aquatica_01_leaves_d','pachira_aquatica_01_bark_d'],(x,y,.48*s_),s_*.95,x*3),t0+.1,.3)
pot(-4.75,8.9,1.1,11.3); pot(2.55,8.9,1.1,11.4); pot(-4.95,-6.2,.95,11.75)
# furniture
FU=[]
def lounger(x,y,rz,t0):
    te=staged('lt','teak'); cu_=staged('lc','fabric'); c,s2=math.cos(rz),math.sin(rz)
    def L(st_,cen,dim,bev,pitch=0):
        Rm=np.array(Matrix.Rotation(rz,3,'Z')@Matrix.Rotation(pitch,3,'X')); cx,cy,cz=cen; st_.add(box((x+c*cx-s2*cy,y+s2*cx+c*cy,cz),dim,bev,R=Rm),t0+cz*.25,.25,.5)
    for sx in(-.32,.32): L(te,(sx,0,.27),(.05,1.95,.07),.008); [L(te,(sx,yy_,.12),(.05,.06,.24),.006) for yy_ in(-.85,.75)]
    for k in range(13): L(te,(0,-.93+k*.1,.30),(.62,.075,.018),.004)
    L(te,(0,.67,.50),(.62,.75,.02),.004,.62)
    L(cu_,(0,-.32,.365),(.60,1.24,.10),.035); L(cu_,(0,.63,.575),(.60,.80,.10),.035,.62); L(cu_,(0,.80,.78),(.46,.24,.11),.05,.62)
    te.build(); cu_.build(); cu_.o.data.shade_smooth()
lounger(-4.1,.9,math.pi/2*1.0+.0,11.75); lounger(-4.1,-1.3,math.pi/2+.03,11.9)
tbx=staged('side','teak'); tbx.add(cyl((-4.35,-.2,.0),(-4.35,-.2,.42),.21,28),12.0,.25,.4); tbx.build()
um=staged('umb','fabric'); up=staged('ump','frame'); ux,uy=-4.7,-.2; up.add(cyl((ux,uy,0),(ux,uy,2.75),.026,14),11.9,.3,-1,(ux,uy,0)); up.add(cyl((ux,uy,0),(ux,uy,.07),.3,28),11.9,.2,.3)
v=[(ux,uy,2.72)];f=[]
for r_,z_ in((.75,2.52),(1.5,2.22),(1.5,2.08)):
    for k in range(32): a=k/32*6.283; q=1-.035*(1-abs(math.cos(4*a))); v.append((ux+r_*q*math.cos(a),uy+r_*q*math.sin(a),z_))
for k in range(32):
    k2=(k+1)%32; f.append([0,1+k,1+k2]); [f.append([1+32*q+k,1+32*(q+1)+k,1+32*(q+1)+k2,1+32*q+k2]) for q in(0,1)]
um.add((np.array(v),f,np.array(v)),12.1,.4,-1,(ux,uy,2.5)); um.build(); up.build()
for o,(x,y,r_) in zip(['outdoor_table_chair_set_01_table','outdoor_table_chair_set_01_chair_01','outdoor_table_chair_set_01_chair_02'],[(-3.2,8.0,0),(-3.2,7.2,3.14),(-2.35,8.1,1.57+3.14)]): grow(put('outdoor_table_chair_set_01',o,(x,y,0),1,r_),11.8,.2)
# ================= EXCAVATOR
class Rig: pass
ex=Rig()
def part(name,pieces,mat,parent=None,loc=(0,0,0)):
    V=[];F=[];n=0
    for v,f,_ in pieces: V.append(v); F+=[[i+n for i in q] for q in f]; n+=len(v)
    o=mesh(name,np.vstack(V),F,M[mat]); o.location=loc; o.parent=parent; return o
root=link(bpy.data.objects.new('exroot',None)); ex.root=root; slew=link(bpy.data.objects.new('slew',None)); slew.parent=root; slew.location=(0,0,.62); ex.slew=slew
tr=[]; trk=[]
for sx in(-1,1):   # tracks along local y? tracks run along local X of root
    r_=.31; L=1.05; seg=[]
    for k in range(44):
        P=2*2*L+2*math.pi*r_; d=k/44*P
        if d<2*L: p=(-L+d,0.); a=0
        elif d<2*L+math.pi*r_: th=(d-2*L)/r_; p=(L+r_*math.sin(th),r_-r_*math.cos(th)); a=th
        elif d<4*L+math.pi*r_: p=(L-(d-2*L-math.pi*r_),2*r_); a=math.pi
        else: th=(d-4*L-math.pi*r_)/r_; p=(-L-r_*math.sin(th),r_+r_*math.cos(th)); a=math.pi+th
        trk.append(box((p[0],sx*.8,p[1]+.02),(.115,.42,.05),.012,R=np.array(Matrix.Rotation(-a,3,'Y'))))
    tr.append(box((0,sx*.8,.33),(2.1,.26,.34),.05))
    for x_ in(-L,L): tr.append(cyl((x_,sx*.8-.15,.33),(x_,sx*.8+.15,.33),.25,20))
part('tracks',trk,'rubber',root); part('under',tr+[box((0,0,.42),(1.1,1.3,.3),.05),cyl((0,0,.5),(0,0,.66),.48,28)],'rubber',root)
part('blade',[box((1.62,0,.28),(.07,2.1,.42),.02),box((1.35,.5,.3),(.5,.1,.12),.02),box((1.35,-.5,.3),(.5,.1,.12),.02)],'yellow',root)
# upper body: +x is front
body=[box((-.35,0,.13),(2.1,1.8,.2),.04),prism([(-1.42,.2),(-1.5,.55),(-1.45,.98),(-1.2,1.08),(-.55,1.08),(-.55,.2)],1.78),box((.35,-.55,.42),(1.1,.62,.45),.05)]
part('body',body,'yellow',slew)
cabp=[prism([(-.5,.2),(-.5,1.85),(-.40,1.95),(.45,1.95),(.62,1.75),(.80,.95),(.80,.2)],.92)]
cab=part('cabin',[box((.13,.42,1.93),(1.2,.98,.07),.03),box((-.52,.42,1.05),(.06,.96,1.7),.02),box((.15,.42,.38),(1.35,.96,.42),.03)]+[cyl((x0_,yy_,.5),(x1_,yy_,1.92),.032,8) for yy_ in(-.03,.87) for x0_,x1_ in((.82,.62),(.12,.12))],'rubber',slew)
gcab=part('cabglass',[(cabp[0][0]*np.array([.98,1,.99])+np.array([0,.42,0]),cabp[0][1],cabp[0][2])],'glass',slew)
part('seat',[box((-.05,.42,.75),(.5,.5,.14),.05),box((-.28,.42,1.1),(.14,.48,.65),.05)],'rubber',slew)
part('exh',[cyl((-1.0,-.55,1.05),(-1.0,-.55,1.4),.04,12),box((-1.47,0,.6),(.03,1.2,.4),.01)],'rubber',slew)
L1,L2=2.75,1.55; ex.bo=(.72,-.12,.35)
boom=part('boom',[prism([(-.12,-.1),(.7,.62),(1.5,.78),(2.78,.12),(2.86,-.03),(2.74,-.13),(1.42,.38),(.95,.28),(.14,-.12)],.24),box((1.5,0,.6),(.3,.3,.12),.03)],'yellow',slew,ex.bo)
stick=part('stick',[prism([(-.42,.16),(0,.2),(1.5,.07),(1.62,-.02),(1.5,-.09),(0,-.13),(-.38,.0)],.19)],'yellow',slew)
bv=[];cv=[(0,.08),(.28,.12),(.10,-.02)]
arc=[(.12+.36*math.cos(a),-.33+.36*math.sin(a)) for a in np.linspace(math.radians(95),math.radians(290),12)]; tip=(.62,-.60)
sh=[]
outer=arc+[tip]; inner=[(x_*.93+.02,z_*.93-.02) for x_,z_ in outer][::-1]
sh.append(prism(outer+inner,.78)); 
for yy_ in(-.39,.39): v_,f_,l_=prism(outer,.03); v_=v_.copy(); v_[:,1]+=yy_; sh.append((v_,f_,l_))
for k in range(5): sh.append(box((.68,-.32+k*.16,-.64),(.16,.055,.035),.008))
sh.append(prism([(-.1,.08),(.22,.08),(.25,-.05),(-.1,-.05)],.24)); bucket=part('bucket',sh,'steel',slew)
dirtb=part('bdirt',[box((.18,0,-.22),(.55,.70,.30),.13),box((.25,.1,-.10),(.35,.4,.22),.1)],'soil',bucket)
cyls=[]
for k in range(3): cyls.append((part(f'cy{k}',[cyl((0,0,0),(0,0,.62),.055,14)],'rubber',slew),part(f'ro{k}',[cyl((0,0,.4),(0,0,1.),.03,12)],'chrome',slew)))
def orient(o,a,b,scale=True):
    a,b=Vector(a),Vector(b); d=b-a; o.location=a; o.rotation_mode='QUATERNION'; o.rotation_quaternion=d.to_track_quat('Z','Y'); o.scale=(1,1,d.length)
def arm(r,z,curl):
    """wrist target in slew space; planar IK"""
    bx_,by_,bz_=ex.bo; dx,dz=r-bx_,z-bz_; d=min(math.hypot(dx,dz),L1+L2-.03); d=max(d,1.35); th=math.atan2(dz,dx); a=math.acos((L1*L1+d*d-L2*L2)/(2*L1*d)); b1=th+a
    boom.rotation_euler=(0,-b1,0); el=(bx_+L1*math.cos(b1),by_,bz_+L1*math.sin(b1)); wx,wz=bx_+d*math.cos(th),bz_+d*math.sin(th); b2=math.atan2(wz-el[2],wx-el[0])
    stick.location=el; stick.rotation_euler=(0,-b2,0); w=(wx,by_,wz); bucket.location=w; bucket.rotation_euler=(0,-curl,0)
    R1=lambda x_,z_:(bx_+x_*math.cos(b1)-z_*math.sin(b1),by_,bz_+x_*math.sin(b1)+z_*math.cos(b1)); R2=lambda x_,z_:(el[0]+x_*math.cos(b2)-z_*math.sin(b2),by_,el[2]+x_*math.sin(b2)+z_*math.cos(b2))
    for (c_,ro),(p,q) in zip(cyls,[((bx_+.25,by_,bz_-.12),R1(1.3,.38)),(R1(1.45,.80),R2(-.38,.10)),(R2(.15,.22),R2(1.35,.16))]): orient(c_,p,q); orient(ro,p,q)
def excav(t):
    vis=1.75<t<6.2
    for o in bpy.data.objects:
        if o.get('ex'): o.hide_render=bool(not vis)
    if not vis: return
    y=float(PchipInterpolator([1.75,2.65,2.95,4.75,5.15,6.2],[-19,3.0,2.6,-3.2,-4.0,-19])(t)); root.location=(-4.05,y,-.05*S(t,2.2,2.6)); root.rotation_euler=(0,0,math.pi/2)
    work=S(t,2.7,2.95)*(1-S(t,4.8,5.05)); c=((t-2.85)/.62)%1.0
    K=[0,.16,.36,.56,.68,.86,1.]
    f=lambda v:float(PchipInterpolator(K,v)(c)); prog=np.clip((t-2.9)/1.9,0,1)
    dig=-.35-1.75*min(1,.35+prog)
    sl=f([-90,-90,-90,68,82,-60,-90]); r=f([4.45,3.9,3.0,3.1,3.4,3.9,4.45]); z=f([-.4,dig+.5,dig*.45+.9,1.75,1.9,1.3,-.4]); cu=f([-20,-75,-150,-150,-35,-20,-20]); fill=(c>.2)&(c<.62)
    slew.rotation_euler=(0,0,math.radians(lerp(0,sl,work))); arm(lerp(2.9,r,work),lerp(1.1,z,work),math.radians(lerp(-120,cu,work))); dirtb.hide_render=bool(not(fill and work>.5))
for o in bpy.data.objects:
    p=o
    while p.parent: p=p.parent
    if p is root and o.type=='MESH': o['ex']=1
# ================= LIGHT
sun=bpy.data.lights.new('sun','SUN'); sun.angle=math.radians(.7); suno=link(bpy.data.objects.new('sun',sun))
w=NT('w',True); sc.world=w.m; tc=w.n('ShaderNodeTexCoord').outputs['Generated']
def env(f,key):
    mp=w.n('ShaderNodeMapping',{'Vector':tc}); mp.name=key; e=w.n('ShaderNodeTexEnvironment',{'Vector':mp.outputs[0]}); e.image=bpy.data.images.load(f); q=w.n('ShaderNodeVectorMath',operation='MINIMUM'); w.set(q.inputs[0],e.outputs[0]); q.inputs[1].default_value=(6,6,6); return q.outputs[0],mp
e1,mp1=env(f'{A}/kloofendal_48d_partly_cloudy_puresky.hdr','m1'); e2,mp2=env(f'{A}/qwantani_sunset_puresky.hdr','m2')
bg=w.n('ShaderNodeBackground',{0:w.mix(drv(w,'eve'),e1,e2),1:drv(w,'sky',1.)}); o_=w.n('ShaderNodeOutputWorld',{0:bg.outputs[0]}); sc.world.cycles.sampling_method='MANUAL'; sc.world.cycles.sample_map_resolution=512
# ================= CAMERA: one spline, no cuts
CT=[0,2.6,5.4,8.3,11.4,15]
CP=np.array([(2.7,-14.6,1.75),(2.55,-13.0,3.3),(1.2,-10.6,5.6),(-1.2,-9.9,5.6),(-2.9,-10.0,3.8),(-2.2,-9.3,1.95)])
CL=np.array([(-.4,2.5,1.5),(-1.75,1.3,.4),(-1.35,.1,-.9),(.1,.4,-.7),(.45,1.2,-.2),(.95,2.7,.25)])
cam=bpy.data.cameras.new('cam'); cam.sensor_fit='VERTICAL'; cam.sensor_height=36; cam.lens=24; cam.clip_end=400; camo=link(bpy.data.objects.new('cam',cam)); sc.camera=camo
ps=CubicSpline(CT,CP,bc_type=((1,(0,.35,.3)),(1,(.05,.16,-.12)))); ls=CubicSpline(CT,CL,bc_type=((1,(0,0,0)),(1,(0.02,.05,.02))))
def camera(t):
    p,l=Vector(ps(t)),Vector(ls(t)); camo.location=p; camo.rotation_mode='QUATERNION'; camo.rotation_quaternion=(l-p).to_track_quat('-Z','Y')
# ================= UPDATE
FILL=(10.45,12.0)
def update(t):
    camera(t); z=ground(t); lawn(t,z); excav(t)
    setv('line',max(-.01,(t-.9)/1.0)); setv('time',t)
    setv('conc',lerp(PY1+1.5,PY0-1.6,np.clip((t-6.35)/1.25,0,1)) if t>6.3 else 99); shell.hide_render=bool(t<6.3)
    setv('plast',lerp(PY1+1.4,PY0-1.4,np.clip((t-9.6)/.8,0,1)) if t>9.55 else 99)
    p=np.clip((t-FILL[0])/(FILL[1]-FILL[0]),0,1); wz=lerp(-2.0,WATER,p**.8); wat.location.z=wz; wat.hide_render=bool(p<=0); setv('water',wz if p>0 else -9); setv('wdist',lerp(.06,.028,S(t,11.5,13)))
    setv('caust',.75*(1-.55*S(t,12.3,14.2)))
    spaw.hide_render=bool(t<11.2); sand.hide_render=bool(t<8.06); SANDF.outputs[0].default_value=lerp(11.2,-8.2,float(np.clip((t-8.06)/.74,0,1))); mulch.location.z=lerp(-.12,0,S(t,9.8,10.3)); mulch.hide_render=bool(t<9.8)
    fl=S(t,11.9,12.4); setv('fall',fl); [setattr(o,'hide_render',bool(fl<=0)) for o in falls]
    for s_ in st: s_.update(t)
    # pavers leave their pallets as the deck is laid
    n=stack.V.shape[0]//STN; left=1-np.clip((t-8.75)/1.35,0,1)
    if t>7.35:
        k=np.arange(n); half=n//2; lvl=(k%half)/half; vis=np.repeat((lvl<left)&(t>7.35),STN); co=stack.V.copy(); pe=float(ease((t-7.35)/.2)); co[:,2]+=.8*(1-pe); co[~vis]=stack.C[~vis]; stack.o.data.vertices.foreach_set('co',co.astype('f').ravel()); stack.o.data.update()
    pal.o.hide_render=bool(t<7.3 or t>10.25); pv.o.hide_render=bool(t<5.2 or t>8.8); PIPEF.outputs[0].default_value=SANDF.outputs[0].default_value
    for o,t0,d,s_,z0 in GROW:
        q=float(np.clip((t-t0)/d,0,1)); o.hide_render=bool(q<=0); e=1-(1-q)**3; e*=1+.10*math.sin(q*math.pi); o.scale=(max(e,.01)*s_,)*3
    # sun sweeps from late morning to golden hour
    ev=S(t,9.5,14.6); az=math.radians(np.interp(t,[0,15],[-38,-108])); el=math.radians(lerp(np.interp(t,[0,10],[50,44]),19,ev))
    az=math.radians(lerp(np.interp(t,[0,9.5],[35,-25]),-30,ev))   # from camera-right to low left
    d=Vector((math.sin(az)*math.cos(el),-math.cos(az)*math.cos(el),math.sin(el))); suno.rotation_mode='QUATERNION'; suno.rotation_quaternion=d.to_track_quat('Z','Y')
    sun.energy=lerp(4.6,3.6,ev); c0=np.array([1,.95,.88]);c1=np.array([1,.56,.27]); sun.color=c0+(c1-c0)*ev
    setv('eve',ev); setv('sky',lerp(.85,1.0,ev)); mp1.inputs['Rotation'].default_value=(0,0,.6+t*.035); mp2.inputs['Rotation'].default_value=(0,0,EVROT+t*.02)
    L=S(t,12.3,14.2); setv('lamp',lerp(1.5,16,L)); setv('plight',7*L)
    for o in PLO: o.hide_render=bool(t<9.9)
    for l in PLT: l.energy=5.5*L
    LIN[0].energy=lerp(60,240,L); LIN[1].energy=70*L; LIN[2].energy=lerp(20,110,L)
EVROT=2.2
def setup(res=1080,spp=32):
    r=sc.render; r.engine='CYCLES'; r.resolution_x=res; r.resolution_y=res*16//9; r.resolution_percentage=100; c=sc.cycles; c.device='CPU'; c.samples=spp; c.use_adaptive_sampling=True; c.adaptive_threshold=.03
    c.use_denoising=True; c.denoiser='OPENIMAGEDENOISE'; c.denoising_input_passes='RGB_ALBEDO_NORMAL'; c.denoising_prefilter='ACCURATE'
    c.max_bounces=7; c.diffuse_bounces=2; c.glossy_bounces=3; c.transmission_bounces=5; c.transparent_max_bounces=14; c.caustics_reflective=False; c.caustics_refractive=False; c.sample_clamp_indirect=3; c.sample_clamp_direct=12; c.blur_glossy=.5
    c.use_light_tree=True; r.use_persistent_data=True; r.threads_mode='AUTO'; c.debug_use_spatial_splits=False
    sc.view_settings.view_transform='AgX'; sc.view_settings.look='AgX - Medium High Contrast'; sc.view_settings.exposure=.35; r.image_settings.file_format='PNG'; r.image_settings.color_mode='RGB'; r.image_settings.compression=15
