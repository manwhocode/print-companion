<template>
  <div class="pc-lab">
    <flow-history v-if="flow"/>
    <div class="lab-grid two nozzle-choice">
      <button type="button" :aria-pressed="!highFlow" @click="selectNozzle(false)">Standard</button>
      <button type="button" :aria-pressed="highFlow" @click="selectNozzle(true)">High Flow</button>
    </div>
    <div class="lab-lead">
      <img v-if="flow && flowHeight===40" src="./flow-40.png" alt="SpeedTestStructure"/>
      <img v-else-if="flow && flowHeight===30" src="./flow-30.png" alt="SpeedTestStructure"/>
      <img v-else-if="flow && flowHeight===20" src="./flow-20.png" alt="SpeedTestStructure"/>
      <img v-else-if="flow" src="./flow-15.png" alt="SpeedTestStructure"/>
      <svg v-else viewBox="0 0 120 74" aria-hidden="true">
        <g v-for="(n,i) in plan.tools" :key="n" :transform="'translate('+(i*29+2)+' 2)'" :fill="colors[n]">
          <g :transform="'scale(1 '+5/(bands.length||1)+')'"><path v-for="j in (bands.length||1)" :key="j" :transform="'translate(0 '+(j*10-10)+')'" d="M1 0h25v2h-1v8h-6V2H8v8H2V2H1Z" :opacity="1-j*0.035"/></g>
          <path d="M0 50h27v3H0Z"/><text x="13" y="68" text-anchor="middle" font-size="12">{{ n+1 }}</text>
        </g>
      </svg>
      <div><strong v-if="flow">SpeedTestStructure · Snapmaker Orca</strong>
        <div>{{ flow && highFlow ? l.hfGuide : flow?l.flow:l.tower }}</div><small>U1 · Ø 0.4 mm · 1.75 mm · {{ flow ? '0.32' : '0.20' }} mm</small></div>
    </div>
    <div v-if="!flow" class="lab-grid two">
      <label>{{ $u1t('Материал') }}<select v-model="plan.material" @change="preset"><option v-for="m in materials" :key="m">{{ m }}</option></select></label>
      <div class="lab-range">{{ unit }}<b>{{ plan.start }} → {{ plan.end }}</b></div>
    </div>
    <div v-if="!flow" class="native-flow lab-grid two tower-mode">
      <button type="button" :aria-pressed="!quad" @click="setQuad(false)">{{ l.single }}</button>
      <button type="button" :aria-pressed="quad" @click="setQuad(true)">{{ l.four }} · H1–H4</button>
    </div>
    <div class="lab-tools">
      <button :disabled="quad" v-for="n in 4" :key="n" type="button" :aria-pressed="plan.tools.includes(n-1)" @click="toggle(n-1)">
        <span :style="{background: colors[n-1]}"></span>{{ n }}
        <small>{{ heads[n-1]?.material || '—' }}</small>
      </button>
    </div>
    <div class="lab-filament" :class="{'flow-filament':flow}" aria-live="polite">
      <div v-for="t in plan.tools" :key="t"><i :style="{background:colors[t]}"></i>{{ filamentLabel(t) }}</div>
      <span v-if="flow && !mismatch" class="lab-range">{{ plan.start }}–{{ plan.end }} {{ unit }}</span>
    </div>
    <section v-if="!flow" class="pack-manager">
      <small>{{ quad ? l.quadHelp : needsPack ? l.optional : l.included }}</small>
      <template v-if="needsPack">
        <button type="button" class="get-pack" :disabled="packBusy" @click="manage(installed?'remove':'get')">
          {{ packBusy?(progress==null?guide.wait:progress+'%'):installed?l.remove:l.getPack }} · {{ plan.material }} <span v-if="packSize">· {{ (packSize/1000000).toFixed(2) }} MB</span>
        </button>
      </template>
      <small v-if="packError" class="lab-notice">{{ l.packError }} <button type="button" @click="manage('status')">↻</button></small>
      <details v-if="packTotal">
        <summary>{{ l.packInfo }} · {{ (packTotal/1000000).toFixed(2) }} MB</summary>
        <small>{{ autoRemove ? l.autoRemove : l.manualRemove }} {{ l.keepFiles }}</small>
        <button type="button" :disabled="packBusy" @click="manage('clear')">{{ l.clearPacks }}</button>
      </details>
    </section>
    <div v-if="mismatch" class="lab-notice" role="status">{{ l.mismatch }}<template v-if="flow"> {{ materials.join(' · ') }}</template></div>
    <div v-if="!flow" class="native-flow tower-options">
      <strong>Snapmaker Orca · {{ l.towerTitle }}</strong>
      <div class="lab-grid tower-five">
        <button type="button" v-for="(r,i) in towerOptions" :key="i"
          :aria-pressed="selectedTemplate===i && (!!model || !!plan.fullTemplate)" @click="chooseTower(i)"
          :disabled="!plan.fullTemplate && r.start<=r.end">
          {{ r.lo }}–{{ r.hi }} °C
          <span v-if="!plan.fullTemplate">{{ r.start>r.end ? r.start+' → '+r.end : '—' }}</span>
        </button>
      </div>
      <small>{{ l.towerRange }}</small>
      <label class="hf-confirm"><input type="checkbox" :checked="!!plan.fullTemplate" @change="fullRange"/>{{ l.fullRange }}</label>
      <div v-if="plan.fullTemplate" class="lab-notice">{{ l.manualRange }}</div>
      <strong v-if="bands.length">{{ plan.start }} → {{ plan.end }} °C · {{ bands.length }} × {{ native ? 10 : 8 }} mm</strong>
      <label v-if="highFlow && !plan.fullTemplate" class="hf-confirm"><input type="checkbox" v-model="hfConfirmed"/>{{ l.hfConfirm }}</label>
    </div>
    <template v-if="!flow || !mismatch">
    <div v-if="flow && highFlow" class="native-flow high-flow">
      <strong>Snapmaker {{ hfProfile }}</strong>
      <small>{{ l.step }} · 1 mm³/s / mm</small>
      <div v-for="width in [20,30]" :key="width" class="lab-grid hf-row" :class="width===20?'four':'three'">
        <button type="button" v-for="lo in (width===20?[10,20,30,40]:[10,20,30])" :key="lo"
          :aria-pressed="plan.start===lo && plan.end===lo+width" @click="chooseRange(lo,width)">
          {{ lo }}–{{ lo+width }}<span v-if="lo+width>55"> ⚠</span>
        </button>
      </div>
      <label class="hf-confirm"><input type="checkbox" v-model="hfConfirmed"/>{{ l.hfConfirm }}</label>
      <label v-if="plan.end>55" class="hf-confirm hf-warn"><input type="checkbox" v-model="aboveConfirmed"/>{{ l.hfWarn }}</label>
    </div>
    <div v-else-if="flow" class="native-flow">
      <div class="lab-grid three">
        <button type="button" v-for="[lo,hi] in standardRanges" :key="lo" :aria-pressed="plan.start===lo" @click="chooseRange(lo,hi-lo)">{{ lo }}–{{ hi }}<span v-if="hi>32"> ⚠</span></button>
      </div>
      <span>{{ l.step }} · mm³/s / mm</span>
      <div class="lab-grid two">
        <button type="button" v-for="step in [0.5,1]" :key="step" :aria-pressed="plan.step===step" @click="plan.step=step">{{ step.toLocaleString($i18n.locale) }}</button>
      </div>
      <label v-if="plan.end>32" class="hf-confirm hf-warn"><input type="checkbox" v-model="aboveConfirmed"/>{{ l.standardWarn }}</label>
    </div>
    <div v-else-if="!plan.fullTemplate" class="lab-grid three">
      <label v-for="key in keys" :key="key">{{ l[key] }}
        <input v-model.number="plan[key]" type="number" :step="flow?0.1:1" :min="key==='step'?(flow?0.1:1):range[0]" :max="range[1]" />
      </label>
    </div>
    <div v-if="!bands.length" class="lab-notice" role="alert">{{ l.invalid }}</div>
    <template v-else>
      <details class="lab-table">
        <summary>{{ l.chart }} · {{ flow ? bands.length-1 : bands.length }} × {{ flow?1:native?10:8 }} mm</summary>
        <div>
          <table>
            <thead><tr><th>Z · mm</th><th v-for="t in plan.tools" :key="t">#{{ t+1 }} · {{ unit }}</th></tr></thead>
            <tbody><tr v-for="b in bands" :key="b.from" :class="{'hf-warn':flow && b.value>ratedFlow}"><td>{{ b.from }}<template v-if="!flow"> – {{ b.to }}</template></td>
              <td v-for="t in plan.tools" :key="t">{{ b.value+(flow?0:plan.offsets[t]) }}</td>
            </tr></tbody>
          </table>
        </div>
        <p>{{ flow?l.readFlow:l.readTower }}</p>
      </details>
      <div v-if="!flow" class="tower-summary" role="status">
        <strong>{{ quad ? l.four : l.single }}</strong>
        <span>{{ plan.tools.map(t=>'H'+(t+1)).join(' · ') }} · {{ plan.material }} · {{ highFlow ? 'High Flow' : 'Standard' }}</span>
      </div>
      <ready-model v-if="!plan.fullTemplate && (!needsPack || installed)" :model="model" :material="plan.material" :tools="plan.tools" :range-tenths="flowRange" :mismatch="mismatch || flowLocked" :high-flow-confirmed="hfConfirmed" :above-rated-confirmed="aboveConfirmed" @reset="defaults" @review="$emit('review',$event)" @found="stored=$event"/>
      <details v-if="!flow" class="manual-model" :open="!!plan.fullTemplate" :key="stored ? 'alternative' : 'manual'">
      <summary>{{ guide.manual }}</summary>
      <p>{{ l.how }}</p>
      <div class="lab-actions">
        <button type="button" class="lab-project" :disabled="busy" @click="download">{{ l.project }}</button>
        <button type="button" class="lab-load" :disabled="busy" @click="choose">{{ l.load }}</button>
        <input ref="slice" type="file" accept=".gcode" hidden @change="finish" />
      </div>
      <div v-if="error" role="alert" class="lab-notice">{{ l.wrong }}</div>
      <div v-if="ready" class="lab-ok" role="status">{{ l.saved }}</div>
      <small>{{ l.check }}</small>
      </details>
    </template>
    </template>
  </div>
