<template>
  <div class="pc-check">
    <div class="pc-choose">
      <img v-if="kind!=='ironing'" :src="models[kind]" :alt="l[kind]"/>
      <div>
        <label>{{ $u1t('Материал') }}
          <select v-model="s.material"><option v-for="m in materials" :key="m">{{ m }}</option></select>
        </label>
        <label>{{ $u1t('Головка') }}
          <select v-model.number="s.tool" @change="followTool">
            <option v-for="(head,t) in heads" :key="t" :value="t">{{ t+1 }} · {{ head.loaded ? head.material : '—' }}</option>
          </select>
        </label>
        <label v-if="kind==='xyz'">{{ l.edge }}
          <input class="edge" v-model.number="s.edge" type="number" min="15" max="50" @input="measured=['','','']"/>
        </label>
        <small>U1 · Ø 0.4 mm · {{ kind==='xyz'?'0.16':kind==='ironing'?((s.layer||20)/100).toFixed(2):'0.20' }} mm</small>
      </div>
    </div>
    <div v-if="kind!=='ironing'" class="demo-nozzle">
      <label>{{ boostCopy.nozzle }}
        <select v-model="s.highFlow" @change="confirmedHF=false">
          <option :value="false">Standard</option><option :value="true">High Flow</option>
        </select>
      </label>
      <template v-if="s.highFlow">
        <small>{{ hf.filament_settings_id[0] }} · {{ hf.nozzle_temperature[0] }} °C · {{ hf.filament_max_volumetric_speed[0] }} mm³/s</small>
        <label><input type="checkbox" v-model="confirmedHF"/> {{ boostCopy.hardware }} H{{ s.tool+1 }}</label>
      </template>
      <small>{{ boostCopy.demo }}</small>
    </div>
    <p v-if="mismatch" class="notice">{{ l.mismatch }}</p>
    <template v-if="kind==='ironing'">
      <strong>{{ labels.layerHeight }}</strong>
      <div class="preset layer-heights">
        <button type="button" v-for="h in [16,20,24,28]" :key="h" :disabled="saving" :aria-pressed="s.layer===h" @click="s.layer=h">{{ (h/100).toFixed(2) }} mm</button>
      </div>
      <small>{{ labels.firstHeight }}</small>
      <label class="spool-target">{{ l.spool }}
        <select v-model="target" :disabled="saving">
          <option value="">{{ current?describe(current):l.choose }}</option>
          <option v-for="row in choices" :key="row.id" :value="row.id">{{ describe(row) }}</option>
        </select>
      </label>
      <div v-if="selected" class="identity">
        <span :style="{backgroundColor:selected.hex}"></span>{{ describe(selected) }}
      </div>
      <div v-if="saved && selected" class="previous" role="status">
        {{ saved.id===selected.id?l.saved:l.inherited }} · {{ saved.speed }} mm/s · {{ saved.flow }}%
        <button type="button" v-if="!sameGrid" @click="restore">{{ l.restore }}</button>
      </div>
      <div class="preset">
        <button type="button" v-for="v in presets" :key="v[0]" :aria-pressed="s.flow===v[0] && s.flowEnd===v[1] && s.flowStep===v[2]" @click="preset(v)">{{ v[0] }}–{{ v[1] }}%</button>
      </div>
      <div class="params">
        <span></span><small>{{ labels.start }}</small><small>{{ labels.end }}</small><small>{{ labels.step }}</small>
        <span>{{ l.speed }}</span>
        <input v-for="k in speedKeys" :key="k" type="number" v-model.number="s[k]" :aria-label="l.speed+' '+field(k)" min="1" max="99"/>
        <span>{{ l.flow }}</span>
        <input v-for="k in flowKeys" :key="k" type="number" v-model.number="s[k]" :aria-label="l.flow+' '+field(k)" min="1" max="80"/>
      </div>
      <template v-if="valid">
        <p>{{ l.chart }}</p>
        <div class="ironing-table">
          <table>
            <tbody><tr v-for="f in reversed" :key="f">
              <th scope="row">{{ f }}%</th>
              <td v-for="v in speeds" :key="v"><button type="button" :disabled="saving" :aria-label="v+' mm/s · '+f+'%'" :aria-pressed="v===picked[0] && f===picked[1]" @click="choose(v,f)">✓</button></td>
            </tr></tbody>
            <tfoot><tr><th>mm/s</th><th v-for="v in speeds" scope="col" :key="v">{{ v }}</th></tr></tfoot>
          </table>
        </div>
        <div class="result" v-if="picked.length" role="status">{{ l.chosen }} · {{ picked[0] }} mm/s · {{ picked[1] }}%</div>
        <button type="button" class="save-ironing" :disabled="saving || !selected || !picked.length" @click="save">
          {{ saving?l.wait:selected && selected.manufacturer && selected.manufacturer.trim()?l.both:l.only }}
        </button>
        <div v-if="message" role="status">{{ message }}</div>
        <p>{{ l.pick }}</p>
      </template>
    </template>
    <p v-if="!valid" class="notice" role="alert">{{ kind==='xyz'?l.invalid:l.wrong }}</p>
    <ready-model v-if="valid" :model="model" :material="s.material" :tools="[s.tool]" :high-flow-confirmed="confirmedHF" :mismatch="mismatch || (!!s.highFlow && !confirmedHF)" @reset="defaults" @review="$emit('review',$event)" @found="stored=$event"/>
    <details class="manual-model" :key="stored ? 'alternative' : 'manual'">
      <summary>{{ l.manual }}</summary>
      <button class="download-test" type="button" :disabled="!valid" @click="download">{{ l.download }}</button>
      <small>{{ l.how }} {{ kind==='ironing'?l.keep:'' }}</small>
    </details>
    <template v-if="kind==='xyz' && valid">
      <p>{{ l.measure }} {{ l.clear }}</p>
      <div class="axes">
        <label v-for="(axis,i) in ['X','Y','Z']" :key="axis">{{ axis }} · mm
          <input type="text" inputmode="decimal" v-model="measured[i]" :placeholder="String(s.edge)" maxlength="8"/>
          <output :aria-label="l.delta">{{ difference(measured[i]) }}</output>
        </label>
      </div>
    </template>
    <details v-if="kind==='quality'" open>
      <summary>{{ l.guide }}</summary>
      <ol><li v-for="g in guide" :key="g">{{ l[g] }}</li></ol>
    </details>
  </div>
