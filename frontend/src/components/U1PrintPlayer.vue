<template>
<v-card dark outlined class="u1-print-player">
  <div class="player-overview">
    <div class="player-preview">
      <img v-if="thumbnail" :src="thumbnail" alt="" @error="missingThumbnail = thumbnail">
      <v-icon v-else size="42">{{ icons.model }}</v-icon>
    </div>
    <div class="player-body">
      <div class="player-track">
        <div class="player-track-info">
          <span class="player-label">{{ $u1t("Управление печатью") }}</span>
          <strong class="player-filename" :title="state?.filename">{{ state?.filename || $u1t("Выберите файл на принтере") }}</strong>
          <span class="player-state">{{ stateLabel }}<template v-if="printing || paused"> · {{ elapsed }}</template></span>
        </div>
        <div class="player-buttons" role="group" :aria-label="$u1t('Управление печатью')">
          <u1-cover-fans />
          <v-btn icon class="player-secondary" :disabled="busy || !state?.canStart" :aria-label="$u1t('Выбрать файл для печати')" :title="$u1t('Выбрать файл для печати')" @click="openStart"><v-icon>$folder</v-icon></v-btn>
          <v-btn fab depressed color="primary" class="player-play" :disabled="busy || (!state?.canStart && !state?.canResume && !state?.canAcknowledgeFault && !state?.canAcknowledgeBed)" :loading="action === 'resume' || action === 'start'" :aria-label="paused ? $u1t('Продолжить печать') : $u1t('Запустить печать')" :title="paused ? $u1t('Продолжить печать') : $u1t('Запустить печать')" @click="play"><v-icon large>$play</v-icon></v-btn>
          <v-btn icon class="player-secondary" :disabled="busy || !state?.canPause" :loading="action === 'pause'" :aria-label="$u1t('Пауза печати')" :title="$u1t('Пауза печати')" @click="send('pause')"><v-icon>$pause</v-icon></v-btn>
          <v-btn icon class="player-secondary" :disabled="busy || !state?.canCancel" :loading="action === 'cancel'" :aria-label="$u1t('Отменить текущую печать')" :title="$u1t('Отменить текущую печать')" @click="confirm('cancel')"><v-icon>$stop</v-icon></v-btn>
          <v-btn icon class="player-secondary" :disabled="busy || (!printing && !paused)" :aria-label="$u1t('Открыть таймер паузы')" :title="$u1t('Пауза с таймером')" @click="$emit('timer')"><v-icon>$clock</v-icon></v-btn>
        </div>
      </div>
      <div class="player-progress">
        <v-progress-linear :value="percent" height="8" rounded :color="paused ? '#ffb864' : accentColor" background-color="#7590ac" :background-opacity="0.28" :aria-label="$u1t('Прогресс печати')" />
        <strong>{{ percent }}%</strong>
      </div>
      <div class="player-telemetry">
        <div><v-icon small>{{ icons.nozzle }}</v-icon><strong>{{ nozzleTemperature }}</strong><small>{{ $u1t('Температура сопла, °C') }}</small></div>
        <div><v-icon small>{{ icons.bed }}</v-icon><strong>{{ bedTemperature }}</strong><small>{{ $u1t('Температура стола, °C') }}</small></div>
        <div><v-icon small>{{ icons.layers }}</v-icon><strong>{{ layer }}</strong><small>{{ $t('app.general.label.layer') }}</small></div>
        <div><v-icon small>{{ icons.clock }}</v-icon><strong>{{ remaining }}</strong><small>{{ $u1t('Осталось') }}</small></div>
        <div class="player-speed">
          <div class="speed-value">
            <v-icon small>{{ icons.speed }}</v-icon><strong>{{ liveSpeed }}</strong>
          </div>
          <v-btn small outlined class="speed-mode" :aria-pressed="speedMode === 'travel'" @click="toggleSpeedMode">
            {{ speedModeLabel }}
          </v-btn>
          <div class="speed-adjustment" role="group" :aria-label="speedModeLabel">
            <v-btn icon class="speed-step" :disabled="!canChangeSpeed(-1)" :title="$u1t('Уменьшить скорость на 10 п. п.')" :aria-label="$u1t('Уменьшить скорость на 10 п. п.')" @click="changeSpeed(-1)"><v-icon small>{{ icons.down }}</v-icon></v-btn>
            <strong>{{ formattedSpeedPercent }}</strong>
            <v-btn icon class="speed-step" :disabled="!canChangeSpeed(1)" :title="$u1t('Увеличить скорость на 10 п. п.')" :aria-label="$u1t('Увеличить скорость на 10 п. п.')" @click="changeSpeed(1)"><v-icon small>{{ icons.up }}</v-icon></v-btn>
          </div>
        </div>
      </div>
    </div>
  </div>
  <u1-magnet-pause><slot /></u1-magnet-pause>
  <v-alert v-if="connectionError || error" dense type="error" class="mt-3 mb-0">{{ connectionError || error }}</v-alert>
  <p v-if="notice" class="player-notice mb-0 mt-2" role="status">{{ notice }}</p>
  <p v-if="(printing || paused) && state?.reason" class="player-notice mb-0 mt-2">{{ state.canAcknowledgeFault ? $u1t('Обнаружено запутывание филамента. Устраните причину и подтвердите продолжение.') : state.reason }}</p>

  <v-dialog v-model="startOpen" content-class="u1-dialog u1-unified-dialog" max-width="700" scrollable>
    <v-card>
      <u1-dialog-close @close="startOpen = false" />
      <v-card-title>{{ $u1t("Запустить печать") }}</v-card-title>
      <v-card-text>
        <v-alert v-if="error" dense type="error">{{ error }}</v-alert>
        <v-autocomplete v-model="filename" :items="files" :label="$u1t('G-code на принтере')" outlined dense :loading="filesLoading" :disabled="busy" @change="resetPlan" />
        <v-row dense><v-col v-for="(_, i) in mapping" :key="i" cols="6" sm="3"><v-select v-model="mapping[i]" :items="heads" :label="$u1t('Филамент T') + (i + 1)" outlined dense :disabled="busy" @change="resetPlan" /></v-col></v-row>
        <v-checkbox v-model="bedLevel" :label="$u1t('Штатное выравнивание стола перед печатью')" :disabled="busy" @change="resetPlan" />
        <v-checkbox v-model="flowCalibration" :label="$u1t('Штатная калибровка K перед печатью')" :disabled="busy" @change="resetPlan" />
        <v-btn outlined :disabled="busy || !filename || !state?.canStart" :loading="action === 'prepare'" @click="prepare">{{ $u1t("Проверить файл и катушки") }}</v-btn>
        <template v-if="plan">
          <v-card outlined class="pa-3 mt-3">
            <strong>{{ plan.filename }}</strong>
            <p v-for="row in plan.rows" :key="row.logical" class="mb-1 mt-2">T{{ row.logical + 1 }} {{ $u1t("→ головка") }} {{ row.head + 1 }} · {{ row.name }} · {{ row.material }} {{ row.hex }}<br>{{ $u1t("Нужно") }} {{ grams(row.required) }} {{ $u1t("г · осталось") }} {{ grams(row.remaining) }} {{ $u1t("г") }}</p>
          </v-card>
          <v-checkbox v-model="confirmed" :label="$u1t('Стол свободен, модель снята, зона движения проверена. Разрешаю штатный запуск с нагревом и движениями.')" :disabled="busy" />
          <v-btn color="primary" :disabled="busy || !confirmed || !state?.canStart" :loading="action === 'start'" @click="start">{{ $u1t("Запустить сейчас") }}</v-btn>
        </template>
        <p class="mt-4">{{ $u1t("Используются файлы, уже загруженные на принтер. Привяжите свои катушки к используемым головкам. Перед запуском повторно проверяются файл, остаток филамента, профили и готовность U1.") }}</p>
      </v-card-text>
    </v-card>
  </v-dialog>
  <v-dialog v-model="confirmOpen" content-class="u1-dialog u1-unified-dialog" max-width="520">
    <v-card>
      <u1-dialog-close @close="confirmOpen = false" />
      <v-card-title>{{ pendingAction === 'ack_bed' ? $u1t("Модель со стола снята?") : pendingAction === 'cancel' ? $u1t("Отменить печать?") : $u1t("Продолжить печать?") }}</v-card-title>
      <v-card-text>
        <p>{{ state?.filename }}</p>
        <template v-if="pendingAction === 'ack_fault'">
          <v-alert dense type="warning">{{ $u1t("Обнаружено запутывание филамента. Устраните причину и подтвердите продолжение.") }}</v-alert>
          <v-checkbox v-model="faultResolved" :label="$u1t('Причина ошибки устранена, филамент подаётся свободно')" :disabled="busy" />
        </template>
        <p v-if="pendingAction === 'ack_bed'">{{ $u1t("U1 остановился при проверке стола до первого слоя. Уберите старую модель и посторонние предметы. Подтверждение запустит штатное продолжение U1 с нагревом, подачей филамента и движением. Остальные ошибки и защиты не сбрасываются.") }}</p>
        <p>{{ pendingAction === 'cancel' ? $u1t("Обычная отмена U1 удалит штатную точку восстановления. Чтобы продолжить позже, выберите паузу вместо отмены. Таймер продолжения также отключится.") : $u1t("Проверьте модель и свободную зону движения. U1 выполнит штатное продолжение; таймер этой паузы будет отключён.") }}</p>
        <v-alert v-if="error" dense type="error">{{ error }}</v-alert>
        <v-btn v-if="pendingAction === 'cancel' && state?.canPause" outlined color="primary" class="mb-2" :disabled="busy || pendingJob !== state?.currentJob" @click="send('pause')">{{ $u1t("Пауза вместо отмены — продолжить позже") }}</v-btn>
        <v-btn :color="pendingAction === 'cancel' ? 'error' : 'primary'" :disabled="busy || !pendingJob || pendingJob !== state?.currentJob || (pendingAction === 'ack_fault' && !faultResolved)" :loading="busy" @click="send(pendingAction)">{{ pendingAction === 'cancel' ? $u1t("Отменить печать") : $u1t("Продолжить печать") }}</v-btn>
      </v-card-text>
    </v-card>
  </v-dialog>
