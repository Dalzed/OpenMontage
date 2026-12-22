"""downloads the CC0 Poly Haven assets the scene needs into /tmp/pool/a (C:\\tmp\\pool\\a on Windows). Safe to re-run."""
import json,subprocess,os
from concurrent.futures import ThreadPoolExecutor as P
A='/tmp/pool/a'
def cu(u): return subprocess.run(['curl','-sfL','--retry','3',u],capture_output=True).stdout
def get(u,p):
    os.makedirs(os.path.dirname(p),exist_ok=True)
    if not os.path.exists(p) or os.path.getsize(p)==0:
        if subprocess.run(['curl','-sfL','--retry','3','-o',p,u]).returncode: print('FAIL',u)
def model(n):
    b=json.loads(cu(f'https://api.polyhaven.com/files/{n}'))['blend']; b=(b.get(RM) or b[min(b)])['blend']
    return [(b['url'],f'{A}/{n}/{n}.blend')]+[(v['url'],f'{A}/{n}/{k}') for k,v in b['include'].items()]
def tex(n):
    j=json.loads(cu(f'https://api.polyhaven.com/files/{n}')); return [(j[k][RT if RT in j[k] else '2k']['jpg']['url'],f'{A}/tex/{n}_{s}.jpg') for k,s in (('Diffuse','diff'),('nor_gl','nor'),('Rough','rough'),('Displacement','disp')) if k in j]
def hdr(n):
    j=json.loads(cu(f'https://api.polyhaven.com/files/{n}'))['hdri']; return [(j[RH if RH in j else '4k']['hdr']['url'],f'{A}/{n}.hdr')]
RM=os.environ.get('RM','1k'); RT=os.environ.get('RT','2k'); RH=os.environ.get('RH','4k')
M='grass_medium_02 shrub_02 island_tree_01 jacaranda_tree tree_small_02 outdoor_table_chair_set_01 fern_02 pachira_aquatica_01 flower_empodium namaqualand_boulder_02 rock_moss_set_01'.split()
TX='leafy_grass brown_mud_dry farm_soil gravel_floor rough_concrete concrete_floor_02 stone_tiles_02 white_stucco weathered_brown_planks raw_wooden_floor_01 grey_roof_tiles_02 excavated_soil_wall fabric_pattern_05'.split()
H='kloofendal_48d_partly_cloudy_puresky qwantani_sunset_puresky'.split()
if __name__=='__main__':
    import shutil; jobs=[]
    with P(10) as p:
        for r in list(p.map(model,M))+list(p.map(tex,TX))+list(p.map(hdr,H)): jobs+=r
        list(p.map(lambda a:get(*a),jobs))
    for k in('diff','rough','disp'):
        if not os.path.exists(f'{A}/tex/fabric_pattern_05_{k}.jpg'): shutil.copy(f'{A}/tex/white_stucco_{k}.jpg',f'{A}/tex/fabric_pattern_05_{k}.jpg')
    print('assets ok',len(jobs))
