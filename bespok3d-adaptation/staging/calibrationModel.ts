// Local-only, stored (uncompressed) ZIP for a small OPC/3MF package.
import towerData from './temperatureTower.json'
import stock from './calibrationStock.json'

function zip (files: Record<string,string>) {
  const enc = new TextEncoder()
  const records: Uint8Array<ArrayBuffer>[] = [], directory: Uint8Array<ArrayBuffer>[] = []
  const u16 = (n: number) => [n & 255, (n >>> 8) & 255]
  const u32 = (n: number) => [...u16(n), ...u16(n >>> 16)]
  let offset = 0
  for (const [name,text] of Object.entries(files)) {
    const data = enc.encode(text), path = enc.encode(name)
    let crc = -1
    for (const b of data) {
      crc ^= b
      for (let i=0;i<8;i++) crc = (crc >>> 1) ^ ((crc & 1) ? 0xedb88320 : 0)
    }
    const meta = [20,0,0,0,0,0,0,0,33,0,...u32(~crc),...u32(data.length),...u32(data.length),...u16(path.length),0,0]
    const entry = Uint8Array.from([80,75,3,4,...meta,...path])
    records.push(entry, data)
    directory.push(Uint8Array.from([80,75,1,2,20,0,...meta,...u32(0),...u16(0),...u32(0),...u32(offset),...path]))
    offset += entry.length + data.length
  }
  const count = u16(directory.length)
  return new Blob([...records,...directory, Uint8Array.from([80,75,5,6,...u32(0),...count,...count,
    ...u32(directory.reduce((n,a)=>n+a.length,0)), ...u32(offset),0,0])],{ type:'model/3mf' })
}

export type Kind = 'flow'|'temp'
export type Material = keyof typeof stock.materials
export interface Plan {
  kind: Kind
  tools: number[] // zero based
  material: Material
  start: number
  end: number
  step: number
  fullTemplate?: boolean
  highFlow?: boolean
  offsets?: number[]
}
export const limits = { PLA:[190,240], PETG:[230,270], ASA:[240,280], ABS:[240,280] }

export const towerTemplates = [[180,220],[200,240],[220,250],[230,280],[250,300]]
export function towerRanges(material:Material) {
  const [min,max]=limits[material]
  return towerTemplates.map(([lo,hi])=>({lo,hi,start:Math.min(hi,max),end:Math.max(lo,min)}))
}
export function nativeTower (p:Plan) {
  return p.kind==='temp' && p.step===5 && p.start>p.end && p.start%5===0 && p.tools.every(t=>(p.offsets?.[t]??0)%5===0)
}
function numberedTower (p:Plan,t:number) {
  const mesh=new Mesh()
  for (const b of levels(p)) {
    const value=b.value+(p.offsets?.[t]??0)
    const [vertices,faces]=towerData.modules[String(value) as keyof typeof towerData.modules]
    // Preserve independent closed shells where two numbered blocks touch.
    const first=mesh.ids.size
    vertices.forEach(([x,y,z],i)=>{
      mesh.ids.set(String(first+i),first+i)
      mesh.vertices+='<vertex x="'+x+'" y="'+y+'" z="'+(b.from+z).toFixed(5)+'"/>'
    })
    for (const [a,b,c] of faces)mesh.tri(first+a,first+b,first+c)
  }
  return mesh.xml()
}
export function levels (p: Plan) {
  const flow = p.kind === 'flow'
  const {start,end,step,tools} = p
  if ((!flow && p.kind!=='temp') || !Object.prototype.hasOwnProperty.call(limits,p.material) || (tools.length!==1 && (flow || tools.join()!=="0,1,2,3")) ||
      tools.some(t=>![0,1,2,3].includes(t)) || new Set(tools).size !== tools.length) return []
  const [lo,hi] = flow ? [1,35] : p.fullTemplate && nativeTower(p) && towerTemplates.some(([a,b])=>p.start===b && p.end===a) && tools.every(t=>!p.offsets?.[t]) ? [180,300] : limits[p.material]
  if (!flow && tools.some(t=>{
    const delta=p.offsets?.[t] ?? 0
    return !Number.isInteger(delta) || Math.min(start,end)+delta<lo || Math.max(start,end)+delta>hi
  })) return []
  const n = Math.round(Math.abs(end-start)/step)
  if (![start,end,step].every(x=>Number.isFinite(x) && Number.isInteger(x*(flow?10:1))) ||
      Math.min(start,end)<lo || Math.max(start,end)>hi || step<=0 || (flow && end<=start) ||
      n<1 || n>(flow?79:nativeTower(p)?20:14) || Math.abs(n*step-Math.abs(end-start))>0.00001) return []
  return Array.from({length:n+1},(_,i)=>({
    from:nativeTower(p)?i*10:1+i*(flow?1:8), to:nativeTower(p)?(i+1)*10:1+(i+1)*(flow?1:8),
    value: Math.round((start+Math.sign(end-start)*i*step)*10)/10
  }))
}

