// Transform only a slice of this exact model. No printer connection or command execution.
import { nativeTower, levels, nameFor, type Plan } from './calibrationModel'

export function calibrate (input:string, p:Plan) {
  const bands=levels(p)
  const flow=p.kind==='flow'
  const check=(ok:boolean)=>{ if(!ok) throw Error('slice') }
  check(!!bands.length && input.length<(p.fullTemplate?64:32)*1024*1024 && !input.includes('; PC_CALIBRATED'))
  const meta=(key:string)=>new RegExp('^; '+key+' = (.+)$','m').exec(input)?.[1]?.trim() || ''
  const list=(key:string)=>meta(key).split(/[,;]/)
  const at=(key:string,t:number)=>Number(list(key)[t]??list(key)[0])
  check(meta('printer_model')==='Snapmaker U1' && meta('print_sequence')==='by layer' &&
    meta('spiral_mode')===(flow?'1':'0') && meta('use_relative_e_distances')==='1' &&
    Number(meta('layer_height'))===0.2 && Number(meta('initial_layer_print_height'))===0.2)
  const temps=new Map<number,number[]>()
  for (const t of p.tools) {
    check(list('filament_type')[t]===p.material && at('nozzle_diameter',t)===0.4 && at('filament_diameter',t)===1.75)
    if(!flow) {
      const values=bands.map(b=>b.value+(p.offsets?.[t]??0))
      check(values.every(v=>v>=at('nozzle_temperature_range_low',t) && v<=at('nozzle_temperature_range_high',t)))
      if(p.fullTemplate) check(at('nozzle_temperature_initial_layer',t)===values[0] && at('nozzle_temperature',t)===values[0])
      temps.set(t,values)
    }
  }
  // For a rounded 0.45 x 0.20 bead, compensate for the selected filament's extrusion multiplier.
  const ratio=at('filament_flow_ratio',p.tools[0]) * Number(meta('print_flow_ratio') || '1')
  const area=(0.2*(0.45-0.2)+Math.PI*0.01)*ratio
  if (flow) check(Number(meta('outer_wall_line_width'))===0.45 && ratio>=0.9 && ratio<=1.1 &&
    p.end/area<=420 && !/^(?:G[23]|M22[01])\s/m.test(input))
  const lines=input.split(/\r?\n/)
  let tool=-1, layer=0, step=-1, object=false, done=false, started=false, passes=0, spiralMoves=0
  const height=bands[bands.length-1].to
  const seen=new Set<number>()
  const visited=new Set<number>()
  const settled=new Set<number>()
  const verifyLayer=()=>{
    if(layer>0) check(seen.size===p.tools.length && (!flow || layer<=5 || spiralMoves>=2))
    spiralMoves=0
    seen.clear()
  }
  for (let i=0;i<lines.length;i++) {
    const line=lines[i]
    if (line.startsWith('PRINT_START')) { check(!started); started=true }
    if (/^PRINT_END\b/.test(line)) { check(!done && started); verifyLayer(); done=true; continue }
    if (done) { check(!/^;Z:|^; printing object /.test(line)); continue }
    const switchTo=/^T(\d+)\b/.exec(line)
    if (switchTo) tool=Number(switchTo[1])
    if (line.startsWith(';Z:')) {
      check(started && p.tools.includes(tool))
      verifyLayer()
      const z=Number(line.slice(3))
      layer++
      // In vase mode the slicer may add one final taper pass at the same Z.
      check(Math.abs(z-Math.min(layer/5,height))<0.001 && layer<=height*5+(flow?1:0))
      object=false
      const next=!nativeTower(p) && z<=1?-1:bands.findIndex(b=>z<=b.to+0.001)
      if (next!==step) {
        step=next
        settled.clear()
        check(step>=0)
        visited.add(step)
        const label=flow?bands[step].value+' mm3/s':p.tools.map(t=>'T'+t+' '+temps.get(t)![step]+'C').join(' ')
        lines[i]+='\n; PC_BAND '+(step+1)+' '+label
        // Previous layer may end on the same head that begins the new band.
        if(!flow) lines[i]+='\nM104 T'+tool+' S'+temps.get(tool)![step]
      }
      continue
    }
    if (!layer) continue
    if (/^; (?:start )?printing object /.test(line)) {
      check(p.tools.includes(tool) && line.split(' id:')[0].endsWith(' '+nameFor(p,tool)) && / copy 0\s*$/.test(line))
      seen.add(tool)
      object=true
    }
    if (line.startsWith('; stop printing object') || line.startsWith('EXCLUDE_OBJECT_END')) object=false
    if (step<0) continue
    if (!flow) {
      // Preserve cooldown and shutdown. Replace slicer preheat and tool-change restores too.
      if (/^M10[49]\s/.test(line)) {
        const cmd=line.split(';')[0]
        const target=Number(/\bT(\d+)\b/.exec(cmd)?.[1]??tool)
        const set=/\bS(\d+(?:\.\d+)?)\b/.exec(cmd)
        check(!!set)
        if (Number(set![1])>=170) {
          check(temps.has(target))
          lines[i]=line.replace(set![0],'S'+temps.get(target)![step])
          if (cmd.startsWith('M109')) settled.add(target)
        } else settled.delete(target)
      }
      if (object && /^EXCLUDE_OBJECT_START\b/.test(line)) {
        // The U1 tool-change macro normally waited already. A head that stays
        // active across the boundary only needs a wait once, not on every layer.
        if (!settled.has(tool)) lines[i]+='\nM109 T'+tool+' S'+temps.get(tool)![step]
        settled.add(tool)
        passes++
      }
    } else if (object && /^G1\s/.test(line) && /\b[XY]/.test(line) && /\bE[.\d]/.test(line)) {
      const feed=Math.round(60*bands[step].value/area)
      const parts=line.split(';')
      parts[0]=parts[0].replace(/\sF[.\d]+/g,'').trimEnd()+' F'+feed
      lines[i]=parts.join(';')
      spiralMoves++
    }
  }
  check(done && layer>=height*5 && visited.size===bands.length)
  if (!flow) check(passes===(height*5-(nativeTower(p)?0:5))*p.tools.length)
  return '; PC_CALIBRATED '+p.kind+'\n'+lines.join('\n')
}
