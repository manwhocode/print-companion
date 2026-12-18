<template>
  <div class="boost">
    <button class="rocket" type="button" :aria-pressed="active?'true':'false'" @click="show"><span class="boost-title"><v-icon small>{{ rocket }}</v-icon> {{ active?.pending ? t.pending : t.boost }}</span><span class="boost-data" v-if="active"><span class="boost-dot"> · </span>H{{ active.head+1 }} · {{ active.limit.toLocaleString($i18n.locale) }} {{ $i18n.locale.startsWith('ru') ? "мм³/с" : "mm³/s" }}{{ active.scale ? " · "+factor(active.scale) : "" }}</span></button>
    <span v-if="waiting" role="status">{{ t.checking }}</span>
    <button v-if="active" type="button" :disabled="busy || waiting" @click="change(false)">{{ t.off }}</button>
    <v-dialog v-model="opened" max-width="550" content-class="u1-dialog u1-unified-dialog" scrollable>
      <v-card dark>
        <v-card-title><v-icon class="mr-2">{{ rocket }}</v-icon>{{ t.boost }}</v-card-title>
        <v-card-text class="boost-controls">
          <p>{{ t.description }}</p>
          <p v-if="missingMotion" role="status">{{ $u1t('Для буста нужен фильтр движений u1-base. Калибровки и лимиты катушек сохраняются.') }}</p>
          <p v-if="waiting" role="status">{{ t.checking }}</p>
          <div v-else-if="active">{{ active.pending ? t.pending : t.on }} · H{{ active.head+1 }} · {{ active.limit }} mm³/s{{ active.scale ? " · "+factor(active.scale) : "" }}
            <button type="button" :disabled="busy" @click="change(false)">{{ t.off }}</button>
          </div>
          <template v-else-if="ctx">
            <label>{{ t.spool }}
              <select v-model.number="head" @change="selectHead">
                <option v-for="(s,i) in ctx.heads" :value="i" :key="i" :disabled="!s">H{{ i+1 }} · {{ s ? [s.manufacturer,s.name,s.material,s.hex].join(' · ') : '—' }}</option>
              </select>
            </label>
            <label>{{ t.nozzle }}
              <select v-model="mode" @change="sync"><option value="standard">Standard</option><option value="high_flow">High Flow</option></select>
            </label>
            <template v-if="spool">
              <strong v-if="profile">{{ profile.test ? t.test+' #'+profile.test : t.manual }} · {{ profile.limit }} mm³/s · {{ profile.temp }} °C</strong>

              <details class="manual-flow" :open="!profile">
                <summary>{{ t.manual }}</summary>
                <div class="boost-row">
                  <label>{{ t.max }} (1–{{ cap }} mm³/s)<input type="number" min="1" :max="cap" step="0.1" v-model.number="limit"/></label>
                  <label>{{ t.temp }} °C<input type="number" min="150" max="300" step="1" v-model.number="temp"/></label>
                </div>
                <label class="once-choice"><input type="checkbox" v-model="once" :disabled="busy || waiting" @change="clear"/>{{ t.once }}</label>
                <button v-if="!once" type="button" class="save-rate" :disabled="busy||!valid||!dirty" @click="save">{{ t.save }}</button>
              </details>
              <p v-if="allowed">{{ t.file }} {{ fileLimit }} mm³/s → {{ t.spoolLimit }} <b>{{ selectedLimit }} mm³/s · {{ factor(selectedLimit/fileLimit) }}</b></p>
              <p v-else role="status" class="boost-reason">{{ reason }}</p>
              <label v-if="allowed" class="confirm"><input type="checkbox" v-model="confirmed"/>{{ t.confirm }}</label>
              <button type="button" class="start-boost" :disabled="busy || !allowed || !confirmed" @click="change(true)">{{ speed?.beforeSecond ? t.arm : t.enable }}</button>
            </template>
            <p v-else>{{ t.assign }}</p>
          </template>
          <p v-if="message" role="status">{{ message }}</p>
        </v-card-text>
        <v-card-actions><v-spacer/><v-btn outlined @click="opened=false">{{ $u1t('Закрыть') }}</v-btn></v-card-actions>
      </v-card>
    </v-dialog>
  </div>