</v-card>
</template>
<script lang="ts">
import { u1t } from '@/plugins/i18n'



import { mdiChevronDown, mdiChevronUp, mdiClockOutline, mdiCubeOutline, mdiHeatingCoil, mdiLayersTripleOutline, mdiSpeedometer, mdiThermometer } from '@mdi/js'
import FilesMixin from '@/mixins/files'
import U1MagnetPause from '@/components/U1MagnetPause.vue'
import U1CoverFans from '@/components/U1CoverFans.vue'
import { Component, Mixins, Prop } from 'vue-property-decorator'
import { u1DataRequest } from '@/utils/u1DataClient'
import { httpClientActions as http } from '@/api/httpClientActions'
import { SocketActions } from '@/api/socketActions'
import { Waits } from '@/globals'
interface State { ready: boolean; state: string; filename: string; progress: number; duration: number; currentJob: string | null; reason: string; canStart: boolean; canPause: boolean; canResume: boolean; canCancel: boolean; canAcknowledgeBed?: boolean; canAcknowledgeFault?: boolean; pauseFaultToken?: string | null }
interface Plan { token: string; filename: string; rows: { logical: number; head: number; name: string; material: string; hex: string; required: number; remaining: number }[] }
interface SplitSpeed { job: string | null; printAvailable: boolean; travelAvailable: boolean; print: number; travel: number }