</template>
<script lang="ts">
import Vue from 'vue'
import { Component, Prop, Watch } from 'vue-property-decorator'
import { type Plan, type Material, towerRanges, nativeTower, limits, levels, project, nameFor } from '@/utils/calibrationModel'
import { calibrate } from '@/utils/calibrationSlice'
import copy from '@/utils/calibrationCopy.json'

import { u1DataRequest } from '@/utils/u1DataClient'
import FlowHistory from './FlowHistory.vue'
import ReadyModel from './ReadyModel.vue'
import guideText from '@/utils/calibrationGuide.json'
@Component({components:{ReadyModel, FlowHistory}})
export default class CalibrationLab extends Vue {
  @Prop({required:true}) readonly flow!: boolean
  @Prop({required:true}) readonly heads!: {loaded:boolean;material:string;hex:string}[]
  @Prop({required:true}) readonly assigned!: ({id:string;name:string;manufacturer?:string}|undefined)[]
  get colors () {return this.heads.map(h=>h.loaded && h.hex ? h.hex : 'transparent')}
  filamentLabel (t:number) {
    const h=this.heads[t], spool=this.assigned[t]
    return ['H'+(t+1),spool?.manufacturer,spool?.name,h?.material || '—',h?.hex].filter(Boolean).join(' · ')
  }
  get selectedFilament () {
    return JSON.stringify(this.plan.tools.map(t=>[t,this.heads[t]?.loaded,this.heads[t]?.material,this.heads[t]?.hex,this.assigned[t]?.id]))
  }
  @Watch('selectedFilament') followFilament () {
    this.hfConfirmed=this.aboveConfirmed=this.ready=this.error=false
    const m=this.heads[this.plan.tools[0]]?.material
    if(this.materials.includes(m) && this.plan.tools.every(t=>this.heads[t]?.loaded && this.heads[t].material===m) && this.plan.material!==m) {
      this.plan.material=m as Material
      this.preset()
    }
  }
  materials=Object.keys(limits)
  keys=['start','end','step'] as const
  busy=false
  stored=false
  highFlow=false
  hfConfirmed=false
  aboveConfirmed=false
  standardRanges=[[5,20],[10,25],[15,35]]
  get ratedFlow () {return this.highFlow ? 55 : 32}
  get flowHeight () {return (this.plan.end-this.plan.start)/this.plan.step}
  get flowLocked () {return (this.highFlow && !this.hfConfirmed) || (this.flow && this.plan.end>this.ratedFlow && !this.aboveConfirmed)}
  get native () { return nativeTower(this.plan) }
  get quad () {return !this.flow && this.plan.tools.length===4}
  setQuad (on:boolean) {
    try { localStorage.setItem('pc.u1.lab.temp.mode',on?'four':'one') } catch { /* Optional preference */ }
    this.plan.tools=on?[0,1,2,3]:[this.heads.findIndex(h=>h.loaded && h.material===this.plan.material)].map(i=>Math.max(0,i))
    this.plan.offsets=[0,0,0,0]
  }
  get needsPack () {return !this.flow && (this.quad || this.plan.material!=='PLA')}
  get packKey () {return (this.quad?'quadtemp-':'temp-')+this.plan.material}
  installed=false
  autoRemove=false
  packBusy=false
  packError=false
  packTotal=0
  packSize=0
  seq=0
  pollTimer=0
  progress:number|null=null
  beforeDestroy () {++this.seq;window.clearTimeout(this.pollTimer)}
  @Watch('packKey') changedPack () {
    this.installed=false
    this.packSize=0
    if(!this.flow)void this.manage('status')
  }
  async manage (action:string) {
    const pack=this.packKey==='temp-PLA'?'quadtemp-PLA':this.packKey
    if(action==='clear' && !window.confirm(this.l.clearPacks+'? '+this.l.keepFiles))return
    window.clearTimeout(this.pollTimer)
    if(action!=='status')this.progress=null
    const seq=++this.seq
    let polling=false
    this.packBusy=true
    this.packError=false
    try {
      const r=await u1DataRequest<{pack:string;installed:boolean;bytes:number;total:number;autoRemove:boolean;downloading:boolean;percent:number|null;failed:boolean}>('tower_packs',{action,pack},action==='get'?60000:15000)
      if(seq!==this.seq)return
      if(r?.pack!==pack)throw Error('pack')
      this.installed=r.installed
      this.packSize=r.bytes
      this.autoRemove=r.autoRemove
      this.packTotal=r.total
      this.progress=r.percent
      this.packError=r.failed
      if(r.downloading) {
        polling=true
        this.pollTimer=window.setTimeout(()=>{if(seq===this.seq)void this.manage('status')},2500)
      }
    } catch { if(seq===this.seq)this.packError=true }
    finally {if(seq===this.seq && !polling)this.packBusy=false}
  }
  selectedTemplate=0
  get towerOptions () {return towerRanges(this.plan.material)}
  fullRange () {
    this.plan.fullTemplate=!this.plan.fullTemplate
    this.chooseTower(this.selectedTemplate)
  }
  chooseTower (index:number) {
    const full=this.plan.fullTemplate
    if(!full && this.towerOptions[index].start<=this.towerOptions[index].end)index=this.defaultTower
    this.selectedTemplate=index
    const r=this.towerOptions[index]
    Object.assign(this.plan,{start:full?r.hi:r.start,end:full?r.lo:r.end,step:5,offsets:[0,0,0,0],highFlow:this.highFlow})
    this.hfConfirmed=false
  }
  get hfProfile () {
    return {PLA:'SnapSpeed PLA · 220 / 65 °C', PETG:'PETG HF · 245 / 70 °C', ABS:'ABS · 280 / 100 °C', ASA:'ASA · 280 / 100 °C'}[this.plan.material]
  }
  selectNozzle (hf:boolean) {
    if(this.highFlow===hf)return
    this.highFlow=hf
    if(!this.flow){this.chooseTower(this.selectedTemplate);return}
    this.plan.step=hf?1:0.5
    this.chooseRange(hf?10:5,hf?20:15)
  }
  ready=false
  error=false
  plan: Plan & {offsets:number[]}={kind:'flow',fullTemplate:false,material:'PLA',tools:[0],start:5,end:20,step:0.5,offsets:[0,0,0,0]}
  get l () { return copy[this.$i18n.locale.split('-')[0] as keyof typeof copy] || copy.en }
  get guide () {return guideText[this.$i18n.locale.split('-')[0] as keyof typeof guideText]||guideText.en}
  get flowRange () {
    const p=this.plan
    return this.flow ? [p.start,p.end,p.step].map(v=>Math.round(v*10)) : undefined
  }
  get model () {
    const p=this.plan
    if(this.flow)return this.highFlow?'flowhf':'flow'
    return !p.fullTemplate && this.towerOptions.some(r=>r.start===p.start && r.end===p.end && r.start>r.end) && p.step===5 && p.tools.every(t=>p.offsets[t]===0)?(this.quad?'quadtemp':'temp')+p.start+'to'+p.end+(this.highFlow?'hf':''):''
  }
  defaults () {
    if(this.flow)Object.assign(this.plan,{start:5,end:20,step:0.5})
    else this.preset()
  }
  get unit () { return this.flow ? 'mm³/s':'°C' }
  chooseRange (lo:number,width:number) {
    this.plan.start=lo
    this.plan.end=lo+width
  }
  get bands () {
    if(this.flow && this.highFlow) return Array.from({length:this.plan.end-this.plan.start+1},(_,i)=>({from:i,to:i+1,value:this.plan.start+i}))
    const rows=levels(this.plan)
    return this.flow ? rows.map((b,i)=>({...b,from:i})) : rows
  }
  get range () { return this.flow?[1,this.highFlow?60:35]:limits[this.plan.material] }
  get mismatch () {
    return this.plan.tools.some(t=>!this.heads[t]?.loaded || this.heads[t].material!==this.plan.material)
  }
  get key () { return this.flow ? 'pc.u1.lab.SpeedTestStructure' : 'pc.u1.lab.'+this.plan.kind }
  mounted () {
    this.plan.kind=this.flow?'flow':'temp'
    const t=this.heads.findIndex(h=>h.loaded && this.materials.includes(h.material))
    if (t>=0) {
      this.plan.material=this.heads[t].material as Material
      this.plan.tools=[t]
    }
    if(!this.flow) {
      try {
        if(localStorage.getItem('pc.u1.lab.temp.mode')==='four')this.plan.tools=[0,1,2,3]
      } catch { /* Optional preference */ }
    }
    this.preset()
    this.changedPack()
    try {
      const prev=JSON.parse(localStorage.getItem(this.key)||'null') as typeof this.plan | null
      if (this.flow && prev && prev.kind===this.plan.kind && Array.isArray(prev.tools) && Array.isArray(prev.offsets) &&
          this.standardRanges.some(([lo,hi])=>prev.start===lo && prev.end===hi) && [0.5,1].includes(prev.step) && prev.offsets.length===4 && prev.offsets.every(Number.isInteger) && levels(prev).length) {
        // A saved range is a preference. A saved material is not a reading from the U1.
        const h=this.heads[prev.tools[0]]
        if(h?.loaded && this.materials.includes(h.material))this.plan.tools=[prev.tools[0]]
        Object.assign(this.plan,{start:prev.start,end:prev.end,step:prev.step})
      }
    } catch { /* Optional local preferences */ }
    this.followFilament()
  }
  @Watch('plan',{deep:true}) reset () {
    this.ready=false
    this.error=false
    this.hfConfirmed=false
    this.aboveConfirmed=false
    if(this.flow && !this.highFlow && this.bands.length) {
      try { localStorage.setItem(this.key,JSON.stringify(this.plan)) } catch { /* Private browsing */ }
    }
  }
  choose () { (this.$refs.slice as HTMLInputElement).click() }
  get defaultTower () {return {PLA:1,PETG:3,ABS:3,ASA:3}[this.plan.material]}
  preset () {
    this.plan.offsets=[0,0,0,0]
    if(this.flow) return
    this.chooseTower(this.defaultTower)
  }
  toggle (t:number) {
    this.plan.tools=[t]
    this.plan.offsets=[0,0,0,0]
    this.followFilament()
  }
  save (blob:Blob,suffix:string) {
    const a=document.createElement('a')
    a.href=URL.createObjectURL(blob)
    a.download=nameFor(this.plan,this.plan.tools[0])+'-x'+this.plan.tools.length+suffix
    document.body.appendChild(a)
    a.click()
    a.remove()
    window.setTimeout(()=>URL.revokeObjectURL(a.href),60000)
  }
  async download () {
    if (this.busy) return
    this.busy=true
    this.error=false
    const snapshot=JSON.stringify(this.plan)
    const highFlow=this.highFlow
    try {
      const plan=JSON.parse(snapshot) as Plan
      const geometry=nativeTower(plan) ? (await import('@/utils/temperatureTower.json')).default : undefined
      if (snapshot!==JSON.stringify(this.plan) || highFlow!==this.highFlow || this.$el?.isConnected===false) return
      try { localStorage.setItem(this.key,snapshot) } catch { /* Private browsing */ }
      this.save(project({...plan,highFlow},geometry),'-slice.3mf')
    } catch { this.error=true } finally { this.busy=false }
  }
  async finish (e:Event) {
    const input=e.target as HTMLInputElement
    const file=input.files?.[0]
    input.value=''
    if(!file || this.busy) return
    this.busy=true
    this.ready=this.error=false
    const snapshot=JSON.stringify(this.plan)
    try {
      if(file.size>(this.plan.fullTemplate?64:32)*1024*1024 || !/\.gcode$/i.test(file.name)) throw Error('size')
      const data=await file.text()
      if(snapshot!==JSON.stringify(this.plan) || this.$el.isConnected===false) return
      const result=calibrate(data,this.plan)
      this.save(new Blob([result],{type:'text/plain'}),'-test.gcode')
      this.ready=true
    } catch { this.error=true } finally { this.busy=false }
  }
}
</script>
<style scoped>
.pc-lab {color:#ebf4ff;padding:6px 9px 12px;line-height:1.45;font-size:14px;min-width:0;overflow-wrap:anywhere;--ink:var(--u1-dialog-accent,#bafd27)}
.lab-lead,.lab-grid,.lab-tools,.lab-actions {display:grid;align-items:stretch;gap:8px;margin:10px 0}
.lab-lead {grid-template-columns:24% 1fr;align-items:center;gap:16px}
.pack-manager{padding:10px;border-radius:10px;border:1px solid #44657c;background:#0b1c2a;margin:8px 0}
.pack-manager button{width:100%;margin-top:7px}
.pack-manager .get-pack{border-color:var(--ink);color:var(--ink)}
.tower-summary {display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:4px 12px;border-left:3px solid var(--u1-dialog-accent,#bdff36);background:#11283a;padding:10px 12px;margin:12px 0 4px;border-radius:4px 10px 10px 4px}
.tower-summary strong {color:var(--u1-dialog-accent,#bdff36)}
.tower-summary span {font-size:14px}
.lab-tools button[disabled][aria-pressed=true]{opacity:1}
.tower-five{grid-template-columns:repeat(auto-fit,minmax(min(100%,108px),1fr))}
.tower-options button span{display:block;font-size:12px;opacity:.85}
.tower-options button:disabled{opacity:.36}
.lab-lead img{width:100%;height:auto;max-height:145px;object-fit:contain}
.pc-lab .native-flow button[aria-pressed=true],.pc-lab .nozzle-choice button[aria-pressed=true]{border-color:var(--ink);background:var(--ink);color:#091422}
.pc-lab .native-flow .hf-row button{font-size:clamp(12px,3.8vw,16px);padding:6px 1px}
.pc-lab label.hf-confirm{display:flex;align-items:flex-start;gap:10px;padding:8px 0;cursor:pointer}
.pc-lab label.hf-confirm input[type=checkbox]{appearance:auto;flex:0 0 19px;width:19px;height:19px;min-height:19px;margin-top:1px;accent-color:var(--ink)}
.pc-lab .native-flow .hf-warn,.pc-lab .lab-table .hf-warn{color:#ffb36b}
.lab-lead svg {width:100%;max-height:80px;color:var(--ink)}
.pc-lab small,.pc-lab label,.lab-range {display:block;color:#b9cde0;font-size:13px}
.pc-lab small {margin-top:5px}
.lab-range b {color:#fff;font-size:16px;display:block;padding:9px 0}
.two,.lab-actions {grid-template-columns:repeat(2,minmax(0,1fr))}
.three {grid-template-columns:repeat(3,minmax(0,1fr))}
.four,.lab-tools {grid-template-columns:repeat(4,minmax(0,1fr))}
.pc-lab button,.pc-lab input:not([hidden]),.pc-lab select {box-sizing:border-box!important;width:100%;min-width:0;max-width:100%;border:1px solid #47637c;color:#eef6ff;background:#112537;border-radius:9px;padding:8px;font-size:16px;min-height:44px}
.pc-lab select {appearance:auto}
.pc-lab button {font-size:14px;font-weight:600;line-height:1.3}
.pc-lab button[aria-pressed=true],.pc-lab button:hover {border-color:var(--ink);color:var(--ink)}
.lab-tools span,.lab-filament i {display:inline-block;width:12px;height:12px;border-radius:50%;border:1px solid #ffffff80;vertical-align:middle;margin-right:6px}
.lab-filament {font-size:13px;color:#d4e4f2;margin:0 0 12px;line-height:1.55}
.flow-filament {display:flex;align-items:baseline;justify-content:space-between;flex-wrap:wrap;gap:4px 12px}
.flow-filament .lab-range {white-space:nowrap;color:#edf6ff;font-weight:600}
.lab-lead svg text {fill:currentColor}
.pc-lab button.lab-project {background:var(--ink);color:#071524;border-color:transparent}
.pc-lab details {border-block-start:1px solid #304459}
.pc-lab summary {cursor:pointer;padding:11px 0;color:var(--ink);font-weight:600}
.lab-table>div {max-height:200px;overflow:auto}
.lab-table table {width:100%;text-align:center;white-space:nowrap;font-variant-numeric:tabular-nums}
.lab-table th,.lab-table td {padding:4px 6px}
.lab-table th {position:sticky;top:0;background:#162e43}
.lab-table tr:nth-child(even) {background:#ffffff09}
.pc-lab p {margin:8px 0}
.lab-notice {color:#ffcb78}
.lab-ok {color:var(--ink)}
@media(max-width:500px){.pc-lab {padding:2px}.lab-actions{grid-template-columns:1fr}.lab-tools,.lab-grid{gap:4px}.pc-lab button{padding:7px 3px}.lab-tools small{font-size:11px}.pc-lab input:not([hidden]){padding:6px 3px}}
</style>