</template>
<script lang="ts">
import Vue from 'vue'
import { Component, Prop, Watch } from 'vue-property-decorator'
import { checkProject, range, type CheckKind, type Settings } from '@/utils/calibrationChecks'
import { limits, type Material } from '@/utils/calibrationModel'
import flowText from '@/utils/flowText.json'
import stock from '@/utils/calibrationStock.json'
import guideText from '@/utils/calibrationGuide.json'
import copy from '@/utils/calibrationCopy.json'
import xyz from '@/assets/pc-xyz.png'
import quality from '@/assets/pc-quality.png'

import ReadyModel from './ReadyModel.vue'
import { lookup, refreshIroning, saveIroning, type Identity } from '@/utils/ironingResults'
type Row=Identity & {name:string}

@Component({components:{ReadyModel}})
export default class PrintChecks extends Vue {
  @Prop({required:true}) readonly kind!: CheckKind
  @Prop({required:true}) readonly heads!: {loaded:boolean;material:string}[]
  @Prop({required:true}) readonly assigned!: (Row|undefined)[]
  @Prop() readonly inventory!: {revision:string;spools:Row[]} | null
  confirmedHF=false
  get boostCopy () {return flowText[this.$i18n.locale.split('-')[0] as keyof typeof flowText]||flowText.en}
  get hf () {return stock.highFlow[this.s.material]}
  target=''
  message=''
  saving=false
  stored=false
  get mismatch () {return !this.heads[this.s.tool]?.loaded || this.heads[this.s.tool].material!==this.s.material}
  get current () {const t=this.assigned[this.s.tool];return t?.material===this.s.material?t:undefined}
  get choices () {return (this.inventory?.spools||[]).filter(t=>t.material===this.s.material && t.id!==this.current?.id)}
  get selected () {return !this.target?this.current:this.inventory?.spools.find(r=>r.id===this.target && r.material===this.s.material)}
  get saved () {return lookup(this.selected,false,this.s.layer)}
  get grid () {const s=this.s;return [s.speed,s.speedEnd,s.speedStep,s.flow,s.flowEnd,s.flowStep]}
  get sameGrid () {return this.saved?.grid.join(',')===this.grid.join(',')}
  get signature () {return JSON.stringify([this.s,this.selected?.id,this.selected?.hex,this.selected?.manufacturer,this.saved?.time])}
  get model () {
    if(this.kind==='xyz')return this.s.edge===20?(this.s.highFlow?'xyzhf':'xyz'):''
    if(this.kind==='quality')return this.s.highFlow?'qualityhf':'quality'
    const p=this.presets.find(v=>[10,30,5,...v].join(',')===this.grid.join(','))
    return p?'ironing'+(this.s.layer===20?'':'h'+this.s.layer+'p')+(p[2]===10?'all':p[0]):''
  }
  describe (t:Row) {
    return [t.name,t.manufacturer,t.material,t.hex,t.secondaryHex,t.fullSpectrum?'Full Spectrum':'',
      this.choices.some(r=>r.id!==t.id && r.name===t.name && r.hex===t.hex) || (this.current && this.current.id!==t.id && this.current.name===t.name && this.current.hex===t.hex)?'#'+t.id.slice(-6):''].filter(Boolean).join(' · ')
  }
  followTool () {
    this.confirmedHF=false
    const h=this.heads[this.s.tool]
    if(h?.loaded && this.materials.includes(h.material))this.s.material=h.material as Material
    this.target=''
    this.measured=['','','']
  }
  defaults () {
    Object.assign(this.s,{edge:20,speed:10,speedEnd:30,speedStep:5,flow:10,flowEnd:30,flowStep:5})
    this.measured=['','','']
  }
  restore () {
    if(!this.saved)return
    const [speed,speedEnd,speedStep,flow,flowEnd,flowStep]=this.saved.grid
    Object.assign(this.s,{speed,speedEnd,speedStep,flow,flowEnd,flowStep})
  }
  choose (v:number,f:number) {this.picked=[v,f];this.message=''}
  async save () {
    if(!this.selected || !this.inventory || !this.valid || this.saving || !this.picked.length)return
    this.saving=true
    const id=this.selected.id
    try {
      await saveIroning(id,this.inventory.revision,this.picked[0],this.picked[1],this.grid,this.s.layer)
      await this.$nextTick()
      if(id===this.selected?.id)this.message=this.l.confirm
    } catch {this.message=this.l.failed}
    finally {this.saving=false}
  }
  materials=Object.keys(limits)
  models={xyz,quality,ironing:''}
  measured=['','','']
  picked:number[]=[]
  presets=[[10,30,5],[35,55,5],[60,80,5],[10,80,10]]
  guide=['bridges','angles','pins','fit','walls'] as const
  speedKeys=['speed','speedEnd','speedStep'] as const
  flowKeys=['flow','flowEnd','flowStep'] as const
  s:Settings={kind:'xyz',layer:20,highFlow:false,tool:0,material:'PLA',edge:20,speed:10,speedEnd:30,speedStep:5,flow:10,flowEnd:30,flowStep:5}
  get lang () {return this.$i18n.locale.split('-')[0] as keyof typeof guideText}
  get l () {return guideText[this.lang] || guideText.en}
  get labels () {return copy[this.lang] || copy.en}
  get flows () {return range(this.s.flow,this.s.flowEnd,this.s.flowStep,80)}
  get reversed () {return this.flows.slice().reverse()}
  get speeds () {return range(this.s.speed,this.s.speedEnd,this.s.speedStep,99)}
  get valid () {
    if(this.kind==='ironing') return !!(this.flows.length && this.speeds.length)
    return this.kind==='quality' || (Number.isInteger(this.s.edge) && this.s.edge>=15 && this.s.edge<=50)
  }
  mounted () {
    if(this.kind==='ironing')void refreshIroning()
    this.s.kind=this.kind
    const slot=this.heads.findIndex(h=>h.loaded && this.materials.includes(h.material))
    if(slot>=0) { this.s.tool=slot; this.s.material=this.heads[slot].material as Material }
  }
  @Watch('s.material') changedMaterial () {this.target=''}
  @Watch('signature',{immediate:true}) reset () {
    this.message=''
    this.picked=this.saved && this.sameGrid?[this.saved.speed,this.saved.flow]:[]
  }
  field (k:string) { return k.endsWith('End')?this.labels.end:k.endsWith('Step')?this.labels.step:this.labels.start }
  preset (v:number[]) { [this.s.flow,this.s.flowEnd,this.s.flowStep]=v }
  difference (raw:string) {
    const n=Number(raw.replace(',','.'))
    if(!/^\d{1,2}([.,]\d{1,3})?$/.test(raw)||n<=0) return raw?'?':'—'
    const d=Math.round((n-this.s.edge)*1000)/1000
    return (d>0?'+':'')+d.toFixed(3)
  }
  download () {
    if(!this.valid) return
    const a=document.createElement('a')
    a.href=URL.createObjectURL(checkProject(this.s))
    const extra=this.kind==='xyz'?'-'+this.s.edge+'mm':this.kind==='ironing'?'-'+((this.s.layer||20)/100).toFixed(2)+'mm-'+this.s.speed+'-'+this.s.speedEnd+'mm-s-'+this.s.flow+'-'+this.s.flowEnd+'pct':''
    a.download='U1-'+this.kind+(this.s.highFlow?'-HF':'')+extra+'-'+this.s.material+'-T'+this.s.tool+'.3mf'
    document.body.appendChild(a)
    a.click()
    a.remove()
    window.setTimeout(()=>URL.revokeObjectURL(a.href),60000)
  }
}
</script>
<style scoped>
.pc-check{--accent:var(--u1-dialog-accent,#bdff36);font-size:14px;line-height:1.45;color:#edf6ff;padding:8px;overflow-wrap:anywhere}
.pc-choose,.params,.preset,.axes{display:grid;align-items:center;gap:8px;margin-bottom:12px}
.pc-choose{grid-template-columns:repeat(2,minmax(0,1fr))}
.pc-choose>div:only-child{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;grid-column:1/-1}
.pc-choose small{grid-column:1/-1}
.pc-check img{width:100%;border-radius:12px}
.pc-check label,.pc-check small{display:block;color:#bfd0de;font-size:13px;margin:6px 0}
.pc-check button,.pc-check select,.pc-check input{appearance:auto;width:100%;min-width:0;box-sizing:border-box!important;border:1px solid #456581;background:#102338;border-radius:8px;padding:8px;color:#eff8ff;min-height:40px;font-size:16px}
.pc-check .demo-nozzle input[type=checkbox]{width:18px;height:18px;min-height:0;vertical-align:middle}
.demo-nozzle{margin:8px 0 14px}
.pc-check button{font-size:14px;font-weight:600;cursor:pointer}
.pc-check button[aria-pressed=true],.pc-check button.download-test{background:var(--accent);border-color:var(--accent);color:#091422}
.pc-check button:disabled{opacity:0.4;cursor:default}
.pc-check .save-ironing,.pc-check .previous button{border-color:var(--accent);color:var(--accent)}
.identity{display:flex;align-items:center;gap:8px;margin:9px 0}
.identity span{width:18px;height:18px;flex-shrink:0;border-radius:50%;border:1px solid #aebdcc}
.previous{color:var(--accent);margin-bottom:10px}
.spool-target select{max-width:100%}
.pc-check .notice{color:#ffc672}
.pc-check p,.pc-check li,.pc-check details{margin:10px 0}
.pc-check summary,.pc-check output,.result{color:var(--accent);font-weight:600;margin:6px 0;cursor:pointer}
.pc-check output{display:block;cursor:default}
.params{grid-template-columns:1.4fr repeat(3,minmax(0,1fr))}
.preset{grid-template-columns:repeat(4,minmax(0,1fr))}
.axes{grid-template-columns:repeat(3,minmax(0,1fr))}
.ironing-table{overflow:auto;background:#091828;border-radius:12px;padding:6px}
.ironing-table table{width:100%;border-spacing:4px;text-align:center;font-size:13px;color:#c5d6e8}
.ironing-table th{min-width:34px}
.ironing-table td button{font-size:16px;min-width:32px;color:transparent;background:linear-gradient(135deg,#345770,#1b344c)}
.ironing-table td button:hover{border-color:var(--accent)}
@media(max-width:500px){
.pc-check{padding:1px}.pc-choose{grid-template-columns:1fr}.pc-check img{max-height:160px;object-fit:contain}
.preset{grid-template-columns:repeat(2,minmax(0,1fr))}.params,.axes{gap:4px}
.pc-check input,.pc-check select{padding:5px}.ironing-table{padding:1px}.ironing-table table{border-spacing:2px}
}
</style>