export class Mesh {
  ids = new Map<string,number>()
  vertices = ''
  triangles = ''
  vertex (x:number,y:number,z:number) {
    const key=[x,y,z].join(',')
    if (!this.ids.has(key)) {
      this.ids.set(key,this.ids.size)
      this.vertices += '<vertex x="'+x+'" y="'+y+'" z="'+z+'"/>'
    }
    return this.ids.get(key)!
  }
  tri (a:number,b:number,c:number) { this.triangles+='<triangle v1="'+a+'" v2="'+b+'" v3="'+c+'"/>' }
  quad (a:number,b:number,c:number,d:number) { this.tri(a,b,c); this.tri(a,c,d) }
  xml () { return '<mesh><vertices>'+this.vertices+'</vertices><triangles>'+this.triangles+'</triangles></mesh>' }
}

// Solid stadium. The slicer's spiral vase mode produces one uninterrupted wall.
function track (height:number) {
  const m = new Mesh()
  const ring:number[][]=[]
  for (const s of [1,-1]) for (let i=0;i<=48;i++) {
    const angle=Math.PI*(i/48-0.5)
    ring.push([0,height].map(z=>m.vertex(s*(45+Number((14*Math.cos(angle)).toFixed(4))),
      s*Number((14*Math.sin(angle)).toFixed(4)),z)))
  }
  ring.forEach(([a,b],i)=>{
    const [c,d]=ring[(i+1)%ring.length]
    m.quad(a,c,d,b)
    m.tri(m.vertex(0,0,0),c,a)
    m.tri(m.vertex(0,0,height),b,d)
  })
  return m.xml()
}

// Extrude the boundary of a tiled XZ section. No coincident internal faces.
// Each band has two isolated pillars, 16 mm of bridging and a stepped outer edge.
function tower (height:number) {
  const m=new Mesh()
  const xs=[-19,-18,-17,-16,-15,-8,8,15,16,17,18,19]
  const solid=(i:number,z:number)=>{
    if (i<0 || i>=xs.length-1 || z<0 || z>=height) return false
    const x=Math.abs((xs[i]+xs[i+1])/2), row=(z-1)%8
    return z===0 || (row===7 && x<18) || (x>8 && x<15+Math.min(row,3))
  }
  for(let z=0;z<height;z++) for(let i=0;i<xs.length-1;i++) {
    if(!solid(i,z)) continue
    const front=[i,i+1,i+1,i].map((j,k)=>m.vertex(xs[j],-6,z+(k>=2?1:0)))
    const back=[i,i+1,i+1,i].map((j,k)=>m.vertex(xs[j],6,z+(k>=2?1:0)))
    m.quad(front[0],front[1],front[2],front[3])
    m.quad(back[3],back[2],back[1],back[0])
    ;[[0,-1],[1,0],[0,1],[-1,0]].forEach(([dx,dz],k)=>{
      const next=(k+1)%4
      if (!solid(i+dx,z+dz)) m.quad(front[k],back[k],back[next],front[next])
    })
  }
  return m.xml()
}

export const nameFor = (p:Plan,t:number) => ['PC',p.kind,p.material,p.start,p.end,p.step,'T'+t].join('-')
export function project (p:Plan) {
  const steps=levels(p)
  if (!steps.length) throw Error('range')
  const flow=p.kind==='flow', height=steps[steps.length-1].to
  const native=nativeTower(p)
  const mesh=flow?track(height):native?'':tower(height)
  const options:Record<string,string|string[]>={}
  if(native) {
    const temps=[0,1,2,3].map(t=>p.start+(p.tools.includes(t)?(p.offsets?.[t]??0):0))
    Object.assign(options,{brim_type:'outer_only',brim_width:'5',brim_object_gap:'0'})
    // Outside the bundled profile export geometry with stock settings only. Validate the actual slice before applying any steps.
    if(!p.fullTemplate)Object.assign(options,{nozzle_temperature:temps.map(String),nozzle_temperature_initial_layer:temps.map(String)})
  }
  return packProject(p.material,flow,p.tools.map((t,index)=>({
    tool:t, name:nameFor(p,t), mesh:native?numberedTower(p,t):mesh,
    x:p.tools.length===1?135:((index%2)?174:96),
    y:p.tools.length<=2?135:((index<2)?105:165)
  })),options,!!p.highFlow)
}

