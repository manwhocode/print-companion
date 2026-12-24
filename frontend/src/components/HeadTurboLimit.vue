<template>
  <div class="head-flow">
    <button type="button" class="flow-toggle" :aria-expanded="opened ? 'true' : 'false'" @click="toggle">
      <v-icon small>{{ rocket }}</v-icon>
      <span>Turbo · {{ $u1t('Временный лимит') }}</span>
      <b v-if="row">{{ row.limit.toLocaleString($i18n.locale) }} {{ units }} · {{ row.temp }} °C</b>
      <span class="flow-arrow">{{ opened ? '−' : '+' }}</span>
    </button>
    <div v-if="opened" class="flow-form">
      <small v-if="session.active">{{ $u1t('Чтобы изменить лимит, сначала выключите Turbo.') }}</small>
      <small v-else-if="loading" role="status">…</small>
      <template v-else>
        <template v-if="mode">
          <strong>H{{ head+1 }} · {{ spool.name }} · {{ mode === 'high_flow' ? 'High Flow' : 'Standard' }}</strong>
          <div class="flow-fields">
            <label>1–{{ cap }} {{ units }}
              <input v-model.number="limit" type="number" inputmode="decimal" min="1" :max="cap" step="0.1">
            </label>
            <label>{{ $u1t('Температура сопла, °C') }}
              <input v-model.number="temp" type="number" inputmode="numeric" min="150" max="300" step="1">
            </label>
          </div>
          <small>{{ $u1t('Только для текущей или следующей печати в этой вкладке. Профиль катушки не изменится. Включите Turbo отдельно.') }}</small>
          <button type="button" class="flow-apply" :disabled="!valid" @click="apply">{{ $u1t('Задать на одну печать') }}</button>
        </template>
        <small v-else role="alert">{{ $u1t('Проверьте катушку и тип сопла 0,4 мм. Обновите данные принтера.') }}</small>
        <button v-if="row" type="button" @click="reset">{{ $u1t('Сбросить') }}</button>
      </template>
    </div>
  </div>
</template>

<script lang="ts">
import Vue from 'vue'
import { Component, Prop, Watch } from 'vue-property-decorator'
import { mdiRocketLaunchOutline } from '@mdi/js'
import { u1DataRequest } from '@/utils/u1PrinterApi'
import { flowCap, validFlow, type FlowSession, type TemporaryFlow } from '@/utils/temporaryFlow'

interface Spool { id: string; name: string; material: string; hex: string }
interface Inspection {
  heads: (Spool | null)[]
  items: { id: string; mode: string; limit: number; temp: number }[]
  nozzle: { nozzle_volume_type?: string; nozzle_diameter?: number; target?: number }
}

@Component
export default class HeadTurboLimit extends Vue {
  @Prop({ required: true }) readonly head!: number
  @Prop({ required: true }) readonly spool!: Spool
  @Prop({ required: true }) readonly session!: FlowSession
  rocket = mdiRocketLaunchOutline
  opened = false
  inspectedGeneration = -1
  loading = false
  mode: TemporaryFlow['mode'] | null = null
  limit: number | string = ''
  temp: number | string = ''
  get units () { return this.$i18n.locale.startsWith('ru') ? 'мм³/с' : 'mm³/s' }
  get cap () { return flowCap(this.mode) }
  get row () { return this.session.rows.find(r => r.head === this.head && r.id === this.spool.id) }
  get valid () {
    return this.inspectedGeneration === this.session.generation && !this.session.active && !this.loading && validFlow(this.mode, this.limit, this.temp)
  }
  @Watch('session.generation') @Watch('session.job') @Watch('session.active')
  close () { this.opened = false }
  async toggle () {
    if (this.loading) return
    this.opened = !this.opened
    if (!this.opened || this.session.active) return
    this.loading = true
    this.inspectedGeneration = this.session.generation
    this.mode = null
    try {
      const { nozzle, heads, items } = await u1DataRequest<Inspection>('flow_state', { inspectHead: this.head }, 10000)
      if (!this.opened || this.inspectedGeneration !== this.session.generation) return
      const s = heads[this.head]
      const mode = nozzle?.nozzle_volume_type
      if (!s || s.id !== this.spool.id || s.material !== this.spool.material || s.hex !== this.spool.hex ||
        nozzle?.nozzle_diameter !== 0.4 || (mode !== 'standard' && mode !== 'high_flow')) return
      this.mode = mode
      const source = this.row?.mode === mode ? this.row : items.find(i => i.id === s.id && i.mode === mode)
      this.limit = source?.limit ?? ''
      const target = nozzle.target ?? 0
      this.temp = source?.temp ?? (target >= 150 && target <= 300 && Number.isInteger(target) ? target : '')
    } catch { this.mode = null } finally { this.loading = false }
  }
  apply () {
    if (!this.opened || !this.valid || !this.mode) return
    this.session.set(this.head, { head: this.head, id: this.spool.id, mode: this.mode,
      limit: Number(this.limit), temp: Number(this.temp), once: true })
    this.close()
  }
  reset () {
    if (this.session.active) return
    this.session.set(this.head)
    this.close()
  }
}
</script>

<style scoped>
.head-flow { margin: 2px 0 10px; border: 1px solid #405b72; border-radius: 10px; background: #0c1c2c; font-size: 13px }
.head-flow button { display: flex; align-items: center; justify-content: center; gap: 6px; width: 100%; min-height: 44px; border-radius: 9px; color: var(--u1-user-accent,#bbf928) }
.head-flow .flow-toggle { justify-content: flex-start; padding: 6px 10px; flex-wrap: wrap }
.flow-toggle .v-icon { color: inherit }
.flow-arrow { margin-left: auto; font-size: 18px }
.flow-form { display: grid; gap: 10px; padding: 0 10px 10px; overflow-wrap: anywhere }
.flow-fields { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); gap: 8px; align-items: end }
.flow-fields input { display: block; width: 100%; min-height: 44px; margin-top: 4px; padding: 0 8px; border: 1px solid #617c91; border-radius: 8px; color: white; font-size: 16px }
.flow-form small { color: #c3d5e7; font-size: 12px }
.head-flow .flow-apply { background: var(--u1-user-accent,#bbf928); color: #091422; font-weight: 700 }
.flow-apply:disabled { opacity: .45 }
</style>
