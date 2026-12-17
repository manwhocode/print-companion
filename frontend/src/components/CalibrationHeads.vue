<template>
  <div class="calibration-heads">
    <v-progress-linear v-if="!heads && !failed" indeterminate />
    <v-btn v-if="failed" outlined small @click="refresh">{{ $u1t("Обновить с принтера") }}</v-btn>
    <slot v-if="heads" :heads="heads" :inventory="inventory" :assigned="assigned" />
  </div>
</template>
<script lang="ts">
import Vue from 'vue'
import { Component, Prop } from 'vue-property-decorator'
import { httpClientActions as http } from '@/api/httpClientActions'
import { assignedHeadSpool } from '@/utils/u1HeadSpool'
import type { TaskConfig } from '@/utils/u1Filament'
import type U1SpoolInventory from './U1SpoolInventory.vue'

type Inventory = U1SpoolInventory['inventory']
type Head = {loaded:boolean;material:string;hex:string;liveMaterial:string;liveHex:string}

// Only mounted for the open print test. Never read or overwrite the editor's draft.
@Component
export default class CalibrationHeads extends Vue {
  @Prop({required:true}) readonly readInventory!: () => Promise<Inventory>
  heads: Head[] | null = null
  inventory: Inventory | null = null
  failed=false
  timer=0
  busy=false
  stopped=false

  get assigned () {
    return this.heads?.map((head,i)=>assignedHeadSpool(head,i,this.inventory)) || []
  }
  mounted () {
    document.addEventListener('visibilitychange',this.refresh)
    void this.refresh()
  }
  beforeDestroy () {
    this.stopped=true
    window.clearTimeout(this.timer)
    document.removeEventListener('visibilitychange',this.refresh)
  }
  async refresh () {
    window.clearTimeout(this.timer)
    if(this.stopped || this.busy || document.hidden)return
    this.busy=true
    try {
      const [result,inventory]=await Promise.all([
        http.get<{result:{status:{print_task_config:TaskConfig}}}>('/printer/objects/query?print_task_config=filament_type,filament_color_rgba,filament_exist'),
        this.readInventory().catch(()=>null)
      ])
      if(this.stopped)return
      const t=result.data.result.status.print_task_config
      if(!Array.isArray(t.filament_exist) || t.filament_exist.length!==4)throw Error('Missing head state')
      this.heads=Array.from({length:4},(_,i)=>{
        const loaded=t.filament_exist[i]===true
        const material=loaded ? (t.filament_type?.[i]||'').trim().toUpperCase() : ''
        const rgb=loaded ? (t.filament_color_rgba?.[i]||'').slice(0,6).toUpperCase() : ''
        const hex=/^[0-9A-F]{6}$/.test(rgb)?'#'+rgb:''
        return {loaded,material,hex,liveMaterial:material,liveHex:hex}
      })
      this.inventory=inventory
      this.failed=false
    } catch {
      this.heads=null
      this.inventory=null
      this.failed=true
    } finally {
      this.busy=false
      if(!this.stopped && !document.hidden)this.timer=window.setTimeout(this.refresh,5000)
    }
  }
}
</script>
