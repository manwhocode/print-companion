<template>
  <div class="boost">
    <button class="rocket" type="button" :aria-pressed="active?'true':'false'" @click="show"><span class="boost-title"><v-icon small>{{ rocket }}</v-icon> {{ active?.pending ? t.pending : t.boost }} · Turbo</span><span class="boost-data" v-if="active?.heads"> · {{ headList }} · {{ activeLabel }}</span><span class="boost-data" v-else-if="active"><span class="boost-dot"> · </span>H{{ active.head+1 }} · {{ active.limit.toLocaleString(locale) }} {{ locale.startsWith('ru') ? "мм³/с" : "mm³/s" }}</span></button>
    <span v-if="waiting" role="status">{{ t.checking }}</span>
    <span v-else-if="!opened && !ctx && message" role="status">{{ message }}</span>
    <button v-if="active" type="button" :disabled="busy || waiting || !stopJob" @click="change(false)">{{ t.off }}</button>
    <div v-if="active || warning" role="status" class="boost-metrics">
      <span v-if="active">{{ u.live }} {{ flow }} mm³/s · {{ u.saved }} {{ seconds(speed?.boostSaved) }}</span>
      <span v-if="projected"> · {{ u.projected }} {{ projected }}</span>
      <span v-if="warning" class="boost-warning">{{ warning }}</span>
    </div>
    <v-dialog v-model="opened" max-width="550" content-class="u1-dialog u1-unified-dialog" scrollable>
      <v-card dark>
        <v-card-title class="boost-heading"><v-icon class="mr-2">{{ rocket }}</v-icon><span>{{ t.boost }}</span></v-card-title>
        <v-card-text class="boost-controls">
          <p>{{ surfaceText[2] }}</p>
          <div class="turbo-setting" v-if="speed?.turboAvailable && (active || (ctx && job))">
            <strong>{{ surfaceText[3] }} · ≤ 500 {{ locale.startsWith('ru') ? 'мм/с' : 'mm/s' }}</strong>
            <small>{{ surfaceText[4] }}</small>
          </div>
          <div v-if="speed?.surfaceBoost && (active || (ctx && job))" class="surface-settings">
            <label class="confirm"><input type="checkbox" :checked="active ? !!((active.surfaces || 0) & 1) : outer" :disabled="busy || !!active" @change="toggleSurface(1)"/>{{ surfaceText[0] }}</label>
            <label class="confirm"><input type="checkbox" :checked="active ? !!((active.surfaces || 0) & 2) : top" :disabled="busy || !!active" @change="toggleSurface(2)"/>{{ surfaceText[1] }}</label>
          </div>
          <div v-if="speed?.lastBoost" class="last-run">
            <b>{{ u.last }}</b> · {{ speed.lastBoost.file }}<br>
            {{ lastHeads }} · {{ u.saved }} {{ seconds(speed.lastBoost.saved) }}
          </div>
          <small v-if="active || speed?.lastBoost">{{ u.estimate }}</small>
          <p v-if="missingMotion" role="status">{{ $u1t('Для буста нужен фильтр движений u1-base. Калибровки и лимиты катушек сохраняются.') }}</p>
          <p v-if="waiting" role="status">{{ t.checking }}</p>
          <div v-else-if="active">
            <div class="boost-item" v-for="r in active.heads || [active]" :key="r.head">
              <strong>H{{ r.head+1 }} · {{ r.limit }} mm³/s</strong>
              <small>{{ r.pending ? t.pending : t.on }}</small>
            </div>
            <button type="button" :disabled="busy || !stopJob" @click="change(false)">{{ t.off }}</button>
          </div>
          <template v-else-if="ctx">
            <template v-if="options.length">
              <div class="boost-tabs">
                <button type="button" :aria-pressed="!multi" @click="choose(false)">{{ u.one }}</button>
                <button type="button" :aria-pressed="multi" @click="choose(true)">{{ u.auto }}</button>
              </div>
            </template>
            <template v-if="multi && options.length">
              <p>{{ u.hint }}</p>
              <label v-for="r in options" :key="r.head" class="boost-item">
                <input type="checkbox" v-model="chosen" :value="r.head" :disabled="busy || !!r.reason" @change="clear"/>
                <span>H{{ r.head+1 }} · {{ ctx.heads[r.head]?.name || '—' }}<br>
                  <small v-if="temporaryFor(r.head)">{{ $u1t('Временный лимит') }} · </small>
                  <small v-if="r.reason">{{ why(r.reason) }}</small>
                  <strong v-else>{{ r.cap }} → {{ r.limit }} mm³/s · {{ r.temp }} °C</strong>
                </span>
              </label>
              <label class="confirm"><input type="checkbox" v-model="confirmed" :disabled="!groupReady"/>{{ u.confirm }}</label>
              <button type="button" class="start-boost" :disabled="busy || !groupReady || !confirmed" @click="change(true)">{{ speed?.beforeSecond ? t.arm : t.enable }}</button>
            </template>
            <template v-else>
            <label>{{ t.spool }}
              <select v-model.number="head" @change="selectHead">
                <option v-for="(s,i) in ctx.heads" :value="i" :key="i" :disabled="!s">H{{ i+1 }} · {{ s ? [s.manufacturer,s.name,s.material,s.hex].join(' · ') : '—' }}</option>
              </select>
            </label>
            <label>{{ t.nozzle }}
              <select v-model="mode" :disabled="!!draft" @change="sync"><option value="standard">Standard</option><option value="high_flow">High Flow</option></select>
            </label>
            <template v-if="spool">
              <strong v-if="draft">{{ $u1t('Временный лимит') }} · {{ draft.limit }} mm³/s · {{ draft.temp }} °C</strong>
              <strong v-else-if="profile">{{ profile.test ? t.test+' #'+profile.test : t.manual }} · {{ profile.limit }} mm³/s · {{ profile.temp }} °C</strong>

              <details v-if="!draft" class="manual-flow" :open="!profile">
                <summary>{{ t.manual }}</summary>
                <div class="boost-row">
                  <label>{{ t.max }} (1–{{ cap }} mm³/s)<input type="number" min="1" :max="cap" step="0.1" v-model.number="limit"/></label>
                  <label>{{ t.temp }} °C<input type="number" min="150" max="300" step="1" v-model.number="temp"/></label>
                </div>
                <label class="once-choice"><input type="checkbox" v-model="once" :disabled="busy || waiting" @change="clear"/>{{ t.once }}</label>
                <button v-if="!once" type="button" class="save-rate" :disabled="busy||!valid||!dirty" @click="save">{{ t.save }}</button>
              </details>
              <p v-if="allowed">{{ t.file }} {{ fileLimit }} mm³/s → {{ once ? $u1t('Временный лимит') : t.spoolLimit }} <b>{{ selectedLimit }} mm³/s</b></p>
              <p v-else role="status" class="boost-reason">{{ reason }}</p>
              <label v-if="allowed" class="confirm"><input type="checkbox" v-model="confirmed"/>{{ t.confirm }}</label>
              <button type="button" class="start-boost" :disabled="busy || !allowed || !confirmed" @click="change(true)">{{ speed?.beforeSecond ? t.arm : t.enable }}</button>
            </template>
            <p v-else>{{ t.assign }}</p>
            </template>
          </template>
          <p v-if="message" role="status">{{ message }}</p>
        </v-card-text>
        <v-card-actions><v-spacer/><v-btn class="boost-close" outlined @click="opened=false">{{ $u1t('Закрыть') }}</v-btn></v-card-actions>
      </v-card>
    </v-dialog>
  </div>
