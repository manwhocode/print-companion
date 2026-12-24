<template>
  <div class="ready-model">
    <template v-if="model">
      <small>{{ rangeTenths ? flowSummary : l.ready }} · {{ material }} · {{ $u1t('Головка') }} {{ tools.map(t=>t+1).join(', ') }} · 0.4 mm · PEI</small>
      <template v-if="file">
        <div class="ready-file" role="status"><strong>✓ {{ l.done }}</strong><div>{{ file }}</div></div>
        <button type="button" class="send-model review-model" @click="review" :disabled="busy || mismatch"><span v-if="model.startsWith('quadtemp') || model.startsWith('temp')">{{ tools.length===4 ? 'H1–H4' : 'H'+(tools[0]+1) }} · </span>{{ $u1t("Проверить файл и катушки") }} →</button>
      </template>
      <button v-else type="button" class="send-model" @click="send" :disabled="busy || mismatch">{{ busy ? l.wait : rangeTenths ? help.flowAction : l.send }}</button>
      <div v-if="error" class="warning-text" role="alert">{{ l.error }}</div>
      <small>{{ rangeTenths ? help.flowHint : file ? help.file : l.hint }}</small>
    </template>
    <template v-else>
      <small>{{ l.custom }}</small>
      <button type="button" class="reset-model" @click="$emit('reset')">{{ l.reset }}</button>
    </template>
  </div>
</template>
<script lang="ts">
import Vue from 'vue'
import { Component, Prop, Watch } from 'vue-property-decorator'
import { u1DataRequest } from '@/utils/u1PrinterApi'
import guide from '@/utils/calibrationGuide.json'
import { helpCopy } from '@/utils/calHelp'
@Component
export default class ReadyModel extends Vue {
  @Prop({required:true}) readonly model!:string
  @Prop({required:true}) readonly material!:string
  @Prop({required:true}) readonly tools!:number[]
  @Prop({required:true}) readonly mismatch!:boolean
  busy=false
  file=''
  @Prop({type:Array}) readonly rangeTenths?:number[]
  @Prop({default:false}) readonly highFlowConfirmed!:boolean
  @Prop({default:false}) readonly aboveRatedConfirmed!:boolean
  get confirmedSpec () {
    if(this.model.endsWith('hf') && this.model!=='flowhf')return {...this.spec,highFlowConfirmed:this.highFlowConfirmed}
    if(this.model==='flow' && this.rangeTenths && this.rangeTenths[1]>320)return {...this.spec,aboveRatedConfirmed:this.aboveRatedConfirmed}
    return this.model==='flowhf' ? {...this.spec,highFlowConfirmed:this.highFlowConfirmed,aboveRatedConfirmed:this.aboveRatedConfirmed} : this.spec
  }
  get help () { return helpCopy(this.$i18n.locale) }
  get flowSummary () {
    const [start,end,step]=(this.rangeTenths || []).map(n=>n/10)
    return start+' → '+end+' mm³/s · +'+step+' / mm'
  }
  error=false
  get l () {return guide[this.$i18n.locale.split('-')[0] as keyof typeof guide]||guide.en}
  get signature () {return JSON.stringify(this.spec)}
  get spec () {return {kind:this.model, material:this.material, tools:[...this.tools], ...(this.rangeTenths ? {rangeTenths:[...this.rangeTenths]} : {})}}
  timer=0
  generation=0
  mounted () {this.reset()}
  beforeDestroy () {window.clearTimeout(this.timer);this.generation++}
  @Watch('file') notify () {this.$emit('found',!!this.file)}
  @Watch('signature') reset () {
    window.clearTimeout(this.timer)
    const current=++this.generation
    this.file=''
    this.error=false
    this.busy=!!this.model
    if(!this.model)return
    this.timer=window.setTimeout(async()=>{
      try {
        const found=await u1DataRequest<{filename:string}>('ready_model_find',this.spec,12000)
        if(current===this.generation)this.file=found?.filename || ''
      } catch { /* The regular upload stays available if discovery fails. */ }
      finally {if(current===this.generation)this.busy=false}
    },220)
  }
  review () {
    if(!this.file || this.mismatch || this.busy)return
    this.$emit('review',{filename:this.file, ready:this.confirmedSpec})
  }
  async send () {
    if(this.busy||!this.model||this.mismatch||this.file)return
    this.busy=true
    this.error=false
    const current=this.generation
    try {
      const r=await u1DataRequest<{filename:string}>('ready_model',this.confirmedSpec,55000)
      if(!r?.filename)throw Error('upload')
      if(current===this.generation)this.file=r.filename
    } catch { if(current===this.generation)this.error=true }
    finally {if(current===this.generation)this.busy=false}
  }
}
</script>
<style scoped>
.ready-model{margin:15px 0 10px;overflow-wrap:anywhere;line-height:1.5}
.ready-model small{display:block;color:#b9cde0}
.ready-file{margin:10px 0 3px;padding:10px 12px;border:1px solid #456581;border-radius:9px;font-size:13px}
.ready-file strong{color:var(--u1-dialog-accent,#bdff36);font-size:15px}
.ready-model button{cursor:pointer;width:100%;margin:7px 0;border-radius:9px;padding:10px;font-weight:650;min-height:44px}
.ready-model .send-model{background:var(--u1-dialog-accent,#bdff36);color:#091422}
.ready-model .reset-model{color:var(--u1-dialog-accent,#bdff36);border:1px solid currentColor}
.ready-model button:disabled{opacity:.55;cursor:default}
.warning-text{color:#ffc672}
</style>
