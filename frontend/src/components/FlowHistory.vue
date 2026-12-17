<template>
  <details class="flow-history" @toggle="toggle">
    <summary>{{ l.title }}</summary>
    <div v-if="open" class="journal">
      <div class="journal-top">
        <small aria-live="polite">{{ loading ? l.loading : error ? l.error : entries.length ? l.prints+' · '+entries.length : l.empty }}</small>
        <button type="button" class="refresh" :disabled="loading" @click="load">{{ l.refresh }}</button>
      </div>
      <div class="journal-list" :aria-busy="loading">
        <article v-for="e in entries" :key="e.key">
          <div class="journal-top">
            <strong>{{ e.mode }} · {{ e.low }}–{{ e.high }} mm³/s</strong>
            <b :class="e.status==='completed'?'done':e.status==='in_progress'?'live':'other'">{{ e.label }}</b>
          </div>
          <div>{{ l.step }} {{ num(e.step) }} · {{ $u1t("Головка") }} {{ e.head }} · {{ e.material }}</div>
          <div class="spool">
            <i v-if="e.hex" :style="{backgroundColor:e.hex}"></i>
            <span>{{ e.spool }}<template v-if="e.hex"> · {{ e.hex }}</template></span>
          </div>
          <small v-if="e.spoolId" :title="e.spoolId">{{ l.spool }} #{{ e.spoolId.slice(0,8) }}<template v-if="e.grams!=null"> · {{ num(e.grams) }} {{ l.g }}</template></small>
          <small v-if="e.review" class="other">{{ l.review }}</small>
          <small><template v-if="e.date">{{ e.date }} · </template>{{ l.job }} #{{ e.id }}</small>
          <small class="filename">{{ e.filename }}</small>
          <flow-result v-if="e.spoolId && !e.review && e.modern && ['completed','cancelled'].includes(e.status)" :entry="e"/>
        </article>
      </div>
    </div>
  </details>
</template>
<script lang="ts">
import Vue from 'vue'
import { Component } from 'vue-property-decorator'
import { httpClientActions as http } from '@/api/httpClientActions'
import { readU1Item } from '@/utils/u1DataClient'
import type { UsageRecord, UsageRow } from '@/utils/u1SpoolStats'
import FlowResult from './FlowResult.vue'
import copy from '@/utils/calibrationCopy.json'

