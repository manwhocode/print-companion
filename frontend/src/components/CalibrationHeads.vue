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
import { printerApi, printerStream } from '@/utils/u1PrinterApi'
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
  stopStream: (() => void) | null = null
  change = 0
  mounted () {
    this.stopStream = printerStream.subscribe(changes => {
      if (!changes.has('reset') && !changes.has('heads') && !changes.has('connected')) return
      this.change++
      if (changes.has('reset')) { this.heads=null; this.inventory=null; return }
      if (document.hidden) return
      const task = printerStream.status.print_task_config
      if (task && this.heads && this.valid(task)) this.show(task)
      void this.refresh()
    })
    document.addEventListener('visibilitychange',this.refresh)
    void this.refresh()
  }
  beforeDestroy () {
    this.stopped=true
    this.stopStream?.()
    window.clearTimeout(this.timer)
    document.removeEventListener('visibilitychange',this.refresh)
  }
  valid (t:TaskConfig) {
    return [t?.filament_exist,t?.filament_type,t?.filament_color_rgba].every(v => Array.isArray(v) && v.length===4)
  }
  show (t:TaskConfig) {
    this.heads=Array.from({length:4},(_,i)=>{
      const loaded=t.filament_exist[i]===true
      const material=loaded ? (t.filament_type?.[i]||'').trim().toUpperCase() : ''
      const rgb=loaded ? (t.filament_color_rgba?.[i]||'').slice(0,6).toUpperCase() : ''
      const hex=/^[0-9A-F]{6}$/.test(rgb)?'#'+rgb:''
      return {loaded,material,hex,liveMaterial:material,liveHex:hex}
    })
  }
  async refresh () {
    window.clearTimeout(this.timer)
    if (this.stopped || this.busy || document.hidden) return
    this.busy=true
    const generation=this.change
    try {
      const live=printerStream.status.print_task_config
      const [t,inventory]=await Promise.all([
        live && this.valid(live) ? live : printerApi.headMaterials().then(s=>s.print_task_config),
        this.readInventory().catch(()=>null)
      ])
      if (this.stopped || generation!==this.change) return
      if (!this.valid(t)) throw Error('Missing head state')
      this.show(t)
      this.inventory=inventory
      this.failed=false
    } catch {
      if (generation!==this.change) return
      this.heads=null
      this.inventory=null
      this.failed=true
    } finally {
      this.busy=false
      if (!this.stopped && !document.hidden) this.timer=window.setTimeout(this.refresh,generation===this.change?5000:100)
    }
  }
}
</script>
