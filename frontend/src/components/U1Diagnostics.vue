<template>
  <section class="pc-diagnostics" aria-live="polite">
    <div class="summary">
      <b>U1 · {{ sample?.version }}</b>
      <v-btn small outlined :loading="busy" @click="load">{{ $u1t('Обновить') }}</v-btn>
    </div>
    <v-alert type="warning" dense v-if="error">{{ u.err }}</v-alert>
    <template v-if="sample">
      <div class="metrics">
        <div v-for="k in counters" :key="k">
          <small>{{ k==='cpu' ? 'CPU' : u[k] }}</small>
          <b>{{ percent(k) }}</b>
          <v-progress-linear :value="value(k) || 0" rounded height="5"/>
          <small v-if="k!=='cpu' && sample[k]">{{ amount(sample[k][1]) }} {{ u.free }}</small>
        </div>
      </div>
      <div class="line"><b>Klipper</b><span :class="{warn:sample.klipper!=='ready'}">{{ sample.klipper }} · {{ sample.job }}</span></div>
      <div class="line" v-for="(ok,name) in checks" :key="name">
        <span>{{ name }}</span><span :class="ok?'ok':'warn'">{{ ok ? u.available : t.unsupported }}</span>
      </div>
      <div v-if="managed && sample.services.feeders==='on'" class="line"><span>{{ u.feed }}</span><span class="warn">{{ u.read }}</span></div>
      <h4>{{ u.core }} · {{ count }}/{{ keys.length }}</h4>
      <div v-for="k in keys" :key="k" class="line">
        <span>{{ names[k] }}</span>
        <span :class="status(k)">{{ description(k) }}</span>
      </div>
    </template>
  </section>
</template>
<script lang="ts">
import Vue from 'vue'
import i18n from '@/plugins/i18n'
import { Component } from 'vue-property-decorator'
import { moduleKeys, moduleLabels, type ModuleName, type ModuleState } from '@/utils/u1Modules'
import { plus } from '@/utils/companionPlus'
import { u1DataRequest } from '@/utils/u1PrinterApi'
type Meter='cpu'|'ram'|'disk'
type Sample=Partial<Record<Meter,number[]>> & {
  version:string;services:ModuleState;klipper:string;job?:string;group?:boolean;dryer?:boolean;magnets?:boolean
  capabilities?:Record<string,boolean>
}
@Component
export default class U1Diagnostics extends Vue {
  sample:Sample|null=null
  cpu:number|null=null
  error=false
  busy=false
  stopped=false
  timer=0
  managed=document.documentElement.dataset.companion==='bespok3d'
  counters:Meter[]=['cpu','ram','disk']
  keys=moduleKeys
  get u () {return plus(i18n.locale)}
  get t () {return moduleLabels(i18n.locale)}
  get names () {return {...this.t,voice:'Alexa',assistant:'GPT',telegram:'Telegram'}}
  get count () {return this.keys.filter(k=>this.status(k)==='on').length}
  status (k:ModuleName) {return this.sample?.services[k] || 'missing'}
  description (k:ModuleName) {
    const s=this.status(k)
    return s==='on' ? this.$u1t('Включено') : s==='off' ? this.$u1t('Выключено') : this.t[s]
  }
  get checks () {
    const d=this.sample
    return {K:d?.capabilities?.pressureAdvance,[this.t.temperatures]:d?.capabilities?.temperatures,
      [this.t.motion]:d?.capabilities?.motion,[this.u.auto]:d?.group,[this.u.dryer]:d?.dryer,[this.u.magnets]:d?.magnets}
  }
  amount (bytes:number) {return bytes>=1073741824?(bytes/1073741824).toFixed(1)+' GiB':Math.round(bytes/1048576)+' MiB'}
  value (k:Meter) {
    if(k==='cpu')return this.cpu
    const a=this.sample?.[k]
    return a?.[0] ? Math.round(100*(1-a[1]/a[0])) : null
  }
  percent (k:Meter) {const n=this.value(k);return n===null?'—':n+'%'}
  mounted () {void this.load()}
  beforeDestroy () {this.stopped=true;window.clearTimeout(this.timer)}
  async load () {
    if(this.busy||this.stopped)return
    window.clearTimeout(this.timer)
    this.busy=true
    try {
      if(document.hidden)return
      const d=await u1DataRequest<Sample>('diagnostics_state',{},7000)
      const a=this.sample?.cpu, b=d.cpu
      this.cpu=a&&b&&b[0]>a[0]?Math.max(0,Math.min(100,Math.round(100*(1-(b[1]-a[1])/(b[0]-a[0]))))):null
      this.sample=d
      this.error=false
    } catch {this.sample=null;this.error=true}
    finally {
      this.busy=false
      if(!this.stopped)this.timer=window.setTimeout(()=>this.load(),this.sample?.cpu&&this.cpu===null?1200:5000)
    }
  }
}
</script>
<style scoped>
.summary,.line{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:8px 0}
.line{border-bottom:1px solid #799ab72e;font-size:14px}
.line span:last-child{text-align:right}
.metrics{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:7px;margin:10px 0}
.metrics>div{background:#102438;border:1px solid #35516b;border-radius:10px;padding:9px;overflow-wrap:anywhere}
.metrics small{color:#bed1e5;line-height:1.2;display:block;margin:4px 0;font-size:12px}
.metrics b{display:block;font-size:22px;margin:4px 0}
.on,.ok{color:#7fe3aa}.warn,.missing,.restart,.incompatible,.dependency,.failed{color:#ffcb60}
.off{opacity:.7}h4{margin-top:16px}
</style>
