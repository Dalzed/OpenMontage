from lib import *
from mathutils import Euler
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
def m_soil(name='soil',dist=.06,lift=1.):
    s=NT(name); p=s.pos(); z=s.sep(p)[2]
    a=s.img(T('brown_mud_dry','diff'),p,1/2.2); b=s.img(T('farm_soil','diff'),p,1/1.7)
    n=s.noise(p,.9,5,.6); c=s.mix(s.ss(n,.35,.65),a,b)
    c=s.mix(1.,c,(.70,.635,.56,1),'MULTIPLY'); c=s.mix(s.ss(s.noise(p,.45,4,.6),.48,.72,0,.45),c,s.mix(1.,c,(.52,.48,.45,1),'MULTIPLY'))
    zz=s.math('ADD',z,s.math('MULTIPLY',s.math('SUBTRACT',n,.5),.35))
    c=s.mix(s.ss(zz,-.55,-.15),s.mix(1.,c,(1.02,.88,.73,1),'MULTIPLY'),c)       # clay below topsoil
    g=s.img(T('leafy_grass','diff'),p,1/1.6); g=s.mix(1.,g,(.15,.21,.075,1),'MULTIPLY')
    c=s.mix(s.attr('soil').outputs['Fac'],g,c)
    q=s.sep(p); sv=s.n('ShaderNodeCombineXYZ',{0:s.math('MULTIPLY',q[0],9.),1:s.math('MULTIPLY',q[1],9.),2:s.math('MULTIPLY',z,1.3)}).outputs[0]
    h=s.math('ADD',s.img(T('brown_mud_dry','disp'),p,1/2.2,True),s.math('MULTIPLY',s.noise(p,9,6,.65),.8)); h=s.math('ADD',h,s.math('MULTIPLY',s.noise(sv,1.,3,.6),s.ss(z,-.5,-.2,1.1,0.))); h=s.math('ADD',h,s.math('MULTIPLY',s.noise(p,55,4,.7),.38))
    if lift!=1.: c=s.mix(1.,c,(lift,lift*.97,lift*.93,1),'MULTIPLY')
    return s.out(s.bsdf(Base_Color=c,Roughness=.95,Normal=s.bump(h,1.,dist)))
def m_grass():
    s=NT('grass'); p=s.pos(); x,y,z=[q for q in s.sep(p)][:3]
    r=s.n('ShaderNodeObjectInfo').outputs['Random']; big=s.noise(p,.35,3); fine=s.attr('rnd').outputs['Fac']
    c=s.mix(big,(.085,.135,.028,1),(.170,.215,.055,1)); c=s.mix(s.ss(fine,.0,1.,0,.55),c,(.25,.29,.095,1))
    c=s.mix(s.ss(fine,.88,.92,0,.85),c,(.42,.35,.17,1))
    st=s.math('SINE',s.math('MULTIPLY',x,5.2)); c=s.mix(s.ss(st,-.25,.25,0,.20),c,(.17,.25,.07,1))   # mower stripes
    c=s.mix(s.ss(s.noise(p,.8,4,.6),.50,.72,0,.55),c,(.225,.215,.075,1)); c=s.mix(s.ss(s.noise(p,3.1,3,.6),.55,.75,0,.4),c,(.075,.13,.03,1))
    root=s.ss(z,0,.05,.30,1.); v=s.n('ShaderNodeVectorMath',operation='SCALE'); s.set(v.inputs[0],c); s.set(v.inputs['Scale'],root); c=v.outputs[0]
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
    tr=s.n('ShaderNodeBsdfTranslucent',{0:c}); return s.out(s.n('ShaderNodeMixShader',{0:.42,1:b,2:tr}))
def m_shell():
    s=NT('shell'); p=s.pos(); x,y,z=[q for q in s.sep(p)][:3]
    n=s.noise(p,2.2,5,.6); f=s.math('ADD',y,s.math('MULTIPLY',s.math('SUBTRACT',n,.5),1.6))
    conc=s.img(T('concrete_floor_02','diff'),p,1/2.5); conc=s.mix(.40,conc,(.33,.325,.31,1)); conc=s.mix(s.ss(s.noise(p,.8,5,.65),.42,.68,0,.45),conc,s.mix(1.,conc,(.70,.69,.67,1),'MULTIPLY')); nz=s.sep(s.n('ShaderNodeNewGeometry').outputs['True Normal'])[2]; conc=s.mix(s.ss(s.math('ABSOLUTE',nz),.4,.7,.42,0.),conc,s.mix(1.,conc,(.45,.44,.43,1),'MULTIPLY'))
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
        return s.math('EXPONENT',s.math('MULTIPLY',v.outputs['Distance'],-24.))
    cs=s.math('MULTIPLY',s.math('ADD',ca(1.5,0),s.math('MULTIPLY',ca(2.7,5),.7)),1.35)
    k=s.math('ADD',1.,s.math('MULTIPLY',s.math('SUBTRACT',cs,.24),s.math('MULTIPLY',s.ss(d,.0,.4),drv(s,'caust',.6))))
    pw=s.mix(1.,pl,att,'MULTIPLY'); v=s.n('ShaderNodeVectorMath',operation='SCALE'); s.set(v.inputs[0],pw); s.set(v.inputs['Scale'],s.math('MINIMUM',s.math('MAXIMUM',k,.80),1.9)); pw=v.outputs[0]
    pf=s.ss(f,s.math('SUBTRACT',drv(s,'plast',99.),.25),D['plast'][-1]); c=s.mix(pf,conc,pw)
    h=s.math('ADD',s.noise(p,30,5,.7),s.math('MULTIPLY',s.noise(p,5,3),1.4)); bs=s.math('SUBTRACT',.75,s.math('MULTIPLY',pf,.65))
    b=s.bsdf(Base_Color=c,Roughness=s.mix(s.math('MULTIPLY',wet,s.math('SUBTRACT',1,pf)),(.42,)*3+(1,),(.85,)*3+(1,)),Normal=s.bump(h,bs,.03))
    return s.out(s.n('ShaderNodeMixShader',{0:s.math('GREATER_THAN',s.attr('pour').outputs['Fac'],.02),1:s.n('ShaderNodeBsdfTransparent'),2:b}))