type Row=Partial<UsageRow>
interface Usage {
  records:UsageRecord[]
  archivedRecords?:string[]
  tracked?:{id:string;filename:string;rows:Row[];changed?:boolean}
  active?:{filename:string;paused:boolean}
}
interface Spool { id:string; manufacturer:string; name:string; hex:string; colorId?:string; material:string }
interface Job {job_id:string;filename:string;status:string;start_time:number;end_time?:number}
interface FlowRun {id:string;filename:string;status:string;time:number;rows:Row[];review:boolean}
// The file identifies the preset. The accounting record for this run identifies the spool.
const pattern=/(?:^|\/)PC-(SpeedTestStructure(?:-HF)?|flow)-(PLA|PETG|ASA|ABS)-H([1-4])-(\d{1,2})-(\d{1,2})-(\d(?:\.\d)?)-[a-f0-9]{12}\.gcode$/i
@Component({components:{FlowResult}})
export default class FlowHistory extends Vue {
  open=false
  loading=false
  error=false
  events:FlowRun[]=[]
  inventory:Spool[]=[]
  get locale () {return this.$i18n.locale}
  get l () {return (copy[this.locale.split('-')[0] as keyof typeof copy]||copy.en).history}
  num (v:number) {return v.toLocaleString(this.locale,{maximumFractionDigits:3})}
  toggle (event:Event) {
    this.open=(event.currentTarget as HTMLDetailsElement).open
    if(this.open)this.load()
  }
  async load () {
    if(this.loading)return
    this.loading=true
    this.error=false
    try {
      const [usage,inventory,history]=await Promise.all([
        readU1Item<Usage>('u1_spool_usage_v1').then(r=>r.data.result.value).catch(()=>null),
        readU1Item<{spools:Spool[]}>('u1_spool_inventory_v1').then(r=>r.data.result.value).catch(()=>null),
        http.get<{result:{jobs:Job[]}}>('/server/history/list?limit=50&order=desc',{timeout:6000}).then(r=>r.data.result.jobs).catch(()=>null)
      ])
      this.inventory=inventory?.spools||[]
      const archived=new Set(usage?.archivedRecords||[])
      const runs=new Map<string,FlowRun>()
      const key=(id:string,file:string)=>id+'\n'+file
      for(const r of usage?.records||[]){
        if(archived.has(r.id)||!pattern.test(r.filename))continue
        runs.set(key(r.id,r.filename),{...r,review:r.state==='review'})
      }
      const tracked=usage?.tracked
      for(const job of history||[]){
        const {filename,job_id:id}=job
        if(archived.has(id)||!pattern.test(filename)||runs.has(key(id,filename)))continue
        const current=tracked && tracked.id===id && tracked.filename===filename ? tracked : null
        const status=job.status==='in_progress' && current && usage?.active?.paused?'paused':job.status
        runs.set(key(id,filename),{id,filename,status,time:job.end_time||job.start_time,rows:current?.rows||[],review:!!current?.changed})
      }
      if(!history && tracked && usage?.active?.filename===tracked.filename && pattern.test(tracked.filename)){
        runs.set(key(tracked.id,tracked.filename),{...tracked,status:usage.active.paused?'paused':'in_progress',time:0,review:!!tracked.changed})
      }
      this.events=Array.from(runs.values()).sort((a,b)=>(b.time||Infinity)-(a.time||Infinity))
      this.error=!usage && !history
    } catch {this.error=true;this.events=[]}
    finally {this.loading=false}
  }
  get entries () {
    const spools=new Map(this.inventory.map(s=>[s.id,s] as const))
    const labels:Record<string,string>={completed:this.l.done,cancelled:this.l.cancelled,in_progress:this.l.active,paused:this.l.paused,error:this.l.failed,interrupted:this.l.failed}
    return this.events.map(r=>{
      const [,type,material,head,low,high,step]=pattern.exec(r.filename)!
      const row=r.rows.length===1 ? r.rows[0] : r.rows.find(v=>v.head===Number(head)-1)
      const spoolId=row?.spoolId
      const linked=spoolId ? spools.get(spoolId) : undefined
      const known=linked && linked.material===material && (!row?.colorId || row.colorId===linked.colorId) ? linked : undefined
      const hex=known && /^#[\da-f]{6}$/i.test(known.hex) ? known.hex : ''
      const spool=spoolId ? [known?.manufacturer,row?.name||row?.colorName||known?.name].filter(Boolean).join(' · ') || this.l.spool : this.l.unknown
      return {...r,modern:/^SpeedTestStructure/i.test(type),key:r.id+'\n'+r.filename,mode:/-HF$/i.test(type)?'High Flow':/^flow$/i.test(type)?this.l.legacy:'Standard',
        material,head:row?.head!=null?row.head+1:Number(head),low,high,step:Number(step),spoolId,spool,hex,
        grams:row?.grams,label:labels[r.status]||r.status,date:r.time ? new Date(r.time*1000).toLocaleString(this.locale,{dateStyle:'short',timeStyle:'short'}) : ''}
    })
  }
}
</script>
<style scoped>
.flow-history{border:1px solid #3b536b;border-radius:12px;background:#102235;margin:4px 0 12px}
.flow-history>summary{color:var(--ink);font-weight:650;cursor:pointer;padding:12px 14px;min-height:44px;box-sizing:border-box}
.flow-history[open]>summary{border-bottom:1px solid #354c64}
.journal{padding:10px 12px}
.journal-top,.spool{display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.journal-top{justify-content:space-between}
.spool i{flex:none;width:15px;height:15px;border:1px solid #ffffff96;border-radius:50%}
.spool span{flex:1;min-width:0}
.journal button.refresh{width:auto;padding:6px 12px;border:1px solid #52718d;border-radius:8px;min-height:36px;color:#e3efff;font-weight:600;background:#162e45}
.journal-list{max-height:min(470px,55vh);overflow-y:auto;overscroll-behavior:contain}
article{background:#0b1928;border:1px solid #30475f;border-radius:9px;padding:12px;line-height:1.55;margin-top:8px;overflow-wrap:anywhere}
article strong{color:var(--ink);font-size:15px}
article b{font-size:13px}
small{display:block;color:#b9cde0;font-size:13px}
.filename{font-size:12px;opacity:.85}
.done{color:#8ce5a2}.other{color:#ffcb78}.live{color:#8bcfff}
</style>