@Component({ components: { U1MagnetPause, U1CoverFans } })
export default class U1PrintPlayer extends Mixins(FilesMixin) {
  @Prop({ type: String, default: '#bbf928' }) readonly accentColor!: string
  icons = {
    model: mdiCubeOutline, nozzle: mdiThermometer, bed: mdiHeatingCoil,
    layers: mdiLayersTripleOutline, clock: mdiClockOutline, speed: mdiSpeedometer,
    down: mdiChevronDown, up: mdiChevronUp
  }
  missingThumbnail = ''
  get telemetryAvailable () {
    return this.$typedGetters['socket/getConnectionState'] && this.$typedGetters['printer/getKlippyReady']
  }

  get thumbnail () {
    if (!this.telemetryAvailable) return ''
    const file = this.$typedGetters['printer/getPrinterFile']
    if (!file) return ''
    const url = this.getThumbUrl(file, 'gcodes', file.path, true, file.modified)
    return url === this.missingThumbnail ? '' : url
  }

  temperature (value: number | undefined) {
    return typeof value === 'number' && Number.isFinite(value)
      ? Math.round(value).toLocaleString(this.$i18n.locale) + '°'
      : '—'
  }

  get nozzleTemperature () {
    return this.temperature(this.telemetryAvailable ? this.$typedGetters['printer/getActiveExtruder']?.temperature : undefined)
  }

  get bedTemperature () {
    return this.temperature(this.telemetryAvailable ? this.$typedState.printer.printer.heater_bed?.temperature : undefined)
  }