def m_water(name='water',tint=(.93,.985,1,1),sc_=1.,foam=False):
    s=NT(name); p=s.pos(); ti=drv(s,'time'); w=s.math('MULTIPLY',ti,.55)
    h=s.math('ADD',s.noise(p,1.5*sc_,3,.5,w),s.math('MULTIPLY',s.noise(p,6.5*sc_,3,.55,s.math('MULTIPLY',ti,1.1)),.42)); h=s.math('ADD',h,s.math('MULTIPLY',s.noise(p,19*sc_,2,.5,s.math('MULTIPLY',ti,1.8)),.10))
    q=s.sep(p); rp=0.
    for (cx,cy) in [(2.05,-2.2),(2.05,-.1),(2.05,2.0),(1.1,3.95)]:
        dd=s.math('SQRT',s.math('ADD',s.math('POWER',s.math('SUBTRACT',q[0],cx),2.),s.math('POWER',s.math('SUBTRACT',q[1],cy),2.)))
        rp=s.math('ADD',rp,s.math('MULTIPLY',s.math('SINE',s.math('SUBTRACT',s.math('MULTIPLY',dd,17.),s.math('MULTIPLY',ti,15.))),s.math('EXPONENT',s.math('MULTIPLY',dd,-1.25))))
    h=s.math('ADD',h,s.math('MULTIPLY',rp,s.math('MULTIPLY',drv(s,'fall'),.16)))
    dist=drv(s,'wdist',.05); nb=s.n('ShaderNodeBump',{'Height':h,'Strength':1.,'Distance':dist}).outputs[0]
    fr=s.n('ShaderNodeFresnel',{'IOR':1.33,'Normal':nb}); rf=s.n('ShaderNodeBsdfRefraction',{'Color':tint,'Roughness':0.,'IOR':1.33,'Normal':nb}); gl=s.n('ShaderNodeBsdfAnisotropic',{'Color':(1,1,1,1),'Roughness':0.,'Normal':nb})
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
M=dict(soil=m_soil(),clod=m_soil('clod',.006,1.35),grass=m_grass(),shell=m_shell(),water=m_water(),fall=m_fall(),foam=m_foam(),mosaic=m_mosaic(),glass=m_glass(),
 paver=pbr('paver','rough_concrete',2.4,tint=(1,.93,.83,1),bump=.35,dist=.006,var=.2,sat=.7,val=.84,rough=.8,dirt=.22),
 coping=pbr('coping','rough_concrete',1.6,tint=(1,.97,.92,1),bump=.3,dist=.004,var=.1,sat=.5,val=1.0,rough=.75,dirt=.12),
 ledger=pbr('ledger','stone_tiles_02',1.3,tint=(1.0,.93,.84,1),bump=.8,dist=.02,var=.5,sat=.9,val=1.15),
 cap=pbr('cap','concrete_floor_02',2.,tint=(.8,.8,.8,1),bump=.3,var=.1,val=.8),
 stucco=pbr('stucco','white_stucco',2.,coord='pos',bump=.8,dist=.008,val=.90,dirt=.10),
 fence=pbr('fence','weathered_brown_planks',2.2,tint=(.92,.86,.80,1),bump=.8,dist=.015,var=.45,sat=.75,val=1.05,dirt=.3),
 tile=pbr('tile','grey_roof_tiles_02',3.,coord='pos',bump=.9,dist=.04,val=.42),brick=pbr('brick','stone_tiles_02',2.,coord='pos',tint=(.75,.55,.45,1),bump=.6),vest=plain('vest',(.85,.24,.02),.7),skin=plain('skin',(.35,.2,.14),.6),leaf=plain('leafl',(.26,.15,.05),.7),
 clad=pbr('clad','raw_wooden_floor_01',2.6,tint=(.62,.47,.35,1),bump=.3,var=.3,sat=.55,val=.8),
 teak=pbr('teak','raw_wooden_floor_01',1.6,tint=(.72,.48,.31,1),bump=.25,var=.2,val=.85),
 mulch=pbr('mulch','brown_mud_dry',.9,coord='pos',tint=(.42,.30,.24,1),bump=1.,dist=.05),
 frame=plain('frame',(.018,.018,.02),.35,.6),roof=plain('roof',(.05,.05,.052),.7),rebar=plain('rebar',(.20,.085,.04),.75,.5,.6),
 lidm=plain('lidm',(.42,.39,.34),.6),eqg=plain('eqg',(.36,.34,.30),.45),pvc2=plain('pvc2',(.8,.8,.78),.35),pvc=plain('pvc',(.78,.78,.76),.35),fabric=pbr('fabric','fabric_pattern_05',.35,tint=(1.,.99,.96,1),bump=.25,dist=.002,sat=0,val=1.05,var=.05),
 yellow=None,rubber=plain('rubber',(.022,.021,.02),.8,0,.8),steel=plain('steel',(.42,.41,.40),.35,.9,.3),chrome=plain('chrome',(.8,.8,.8),.12,1.),
 lamp=plain('lamp',(1,1,1),.4,emis=(1,.72,.42)),plight=plain('plight',(.9,.95,1),.3,emis=(.75,.93,1)),inwall=plain('inwall',(.62,.55,.47),.8),infloor=plain('infloor',(.30,.19,.11),.35),sofa=plain('sofa',(.35,.34,.33),.9),art=plain('art',(.12,.20,.24),.6),
 curtain=plain('curtain',(.75,.72,.67),.9))
s=NT('yellow'); d=s.noise(s.pos(),3,6,.7); z=s.sep(s.pos())[2]; dd=s.math('MULTIPLY',s.ss(d,.42,.7),s.ss(z,.3,2.2,.85,.25)); b=s.bsdf(Base_Color=s.mix(dd,(.80,.36,.018,1),(.20,.13,.07,1)),Roughness=s.mix(dd,(.32,)*3+(1,),(.9,)*3+(1,))); b.inputs['Coat Weight'].default_value=.3; M['yellow']=s.out(b)
D['lamp']=[M['lamp'].node_tree.nodes['E'].outputs[0]]; D['plight']=[M['plight'].node_tree.nodes['E'].outputs[0]]
st=[]
def staged(n,m): x=Staged(n,M[m]); st.append(x); return x
# ================= GROUND + EXCAVATION
G,Q=grid(-7.6,7.6,-9,12.7,.05)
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
eo=.25+.05*N2; hx=np.clip((PX+eo-np.abs(gx))/.12,0,1)*np.clip((gy-PY0+eo)/.12,0,1)*np.clip((PY1+eo-gy)/.12,0,1)
TRK=(np.exp(-((np.abs(gx+4.05)-.8)/.20)**4)*(gy<4.2)); TRD=np.sign(np.sin(gy*2*np.pi/.2))
target=(floorz(gy)-.24)
T_STRIP=lambda y: 2.05+(9-y)/16*.75
def pile_t(y): return 3.0+np.clip(5.5-y,0,9.7)/9.3*1.9
def sod_t(y): return 10.5+(7.4-y)/11.6*1.0
_pz=np.clip((gx+7.42)/.10,0,1)*np.clip((-5.25-gx+.12*N2)/.10,0,1)*np.clip((gy+4.2+.25*N2)/.2,0,1)*np.clip((7.4-gy+.25*N1)/.2,0,1)
TS=[((-6.0,8.05),(-3.2,8.05),.34),((-3.2,8.3),(-3.2,-5.5),.30),((-3.39,7.15),(3.02,7.15),.13),((3.02,7.15),(3.02,-2.2),.13),((-3.3,-5.45),(1.35,-5.45),.13)]+[((-3.2,y),(-2.6,y),.11) for y in(-3.0,-3.9,-1.7,-2.35,.9)]+[((x,7.15),(x,5.5),.11) for x in(.55,1.65)]+[((3.02,y),(2.6,y),.10) for y in(-2.2,-.1,2.0)]
_tr=np.zeros(len(G)); _tb=np.zeros(len(G)); _tw=.035*vnoise(gx,gy,8.,41)
for a_,b_,w_ in TS:
    a_,b_=np.array(a_),np.array(b_); u_=np.clip(((G-a_)@(b_-a_))/((b_-a_)@(b_-a_)),0,1); d_=np.linalg.norm(G-a_-u_[:,None]*(b_-a_),axis=1)+_tw
    _tr=np.maximum(_tr,1-ease((d_-w_)/.09)); _tb=np.maximum(_tb,np.exp(-((d_-w_-.24)/.13)**2)*(w_>.12))
_tb=_tb*(1-_tr)*(~hole)*np.clip(1+1.1*N2,.2,2)
TRENCH=lambda y: 4.75+(8.3-y)/14*.45
N5=vnoise(gx,gy,13.,42); N6=vnoise(gx,gy,24.,43); RV=np.random.RandomState(44).rand(len(G))-.5
def ground(t):
    s=ease((t-T_STRIP(gy)-N3*.12+.02-.03*N2)/.07)*site; bare=ease((t-T_STRIP(gy)-N3*.12+.17)/.05)*site
    z=-.075*s+ s*(.022*N2+.03*N1); z=z-TRK*s*S(t,2.15,2.6)*(.035+.014*TRD)
    p=np.clip((t-2.95-(PY1-gy)/9.7*1.35-N1*.10)/.75,0,1); p=p+.035*np.sin(p*18+N2*1.5)*np.sin(np.pi*p); p=np.clip(p,0,1)
    rough=(1-np.clip((t-4.6)/.5,0,1))*.75+.25; q=1-S(t,4.3,4.9)
    e2=eo+q*(.10*N2+.05*N5)-.06*q; w2=.12+.34*q; hx2=np.clip((PX+e2-np.abs(gx))/w2,0,1)*np.clip((gy-PY0+e2)/w2,0,1)*np.clip((PY1+e2-gy)/w2,0,1)
    k=np.clip(p*4,0,1); z=z+(hx2*q+hx*(1-q))*p*target+hole*k*(N2*.07+q*(.055*N5+.030*N6+.022*RV))*rough+s*(~hole)*(.010*N5+.006*RV)*(1-S(t,9.4,10.2))
    tq=ease((t-TRENCH(gy))/.14)*(1-ease((t-7.55-(8.3-gy)/14*.45)/.16)); z=z-(~hole)*_tr*tq*(.165+.012*N5)+_tb*tq*(.055+.02*N5)
    # crumbled rim
    rim=np.exp(-((np.maximum(np.abs(gx)-PX-.3,np.maximum(PY0-.3-gy,gy-PY1-.3)))/.16)**2)*(~hole)
    z=z+rim*np.clip(p*3,0,1)*(.05+.05*N2)*(1-S(t,7.2,7.9))
    # spoil berm along the left fence
    v=S(t,3.0,4.9)*(1-S(t,5.1,6.2)); front=lerp(5.5,-3.8,float(np.clip((t-3.0)/1.9,0,1)))
    b=np.exp(-((gx+6.45)/.62)**2)*ease((gy-front)/1.6)*ease((7.2-gy)/1.4)*1.35*(1+.22*N1+.12*N2)*v
    z=np.where(b>.03,np.maximum(z,b),z)
    soil=np.clip(bare+(b>.03)+(_tr>.02)*(t>4.7)*(1-ease((t-sod_t(gy))/.1))+_pz*ease((t-pile_t(gy)-.05*N2)/.12)*(1-ease((t-sod_t(gy))/.1)),0,1)
    # finished: backfill under paving, planting bed raised with mulch
    f=S(t,7.8,8.5); z=np.where(deck&~hole,z*(1-f)-.115*f,z); z=np.where(bed,z+.05*S(t,9.6,10.2),z)
    gnd.data.vertices.foreach_set('co',np.c_[G,z].astype('f').ravel()); so.data.foreach_set('value',soil.astype('f')); gnd.data.update()
    return z