export interface Model {
  tool:number; name:string; mesh:string; x:number; y:number
  parts?: {name:string;mesh:string;params:Record<string,string>}[]
}

export function packProject (kind:Material,flow:boolean,models:Model[],options:Record<string,string|string[]>={},highFlow=false) {
  const cfg:Record<string,unknown>={...stock.config}
  const colors=['#8DCEFF','#FCB745','#CFAAFF','#52ECC2']
  const material=highFlow?stock.highFlow[kind]:stock.materials[kind]
  if(highFlow)Object.assign(cfg,{nozzle_type:'hardened_steel',nozzle_volume_type:'high_flow'})
  for(const [key,val] of Object.entries(material)) if(Array.isArray(val)) cfg[key]=Array(4).fill(val[0])
  Object.assign(cfg,{
    version:'2.4.2',filament_colour:colors,extruder_colour:colors,
    layer_height:'0.2',initial_layer_print_height:'0.2', enable_support:'0',
    spiral_mode:flow?'1':'0', wall_loops:flow?'1':'2',top_shell_layers:flow?'0':'3',
    bottom_shell_layers:flow?'5':'3',bottom_shell_thickness:'0',top_shell_thickness:'0',
    sparse_infill_density:flow?'0%':'15%', outer_wall_line_width:'0.45',
    enable_prime_tower:new Set(models.map(m=>m.tool)).size>1?'1':'0', print_sequence:'by layer',
    brim_type:'no_brim',skirt_loops:'0', enable_arc_fitting:'0', exclude_object:'1',
    reduce_crossing_wall:'0', wall_generator:'classic',curr_bed_type:'Textured PEI Plate',...options
  })
  const xml='<?xml version="1.0" encoding="UTF-8"?>'
  let objects='',items='',settings='',instances=''
  let partId=models.length
  models.forEach(({tool:t,name,mesh,x,y,parts},index)=>{
    const id=index+1
    let contents=mesh,meta='<part id="'+id+'" subtype="normal_part"><metadata key="name" value="'+name+'"/></part>'
    if(parts) {
      contents='<components>'
      meta=''
      for (const part of parts) {
        partId++
        objects+='<object id="'+partId+'" type="model" name="'+part.name+'">'+part.mesh+'</object>'
        contents+='<component objectid="'+partId+'"/>'
        meta+='<part id="'+partId+'" subtype="normal_part"><metadata key="name" value="'+part.name+'"/>'
        for(const [key,value] of Object.entries(part.params)) meta+='<metadata key="'+key+'" value="'+value+'"/>'
        meta+='</part>'
      }
      contents+='</components>'
    }
    objects+='<object id="'+id+'" type="model" name="'+name+'">'+contents+'</object>'
    items+='<item objectid="'+id+'" transform="1 0 0 0 1 0 0 0 1 '+x+' '+y+' 0" printable="1"/>'
    settings+='<object id="'+id+'"><metadata key="name" value="'+name+'"/><metadata key="extruder" value="'+(t+1)+'"/>'+meta+'</object>'
    instances+='<model_instance><metadata key="object_id" value="'+id+'"/><metadata key="instance_id" value="0"/><metadata key="identify_id" value="'+id+'"/></model_instance>'
  })
  return zip({
    '[Content_Types].xml':xml+'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/><Default Extension="config" ContentType="application/octet-stream"/></Types>',
    '_rels/.rels':xml+'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>',
    '3D/3dmodel.model':xml+'<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02"><metadata name="Application">Snapmaker_Orca-2.4.2</metadata><metadata name="Snapmaker_Orca:3mfVersion">1</metadata><resources>'+objects+'</resources><build>'+items+'</build></model>',
    'Metadata/model_settings.config':xml+'<config>'+settings+'<plate><metadata key="plater_id" value="1"/><metadata key="plater_name" value="Print Companion"/>'+instances+'</plate></config>',
    'Metadata/project_settings.config':JSON.stringify(cfg,null,2)
  })
}