</template>
<script lang="ts">
import Vue from 'vue'
import { Component, Prop, Watch } from 'vue-property-decorator'
import { mdiRocketLaunchOutline } from '@mdi/js'
import { u1DataRequest } from '@/utils/u1PrinterApi'
import text from '@/utils/flowText.json'
interface Context {
  heads:({id:string;name:string;manufacturer:string;hex:string;material:string}|null)[]
  items:{id:string;mode:string;limit:number;temp:number;test?:string}[]
  inventory:string
  revision:string
}
@Component
export default class BoostPanel extends Vue {
  @Prop() readonly state!:{state:string;filename:string}|null
  @Prop() readonly speed!:{motionAvailable?:boolean;job?:string;boostJob?:string;beforeSecond?:boolean;printAvailable:boolean;print:number;caps?:Record<string,number>;boostType?:string;boostTypes?:Record<string,string>;boost?:{head:number;limit:number;scale?:number;pending?:boolean}}|null
  get t () {return text[this.$i18n.locale.split('-')[0] as keyof typeof text]||text.en}
  rocket=mdiRocketLaunchOutline
  opened=false
  busy=false
  once=false
  confirmed=false
  message=''
  head=0
  mode='standard'
  limit:number|string=''
  temp:number|string=''
  ctx:Context|null=null
  get missingMotion () {
    return document.documentElement.dataset.companion === 'bespok3d' && (!this.speed || this.speed.motionAvailable === false)
  }
  get active () {return this.speed?.boost}
  get job () {return this.speed?.boostJob || this.speed?.job}
  get spool () {return this.ctx?.heads[this.head]}
  get profile () {return this.ctx?.items.find(s=>s.id===this.spool?.id && s.mode===this.mode)}
  get cap () {return this.mode==='high_flow'?55:32}
  get valid () {return typeof this.temp==='number' && Number.isInteger(this.temp) && this.temp>=150 && this.temp<=300 && typeof this.limit==='number' && this.limit>=1 && this.limit<=this.cap}
  get fileMode () {return this.speed?.boostTypes?.[this.head] || this.speed?.boostType}
  selectHead () {
    this.mode=this.fileMode==='high_flow'?'high_flow':'standard'
    this.sync()
  }
  factor (scale:number) {return scale.toLocaleString(this.$i18n.locale,{maximumFractionDigits:3})+'×'}
  get fileLimit () {return this.speed?.caps?.[this.head]||0}
  get selectedLimit () {return this.once ? Number(this.limit) : this.profile?.limit || 0}
  get dirty () {return this.limit!==this.profile?.limit || this.temp!==this.profile?.temp}
  get reason () {
    if(this.state?.state!=='printing')return this.t.start
    const name=(this.state.filename||'').split('/').pop()||''
    if(/^(?:PC-(?:SpeedTestStructure|flow|temp|ironing)|SpeedTestStructure)/i.test(name))return this.t.fixed
    if(this.speed?.print!==undefined && this.speed.print!==100)return this.t.normal
    if(this.fileLimit && !this.fileMode)return this.t.noType
    if(this.fileMode==='standard' && Number(this.limit)>32)return this.t.standard
    if(this.fileMode==='standard' && (this.mode==='high_flow'||(!this.profile && this.ctx?.items.some(s=>s.id===this.spool?.id && s.mode==='high_flow'))))return this.t.standard
    if(this.fileMode && this.fileMode!==this.mode)return this.t.other
    if(!this.job && this.fileMode)return this.t.warm
    if(this.once&&!this.valid)return this.t.badRange
    if(!this.once&&!this.profile)return this.t.need
    if(!this.once&&this.dirty)return this.t.unsaved
    return this.t.blocked
  }
  get allowed () {return !!(this.state?.state==='printing' && this.job && (this.once || (this.profile && !this.dirty)) && this.valid && this.fileLimit && (this.speed?.boostJob || this.speed?.printAvailable) && this.speed?.print===100 && this.fileMode===this.mode)}
  @Watch('job') jobChanged () {this.once=false;this.clear()}
  @Watch('fileLimit') @Watch('limit') @Watch('temp') clear () {this.confirmed=false}
  sync () {
    this.once=false
    this.clear()
    this.limit=this.profile?.limit??''
    this.temp=this.profile?.temp??''
    this.message=''
  }
  async show () {
    if(this.busy || this.waiting)return
    this.opened=true
    this.ctx=null
    this.message=''
    this.busy=true
    try {
      this.ctx=await u1DataRequest<Context>('flow_state',{},10000)
      const n=this.ctx.heads.findIndex((s,i)=>s && this.speed?.caps?.[i])
      this.head=n>=0?n:Math.max(0,this.ctx.heads.findIndex(s=>s))
      this.selectHead()
    } catch {this.message=this.t.error} finally {this.busy=false}
  }
  async save () {
    if(this.busy||!this.valid||!this.spool||!this.ctx)return
    this.busy=true
    try {
      await u1DataRequest('flow_save',{id:this.spool.id,mode:this.mode,limit:this.limit,temp:this.temp,previous:this.ctx.revision,inventory:this.ctx.inventory},12000)
      this.ctx=await u1DataRequest<Context>('flow_state',{},10000)
      this.sync()
      this.message=this.t.saved
    } catch {this.message=this.t.error} finally {this.busy=false}
  }
  waiting=false
  async change (enabled:boolean) {
    if(this.busy||this.waiting||!this.job||(enabled&&(!this.allowed||!this.confirmed)))return
    this.busy=true
    this.clear()
    this.message=''
    this.waiting=true
    const job=this.job
    const head=this.head
    const confirmedLimit=this.selectedLimit
    const matched=()=>this.active?.head===head && this.active?.limit===confirmedLimit
    try {
      const result=await u1DataRequest<{waiting?:boolean}>('flow_boost',{job,enabled,confirmedLimit,once:this.once,temp:this.temp,head:this.head,mode:this.mode,id:this.spool?.id,revision:this.ctx?.revision,inventory:this.ctx?.inventory},10000,Date.now()/1000+8)
      if(result?.waiting){
        for(let i=0;i<60 && this.job===job;i++){
          if(enabled ? matched() : !this.active)break
          if(i%5===0)this.$emit('refresh')
          await new Promise(resolve=>window.setTimeout(resolve,1000))
        }
        if(this.job!==job || (enabled ? !matched() : !!this.active))throw Error('Unconfirmed')
      }
      this.opened=false
    } catch {
      if(this.job===job && (enabled ? matched() : !this.active))this.opened=false
      else this.message=this.t.error
    }
    finally {this.waiting=false;this.busy=false;this.$emit('refresh')}
  }
}
</script>
<style scoped>
.boost{display:flex;flex-wrap:wrap;justify-content:flex-end;gap:6px;margin-top:8px}
.boost button,.boost-controls button,.boost-controls input[type=number],.boost-controls select{min-height:38px;border-radius:10px;border:1px solid #536e84;color:#f1f6fc;background:#11263b;padding:6px 12px;font-weight:600}
.boost .rocket{display:flex;align-items:center;gap:6px;color:var(--u1-user-accent,#bbf928);border-color:currentColor}
.rocket .v-icon{color:inherit}.boost .rocket[aria-pressed=true],.boost-controls .start-boost{background:var(--u1-user-accent,#bbf928);color:#091422}
.boost-controls label,.boost-controls summary{display:block;color:#cadcec;margin:12px 0}
.boost-controls summary{display:list-item;cursor:pointer;color:var(--u1-user-accent,#bbf928)}
.boost-controls .once-choice,.boost-controls .confirm{display:flex;align-items:center;gap:10px}
.once-choice input,.confirm input{appearance:auto;width:20px;height:20px;flex-shrink:0}
.boost-controls select,.boost-controls input[type=number],.boost-controls button{width:100%;margin-top:5px;min-width:0;box-sizing:border-box}
.boost-controls button:disabled{opacity:.45}
.boost-row{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
.boost-controls p{margin:12px 0!important}.boost-controls strong{color:#eef8ff}
.boost-title{display:inline-flex;align-items:center;gap:6px}
@media(max-width:600px){
  .boost{width:100%;display:flex;flex-direction:column;align-items:stretch}
  .boost .rocket,.boost>button{width:100%;margin:0;min-height:42px}
  .boost .rocket{display:flex;flex-direction:column;justify-content:center;align-items:center;gap:4px;padding:10px 4px;line-height:1.25;text-align:center}
  .boost-title{font-size:clamp(12px,3.8vw,16px);font-weight:700;justify-content:center}
  .boost-data{font-size:13px;font-weight:600;white-space:nowrap;font-variant-numeric:tabular-nums}
  .boost-dot{display:none}
}
</style>