bx=mesh('outer',[(-60,-60,-.0008),(60,-60,-.0008),(60,-9,-.0008),(-60,-9,-.0008),(-60,12.7,-.0008),(60,12.7,-.0008),(60,90,-.0008),(-60,90,-.0008),(-7.6,-9,-.0008),(-7.6,12.7,-.0008),(7.6,-9,-.0008),(7.6,12.7,-.0008)],[(0,1,2,10,8,3),(4,9,11,5,6,7),(3,8,9,4),(10,2,5,11)],M['soil'])
# mulch sheet
mulch=fastmesh('mulch',*(lambda g:(np.c_[g[0],.02+.02*vnoise(g[0][:,0],g[0][:,1],7,5)],g[1]))(grid(3.0,5.15,-6.8,9.9,.08)),M['mulch'])
# ================= LAWN
gcol=bpy.data.collections.new('gt'); fcol=bpy.data.collections.new('gtf'); NC=4
for k in range(8):
    r=np.random.RandomState(50+k); n=1300; bxy=r.rand(n,2)*.30-.15; V=[];F=[];Rr=[]
    for i in range(n):
        h=r.uniform(.026,.060)*(1.55 if r.rand()<.14 else 1.); a=r.rand()*6.28; ln=r.uniform(.004,.046); w=r.uniform(.0012,.0028); d=np.array([math.cos(a),math.sin(a)]); q=np.array([-d[1],d[0]])*w
        b0=bxy[i]; m_=b0+d*ln*.35; e_=b0+d*ln; j=len(V)
        V+=[(*(b0-q),0),(*(b0+q),0),(*(m_-q*.8),h*.6),(*(m_+q*.8),h*.6),(*e_,h)]; F+=[(j,j+1,j+3,j+2),(j+2,j+3,j+4)]; Rr+=[r.rand()]*5
    me=bpy.data.meshes.new(f'g{k}'); me.from_pydata(V,[],F); me.materials.append(M['grass']); a=me.attributes.new('rnd','FLOAT','POINT'); a.data.foreach_set('value',np.array(Rr,'f')); gcol.objects.link(bpy.data.objects.new(f'g{k}',me))
    ce=np.clip(((bxy+.15)/.30*NC).astype(int),0,NC-1); ce=ce[:,0]*NC+ce[:,1]; VA=np.array(V).reshape(n,5,3); RA=np.array(Rr).reshape(n,5)
    for q_ in range(NC*NC):
        ii=np.where(ce==q_)[0]; m2=bpy.data.meshes.new(f'f{k}_{q_:02d}'); b=np.arange(len(ii))*5
        m2.from_pydata(VA[ii].reshape(-1,3).tolist(),[],[f_ for j in b for f_ in ((j,j+1,j+3,j+2),(j+2,j+3,j+4))]); m2.materials.append(M['grass']); a=m2.attributes.new('rnd','FLOAT','POINT'); a.data.foreach_set('value',RA[ii].ravel().astype('f')); fcol.objects.link(bpy.data.objects.new(f'f{k}_{q_:02d}',m2))
