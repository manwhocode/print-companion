<template>
  <details class="flow-result" @toggle="toggle">
    <summary>{{ t.result }}</summary>
    <p>{{ t.how }}</p>
    <p v-if="entry.status==='cancelled'" class="warn">{{ t.partial }}</p>
    <div class="marks">
      <button v-for="i in marks" :key="i" type="button" :aria-pressed="z===2*i" @click="z=i*2">#{{ i }}<small>{{ i*2 }} mm</small></button>
    </div>
    <div class="inputs">
      <label>{{ t.height }}<input type="number" step="0.1" min="0.1" :max="height" v-model.number="z"/></label>
      <label>{{ t.margin }}<select v-model.number="margin"><option v-for="m in [10,15,20]" :key="m" :value="m">{{ m }}%</option></select></label>
    </div>
    <p v-if="valid">{{ t.defect }} ≈ {{ +(q.toFixed(2)) }} mm³/s → <strong>{{ limit }} mm³/s</strong> · {{ temp }} °C</p>
    <p v-if="valid && !allowed" class="warn">{{ t.max }} {{ cap }} mm³/s</p>
    <button type="button" class="result-save" :disabled="busy || !allowed || !ctx" @click="save">{{ t.save }}</button>
    <p role="status">{{ message }}</p>
  </details>
</template>
<script lang="ts">
import Vue from 'vue'
import { Component, Prop, Watch } from 'vue-property-decorator'
import { u1DataRequest } from '@/utils/u1PrinterApi'
import text from '@/utils/flowText.json'
@Component
export default class FlowResult extends Vue {
  @Prop({required:true}) readonly entry!:{id:string;low:string;high:string;step:number;spoolId:string;mode:string;material:'PLA'|'PETG'|'ABS'|'ASA';status:string}
  get t () {return text[this.$i18n.locale.split('-')[0] as keyof typeof text]||text.en}
  z:number|string=''
  margin=10
  busy=false
  message=''
  ctx:{revision:string;inventory:string}|null=null
  get height () {return (Number(this.entry.high)-Number(this.entry.low))/this.entry.step}
  get marks () {return Math.max(0,Math.min(40,Math.ceil(this.height/2)-1))}
  get hf () {return this.entry.mode==='High Flow'}
  get temp () {return (this.hf?{PLA:220,PETG:245,ABS:280,ASA:280}:{PLA:220,PETG:255,ABS:270,ASA:260})[this.entry.material]}
  get cap () {return this.hf?55:32}
  get valid () {return typeof this.z==='number' && this.z>0 && this.z<=this.height}
  get q () {return Number(this.entry.low)+Number(this.z)*this.entry.step}
  get limit () {return Math.floor(this.q*(100-this.margin)/10+1e-8)/10}
  get allowed () {return this.valid && this.limit>=1 && this.limit<=this.cap}
  @Watch('z') @Watch('margin') clear () {this.message=''}
  async toggle (ev:Event) {
    if(!(ev.currentTarget as HTMLDetailsElement).open)return
    this.ctx=null
    try {this.ctx=await u1DataRequest<{revision:string;inventory:string}>('flow_state',{},10000)}
    catch {this.message=this.t.error}
  }
  async save () {
    if(!this.allowed||!this.ctx||this.busy)return
    this.busy=true
    try {
      const r=await u1DataRequest<{limit:number}>('flow_save',{id:this.entry.spoolId,test:this.entry.id,height:this.z,margin:this.margin,previous:this.ctx.revision,inventory:this.ctx.inventory},12000)
      this.message=this.t.saved+' · '+r.limit+' mm³/s'
      this.ctx=await u1DataRequest<{revision:string;inventory:string}>('flow_state',{},10000)
    } catch {this.message=this.t.error} finally {this.busy=false}
  }
}
</script>
<style scoped>
.flow-result{margin-top:8px}.flow-result summary{color:var(--ink);cursor:pointer;padding:7px 0}
.inputs,.marks{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:7px;margin:9px 0}
.marks{grid-template-columns:repeat(auto-fit,minmax(50px,1fr))}
.flow-result input,.flow-result button,.flow-result select{background:#11283c;border:1px solid #536e84;border-radius:8px;color:#e3efff;padding:6px;min-height:40px;width:100%;min-width:0}
.flow-result small{display:block}.warn{color:#ffcb78}
.flow-result button[aria-pressed=true],.flow-result button.result-save{background:var(--ink);color:#071524;font-weight:650}
.flow-result button:disabled{opacity:.5}.flow-result p{margin:8px 0}
</style>
