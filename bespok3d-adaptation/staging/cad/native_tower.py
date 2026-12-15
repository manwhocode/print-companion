"""Extract full 10-mm modules of Snapmaker Orca's numbered temperature tower."""
from pathlib import Path
import numpy as np
import json, hashlib
source=Path('C:/Program Files/Snapmaker_Orca/resources/calib/temperature_tower/temperature_tower.stl')
raw=source.read_bytes()
v=np.frombuffer(raw,dtype='3f4,(3,3)f4,u2',offset=84)['f1'].copy()
v-=v.min(axis=(0,1))
assert np.allclose(v.max(axis=(0,1)),[44.48766,10,370])
modules={}
for temp in range(180,301,5):
    z=(350-temp)*2
    lo,hi=v[:,:,2].min(1),v[:,:,2].max(1)
    normal=np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0])[:,2]
    selected=(lo>=z)&(hi<=z+10)&((hi>z)|(normal<0))&((lo<z+10)|(normal>0))
    tri=v[selected].astype(float)
    tri-=[22.24383,5,z]
    verts,f=np.unique(tri.reshape(-1,3).round(5),axis=0,return_inverse=True)
    faces=f.reshape(-1,3)
    edges=np.vstack([faces[:,[i,(i+1)%3]] for i in range(3)])
    _,counts=np.unique(np.sort(edges,axis=1),axis=0,return_counts=True)
    assert (counts==2).all() and len(np.unique(edges,axis=0))==len(edges),temp
    modules[temp]=[verts.tolist(),faces.tolist()]
out=Path(__file__).resolve().parents[1]/'temperatureTower.json'
out.write_text(json.dumps({'source':hashlib.sha256(raw).hexdigest(),'modules':modules},separators=(',',':')))
print(len(modules),out.stat().st_size)