def GSZ(P): return np.clip(1.16+.16*vnoise(P[:,0],P[:,1],1.7,11)+.10*vnoise(P[:,0],P[:,1],5.,12),1.02,1.4)
def lawn_obj(name,P,fine=False):
    me=bpy.data.meshes.new(name); me.from_pydata(P.tolist(),[],[]); n=len(P)
    r=np.random.RandomState(7); a=me.attributes.new('rz','FLOAT_VECTOR','POINT'); rq=r.randint(0,4,n); C2=NC*NC
    if fine:
        me.clear_geometry(); me.from_pydata(np.repeat(P,C2,0).tolist(),[],[]); a=me.attributes.new('rz','FLOAT_VECTOR','POINT'); rq2=np.repeat(rq,C2); a.data.foreach_set('vector',np.c_[np.zeros((n*C2,2)),rq2*math.pi/2].astype('f').ravel()); a=me.attributes.new('ix','INT','POINT'); a.data.foreach_set('value',((np.arange(n)%8)[:,None]*C2+np.arange(C2)).ravel().astype('i')); lawn_obj.rq=rq
    else: a.data.foreach_set('vector',np.c_[np.zeros((n,2)),rq*math.pi/2].astype('f').ravel())
    a=me.attributes.new('sz','FLOAT','POINT'); a.data.foreach_set('value',(np.repeat(GSZ(P),C2) if fine else GSZ(P)).astype('f'))
    ng=bpy.data.node_groups.new(name,'GeometryNodeTree'); ng.interface.new_socket('Geometry',in_out='INPUT',socket_type='NodeSocketGeometry'); ng.interface.new_socket('Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    N=ng.nodes; L=ng.links; i=N.new('NodeGroupInput');o=N.new('NodeGroupOutput'); ip=N.new('GeometryNodeInstanceOnPoints'); ci=N.new('GeometryNodeCollectionInfo'); ci.inputs[0].default_value=fcol if fine else gcol; ci.inputs[1].default_value=True; ip.inputs['Pick Instance'].default_value=True
    def na(k,ty): q=N.new('GeometryNodeInputNamedAttribute'); q.data_type=ty; q.inputs[0].default_value=k; return next(x for x in q.outputs if x.enabled and x.name=='Attribute')
    ex=N.new('FunctionNodeEulerToRotation'); L.new(na('rz','FLOAT_VECTOR'),ex.inputs[0]); L.new(ex.outputs[0],ip.inputs['Rotation'])
    L.new(na('sz','FLOAT'),ip.inputs['Scale']); (L.new(na('ix','INT'),ip.inputs['Instance Index']) if fine else None); L.new(i.outputs[0],ip.inputs['Points']); L.new(ci.outputs[0],ip.inputs['Instance']); L.new(ip.outputs[0],o.inputs[0])
    ob=link(bpy.data.objects.new(name,me)); ob.modifiers.new('g','NODES').node_group=ng; return ob
st_=.30; X,Y=np.meshgrid(np.arange(-7.45,7.46,st_),np.arange(-17.5,12.51,st_)); LP=np.c_[X.ravel(),Y.ravel()]; LP=LP[~((LP[:,1]>9.9)&(LP[:,0]>-5.4)&(LP[:,0]<3.5))]
lx,ly=LP[:,0],LP[:,1]; dyn=(ly>-6.85)&(lx<5.3)&(ly<9.95); keep=~((lx>-5.4)&(lx<5.0))   # keep = lawn that comes back as sod
lawnS=lawn_obj('lawnS',np.c_[LP[~dyn],np.zeros((~dyn).sum())]); LD=LP[dyn]; lawnD=lawn_obj('lawnD',np.c_[LD,np.zeros(len(LD))],True)
_c=(np.stack(np.meshgrid(np.arange(NC),np.arange(NC),indexing='ij'),-1).reshape(-1,2)+.5)/NC*.30-.15; _a=lawn_obj.rq*math.pi/2; _cs,_sn=np.cos(_a)[:,None],np.sin(_a)[:,None]; LG=np.repeat(GSZ(LD),NC*NC)
_o=np.stack([_c[:,0]*_cs-_c[:,1]*_sn,_c[:,0]*_sn+_c[:,1]*_cs],-1); LT=np.repeat(LD,NC*NC,0); kd=np.repeat(keep[dyn],NC*NC); LD=LT+_o.reshape(-1,2)*LG[:,None]; LJ=np.random.RandomState(9).rand(len(LD))
from scipy.spatial import cKDTree
gi=cKDTree(G).query(LD)[1]; ln3=N3[gi]
def lawn(t,gz):
    ts=T_STRIP(LD[:,1])+ln3*.12+(LJ-.5)*.035+.025*vnoise(LD[:,0],LD[:,1],6.,31); s=np.where(kd,1.,(t<ts)*1.); s=np.where(kd&(gz[gi]>.05),0,s)
    lost=kd&(LD[:,0]<-5.25)&(LD[:,0]>-7.42)&(t>pile_t(LD[:,1])+(LJ-.5)*.08)&(LD[:,1]+.25*vnoise(LD[:,0],LD[:,1],6.,31)>-4.2)&(LD[:,1]+.25*vnoise(LD[:,0],LD[:,1],6.,31)<7.4); back=t-sod_t(LT[:,1]); s=np.where(lost,np.where(back>0,ease(back/.12),0),s)
    tg=kd&(_tr[gi]>.05)&(t>TRENCH(LD[:,1])); s=np.where(tg,np.where(t>sod_t(LT[:,1]),ease((t-sod_t(LT[:,1]))/.12),0),s); lawnD.data.attributes['sz'].data.foreach_set('value',(s*LG).astype('f')); lawnD.data.update()
# ================= CLODS, STONES, LEAVES
def scatter_col(name,n,mk):
    c=bpy.data.collections.new(name)
    for k in range(n): c.objects.link(mk(k))
    return c
def mk_clod(k):
    bm=bmesh.new(); bmesh.ops.create_icosphere(bm,subdivisions=2,radius=1); r=np.random.RandomState(300+k); ax=r.uniform(.6,1.15,3)*[1,1,.7]; ph_=r.rand(9)*6
    for v in bm.verts: q=v.co.copy(); d=1+.22*math.sin(3.1*q.x+ph_[0])*math.sin(2.7*q.y+ph_[1])+.16*math.sin(5*q.z+ph_[2]+3*q.x)+r.uniform(-.09,.09); v.co=(q.x*ax[0]*d,q.y*ax[1]*d,q.z*ax[2]*d)
    me=bpy.data.meshes.new(f'clod{k}'); bm.to_mesh(me); bm.free(); a=me.attributes.new('soil','FLOAT','POINT'); a.data.foreach_set('value',np.ones(len(me.vertices),'f')); me.materials.append(M['clod']); return bpy.data.objects.new(f'clod{k}',me)
def mk_leaf(k):
    r=np.random.RandomState(400+k); me=bpy.data.meshes.new(f'lf{k}'); w_=r.uniform(.25,.45); me.from_pydata([(-1,0,0),(-.3,w_,.12),(.5,w_*.7,.05),(1,0,.2),(.5,-w_*.7,.08),(-.3,-w_,.1),(0,0,-.05)],[],[(0,1,6),(1,2,6),(2,3,6),(3,4,6),(4,5,6),(5,0,6)]); me.materials.append(M['leaf']); return bpy.data.objects.new(f'lf{k}',me)
_g=gcol; r7=np.random.RandomState(77)
gcol=scatter_col('clods',7,mk_clod); n=16000; CP_=np.c_[r7.uniform(-5.3,4.9,n),r7.uniform(-6.7,9.9,n)]; 
hd=np.maximum(np.abs(CP_[:,0])-PX-.3,np.maximum(PY0-.3-CP_[:,1],CP_[:,1]-PY1-.3)); _k=(hd>0)|(r7.rand(len(hd))<.75); CP_=CP_[_k]; hd=np.maximum(hd[_k],.25); CZ=np.clip(r7.lognormal(-4.95,.80,len(CP_))*(1+1.2*np.exp(-hd/.35)),.004,.06)
clods=lawn_obj('clodsO',np.c_[CP_,np.zeros(len(CP_))]); ci_=cKDTree(G).query(CP_)[1]
gcol=scatter_col('leaves',4,mk_leaf); LV=np.c_[r7.uniform(-7.3,7.3,260),r7.uniform(-17,12,260),r7.uniform(.03,.05,260)]; leaves=lawn_obj('leavesO',LV); leaves.data.attributes['sz'].data.foreach_set('value',r7.uniform(.014,.03,260).astype('f')); gcol=_g
LVs=r7.uniform(.014,.03,260)
def clod(t,gz):
    v=(t>T_STRIP(CP_[:,1])+N3[ci_]*.12+.12)&np.where(CP_[:,0]<2.9,CP_[:,1]<float(np.interp(t,[8.06,8.55,9.12],[11.2,-2.4,-8.6])),t<9.85)
    clods.data.vertices.foreach_set('co',np.c_[CP_,gz[ci_]+CZ*.3].astype('f').ravel()); clods.data.attributes['sz'].data.foreach_set('value',(v*CZ).astype('f')); clods.data.update()
    inn=(LV[:,0]>-5.5)&(LV[:,0]<5.1)&(LV[:,1]>-6.95)&(LV[:,1]<10.1); leaves.data.attributes['sz'].data.foreach_set('value',np.where(inn&(t>T_STRIP(LV[:,1])-.1),0,LVs).astype('f')); leaves.data.update()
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
# ----- full pool plumbing: every line runs back to the equipment pad by the house
def run(P,t0,t1,r_=.032,fit=True):
    """a PVC line laid stick by stick along the corner points P, with a glued socket at every joint"""
    P=[np.array(p,float) for p in P]; L=[np.linalg.norm(b-a) for a,b in zip(P,P[1:])]; tot=sum(L); d0=0
    for a,b,l in zip(P,P[1:],L):
        n_=max(1,int(round(l/1.5))); u=(b-a)/l
        for k in range(n_):
            p,q=a+(b-a)*k/n_,a+(b-a)*(k+1)/n_; t=t0+(t1-t0)*(d0+l*k/n_)/tot
            pv.add(cyl(tuple(p),tuple(q),r_,12),t,.12,.16); c_=q-u*.05; e_=q+u*(.05 if k<n_-1 else .036)
            pv.add(cyl(tuple(c_),tuple(e_),r_*1.32,12),t+.03,.12,.16)
        d0+=l
_rs0=rs.get_state()
fz=lambda y: float(floorz(y))
Zp=-.175; XL=[-3.0,-3.13,-3.26,-3.39]; YP=[7.75,7.95,8.15,8.35]; PADX=-5.95; R0=-2.53
def home(i): return [(PADX,YP[i],Zp),(XL[i],YP[i],Zp)]
DR=[(0,-3.6),(0,-2.4)]
run([(0,-3.6,fz(-3.6)-.15),(0,-2.4,fz(-2.4)-.15)],5.42,5.5); run([(0,-3.0,fz(-3.0)-.15),(R0,-3.0,fz(-3.0)-.15),(R0,-3.0,Zp),(XL[0],-3.0,Zp)],5.46,5.75); run(home(0)+[(XL[0],-3.0,Zp)],5.3,5.72)
SK=[-3.9,-1.7]
run(home(1)+[(XL[1],SK[0],Zp),(-2.8,SK[0],Zp)],5.36,5.86); run([(XL[1],SK[1],Zp),(-2.8,SK[1],Zp)],5.78,5.86)
run(home(2)+[(XL[2],-5.45,Zp),(1.3,-5.45,Zp)],5.42,6.12)
for y in(-2.35,.9): run([(XL[2],y,Zp),(R0,y,Zp),(R0,y,-.5)],5.85,6.0,.026)
for x in(-1.3,1.3): run([(x,-5.45,Zp),(x,-5.13,Zp),(x,-5.13,-.5)],6.05,6.2,.026)
run([(PADX,YP[3],Zp),(XL[3],YP[3],Zp),(XL[3],7.15,Zp),(3.02,7.15,Zp),(3.02,-2.2,Zp)],5.48,6.3)
for y in(-2.2,-.1,2.0): run([(3.02,y,Zp),(2.66,y,Zp),(2.66,y,.22)],6.1,6.25,.026)
for x in(.55,1.65): run([(x,7.15,Zp),(x,5.5,Zp),(x,5.5,.16)],6.05,6.25,.026)
eq=staged('skim','pvc2'); eqd=staged('eqdark','frame'); eqc=staged('eqpad','cap'); lid=staged('lid','lidm')
for x,y in DR: eq.add(cyl((x,y,fz(y)-.2),(x,y,fz(y)-.012),.115,24),5.4,.15,.2); eqd.add(cyl((x,y,fz(y)-.01),(x,y,fz(y)+.018),.125,28),10.3,.12,.05)
for y in SK:
    eq.add(box((-2.72,y,-.275),(.24,.28,.30),.02),5.75,.15,.2); eqd.add(box((-2.385,y,-.10),(.016,.24,.15),.004),10.35,.12,-1)      # skimmer body, then its mouth at the waterline
    lid.add(cyl((-2.86,y,-.03),(-2.86,y,.004),.11,32),10.3,.12,.05)
for y in(-2.35,.9): eq.add(cyl((-2.42,y,-.5),(-2.375,y,-.5),.045,20),10.35,.12,-1)
# pad, pump, filter, heater, valves
eqc.add(box((-6.55,8.35,.03),(1.25,2.5,.24),.015),6.35,.25,.25); T0=.15; ta=6.6
g=staged('eqgrey','eqg'); 
g.add(cyl((-6.75,9.1,T0),(-6.75,9.1,T0+.82),.27,40),ta+.05,.25,.5); g.add(cyl((-6.75,9.1,T0+.82),(-6.75,9.1,T0+1.0),.27,40,.10),ta+.05,.25,.5); eqd.add(cyl((-6.75,9.1,T0+.50),(-6.75,9.1,T0+.56),.285,40),ta+.1,.25,.5); eqd.add(cyl((-6.75,9.1,T0+1.0),(-6.75,9.1,T0+1.10),.045,16),ta+.1,.25,.5)
g.add(box((-6.75,7.72,T0+.38),(.62,.66,.72),.03),ta+.2,.25,.5); eqd.add(box((-6.75,7.72,T0+.77),(.50,.54,.05),.01),ta+.22,.25,.5); eqd.add(box((-6.43,7.72,T0+.52),(.012,.34,.16),.004),ta+.22,.25,.5); [eqd.add(box((-6.43,7.72,T0+.12+.05*k),(.012,.5,.018),.003),ta+.22,.25,.5) for k in range(5)]
eqd.add(cyl((-6.22,8.62,T0+.17),(-6.22,8.98,T0+.17),.10,28),ta+.12,.25,.4); eqd.add(cyl((-6.22,8.30,T0+.02),(-6.22,8.30,T0+.33),.115,28),ta+.12,.25,.4); eqd.add(cyl((-6.22,8.30,T0+.17),(-6.22,8.62,T0+.17),.085,24),ta+.12,.25,.4); eq.add(cyl((-6.22,8.30,T0+.33),(-6.22,8.30,T0+.37),.12,28),ta+.14,.25,.4)
def eqrun(P,t,r_=.032):
    P=[np.array(p,float) for p in P]
    for a,b in zip(P,P[1:]):
        u=(b-a)/np.linalg.norm(b-a); eq.add(cyl(tuple(a),tuple(b),r_,14),t,.15,.2); eq.add(cyl(tuple(b-u*.05),tuple(b+u*.036),r_*1.32,14),t,.15,.2)
for i in range(4): eqrun([(PADX,YP[i],Zp),(PADX,YP[i],T0+.30)],ta+.25); eqd.add(box((PADX,YP[i],T0+.18),(.09,.09,.10),.015),ta+.3,.15,.2); eqd.add(box((PADX+.07,YP[i],T0+.18),(.05,.12,.022),.006),ta+.32,.15,.2)
eqrun([(PADX,YP[0],T0+.30),(PADX,YP[1],T0+.30),(-6.22,YP[1],T0+.30),(-6.22,YP[1],T0+.17),(-6.22,8.22,T0+.17)],ta+.32)
eqrun([(-6.22,8.30,T0+.37),(-6.22,8.30,T0+.62),(-6.50,8.30,T0+.62),(-6.50,8.95,T0+.62)],ta+.38); eqrun([(-6.75,8.85,T0+.30),(-6.75,8.05,T0+.30)],ta+.42)
eqrun([(-6.46,7.60,T0+.30),(-6.12,7.60,T0+.30),(-6.12,YP[3],T0+.44),(PADX,YP[3],T0+.44),(PADX,YP[3],T0+.30)],ta+.46); eqrun([(-6.12,YP[2],T0+.41),(PADX,YP[2],T0+.41),(PADX,YP[2],T0+.30)],ta+.48)
for q_ in(eq,eqd,eqc,g,lid): q_.build()
pv.build(True)
rs.set_state(_rs0); rs.rand(836)
# ================= SHELL
def quad(o,u,v,st=.06):
    o,u,v=map(np.array,(o,u,v)); nu=max(1,int(np.linalg.norm(u)/st)); nv=max(1,int(np.linalg.norm(v)/st)); a,b=np.meshgrid(np.linspace(0,1,nu+1),np.linspace(0,1,nv+1)); P=o+a.reshape(-1,1)*u+b.reshape(-1,1)*v
    i=np.arange(nv*(nu+1)).reshape(-1,nu+1)[:,:-1].ravel(); return P,np.stack([i,i+1,i+nu+2,i+nu+1],1)
SV=[];SQ=[];SD=[];SB=[];nv=0
def aq(*a,d=(0,0,-.27),b=0):
    global nv
    P,q=quad(*a); SV.append(P); SD.append(np.tile(d,(len(P),1))); SB.append(np.full(len(P),b)); SQ.append(q+nv); nv+=len(P)
ys=[PY0,-1.5,1.5,PY1]
for a,b in zip(ys[:-1],ys[1:]): aq((-PX,a,floorz(a)),(2*PX,0,0),(0,b-a,floorz(b)-floorz(a)))
aq((PX,PY0,-2),(0,PY1-PY0,0),(0,0,1.97),d=(.27,0,0)); aq((-PX,PY1,-2),(0,PY0-PY1,0),(0,0,1.97),d=(-.27,0,0)); aq((-PX,PY0,-2),(2*PX,0,0),(0,0,1.97),d=(0,-.27,0)); aq((PX,PY1,-2),(-2*PX,0,0),(0,0,1.97),d=(0,.27,0))
def bench(x0,x1,y0,y1,z):
    aq((x0,y0,z),(x1-x0,0,0),(0,y1-y0,0),b=1); aq((x1,y0,-1.6),(0,y1-y0,0),(0,0,z+1.6),b=1); aq((x0,y0,-1.6),(x1-x0,0,0),(0,0,z+1.6),b=1)
bench(-PX,-.75,1.3,PY1,-.36); bench(-PX,-.35,.9,PY1,-.66); bench(-PX,.05,.5,PY1,-.95)     # sun shelf and steps
for a,b in(((-PX-.36,PY0-.36,-.03),(2*PX+.72,.36)),((-PX-.36,PY1,-.03),(2*PX+.72,.36)),((-PX-.36,PY0,-.03),(.36,PY1-PY0)),((PX,PY0,-.03),(.36,PY1-PY0))): aq(a,(b[0],0,0),(0,b[1],0))
shell=fastmesh('shell',np.vstack(SV),np.vstack(SQ),M['shell'],False)
SV=np.vstack(SV); SD=np.vstack(SD); SB=np.concatenate(SB)>0; pa=shell.data.attributes.new('pour','FLOAT','POINT')
SF=SV[:,1]-.45*SV[:,2]+.42*vnoise(SV[:,0]+.6*SV[:,2],SV[:,1],1.5,21)+.13*vnoise(SV[:,0]+SV[:,2],SV[:,1]-SV[:,2],6.,22); SL=vnoise(SV[:,0]+SV[:,2],SV[:,1]+.7*SV[:,2],9.,23)
def pour(front):
    '''shotcrete builds up through the steel: the wet edge starts behind the bars and swells to full thickness'''
    q=np.clip((SF-front)/.85,0,1); e=1-(1-q)**2.2; V=SV+SD*(1-e)[:,None]
    V[SB,2]=np.minimum(SV[SB,2],lerp(floorz(SV[SB,1])-.27,SV[SB,2],e[SB])); V+=np.where(np.abs(SD)>0,1,0)*(SL*.055*np.sin(np.pi*e))[:,None]
    shell.data.vertices.foreach_set('co',V.astype('f').ravel()); pa.data.foreach_set('value',q.astype('f')); shell.data.update()
# waterline tile (thin plates)
tl=staged('tile','mosaic')
for i in range(31):
    y=PY1-(i+.5)*.297
    for sx in(-1,1): tl.add(box((sx*(PX-.006),y,-.13),(.014,.297,.2),.001),8.35+i*.018,.10,-1)
for (x1_,y0_,z_) in((-.75,1.3,-.36),(-.35,.9,-.66),(.05,.5,-.95)):
    tl.add(box((x1_-.03,(y0_+PY1)/2,z_+.003),(.075,PY1-y0_,.012),.001),9.0,.2,-1); tl.add(box(((x1_-PX)/2,y0_+.03,z_+.003),(x1_+PX,.075,.012),.001),9.0,.2,-1)
for i in range(16):
    x=-PX+(i+.5)*.3
    for y in(PY1-.006,PY0+.006): tl.add(box((x,y,-.13),(.3,.014,.2),.001),8.35+(0 if y>0 else .5)+i*.012,.10,-1)
# ================= COPING, SPA, WALL, DECK
cp=staged('coping','coping'); cw=.36
for i in range(16):
    y=PY1-(i+.5)*(PY1-PY0+cw)/16; cp.add(box((-PX-cw/2+.03,y,-.005),(cw,(PY1-PY0+cw)/16-.005,.055),.014),7.75+i*.05,.16,.13)
for i in range(8): cp.add(box((-PX+(i+.5)*2*PX/8,PY0-cw/2+.03,-.005),(2*PX/8-.005,cw,.055),.014),8.45+i*.05,.16,.13)
for i in range(4): cp.add(box((-PX+(i+.5)*.55,PY1+cw/2-.03,-.005),(.545,cw,.055),.014),7.7+i*.05,.16,.13)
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
                if not(skip and skip(c_)): lg.add(box(c_,d_,.007),t0+span*(c/nC)+(1-u/L if side<2 else u/L)*span*.5+rs.rand()*.05,.12,.09)
                u+=l
core=staged('core','cap')
# water wall on the right edge
WX0,WX1,WY0,WY1,WH=PX,PX+.5,-3.4,3.2,.86
ledge_wall(WX0,WX1,WY0,WY1,-.06,WH,7.6,1.0); core.add(box(((WX0+WX1)/2,(WY0+WY1)/2,.35),(WX1-WX0-.2,WY1-WY0-.2,.9)),7.9,.8,-1,((WX0+WX1)/2,0,-.1))
for i in range(6): ca_.add(box(((WX0+WX1)/2,WY1-(i+.5)*1.1,WH+.03),(WX1-WX0+.1,1.094,.06),.012),9.0+i*.05,.16,.13)
for i in range(3): cp.add(box((PX+.18-.03,PY0+(i+.5)*.533,-.005),(cw,.528,.055),.014),8.4+i*.06,.16,.13)
cp.add(box((PX+.18-.03,WY1+.5,-.005),(cw,.995,.055),.014),7.8,.16,.13)
FY=[-2.2,-.1,2.0]
for y in FY: ca_.add(box((WX0-.02,y,.66),(.12,1.0,.035),.004),9.2,.2,-1)     # sheer descent lips
# raised spa at the far end, spilling toward camera
SX0,SX1,SY0,SY1,SH=-.15,2.4,PY1,PY1+2.45,.50
ledge_wall(SX0,SX1,SY0,SY1,-.06 ,SH,7.9,.8,skip=lambda c:False)
core.add(box(((SX0+SX1)/2,(SY0+SY1)/2,.0),(SX1-SX0-.2,SY1-SY0-.2,.3)),8.0,.6,-1,(1.1,5.4,-.1))
for (c,d) in [(((SX0+SX1)/2,SY1-.17,SH+.03),(SX1-SX0+.08,.40,.06)),((SX0+.16,(SY0+SY1)/2+.0,SH+.03),(.40,SY1-SY0-.72,.06)),((SX1-.16,(SY0+SY1)/2,SH+.03),(.40,SY1-SY0-.72,.06)),((SX0+.3,SY0+.17,SH+.03),(.68,.40,.06)),((SX1-.3,SY0+.17,SH+.03),(.68,.40,.06))]: ca_.add(box(c,d,.012),9.0+rs.rand()*.3,.16,.13)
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
            if q-p>.03 and s2-r>.03: dk.add(box(((p+q)/2,(r+s2)/2,-.025),(q-p-.006,s2-r-.006,.05),.004),t0,.14,.08)
    yy-=h; row+=1
dk.build()
sand=mesh('sandbed',[(-5.4,-6.8,-.062),(-PX-.2,-6.8,-.062),(-PX-.2,9.9,-.062),(-5.4,9.9,-.062),(2.9,-6.8,-.062),(2.9,PY0-.2,-.062),(-PX-.2,PY0-.2,-.062),(2.9,9.9,-.062),(2.9,PY1+.2,-.062),(-PX-.2,PY1+.2,-.062)],[(0,1,2,3),(1,4,5,6),(9,8,7,2)],pbr('sand','gravel_floor',1.2,coord='pos',val=.62,sat=.38,bump=1.,dist=.03,dirt=.45))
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
    e=M('ADD',y.outputs[1],M('ADD',M('MULTIPLY',nz(.6,2),1.7),M('MULTIPLY',nz(60,1),1.5)))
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
def fpanel(x0,y0,x1,y1):
    L=math.hypot(x1-x0,y1-y0); a=math.atan2(y1-y0,x1-x0); cx,cy=(x0+x1)/2,(y0+y1)/2
    for r_ in range(13): fe.add(box((cx,cy,.10+r_*.142),(L-.015,.022,.134),.003,rz=a))
    fe.add(box((x0,y0,.95),(.09,.09,1.95),.006)); fe.add(box((x1,y1,.95),(.09,.09,1.95),.006)); fe.add(box((cx,cy,1.95),(L,.12,.03),.004,rz=a))
BYF=-17.75
for x_ in np.arange(-2.4,7.6,1.995): fpanel(x_,BYF,min(x_+1.995,7.6),BYF)
fpanel(-7.6,BYF,-5.7,BYF); fpanel(-5.7,BYF,-6.1,BYF-1.75); fpanel(-2.4,BYF,-2.0,BYF-1.75)
fe.build()
def neighbour(x,y,rz,w_,d_,h_,mt):
    c,s2=math.cos(rz),math.sin(rz); rot=lambda V:[(x+c*a-s2*b,y+s2*a+c*b,z_) for a,b,z_ in V]; W_,D_=w_/2,d_/2; rh=d_*.30
    mesh('nb',rot([(-W_,-D_,0),(W_,-D_,0),(W_,D_,0),(-W_,D_,0),(-W_,-D_,h_),(W_,-D_,h_),(W_,D_,h_),(-W_,D_,h_),(-W_,0,h_+rh),(W_,0,h_+rh)]),[(0,1,5,4),(1,2,6,9,5),(2,3,7,6),(3,0,4,8,7)],M[mt])
    e=.45; k=rh*(D_+e)/D_
    for o in(0,-.12): mesh('nr',rot([(-W_-e,-D_-e,h_+rh-k+o+.1),(W_+e,-D_-e,h_+rh-k+o+.1),(W_+e,0,h_+rh+o+.1),(-W_-e,0,h_+rh+o+.1),(W_+e,D_+e,h_+rh-k+o+.1),(-W_-e,D_+e,h_+rh-k+o+.1)]),[(0,1,2,3),(3,2,4,5)],M['tile' if o==0 else 'inwall'])
    for sy in(-1,1):
        for q in np.linspace(-W_+1.6,W_-1.6,max(2,int(w_/3.2))):
            for zz in ([1.0] if h_<4 else [1.0,3.9]):
                for (g_,m_,yo) in((.08,'inwall',.02),(0,'frame',.035)): mesh('nw',rot([(q-.7-g_,sy*(D_+yo),zz-g_),(q+.7+g_,sy*(D_+yo),zz-g_),(q+.7+g_,sy*(D_+yo),zz+1.3+g_),(q-.7-g_,sy*(D_+yo),zz+1.3+g_)]),[(0,1,2,3)],M[m_])
neighbour(5,-36,.05,15,9,5.6,'stucco'); neighbour(-17,-38,-.12,14,9,3.2,'brick'); neighbour(-27,-6,1.62,14,9,3.1,'stucco'); neighbour(-27,14,1.5,13,9,5.6,'brick'); neighbour(27,-14,1.55,14,9,5.6,'stucco'); neighbour(27,6,1.6,13,9,3.2,'brick')
for s_ in(hs,fr,cl,rf,lm,iw,ifl,sf,cu,ar): s_.build()
# ================= TREES (always there, beyond the fence)
R=random.Random(8)
for (a,w,x,y,s_,r_) in [('island_tree_01','island_tree_01_LOD1',-10.4,3,1.35,0),('island_tree_01','island_tree_01_LOD1',10.6,-1,1.3,2),('island_tree_01','island_tree_01_LOD1',10.2,7,1.55,4),('tree_small_02','tree_small_02_LOD1',9.7,-7.5,1.25,2.5),('jacaranda_tree','jacaranda_tree_LOD1',-9.5,27,.62,1),('jacaranda_tree','jacaranda_tree_LOD1',8.5,29,.70,3.5),('island_tree_01','island_tree_01_LOD1',-10.8,9.5,1.6,5),('jacaranda_tree','jacaranda_tree_LOD1',0,36,.75,5.2),('jacaranda_tree','jacaranda_tree_LOD1',19,14,.5,2),('jacaranda_tree','jacaranda_tree_LOD1',-19,12,.5,2.2)]+[('island_tree_01','island_tree_01_LOD1',sx*(12.6+(k%2)*1.7),-14+k*3.1,1.25+.12*(k%3),k*1.3+sx) for k in range(9) for sx in(-1,1) if sx>0 or k>4]+[('tree_small_02','tree_small_02_LOD1',9.6,13.5,1.3,1.)]+[('island_tree_01','island_tree_01_LOD1',x_,y_,s1,x_*2.1) for x_,y_,s1 in [(-9.5,-21.5,1.35),(-.3,-22.6,1.5),(4.2,-20.8,1.15),(8.4,-22.5,1.5),(12.5,-20,1.4),(-13,-26,1.5),(1.8,-27,1.7),(-6,-28.5,1.6),(-17,2,1.5),(-15.5,7,1.6),(-12.5,-1.5,1.2),(17,-6,1.5),(17,3,1.6),(18,10,1.5)]]+[('jacaranda_tree','jacaranda_tree_LOD1',38*math.cos(a_)*(1+.12*(i%3)),-4+38*math.sin(a_)*(1+.12*(i%3)),.62+.09*(i%4),i*1.7) for i,a_ in enumerate(np.linspace(0,6.283,34,endpoint=False)) if not 3.45<a_<4.05]+[('jacaranda_tree','jacaranda_tree_LOD1',52*math.cos(a_),-2+50*math.sin(a_),.66,a_*9) for a_ in np.linspace(3.35,4.15,9)]+[('island_tree_01','island_tree_01_LOD1',x_,y_,s1,x_*2.1) for x_,y_,s1 in [(-10.2,-3.6,.62),(-10.6,-7.2,.68),(-10.0,-10.6,.6),(-13.8,-5.2,.8),(-14.5,-9.8,.85),(-10.5,-14.5,.75)]]: put(a,w,(x,y,-.05),s_,r_)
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
for i,(x_,y_) in enumerate([(6.9,-16.9),(5.6,-17.0),(3.9,-16.95),(1.6,-17.05),(.4,-16.9),(-7.0,-16.6),(-7.0,-14.4),(6.95,-14.8),(6.95,-12.1)]): put('shrub_02',['shrub_02_d_LOD0','shrub_02_b_LOD0','shrub_02_c_LOD0'][i%3],(x_,y_,0),1.5+.35*math.sin(i*2.3),i*1.9)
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
def tube(P,r_=.018):
    P=np.array(P,float); T_=np.linspace(0,1,len(P)); cs=CubicSpline(T_,P); q=cs(np.linspace(0,1,14)); return [cyl(a,b,r_,8) for a,b in zip(q[:-1],q[1:])]
part('hoses',tube([(.1,.16,.25),(.75,.17,.85),(1.6,.17,1.0),(2.5,.17,.5),(2.8,.17,.15)])+tube([(.1,.20,.2),(.75,.20,.80),(1.6,.20,.95),(2.4,.20,.46)])+tube([(.0,-.16,.2),(.7,-.17,.83),(1.55,-.17,.98),(2.0,-.17,.75)]),'rubber',boom)
part('pins',[cyl((x_,-.17,z_),(x_,.17,z_),.055,16) for x_,z_ in((0,0),(1.45,.80),(1.3,.38),(2.74,0))],'steel',boom); part('pins2',[cyl((x_,-.14,z_),(x_,.14,z_),.05,16) for x_,z_ in((-.38,.10),(0,.03),(.15,.22),(1.35,.16),(1.55,0))],'steel',stick)
part('stripe',[box((1.75,-.122,.52),(.55,.004,.13),.001),box((1.75,.122,.52),(.55,.004,.13),.001)],'rubber',boom)
part('louvre',[box((-1.0+k*.075,-.895,.72),(.035,.012,.42),.003) for k in range(6)]+[box((-1.0+k*.075,.895,.72),(.035,.012,.42),.003) for k in range(6)]+[box((-1.505,0,.40+k*.07),(.012,1.1,.03),.003) for k in range(6)],'rubber',slew)
part('rails',tube([(.85,-.80,.62),(.85,-.80,1.05),(.45,-.80,1.12),(-.1,-.80,1.1),(-.15,-.80,.9)],.016)+tube([(.86,.94,.7),(.80,.96,1.2),(.66,.96,1.65)],.014)+[box((.86,.98,1.55),(.03,.16,.26),.01),box((.86,-.86,1.12),(.03,.16,.22),.01)]+[cyl((.70,yy_,2.0),(.76,yy_,2.0),.06,14) for yy_ in(.1,.75)],'rubber',slew)
part('opv',[box((.0,.42,1.14),(.24,.42,.52),.1),box((.22,.20,1.12),(.42,.11,.11),.05),box((.22,.64,1.12),(.42,.11,.11),.05)],'vest',slew); part('oph',[cyl((0,.42,1.40),(0,.42,1.60),.085,14)],'skin',slew); part('oplid',[cyl((0,.42,1.56),(0,.42,1.70),.135,18,.09)],'pvc2',slew)
part('spr',[cyl((x_,sx*.8-.19,z_),(x_,sx*.8+.19,z_),r_,18) for sx in(-1,1) for x_,z_,r_ in [(-1.05,.33,.12),(1.05,.33,.12)]+[(q,.13,.085) for q in np.linspace(-.75,.75,6)]],'steel',root)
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
    if not 1.6<t<6.35: return
    y=float(PchipInterpolator([1.75,2.65,2.95,4.75,5.15,6.2],[-19,3.0,2.6,-3.2,-4.0,-19])(t)); root.location=(-4.05,y,-.05*S(t,2.2,2.6)); root.rotation_euler=(0,0,math.pi/2)
    work=S(t,2.7,2.95)*(1-S(t,4.8,5.05)); c=((t-2.85)/1.38)%1.0
    K=[0,.12,.24,.58,.66,.96,1.]
    f=lambda v:float(PchipInterpolator(K,v)(c)); prog=np.clip((t-2.9)/1.9,0,1)
    dig=-.35-1.75*min(1,.35+prog)
    sl=f([-90,-90,-90,68,82,-60,-90]); r=f([4.45,3.9,3.0,3.1,3.4,3.9,4.45]); z=f([-.4,dig+.5,dig*.45+.9,1.75,1.9,1.3,-.4]); cu=f([-20,-75,-150,-150,-35,-20,-20]); fill=(c>.14)&(c<.62)
    slew.rotation_euler=(0,0,math.radians(lerp(0,sl,work))); arm(lerp(2.9,r,work),lerp(1.1,z,work),math.radians(lerp(-120,cu,work))); dirtb.hide_render=bool(not(fill and work>.5))
for o in bpy.data.objects:
    p=o
    while p.parent: p=p.parent
    if p is root and o.type=='MESH': o['ex']=1
# ================= LIGHT
sun=bpy.data.lights.new('sun','SUN'); sun.angle=math.radians(.55); suno=link(bpy.data.objects.new('sun',sun))
w=NT('w',True); sc.world=w.m; tc=w.n('ShaderNodeTexCoord').outputs['Generated']
def env(f,key):
    mp=w.n('ShaderNodeMapping',{'Vector':tc}); mp.name=key; e=w.n('ShaderNodeTexEnvironment',{'Vector':mp.outputs[0]}); e.image=bpy.data.images.load(f); q=w.n('ShaderNodeVectorMath',operation='MINIMUM'); w.set(q.inputs[0],e.outputs[0]); q.inputs[1].default_value=(6,6,6); return q.outputs[0],mp
e1,mp1=env(f'{A}/kloofendal_48d_partly_cloudy_puresky.hdr','m1'); e2,mp2=env(f'{A}/qwantani_sunset_puresky.hdr','m2')
bg=w.n('ShaderNodeBackground',{0:w.mix(drv(w,'eve'),e1,e2),1:drv(w,'sky',1.)}); o_=w.n('ShaderNodeOutputWorld',{0:bg.outputs[0]}); sc.world.cycles.sampling_method='MANUAL'; sc.world.cycles.sample_map_resolution=512
# ================= CAMERA: one spline, no cuts
CT=[0,1.8,3.7,5.7,7.7,9.7,11.6,13.4,15]
CP=np.array([(.7,8.9,.42),(2.5,7.7,1.35),(5.3,4.0,3.5),(5.9,-2.4,5.3),(3.9,-8.5,6.2),(-.6,-11.2,5.0),(-3.9,-9.7,3.0),(-2.7,-7.7,1.7),(.2,-6.1,1.0)])
CL=np.array([(-1.1,-6,.95),(-2.4,-4,.6),(-3.0,-1.2,-.1),(-1.0,-.2,-.9),(-.1,.3,-.8),(.05,1.0,-.5),(.1,1.7,0.),(.0,3.0,.35),(-.1,4.6,.75)])
cam=bpy.data.cameras.new('cam'); cam.sensor_fit='VERTICAL'; cam.sensor_height=36; cam.lens=24; cam.clip_end=400; camo=link(bpy.data.objects.new('cam',cam)); sc.camera=camo
ps=CubicSpline(CT,CP,bc_type=((1,(.35,-.35,.12)),(1,(.45,.32,-.08)))); ls=CubicSpline(CT,CL,bc_type=((1,(-.1,.5,-.1)),(1,(.03,.3,.05))))
cam.dof.use_dof=True; cam.dof.aperture_fstop=3.5
def camera(t):
    p,l=Vector(ps(t)),Vector(ls(t)); camo.location=p; camo.rotation_mode='QUATERNION'; _w=lambda f,a,b: math.radians(a)*(math.sin(t*f+b)+.5*math.sin(t*f*2.3+b*3)); camo.rotation_quaternion=(l-p).to_track_quat('-Z','Y')@Euler((_w(2.1,.10,.4),_w(1.7,.10,2.),_w(1.3,.12,1.))).to_quaternion(); cam.dof.focus_distance=max(2.4,(l-p).length*lerp(.36,.8,S(t,0,2.4)))
# ================= UPDATE
FILL=(10.45,12.0)
def update(t):
    camera(t); z=ground(t); lawn(t,z); clod(t,z); excav(t)
    setv('line',max(-.01,(t-.9)/1.0)); setv('time',t)
    setv('conc',lerp(PY1+1.9,PY0-1.6,np.clip((t-6.35)/1.25,0,1)) if t>6.3 else 99); shell.hide_render=bool(t<6.3); pour(lerp(PY1+1.9,PY0-1.8,np.clip((t-6.35)/1.25,0,1)) if t>6.3 else 99)
    setv('plast',lerp(PY1+1.4,PY0-1.4,np.clip((t-9.6)/.8,0,1)) if t>9.55 else 99)
    p=np.clip((t-FILL[0])/(FILL[1]-FILL[0]),0,1); wz=lerp(-2.0,WATER,p**.8); wat.location.z=wz; wat.hide_render=bool(p<=0); setv('water',wz if p>0 else -9); setv('wdist',lerp(.06,.028,S(t,11.5,13)))
    setv('caust',.70*(1-.80*S(t,11.9,13.8)))
    spaw.hide_render=bool(t<11.2); sand.hide_render=bool(t<8.06); SANDF.outputs[0].default_value=float(np.interp(t,[8.06,8.55,9.12],[11.2,-2.4,-8.6])); mulch.location.z=lerp(-.12,0,S(t,9.8,10.3)); mulch.hide_render=bool(t<9.8)
    fl=S(t,11.9,12.4); setv('fall',fl); [setattr(o,'hide_render',bool(fl<=0)) for o in falls]
    for s_ in st: s_.update(t)
    # pavers leave their pallets as the deck is laid
    n=stack.V.shape[0]//STN; left=1-np.clip((t-8.75)/1.35,0,1)
    if t>7.35:
        k=np.arange(n); half=n//2; lvl=(k%half)/half; vis=np.repeat((lvl<left)&(t>7.35),STN); co=stack.V.copy(); pe=float(ease((t-7.35)/.2)); co[:,2]+=.8*(1-pe); co[~vis]=stack.C[~vis]; stack.o.data.vertices.foreach_set('co',co.astype('f').ravel()); stack.o.data.update()
    pal.o.hide_render=bool(t<7.3 or t>10.25); pv.o.hide_render=bool(t<5.2 or t>9.12); PIPEF.outputs[0].default_value=SANDF.outputs[0].default_value
    for o,t0,d,s_,z0 in GROW:
        q=float(np.clip((t-t0)/d,0,1)); o.hide_render=bool(q<=0); e=1-(1-q)**3; e*=1+.10*math.sin(q*math.pi); o.scale=(max(e,.01)*s_,)*3
    # sun sweeps from late morning to golden hour
    ev=S(t,9.5,14.6); az=math.radians(np.interp(t,[0,15],[-38,-108])); el=math.radians(lerp(np.interp(t,[0,10],[47,44]),21,ev))
    az=math.radians(lerp(np.interp(t,[0,9.5],[42,-28]),-62,ev))   # from camera-right to low left
    d=Vector((math.sin(az)*math.cos(el),-math.cos(az)*math.cos(el),math.sin(el))); suno.rotation_mode='QUATERNION'; suno.rotation_quaternion=d.to_track_quat('Z','Y')
    sun.energy=lerp(5.6,7.0,ev); c0=np.array([1,.95,.88]);c1=np.array([1,.52,.22]); sun.color=c0+(c1-c0)*ev
    setv('eve',ev); setv('sky',lerp(.72,.8,ev)); mp1.inputs['Rotation'].default_value=(0,0,.6+t*.035); mp2.inputs['Rotation'].default_value=(0,0,EVROT+t*.02)
    L=S(t,12.3,14.2); setv('lamp',lerp(1.5,16,L)); setv('plight',7*L)
    for o in PLO: o.hide_render=bool(t<9.9)
    for l in PLT: l.energy=5.5*L
    LIN[0].energy=lerp(60,240,L); LIN[1].energy=70*L; LIN[2].energy=lerp(20,110,L)
EVROT=2.2
def setup(res=1080,spp=32):
    r=sc.render; r.engine='CYCLES'; r.resolution_x=res; r.resolution_y=res*16//9; r.resolution_percentage=100; c=sc.cycles; c.device='CPU'; c.samples=spp; c.use_adaptive_sampling=True; c.adaptive_threshold=.03
    c.use_denoising=True; c.denoiser='OPENIMAGEDENOISE'; c.denoising_input_passes='RGB_ALBEDO_NORMAL'; c.denoising_prefilter='ACCURATE'
    c.max_bounces=9; c.diffuse_bounces=3; c.glossy_bounces=4; c.transmission_bounces=6; c.transparent_max_bounces=24; c.caustics_reflective=False; c.caustics_refractive=False; c.sample_clamp_indirect=6; c.sample_clamp_direct=0; c.blur_glossy=.5
    c.use_light_tree=True; r.use_persistent_data=True; r.threads_mode='AUTO'; c.debug_use_spatial_splits=False
    sc.view_settings.view_transform='AgX'; sc.view_settings.look='AgX - Medium High Contrast'; sc.view_settings.exposure=.35; r.image_settings.file_format='PNG'; r.image_settings.color_mode='RGB'; r.image_settings.compression=15

BLUR=[camo]+[o for o in bpy.data.objects if o in (root,slew,boom,stick,bucket) or any(o in q for q in cyls)]
for q_ in cyls:
    for o in q_: o.rotation_mode='QUATERNION'
def frame(t,sh=.4):
    sc.view_settings.exposure=.35+.5*S(t,2.1,3.4)*(1-S(t,8.0,9.2))
    '''one frame with real shutter blur on the camera and the machine (180 degree shutter)'''
    r=sc.render; r.use_motion_blur=True; r.motion_blur_shutter=sh; F=100; h=sh/2; K=[]
    for o in BLUR: o.animation_data_clear()
    for d in(-h,h):
        x=max(0,t+d/FPS); camera(x); excav(max(0,t+.4*d/FPS)); K.append([(o.location.copy(),(o.rotation_quaternion if o.rotation_mode=='QUATERNION' else o.rotation_euler).copy(),o.scale.copy()) for o in BLUR])
    update(t)
    for d,k in((-h,K[0]),(h,K[1])):
        for n_,(o,(l,q,z)) in enumerate(zip(BLUR,k)):
            o.location=l; o.scale=z; o.keyframe_insert('location',frame=F+d); o.keyframe_insert('scale',frame=F+d)
            if o.rotation_mode=='QUATERNION':
                if d>0 and q.dot(K[0][n_][1])<0: q=-q
                o.rotation_quaternion=q; o.keyframe_insert('rotation_quaternion',frame=F+d)
            else: o.rotation_euler=q; o.keyframe_insert('rotation_euler',frame=F+d)
    sc.frame_set(F)