  get layer () {
    if (!this.telemetryAvailable || (!this.printing && !this.paused)) return '—'
    const total = this.$typedGetters['printer/getPrintLayers']
    const current = this.$typedGetters['printer/getPrintLayer']
    return total > 0 ? current + ' / ' + total : '—'
  }

  get remaining () {
    if (!this.telemetryAvailable || (!this.printing && !this.paused)) return '—'
    const seconds = Math.round((this.$typedGetters['printer/getTimeEstimates'].eta - Date.now()) / 1000)
    return seconds > 0 ? this.$filters.formatCounterSeconds(seconds) : '—'
  }

  get liveSpeed () {
    const speed = this.$typedState.printer.printer.motion_report?.live_velocity
    if (!this.telemetryAvailable || (!this.printing && !this.paused) || typeof speed !== 'number' || !Number.isFinite(speed)) return '—'
    return new Intl.NumberFormat(this.$i18n.locale, {
      style: 'unit', unit: 'millimeter-per-second', unitDisplay: 'short', maximumFractionDigits: 1
    }).format(Math.max(0, speed))
  }

  speedMode: 'print' | 'travel' = 'print'
  splitSpeed: SplitSpeed | null = null

  get speedModeLabel () { return this.speedMode === 'travel' ? u1t('Перемещения') : String(this.$t('app.general.label.speed')) }

  toggleSpeedMode () { this.speedMode = this.speedMode === 'print' ? 'travel' : 'print' }

  get speedPercent () {
    const speed = this.splitSpeed
    return speed && (this.speedMode === 'print' ? speed.printAvailable : speed.travelAvailable)
      ? speed[this.speedMode] : null
  }

  get formattedSpeedPercent () {
    return this.speedPercent === null ? '—' : new Intl.NumberFormat(this.$i18n.locale, {
      style: 'percent', maximumFractionDigits: 0
    }).format(this.speedPercent / 100)
  }

  canChangeSpeed (direction: -1 | 1) {
    const speed = this.speedPercent
    return !this.busy && this.telemetryAvailable && this.printing && speed !== null &&
      !!this.splitSpeed?.job && /^[a-f0-9]{24}$/.test(this.splitSpeed.job) &&
      this.$typedState.printer.printer.print_stats?.state === 'printing' &&
      (direction === 1 ? speed < 200 : speed > 10)
  }

  async changeSpeed (direction: -1 | 1) {
    if (!this.canChangeSpeed(direction)) return
    const job = this.splitSpeed?.job
    if (!job || !/^[a-f0-9]{24}$/.test(job)) return
    const mode = this.speedMode === 'travel' ? 'travel' : 'print'
    this.action = 'speed'; this.error = ''
    try {
      await SocketActions.printerGcodeScript(`U1_ADJUST_PRINT_SPEED MODE=${mode} DELTA=${direction * 10} JOB=${job}`, { wait: Waits.onSetSpeed })
    } catch (error) {
      this.error = u1t((error as Error).message)
    } finally {
      this.action = ''
      void this.load()
    }
  }

  state: State | null = null
  action = ''
  loading = false
  error = ''
  connectionError = ''
  notice = ''
  timer: number | null = null
  startOpen = false
  confirmOpen = false
  pendingAction: 'resume' | 'cancel' | 'ack_bed' | 'ack_fault' = 'resume'
  pendingJob: string | null = null
  pendingFaultToken: string | null = null
  faultResolved = false
  files: string[] = []
  filesLoading = false
  filename = ''
  mapping = [0, 1, 2, 3]
  heads = [0, 1, 2, 3].map(value => ({ value, text: u1t("Головка ") + (value + 1) }))
  bedLevel = true
  flowCalibration = false
  confirmed = false
  plan: Plan | null = null
  get busy () { return this.action !== '' }
  get printing () { return this.state?.state === 'printing' }
  get paused () { return this.state?.state === 'paused' }
  get percent () { return Math.round((this.state?.progress || 0) * 100) }
  get stateLabel () { if (this.connectionError || !this.state?.ready) return u1t("Нет готового соединения с принтером"); return ({ standby: u1t("Готов к печати"), complete: u1t("Печать завершена"), cancelled: u1t("Печать отменена"), printing: u1t("Печать"), paused: u1t("Пауза"), error: u1t("Ошибка") } as Record<string, string>)[this.state.state] || this.state.state }
  get elapsed () { const s = Math.max(0, Math.floor(this.state?.duration || 0)); return Math.floor(s / 3600) + ':' + String(Math.floor(s % 3600 / 60)).padStart(2, '0') + ':' + String(s % 60).padStart(2, '0') }
  grams (value: number) { return value.toLocaleString(this.$i18n.locale, { maximumFractionDigits: 1 }) }
  resetPlan () { this.plan = null; this.confirmed = false }
  async loadSplitSpeed () {
    try {
      const response = await http.get<{ result: { status: { u1_filament_profiles?: { split_speed?: SplitSpeed } } } }>('/printer/objects/query?u1_filament_profiles=split_speed')
      return response.data.result.status.u1_filament_profiles?.split_speed ?? null
    } catch { return null }
  }