</template>
<script lang="ts">
import Vue from 'vue'
import i18n, { u1t } from '@/plugins/i18n'
import { Component, Prop, Watch } from 'vue-property-decorator'
import { mdiRocketLaunchOutline } from '@mdi/js'
import { u1DataRequest } from '@/utils/u1PrinterApi'
import text from '@/utils/flowText.json'
import surfaces from '@/utils/boostSurfaces.json'
import { plus } from '@/utils/companionPlus'
import { flowCap, validFlow, validProfile, type TemporaryFlow } from '@/utils/temporaryFlow'
type Option = {head:number;id:string;reason?:string;mode:string;limit:number;cap:number;temp:number;once?:boolean}
type Active = {turbo?:boolean;surfaces?:number;head:number;limit:number;temp?:number;pending?:boolean}
interface Context {
  options?:Option[]
  heads:({id:string;name:string;manufacturer:string;hex:string;material:string}|null)[]
  items:{id:string;mode:string;limit:number;temp:number;test?:string}[]
  inventory:string
  revision:string
}
@Component
export default class BoostPanel extends Vue {
  @Prop({default:()=>[]}) readonly temporary!: TemporaryFlow[]
  temporaryFor (head:number) {return this.temporary.find(r=>r.head===head)}
  get draft () {return this.temporaryFor(this.head)}
  private draftsChanged=false
  @Watch('temporary') invalidateDrafts () {
    this.clear()
    this.ctx=null
    if(this.busy)this.draftsChanged=true
    else this.opened=false
  }
  @Prop() readonly state!:{state:string;filename:string;progress?:number}|null
  @Prop() readonly speed!:{turboAvailable?:boolean;surfaceBoost?:boolean;motionAvailable?:boolean;job?:string;boostJob?:string;boostOffJob?:string|null;beforeSecond?:boolean;printAvailable:boolean;print:number;caps?:Record<string,number>;boostType?:string;boostTypes?:Record<string,string>;boost?:Active & {heads?:Active[];activeHead?:number};boostReason?:string;rejectedHead?:number;boostSaved?:number;lastBoost?:{file:string;saved:number;heads:number[]}}|null
  get t () {return text[i18n.locale.split('-')[0] as keyof typeof text]||text.en}
  get locale () {return i18n.locale}
  get u () { return plus(i18n.locale) }
  outer=false
  top=false
  get surfaceText () {
    const lang=this.locale.replace('_','-')
    return surfaces[lang as keyof typeof surfaces] || surfaces[lang.split('-')[0] as keyof typeof surfaces] || surfaces.en
  }
  toggleSurface (bit:number) {
    if(this.busy || this.active)return
    if(bit===1)this.outer=!this.outer
    else this.top=!this.top
    this.clear()
  }
  get surfaces () {return this.speed?.surfaceBoost ? (this.outer ? 1 : 0)+(this.top ? 2 : 0) : 0}
  multi=false
  chosen:number[]=[]
  optionsJob=''
  get headList () {return this.active?.heads?.map(r=>'H'+(r.head+1)).join(' / ')}
  get lastHeads () {return this.speed?.lastBoost?.heads.map(h=>'H'+(h+1)).join(' · ')}
  get activeLabel () {
    const row=this.active?.heads?.find(r=>r.head===this.active?.activeHead)
    return row ? 'H'+(row.head+1)+' · '+row.limit+' mm³/s' : this.u.stock
  }
  get flow () {
    const v=this.$typedState.printer.printer.motion_report?.live_extruder_velocity
    return typeof v==='number' && Number.isFinite(v) ? (Math.max(0,v)*Math.PI*.875**2).toFixed(1) : '—'
  }
  seconds (s=0) {return (s<0?'−':'')+this.$filters.formatCounterSeconds(Math.round(Math.abs(s)))}
  get projected () {
    const p=this.state?.progress || 0, s=this.speed?.boostSaved || 0
    return p>=.1 && p<1 && s>0 ? this.seconds(s/p) : ''
  }
  get warning () {
    const r=this.speed?.boostReason
    if(!r || this.state?.state!=='printing')return ''
    const head=this.speed?.rejectedHead
    return r==='speed' ? this.t.normal : (head==null ? '' : 'H'+(head+1)+' · ')+this.why(r)
  }
  why (reason:string) {
    return ({file:this.u.notInFile,assign:this.t.assign,nozzle:this.t.other,need:this.t.need,badRange:this.t.badRange,low:this.u.low,material:this.u.material,temperature:this.u.temp} as Record<string,string>)[reason]||this.t.blocked
  }
  get options () {
    if(this.optionsJob!==this.job)return []
    return (this.ctx?.options || []).map(r=>{
      const draft=this.temporaryFor(r.head)
      if(!draft || r.reason)return r
      return r.once && r.id===draft.id && r.temp===draft.temp && r.limit===draft.limit &&
        r.mode===draft.mode ? r : {...r,reason:'need'}
    })
  }
  get selected () {return this.options.filter(r=>!r.reason && this.chosen.includes(r.head))}
  get groupReady () {return !!(this.speed?.turboAvailable && this.job && this.job===this.speed?.boostJob && this.state?.state==='printing' && this.speed?.print===100 && this.selected.length)}
  choose (group:boolean) {
    this.outer=this.top=false
    this.multi=group
    this.chosen=group ? this.options.filter(r=>!r.reason).map(r=>r.head) : []
    this.clear()
    this.message=''
  }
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
  get stopJob () {return this.job || this.speed?.boostOffJob}
  get spool () {return this.ctx?.heads[this.head]}
  get profile () {return this.ctx?.items.find(s=>s.id===this.spool?.id && s.mode===this.mode)}
  get cap () {return flowCap(this.mode)}
  get valid () {
    const check = !this.once && this.profile && !this.dirty ? validProfile : validFlow
    return check(this.mode, this.limit, this.temp)
  }
  get fileMode () {return this.speed?.boostTypes?.[this.head] || this.speed?.boostType}
  selectHead () {
    this.mode=this.draft?.mode || (this.fileMode==='high_flow'?'high_flow':'standard')
    this.sync()
  }
  get fileLimit () {return this.speed?.caps?.[this.head]||0}
  get selectedLimit () {return this.once ? Number(this.limit) : this.profile?.limit || 0}
  get dirty () {return this.limit!==this.profile?.limit || this.temp!==this.profile?.temp}
  get reason () {
    if(this.state?.state!=='printing')return this.t.start
    if(this.draft && this.draftReason)return this.why(this.draftReason)
    const name=(this.state.filename||'').split('/').pop()||''
    if(/^(?:PC-(?:SpeedTestStructure|flow|temp|ironing)|SpeedTestStructure)/i.test(name))return this.t.fixed
    if(this.speed?.print!==undefined && this.speed.print!==100)return this.t.normal
    if(this.fileLimit && !this.fileMode)return this.t.noType
    if(this.fileMode==='standard' && Number(this.limit)>32)return this.t.standard
    if(this.fileMode==='standard' && (this.mode==='high_flow'||(!this.profile && this.ctx?.items.some(s=>s.id===this.spool?.id && s.mode==='high_flow'))))return this.t.standard
    if(this.fileMode && this.fileMode!==this.mode)return this.t.other
    if(!this.job && this.fileMode)return this.t.warm
    if(this.selectedLimit && this.selectedLimit<=this.fileLimit)return this.u.low
    if(this.once&&!this.valid)return this.t.badRange
    if(!this.once&&!this.profile)return this.t.need
    if(!this.once&&this.dirty)return this.t.unsaved
    return this.t.blocked
  }
  get draftReason () {
    if(!this.draft)return ''
    const option=this.options.find(r=>r.head===this.head)
    if(option?.reason)return option.reason
    return option?.once ? '' : 'need'
  }
  get allowed () {return !!(!this.draftReason && this.state?.state==='printing' && this.job && (this.once || (this.profile && !this.dirty)) && this.valid && this.fileLimit && this.speed?.turboAvailable && this.selectedLimit>this.fileLimit && (this.speed?.boostJob || this.speed?.printAvailable) && this.speed?.print===100 && this.fileMode===this.mode)}
  @Watch('job') jobChanged () {
    // Pause temporarily hides the job ID. Keep the form, never the confirmation.
    if(this.job && this.job!==this.optionsJob)this.once=!!this.draft
    this.choose(false)
    if(this.opened && !this.busy && !this.waiting && this.job && (this.job!==this.optionsJob || !this.ctx)) void this.show()
  }
  @Watch('fileLimit') @Watch('limit') @Watch('temp') clear () {this.confirmed=false}
  sync () {
    this.once=!!this.draft
    this.clear()
    this.limit=this.draft?.limit??this.profile?.limit??''
    this.temp=this.draft?.temp??this.profile?.temp??''
    this.message=''
  }
  async readContext () {
    const temporary=this.temporary
    const job=this.optionsJob
    const ctx=await u1DataRequest<Context>('flow_state',{job,...(temporary.length ? {temporary} : {})},10000)
    if(temporary!==this.temporary || job!==(this.job||''))throw Error('Refresh Turbo')
    return ctx
  }
  async finishRequest (): Promise<void> {
    this.busy=false
    const reload=this.draftsChanged
    this.draftsChanged=false
    // The watcher skips changes while busy. Refresh data only, never replay a command.
    if(this.opened && (reload || (this.job && this.job!==this.optionsJob))){
      await this.show()
      if(reload && this.opened && !this.ctx){
        this.opened=false
        this.message=u1t('Профили изменились. Обновите окно.')
      }
    }
  }
  async show (): Promise<void> {
    if(this.busy || this.waiting)return
    this.opened=true
    this.ctx=null
    this.message=''
    this.busy=true
    try {
      this.choose(false)
      this.optionsJob=this.job||''
      this.ctx=await this.readContext()
      const n=this.ctx.heads.findIndex((s,i)=>s && this.speed?.caps?.[i])
      this.head=n>=0?n:Math.max(0,this.ctx.heads.findIndex(s=>s))
      this.selectHead()
      const inFile=this.options.filter(r=>this.speed?.caps?.[r.head])
      const drafts=inFile.filter(r=>this.temporaryFor(r.head))
      if(drafts.length && inFile.length>1){
        this.choose(true)
        if(drafts.some(r=>r.reason))this.chosen=[]
      }
    } catch {this.message=this.t.error} finally {await this.finishRequest()}
  }
  async save () {
    if(this.busy||this.once||this.draft||!this.valid||!this.spool||!this.ctx)return
    this.busy=true
    try {
      await u1DataRequest('flow_save',{id:this.spool.id,mode:this.mode,limit:this.limit,temp:this.temp,previous:this.ctx.revision,inventory:this.ctx.inventory},12000)
      if(this.job && this.job!==this.optionsJob)return
      this.ctx=await this.readContext()
      this.sync()
      this.message=this.t.saved
    } catch {this.message=this.t.error} finally {await this.finishRequest()}
  }
  waiting=false
  async change (enabled:boolean) {
    const currentJob = () => enabled ? this.job : this.stopJob
    const job = currentJob()
    if(this.busy || this.waiting || !job)return
    if(!enabled && this.state?.state==='paused' && !this.active)return
    if(enabled && (!(this.multi?this.groupReady:this.allowed) || !this.confirmed))return
    this.busy=true
    this.clear()
    this.message=''
    this.waiting=true
    const head=this.head
    const confirmedLimit=this.selectedLimit
    const group=enabled && this.multi ? this.selected : undefined
    const surfaces=this.surfaces
    const expected=group ? group.map(({head,limit,temp})=>({head,limit,temp})) : [{head,limit:confirmedLimit,temp:Number(this.temp)}]
    const matched=()=>{
      const active=this.active
      if(currentJob()!==job || active?.turbo!==true || (active.surfaces===undefined ? 0 : active.surfaces)!==surfaces)return false
      const actual=active.heads===undefined && !group ? [active] : active.heads
      const matches=(s:Active)=>expected.some(r=>s?.head===r.head && s.limit===r.limit && s.temp===r.temp)
      // The focused row and full list must describe the same plan.
      if(('head' in active || 'limit' in active || 'temp' in active) && !matches(active))return false
      return Array.isArray(actual) && actual.length===expected.length && actual.every(matches) &&
        new Set(actual.map(s=>s.head)).size===expected.length
    }
    try {
      const result=await u1DataRequest<{ok?:boolean;waiting?:boolean}>('flow_boost',{job,enabled,...(enabled ? {turbo:true} : {}),...(enabled && surfaces ? {surfaces} : {}),revision:this.ctx?.revision,inventory:this.ctx?.inventory,...(group ? {heads:group} : {confirmedLimit,once:this.once,temp:this.temp,head:this.head,mode:this.mode,id:this.spool?.id})},10000,Date.now()/1000+8)
      // A late success for another print is just as stale as a late timeout.
      if(currentJob()!==job)return
      if(result?.waiting===true){
        for(let i=0;i<60 && currentJob()===job;i++){
          if(enabled ? matched() : !this.active)break
          if(i%5===0)this.$emit('refresh')
          await new Promise(resolve=>window.setTimeout(resolve,1000))
        }
        if(currentJob()!==job)return
        if(enabled ? !matched() : !!this.active)throw Error('Unconfirmed')
      } else if(result?.ok!==true){this.message=this.t.error;return}
      this.opened=false
    } catch {
      if(currentJob()!==job)return
      if(enabled ? matched() : !this.active)this.opened=false
      else this.message=this.t.error
    }
    finally {this.waiting=false;this.$emit('refresh');await this.finishRequest()}
  }
}
</script>
<style scoped>
/* The close action is in the footer, so this title needs no button gutter. */
.v-card > .v-card__title.boost-heading{padding-inline-end:20px !important;flex-wrap:nowrap;word-break:normal;overflow-wrap:anywhere}
@media(max-width:360px){.v-card__title.boost-heading{font-size:16px;line-height:1.3}}
.boost-metrics,.last-run{width:100%;font-size:13px;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}
.boost-warning{display:block;color:#ffcb60}
.turbo-setting{padding:0 12px;border:1px solid var(--u1-user-accent,#bbf928);border-radius:10px}
.turbo-setting small{display:block;line-height:1.45;margin-bottom:12px}
.turbo-setting strong{display:block;margin:10px 0;color:var(--u1-user-accent,#bbf928)}
.surface-settings{border:1px solid #536e84;border-radius:10px;padding:0 12px;margin:12px 0}
.boost-controls .surface-settings label{margin:0;min-height:44px}
.surface-settings label+label{border-top:1px solid #536e8466}
.surface-settings input{accent-color:var(--u1-user-accent,#bbf928)}
.boost-tabs{display:grid;grid-template-columns:1fr 1fr;gap:6px}
.boost-tabs button[aria-pressed=true]{border-color:var(--companion-accent);color:var(--companion-accent)}
.boost-controls .boost-item{display:flex;align-items:center;gap:12px;border-bottom:1px solid #536e8466;padding:10px 0;overflow-wrap:anywhere}
.boost-item input{appearance:auto;width:20px;height:20px;flex-shrink:0}
.last-run{padding:10px;border-radius:10px;background:#102538;margin-bottom:8px}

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
  .boost .rocket,.boost>button{width:100%;margin:0;min-height:44px}
  .boost-close.v-btn,.boost-controls button,.boost-controls input[type=number],.boost-controls select{min-height:44px}
  .boost .rocket{display:flex;flex-direction:column;justify-content:center;align-items:center;gap:4px;padding:10px 4px;line-height:1.25;text-align:center}
  .boost-title{font-size:clamp(12px,3.8vw,16px);font-weight:700;justify-content:center}
  .boost-data{font-size:13px;font-weight:600;white-space:nowrap;font-variant-numeric:tabular-nums}
  .boost-dot{display:none}
}
</style>
