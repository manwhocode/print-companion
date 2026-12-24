<template>
<div>
  <v-btn v-if="!inline && !hideLauncher" small outlined @click="open">{{ $u1t("Запустить калибровку") }}</v-btn>
  <u1-settings-content :inline="inline" :value="opened" content-class="u1-dialog u1-unified-dialog" max-width="620" scrollable @input="!$event && close()">
    <v-card :flat="inline">
      <u1-dialog-close v-if="!inline" @close="close()" />
      <v-card-title v-if="!machineKind && !inline">{{ $u1t("Запуск калибровки K") }}<v-spacer /></v-card-title>
      <v-card-text>
        <v-alert v-if="message" dense :type="failed ? 'error' : 'info'">{{ message }}</v-alert>
        <template v-if="machineKind">
          <p v-if="machineKind === 'bed'">{{ $u1t("Освободите стол и установите печатную пластину. U1 выполнит штатную калибровку с нагревом стола до 55 °C и движениями. После успеха отметка сохранится автоматически. Окно можно закрыть.") }}</p>
          <p v-else>{{ $u1t("Освободите стол и установите пластину. Принтер будет двигаться и сильно вибрировать по обеим осям. Оставайтесь рядом. Запустить?") }}</p>
          <v-checkbox v-model="acknowledged" :label="$u1t('Стол освобождён, печатная пластина установлена')" :disabled="running || submitting || !ready" dense />
          <v-progress-linear v-if="running" indeterminate />
        </template>
        <template v-else>
        <p>{{ $u1t("Выберите головки. Принтер последовательно выполнит штатную динамическую калибровку K с нагревом, перемещениями и подачей филамента.") }}</p>
        <p>{{ $u1t("TPU: филамент в головке или податчике. Остальные материалы: филамент в податчике. Если до головки материал ещё не загружен, перед тестом будет выполнена штатная загрузка U1.") }}</p>
        <v-btn small outlined :loading="refreshing" :disabled="running" @click="refresh(false)">{{ $u1t("Обновить датчики") }}</v-btn>
        <div v-for="slot in [0, 1, 2, 3]" :key="slot" class="calibration-head">
          <v-checkbox :input-value="selected.includes(slot)" :label="$u1t('Головка ') + (slot + 1)" :disabled="running || !!reason(slot) || !idle" hide-details dense @change="selectHead(slot, $event)" />
          <p>{{ reason(slot) || ((headLoaded(slot) ? $u1t("Филамент в головке") : $u1t("Филамент в податчике · загрузка перед калибровкой")) + ' · ' + (status.print_task_config?.filament_type[slot] || '')) }}</p>
        </div>
        <v-alert v-if="!idle && !running" dense type="warning">{{ idleReason }}</v-alert>
        <v-checkbox v-model="saveResults" :label="$u1t('Сохранить измеренный K для привязанных катушек')" :disabled="running" dense hide-details />
        <p class="mt-2">{{ $u1t("Используется выбранный режим хранения: общая калибровка филамента или индивидуальная для катушки. Без привязки катушки результат останется в принтере и в этом окне.") }}</p>
        <v-checkbox v-model="acknowledged" :label="$u1t('Зона движения свободна. Подтверждаю штатную загрузку при необходимости, нагрев и движения выбранных головок.')" :disabled="running || !selected.length || !idle" dense />
        <p>{{ $u1t("Очередь выполняется сервисом на принтере. Можно закрыть окно или вкладку: результаты сохранятся автоматически. После перезапуска принтера или сервиса очередь не возобновляется.") }}</p>
        <v-progress-linear v-if="running" indeterminate />
        <p v-if="running && !jobKind">{{ activeSlot === null ? $u1t("Проверка перед запуском…") : $u1t("{p0} головки {p1}…", { p0: phase === 'load' ? $u1t("Штатная загрузка") : $u1t("Калибровка"), p1: activeSlot + 1 }) }}</p>
        <v-alert v-for="row in results" :key="row.slot" dense :type="row.warning ? 'warning' : 'success'">{{ $u1t("Головка") }} {{ row.slot + 1 }} · K {{ row.value }}. {{ resultLabel(row) }}</v-alert>
        <v-btn v-if="running && !jobKind" small outlined @click="stop">{{ $u1t("Не запускать следующие головки") }}</v-btn>
        <p v-if="running && stopRequested">{{ $u1t("Текущая головка завершит штатную процедуру; следующие запускаться не будут. Для немедленной аварийной остановки используется красная кнопка принтера.") }}</p>
        </template>
      </v-card-text>
      <v-card-actions class="run-actions">
        <v-spacer />
        <v-btn color="primary" :loading="submitting" :disabled="!canStart" @click="start">{{ $u1t("Запустить") }}</v-btn>
        
      </v-card-actions>
    </v-card>
  </u1-settings-content>