  async load () {
    if (this.loading || this.busy) return
    this.loading = true
    try {
      const [state, splitSpeed] = await Promise.all([
        u1DataRequest<State>('print_player_state', {}, 12000),
        this.loadSplitSpeed()
      ])
      this.state = state
      this.splitSpeed = splitSpeed
      this.connectionError = ''
    } catch (error) {
      this.connectionError = (error as Error).message
      this.state = this.splitSpeed = null
    } finally { this.loading = false }
  }
  play () { if (this.paused) this.confirm(this.state?.canAcknowledgeFault ? 'ack_fault' : this.state?.canAcknowledgeBed ? 'ack_bed' : 'resume'); else this.openStart() }
  confirm (action: 'resume' | 'cancel' | 'ack_bed' | 'ack_fault') { this.error = ''; this.pendingAction = action; this.faultResolved = false; this.pendingFaultToken = this.state?.pauseFaultToken || null; this.pendingJob = this.state?.currentJob || null; this.confirmOpen = true }
  async chooseFavorite (filename: string) { await this.openStart(); this.filename = filename; this.resetPlan() }
  async openStart () {
    this.startOpen = true; this.error = ''; this.resetPlan(); this.filesLoading = true
    try { const result = await http.get<{result: {path: string}[]}>('/server/files/list?root=gcodes'); this.files = result.data.result.filter(f => f.path.toLowerCase().endsWith('.gcode')).map(f => f.path); if (!this.filename && this.state?.filename && this.files.includes(this.state.filename)) this.filename = this.state.filename } catch (error) { this.error = (error as Error).message } finally { this.filesLoading = false }
  }
  async prepare () {
    this.action = 'prepare'; this.error = ''; this.resetPlan()
    try { this.plan = await u1DataRequest<Plan>('print_player_prepare', { filename: this.filename, mapping: this.mapping, bedLevel: this.bedLevel, flowCalibration: this.flowCalibration }) } catch (error) { this.error = (error as Error).message } finally { this.action = '' }
  }
  async start () {
    if (!this.plan || !this.confirmed || this.busy) return
    this.action = 'start'; this.error = ''
    try { const result = await u1DataRequest<{message: string}>('print_player_start', { token: this.plan.token, confirmed: true }); this.notice = result.message; this.startOpen = false } catch (error) { this.error = (error as Error).message } finally { this.resetPlan(); this.action = ''; this.load() }
  }
  async send (action: 'pause' | 'resume' | 'cancel' | 'ack_bed' | 'ack_fault') {
    if (this.busy) return
    const currentJob = action === 'pause' ? this.state?.currentJob : this.pendingJob
    if (!currentJob || (action === 'ack_fault' && !this.faultResolved)) return
    this.action = action; this.error = ''
    try { const result = await u1DataRequest<{message: string}>('print_player_action', { action, currentJob, confirmed: action !== 'pause', ...(action === 'ack_fault' ? { faultToken:this.pendingFaultToken } : {}) }); this.notice = result.message; this.confirmOpen = false } catch (error) { this.error = (error as Error).message } finally { this.action = ''; this.load() }
  }
  mounted () { this.load(); this.timer = window.setInterval(() => this.load(), 3000) }
  beforeDestroy () { if (this.timer !== null) window.clearInterval(this.timer) }
}
</script>
<style scoped>
.u1-print-player.v-card {
  container-type: inline-size;
  min-width: 0;
  padding: 13px;
  border: 1px solid #526f89;
  border-radius: 16px;
  background: radial-gradient(ellipse at 0% 0%, #39739a6b, transparent 40%), linear-gradient(140deg, #13293a, #0a1626 60%);
  box-shadow: inset 0 1px 5px #7fbdff50;
}
.player-overview { display: grid; grid-template-columns: minmax(72px, 112px) minmax(0, 1fr); align-items: stretch; gap: 12px; margin-bottom: 8px }
.player-preview { min-height: 114px; border: 1px solid #465e73; border-radius: 12px; display: grid; place-items: center; overflow: hidden; background: radial-gradient(ellipse at 50% 80%, color-mix(in srgb, var(--companion-accent, #bbf928) 22%, #0b1826), #0b1826 74%) }
.player-preview img { width: 100%; max-height: 158px; object-fit: contain }
.player-preview .v-icon { color: var(--companion-accent, #bbf928) }
.player-body { min-width: 0; display: flex; flex-direction: column; justify-content: center; gap: 10px }
.player-track { display: flex; align-items: center; justify-content: space-between; gap: 9px }
.player-track-info { display: flex; flex-direction: column; gap: 3px; min-width: 0; flex: 1 }
.player-label { color: var(--companion-accent, #bbf928); font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: .025em }
.player-filename { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 15px }
.player-state, .player-notice { font-size: 12px; color: #c3d2e6 }
.player-buttons { display: flex; align-items: center; gap: 4px; flex-shrink: 0 }
.player-play.v-btn { width: 45px; height: 45px }
.player-play:not(.v-btn--disabled) {
  background: var(--companion-accent, #bbf928) !important;
  color: #101522 !important;
  box-shadow: 0 0 15px color-mix(in srgb, var(--companion-accent, #bbf928) 25%, transparent);
}
.player-secondary { width: 32px; height: 32px; border: 1px solid #435b72; border-radius: 50% }
.player-progress { display: flex; align-items: center; gap: 8px; font-size: 13px; font-variant-numeric: tabular-nums }
.player-progress >>> .v-progress-linear { flex: 1; min-width: 0 }
.player-telemetry { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)) minmax(120px, 1.24fr); gap: 5px }
.player-telemetry > div { min-width: 0; display: grid; grid-template-columns: auto minmax(0, 1fr); align-items: center; gap: 1px 3px; padding: 5px; background: #192b3f; border: 1px solid #425970; border-radius: 7px }
.player-telemetry .v-icon { color: #bdd9f4 }
.player-telemetry strong { color: #f5f8ff; font-size: 13px; font-weight: 700; font-variant-numeric: tabular-nums; overflow-wrap: anywhere }
.player-telemetry small { grid-column: 1 / -1; color: #c2d0e3; font-size: 10px; line-height: 1.15; overflow-wrap: anywhere }
.player-telemetry > .player-speed { display: flex; flex-direction: column; align-items: stretch; justify-content: center; gap: 4px; padding: 5px 7px }
.speed-value { display: grid; grid-template-columns: auto minmax(0, 1fr); align-items: center; gap: 2px 4px }
.speed-mode.v-btn {
  height: auto; min-height: 28px; min-width: 0; padding: 3px 5px;
  border-color: #546e88; border-radius: 6px; color: var(--companion-accent, #bbf928);
  font-size: 11px; line-height: 1.15; letter-spacing: 0; text-transform: none; white-space: normal;
}
.speed-mode >>> .v-btn__content { white-space: normal; overflow-wrap: anywhere }
.speed-adjustment { display: flex; align-items: center; justify-content: space-between; gap: 4px }
.speed-adjustment strong { white-space: nowrap }
.speed-step.v-btn { width: 28px; height: 28px; border: 1px solid #546e88; border-radius: 7px; color: var(--companion-accent, #bbf928) }
.speed-step:not(.v-btn--disabled) .v-icon { color: inherit }
@container (max-width: 620px) {
  .player-telemetry { grid-template-columns: repeat(4, minmax(0, 1fr)) }
  .player-telemetry > .player-speed { grid-column: 1 / -1; flex-direction: row; align-items: center; justify-content: space-between }
  .speed-step.v-btn { width: 36px; height: 36px }
}
@container (max-width: 580px) {
  .player-track { align-items: flex-start; flex-direction: column }
  .player-track-info { width: 100% }
  .player-buttons { align-self: flex-end; flex-wrap: wrap }
}
@container (max-width: 405px) {
  .player-overview { grid-template-columns: minmax(0, 1fr) }
  .player-preview { display: none }
  .player-telemetry { grid-template-columns: repeat(2, minmax(0, 1fr)) }
  .speed-mode.v-btn { min-height: 36px }
}
</style>
