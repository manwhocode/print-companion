import { Mesh, packProject, limits, type Material, type Model } from './calibrationModel'
import masters from './calibrationMeshes.json'

export type CheckKind = 'quality'|'xyz'|'ironing'
export interface Settings {
  kind:CheckKind; layer?:number; highFlow?:boolean; tool:number; material:Material; edge:number
  speed:number; speedEnd:number; speedStep:number; flow:number; flowEnd:number; flowStep:number
}
export function range (start:number,end:number,step:number,limit:number) {
  if(![start,end,step].every(Number.isInteger) || start<1 || end>limit || end<=start ||
     step<1 || (end-start)%step!==0 || (end-start)/step>9) return []
  return Array.from({length:1+(end-start)/step},(_,i)=>start+i*step)
}

function fromMaster (kind:CheckKind,x=0,y=0,z=0,sx=1,sy=sx,sz=sx) {
  const mesh=new Mesh()
  const master=masters[kind]
  const ids=master.v.map(([a,b,c])=>mesh.vertex(+(x+a*sx).toFixed(5),+(y+b*sy).toFixed(5),+(z+c*sz).toFixed(5)))
  master.f.forEach(([a,b,c])=>mesh.tri(ids[a],ids[b],ids[c]))
  return mesh.xml()
}

// Four millimetre cylindrical gauge, resting on a wider handle.
function gauge () {
  const m=new Mesh()
  const ring=(r:number,z:number)=>Array.from({length:64},(_,i)=>
    m.vertex(+(r*Math.cos(i*Math.PI/32)).toFixed(5),+(r*Math.sin(i*Math.PI/32)).toFixed(5),z))
  const rings=[ring(5,0),ring(5,2),ring(2,2),ring(2,10)]
  for(let i=0;i<64;i++) {
    const j=(i+1)%64
    m.tri(m.vertex(0,0,0),rings[0][j],rings[0][i])
    for(let k=0;k<3;k++) {
      const a=rings[k],b=rings[k+1]
      m.quad(a[i],a[j],b[j],b[i])
    }
    m.tri(m.vertex(0,0,10),rings[3][i],rings[3][j])
  }
  return m.xml()
}

// Raised seven-segment digits live outside the ironed areas on the same base.
function labels (speeds:number[],flows:number[],x:number,y:number,plate:number,layer:number) {
  const m=new Mesh()
  const segments=['abcdef','bc','abdeg','abcdg','bcfg','acdfg','acdefg','abc','abcdefg','abcdfg']
  function digit (c:string,cx:number,cy:number) {
    for(const seg of segments[Number(c)]) {
      const horiz='adg'.includes(seg)
      const u=cx+(horiz?0:'bc'.includes(seg)?1.45:-1.45)
      const v=cy+(horiz?(seg==='g'?0:seg==='a'?2.9:-2.9):'bf'.includes(seg)?1.45:-1.45)
      const w=horiz?1.05:0.35,h=horiz?0.35:1.05
      const ring=(z:number)=>[[-w,-h],[w,-h],[w,h],[-w,h]].map(([i,j])=>m.vertex(+(u+i).toFixed(3),+(v+j).toFixed(3),z))
      const a=ring(plate),b=ring(plate+3*layer)
      m.quad(a[3],a[2],a[1],a[0])
      m.quad(b[0],b[1],b[2],b[3])
      a.forEach((v,i)=>m.quad(v,a[(i+1)%4],b[(i+1)%4],b[i]))
    }
  }
  function mark (n:number,u:number,v:number) {
    const s=String(n)
    Array.from(s).forEach((c,i)=>digit(c,u+(i-(s.length-1)/2)*4.6,v))
  }
  speeds.forEach((s,i)=>mark(s,x+18*i,y-15))
  flows.forEach((f,i)=>mark(f,x-15,y+18*i))
  return m.xml()
}

export function checkProject (s:Settings) {
  if(![0,1,2,3].includes(s.tool) || !Object.prototype.hasOwnProperty.call(limits,s.material)) throw Error('settings')
  const main:Model={tool:s.tool,name:'PC-'+s.kind,mesh:'',x:135,y:135}
  if(s.kind==='xyz'){
    if(!Number.isInteger(s.edge)||s.edge<15||s.edge>50) throw Error('edge')
    main.mesh=fromMaster('xyz',0,0,0,s.edge/20)
    main.name+='-'+s.edge+'mm'
    return packProject(s.material,false,[main],{layer_height:'0.16',initial_layer_print_height:'0.16',sparse_infill_density:'30%'},s.highFlow)
  }
  if(s.kind==='quality'){
    main.mesh=fromMaster('quality')
    return packProject(s.material,false,[main,{tool:s.tool,name:'PC-Gauge-4mm',x:195,y:126,mesh:gauge()}],
      {detect_thin_wall:'1',wall_generator:'arachne'},s.highFlow)
  }
  const speeds=range(s.speed,s.speedEnd,s.speedStep,99)
  const flows=range(s.flow,s.flowEnd,s.flowStep,80)
  if (s.kind!=='ironing'|| !speeds.length || !flows.length) throw Error('grid')
  const w=18*speeds.length+16,h=18*flows.length+16
  const x=23-w/2,y=23-h/2
  const layer=(s.layer??20)/100
  if(![0.16,0.2,0.24,0.28].includes(layer))throw Error('layer')
  const plate=0.2+Math.round(0.6/layer)*layer
  const tile=Math.round(1.2/layer)*layer
  main.parts=[
    {name:'Plate',mesh:fromMaster('ironing',0,0,0,w/15,h/15,plate/1.2),params:{}},
    {name:'Scale',mesh:labels(speeds,flows,x,y,plate,layer),params:{}}
  ]
  flows.forEach((f,j)=>speeds.forEach((v,i)=>{
    main.parts!.push({name:'S'+v+'-F'+f,mesh:fromMaster('ironing',x+18*i,y+18*j,plate,1,1,tile/1.2),
      params:{ironing_type:'top',ironing_speed:String(v),ironing_flow:f+'%',ironing_spacing:'0.15'}})
  }))
  return packProject(s.material,false,[main],{layer_height:String(layer),ironing_type:'no ironing',ironing_spacing:'0.15',ironing_angle:'0'})
}