</div>
</template>

<script lang="ts">
import { printerApi, printerStream, u1DataRequest } from '@/utils/u1PrinterApi'
import { pollWhileVisible } from '@/utils/u1Polling'
import { u1t } from '@/plugins/i18n'

import { helpCopy } from '@/utils/calHelp'
import Vue from 'vue'
import U1SettingsContent from './U1SettingsContent.vue'
import { Component, Prop } from 'vue-property-decorator'
import { assertCalibrationIdle, calibrationHeadReason, calibrationHeadLoaded, type CalibrationStatus } from '@/utils/u1CalibrationRun'
interface Job { kind?: string; state: string; activeSlot?: number | null; stopRequested?: boolean; message?: string; results?: {slot: number; value: number; saved: string; warning: string}[] }

@Component({components:{U1SettingsContent}})
export default class U1CalibrationRunner extends Vue {
  @Prop({default:false,type:Boolean}) readonly inline!: boolean
  @Prop({default:false,type:Boolean}) readonly hideLauncher!: boolean
  @Prop({type:String,default:''}) readonly machineKind!: '' | 'bed' | 'vibration'
  ready = false
  jobKind = ''
  get canStart () {
    return this.opened && this.ready && !this.submitting && !this.running && !this.refreshing &&
      this.acknowledged && (!!this.machineKind || (this.idle && !!this.selected.length))
  }
  mounted () { if (this.inline) this.open() }
  opened = false
  refreshing = false
  polling = false
  running = false
  selected: number[] = []
  acknowledged = false
  saveResults = true
  stopRequested = false
  activeSlot: number | null = null
  phase = 'calibrate'
  status: CalibrationStatus = {}
  message = ''
  failed = false
  results: {slot: number; value: number; saved: string; warning: string}[] = []
  stopPolling: (() => void) | null = null
  submitting = false
  refreshGeneration = 0
  get idleReason () { try { assertCalibrationIdle(this.status); return '' } catch (error) { return error instanceof Error ? error.message : String(error) } }
  resultLabel (row: { saved: string; warning: string; filament?: string; scope?: string }) {
    const l=helpCopy(this.$i18n.locale)
    const raw=row.saved || ''
    const label=row.filament || raw.match(/«(.+)»/)?.[1] || ''
    const mode=row.scope || (raw.includes('общей карточке') ? 'color' : raw.includes('для катушки') ? 'spool' : '')
    const target=mode==='color' ? l.shared : mode==='spool' ? l.spool : l.native
    const warning=row.warning?.startsWith('Нет привязанной катушки') ? l.unassigned : row.warning
    return [label, warning || target].filter(Boolean).join(' · ')
  }
  get idle () { return !this.idleReason }
  reason (slot: number) { return calibrationHeadReason(this.status, slot) }
  headLoaded (slot: number) { return calibrationHeadLoaded(this.status, slot) }
  selectHead (slot: number, checked: boolean) {
    this.acknowledged = false
    this.selected = checked && !this.reason(slot) && this.idle ? [...new Set([...this.selected, slot])] : this.selected.filter(head => head !== slot)
  }
  async readStatus () {
    return printerApi.calibration()
  }
  stopStream: (() => void) | null = null
  sensorTimer: number | null = null
  async open () {
    if (!this.stopStream) this.stopStream = printerStream.subscribe(changes => {
      if (!this.opened) return
      if (changes.has('reset')) {
        this.ready = false
        this.status = {}
        this.acknowledged = false
        return
      }
      if (!changes.has('connected') && !changes.has('job') && !changes.has('heads') && !changes.has('sensors')) return
      if (changes.has('heads') || changes.has('connected')) this.acknowledged = false
      if (document.hidden || this.sensorTimer !== null) return
      this.sensorTimer=window.setTimeout(() => {
        this.sensorTimer=null
        if (!document.hidden && this.opened) void this.refresh(true)
      }, 150)
    })
    this.opened = true
    this.selected = []
    this.acknowledged = false
    this.message = ''
    this.failed = false
    this.refresh(false)
    if (this.stopPolling === null && this.opened) this.stopPolling = pollWhileVisible(() => this.refresh(true), () => this.running || !this.ready || !printerStream.fresh ? 2000 : 8000, { immediate:false, enabled: () => this.opened })
  }
  close () {
    this.opened = false
    this.refreshGeneration++
    this.refreshing = false
    this.polling = false
    this.stopStream?.()
    this.stopStream=null
    if (this.sensorTimer !== null) window.clearTimeout(this.sensorTimer)
    this.sensorTimer=null
    this.stopPolling?.()
    this.stopPolling = null
  }
  beforeDestroy () { this.close() }
  async refresh (silent = false) {
    if (this.polling || this.submitting) return
    const generation = ++this.refreshGeneration
    let timeout: number | undefined
    this.polling = true
    this.refreshing = !silent
    try {
      const result = await Promise.race([
        Promise.all([u1DataRequest<Job>('calibration_run_state', {}, 12000), this.machineKind ? Promise.resolve<CalibrationStatus>({}) : this.readStatus()]),
        new Promise<never>((_, reject) => { timeout=window.setTimeout(() => reject(new Error(u1t("Не удалось обновить состояние за 12 секунд. Нажмите «Обновить датчики»."))), 12000) })
      ])
      if (!this.opened || generation !== this.refreshGeneration) return
      this.ready = true
      this.applyJob(result[0])
      if (this.machineKind) return
      this.status = result[1]
      const selected = this.selected.filter(slot => !this.reason(slot))
      if (selected.length !== this.selected.length) this.acknowledged = false
      if (!this.running) this.selected = selected
    } catch (error) { if (this.opened && generation === this.refreshGeneration) { this.ready = false; this.status = {}; this.acknowledged = false; this.failed = true; this.message = String(error) } } finally { window.clearTimeout(timeout); if (generation === this.refreshGeneration) { this.refreshing = false; this.polling = false } }
  }
  applyJob (job: Job) {
    const wasRunning = this.running
    this.running = ['starting', 'loading', 'calibrating', 'saving', 'finishing'].includes(job.state)
    this.jobKind = job.kind || ''
    if (this.running) this.acknowledged = false
    this.activeSlot = job.activeSlot ?? null
    this.phase = job.state === 'loading' ? 'load' : 'calibrate'
    this.stopRequested = job.stopRequested === true
    this.results = job.results || []
    const ownJob = (job.kind || '') === this.machineKind
    this.message = ownJob ? job.message || '' : this.running ? u1t("Выполняется калибровка.") : ''
    if (this.running && !this.message) this.message = u1t("Проверка перед запуском…")
    this.failed = ['failed', 'interrupted'].includes(job.state)
    if (wasRunning && !this.running) this.$emit('finished')
  }
  async stop () {
    try { this.applyJob(await u1DataRequest<Job>('calibration_run_stop')) } catch (error) { this.failed = true; this.message = String(error) }
  }
  async start () {
    if (!this.canStart) return
    // Keep keyboard focus in the dialog while Start is disabled.
    const panel = this.$el?.closest('.v-expansion-panel')
    panel?.querySelector<HTMLElement>('.v-expansion-panel-header')?.focus({ preventScroll: true })
    this.refreshGeneration++
    this.polling = false
    this.submitting = true
    this.failed = false
    try {
      if (this.machineKind) {
        const operation = this.machineKind === 'bed' ? 'bed_calibration' : 'vibration_calibration'
        const plan = await u1DataRequest<{token: string}>(operation + '_prepare', {}, 12000)
        if (!this.opened || !this.acknowledged || !plan.token) return
        this.applyJob(await u1DataRequest<Job>(operation + '_start', { token: plan.token, confirmed: true }, 12000))
        return
      }
      const plan = await u1DataRequest<{token: string}>('calibration_run_prepare', { heads: [...this.selected], saveResults: this.saveResults })
      if (!this.opened || !this.acknowledged || !plan.token) return
      this.applyJob(await u1DataRequest<Job>('calibration_run_start', { token: plan.token }))
      this.acknowledged = false
    } catch (error) {
      this.failed = true
      this.message = String(error) + u1t(" Обновите состояние перед повторным запуском.")
    } finally { this.acknowledged = false; this.submitting = false }
  }
}
</script>

<style scoped>
.calibration-head { border-bottom: 1px solid rgba(127,127,127,.25); padding-bottom: 4px }
.calibration-head p { margin: 4px 0 4px 32px; font-size: .85rem }
.run-actions { padding-left: 64px !important; gap: 6px }
.run-actions .v-btn { margin: 0 !important }
</style>
