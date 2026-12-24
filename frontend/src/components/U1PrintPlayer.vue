<template>
<v-card dark outlined class="u1-print-player">
  <div class="player-overview">
    <div class="player-preview">
      <img v-if="thumbnail" :src="thumbnail" alt="" @error="missingThumbnail = thumbnail">
      <v-icon v-else size="42">{{ icons.model }}</v-icon>
    </div>
    <div class="player-body">
      <div v-show="phone" class="phone-monitor">
        <slot name="monitor" />
        <div v-if="phone" class="phone-model">
          <img v-if="thumbnail" :src="thumbnail" alt="" @error="missingThumbnail = thumbnail">
          <v-icon v-else size="36">{{ icons.model }}</v-icon>
          <v-progress-circular :value="percent" :size="66" :width="5" :color="paused ? '#ffb864' : accentColor"
            :aria-label="$u1t('Прогресс печати')">
            <b>{{ telemetryAvailable && state ? Math.round(percent)+'%' : '—' }}</b>
          </v-progress-circular>
          <span>{{ $u1t('Осталось') }} · {{ remaining }}</span>
        </div>
      </div>
      <div class="player-track">
        <div class="player-track-info">
          <span class="player-label">{{ $u1t("Управление печатью") }}</span>
          <strong class="player-filename" :title="state?.filename">{{ state?.filename || $u1t("Выберите файл на принтере") }}</strong>
          <span class="player-state">{{ stateLabel }}<template v-if="printing || paused"> · {{ elapsed }}</template></span>
        </div>
        <div class="player-buttons" role="group" :aria-label="$u1t('Управление печатью')">
          <u1-cover-fans />
          <v-btn icon class="player-secondary" :disabled="busy || !state?.canStart" :aria-label="$u1t('Выбрать файл для печати')" :title="$u1t('Выбрать файл для печати')" @click="openStart()"><v-icon>$folder</v-icon></v-btn>
          <v-btn fab depressed color="primary" class="player-play" :disabled="busy || (!state?.canStart && !state?.canResume && !state?.canAcknowledgeFault && !state?.canAcknowledgeBed)" :loading="action === 'resume' || action === 'start'" :aria-label="paused ? $u1t('Продолжить печать') : $u1t('Запустить печать')" :title="paused ? $u1t('Продолжить печать') : $u1t('Запустить печать')" @click="play"><v-icon large>$play</v-icon></v-btn>
          <v-btn icon class="player-secondary" :disabled="busy || !state?.canPause" :loading="action === 'pause'" :aria-label="$u1t('Пауза печати')" :title="$u1t('Пауза печати')" @click="send('pause')"><v-icon>$pause</v-icon></v-btn>
          <v-btn icon class="player-secondary" :disabled="busy || !state?.canCancel" :loading="action === 'cancel'" :aria-label="$u1t('Отменить текущую печать')" :title="$u1t('Отменить текущую печать')" @click="confirm('cancel')"><v-icon>$stop</v-icon></v-btn>
          <v-btn v-if="moduleOn('schedule')" icon class="player-secondary" :disabled="busy || (!printing && !paused)" :aria-label="$u1t('Открыть таймер паузы')" :title="$u1t('Пауза с таймером')" @click="$emit('timer')"><v-icon>$clock</v-icon></v-btn>
        </div>
      </div>
      <flow-race v-if="raceStyle==='true'||raceStyle==='winter'" :winter="raceStyle==='winter'" :state="raceState" :gain="splitSpeed?.gain || 0"/>
      <div v-if="phone || (raceStyle!=='winter' && raceStyle!=='true')" class="player-progress">
        <v-progress-linear :value="percent" height="8" rounded :color="paused ? '#ffb864' : accentColor" background-color="#7590ac" :background-opacity="0.28" :aria-label="$u1t('Прогресс печати')" />
        <strong>{{ percent.toLocaleString($i18n.locale) }}%</strong>
      </div>
      <slot v-if="phone" name="supplies" />
      <div class="player-telemetry">
        <div v-for="zone in heatZones" :key="zone" class="pc-heat">
          <v-icon small>{{ icons[zone] }}</v-icon>
          <strong>{{ zone==='bed'?bedTemperature:nozzleTemperature }}</strong>
          <small>{{ heatName(zone) }}</small>
          <div class="heat-steps">
            <button type="button" :aria-label="heatName(zone)+' −1 °C'" :disabled="!canHeat(zone,-1)" @click="setHeat(zone,'down')"><v-icon small>{{ icons.down }}</v-icon></button>
            <b>{{ splitSpeed?.heat?.[zone]?.target ?? '—' }}°</b>
            <button type="button" :aria-label="heatName(zone)+' +1 °C'" :disabled="!canHeat(zone,1)" @click="setHeat(zone,'up')"><v-icon small>{{ icons.up }}</v-icon></button>
          </div>
          <label :title="heatCopy.hint"><input type="checkbox" :checked="!!splitSpeed?.heat?.[zone]?.locked"
            :disabled="!canHeat(zone,0)" @change="setHeat(zone,splitSpeed?.heat?.[zone]?.locked?'unlock':'lock',$event)"/>{{ heatCopy.lock }}</label>
        </div>
        <div><v-icon small>{{ icons.layers }}</v-icon><strong>{{ layer }}</strong><small>{{ $t('app.general.label.layer') }}</small></div>
        <div><v-icon small>{{ icons.clock }}</v-icon><strong>{{ remaining }}</strong><small>{{ $u1t('Осталось') }}</small></div>
        <div class="player-speed">
          <div class="speed-value">
            <v-icon small>{{ icons.speed }}</v-icon><strong>{{ liveSpeed }}</strong>
          </div>
          <v-btn small outlined class="speed-mode" :aria-pressed="speedMode === 'travel'" @click="toggleSpeedMode">
            {{ speedModeLabel }}<template v-if="stockMode"> · {{ speedMode === 'travel' ? 'M221' : 'M220' }}</template>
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
  <boost-panel :state="state" :speed="splitSpeed" :temporary="flowSession?.rows" @refresh="load"/>
  <u1-magnet-pause v-if="moduleOn('magnets')"><slot /></u1-magnet-pause>
  <div v-else class="independent-tools"><slot /></div>
  <v-alert v-if="connectionError || error" dense type="error" class="mt-3 mb-0">{{ connectionError || error }}</v-alert>
  <p v-if="notice" class="player-notice mb-0 mt-2" role="status">{{ notice }}</p>
  <p v-if="(printing || paused) && state?.reason" class="player-notice mb-0 mt-2">{{ state.canAcknowledgeFault ? $u1t('Обнаружено запутывание филамента. Устраните причину и подтвердите продолжение.') : state.reason }}</p>

  <v-dialog v-model="startOpen" content-class="u1-dialog u1-unified-dialog" max-width="700" scrollable>
    <v-card>
      <u1-dialog-close @close="startOpen = false" />
      <v-card-title>{{ $u1t("Запустить печать") }}</v-card-title>
      <v-card-text>
        <v-alert v-if="error" dense type="error">{{ error }}</v-alert>
        <div v-if="reviewModel" class="pc-review mb-3" style="overflow-wrap:anywhere">
          <strong>{{ filename }}</strong>
          <div v-if="reviewModel.kind==='flow' && reviewModel.rangeTenths && reviewModel.rangeTenths[1]>320" style="color:#ffcb78">Standard · 0.4 mm <strong>⚠ 35 &gt; 32 mm³/s</strong></div>
          <div v-if="reviewModel.kind.endsWith('hf')" style="color:#ffcb78">High Flow · 0.4 mm <strong v-if="reviewModel.rangeTenths && reviewModel.rangeTenths[1]>550">⚠ 60 &gt; 55 mm³/s</strong></div>
          <div v-if="reviewModel.rangeTenths">{{ reviewModel.rangeTenths[0]/10 }} → {{ reviewModel.rangeTenths[1]/10 }} mm³/s · +{{ reviewModel.rangeTenths[2]/10 }} / mm</div>
          <div>{{ reviewModel.material }} · {{ $u1t("Головка") }} {{ reviewModel.tools.map(t=>t+1).join(', ') }} · 0.4 mm · PEI</div>
          <p v-if="!state?.canStart">{{ state?.reason || stateLabel }}</p>
        </div>
        <v-autocomplete v-else v-model="filename" :items="files" :label="$u1t('G-code на принтере')" outlined dense :loading="filesLoading" :disabled="filesLoading || busy" @change="resetPlan" />
        <v-row v-if="!reviewModel" dense><v-col v-for="(_, i) in mapping" :key="i" cols="6" sm="3"><v-select v-model="mapping[i]" :items="heads" :label="$u1t('Филамент T') + (i + 1)" outlined dense :disabled="filesLoading || busy" @change="resetPlan" /></v-col></v-row>
        <v-checkbox v-model="bedLevel" :label="$u1t('Штатное выравнивание стола перед печатью')" :disabled="filesLoading || busy" @change="resetPlan" />
        <v-checkbox v-model="flowCalibration" :label="$u1t('Штатная калибровка K перед печатью')" :disabled="filesLoading || busy" @change="resetPlan" />
        <v-btn v-if="!reviewModel || !plan" outlined :disabled="filesLoading || busy || !filename || !state?.canStart" :loading="action === 'prepare'" @click="prepare">{{ $u1t("Проверить файл и катушки") }}</v-btn>
        <template v-if="plan && plan.filename === filename">
          <v-card outlined class="pa-3 mt-3">
            <strong v-if="!reviewModel">{{ plan.filename }}</strong>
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
import { u1DataRequest, printerApi, printerStream } from '@/utils/u1PrinterApi'
import { pollWhileVisible } from '@/utils/u1Polling'
import { u1t } from '@/plugins/i18n'
import { mdiChevronDown, mdiChevronUp, mdiClockOutline, mdiCubeOutline, mdiHeatingCoil, mdiLayersTripleOutline, mdiSpeedometer, mdiThermometer } from '@mdi/js'
import FilesMixin from '@/mixins/files'
import FlowRace from './FlowRace.vue'
import BoostPanel from './BoostPanel.vue'
import type { FlowSession } from '@/utils/temporaryFlow'
import { modules } from '@/utils/u1Modules'
import U1MagnetPause from '@/components/U1MagnetPause.vue'
import U1CoverFans from '@/components/U1CoverFans.vue'
import { Component, Mixins, Prop } from 'vue-property-decorator'
import { displayProgress } from '@/utils/u1Live'
import { adjustHeat, adjustSpeed, stockControls, type HeatAction, type HeatZone, type ProfileStatus, type SplitSpeed } from '@/utils/u1PrintControls'
interface State { profile?: ProfileStatus; ready: boolean; state: string; filename: string; progress: number; duration: number; currentJob: string | null; reason: string; canStart: boolean; canPause: boolean; canResume: boolean; canCancel: boolean; canAcknowledgeBed?: boolean; canAcknowledgeFault?: boolean; pauseFaultToken?: string | null }
interface Plan { token: string; filename: string; rows: { logical: number; head: number; name: string; material: string; hex: string; required: number; remaining: number }[] }
@Component({ components: { FlowRace, BoostPanel, U1MagnetPause, U1CoverFans } })
export default class U1PrintPlayer extends Mixins(FilesMixin) {
  moduleOn = modules.on
  @Prop({type:String}) readonly raceStyle!:string
  @Prop() readonly flowSession?: FlowSession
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
    const layer = this.$typedGetters['printer/getPrintLayer']
    // A missing layer counter can persist for the entire print. Ignore only startup progress.
    const progress = this.phone ? this.phoneProgress : (this.state?.progress ?? 0)
    if (layer <= 0 && (!(this.state && this.state.duration > 0) || progress < 0.01)) return '0:00'
    if(this.phone){
      const total=this.phoneEstimate?.key===this.estimateKey ? this.phoneEstimate.seconds : 0
      if(!total)return '—'
      // The U1 reports Orca M73 progress. Never extrapolate warm-up time from file bytes.
      const left=Math.round(total*(1-progress))
      if(left<=0)return '—'
      const locale=this.$i18n.locale.split('-')[0]
      const minutes=Math.round(left/60)
      const hours=Math.floor(minutes/60), rest=minutes%60
      if(locale==='ru')return left<60?'≈ '+left+' с':'≈ '+(hours?hours+' ч ':'')+(rest?rest+' мин':'')
      return '≈ '+this.$filters.formatCounterSeconds(left)
    }
    // Warm-up and priming can consume minutes while advancing only a few G-code bytes.
    const estimates = this.$typedGetters['printer/getTimeEstimates']
    const early = layer === 1 || this.$typedGetters['printer/getFileRelativePrintProgress'] < 0.01
    const seconds = Math.round(early
      ? (estimates.actualLeft > 0 ? estimates.actualLeft : estimates.slicerLeft)
      : (estimates.eta - Date.now()) / 1000)
    if (Number.isFinite(seconds) && seconds > 0) return this.$filters.formatCounterSeconds(seconds)
    return early ? '0:00' : '—'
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

  stockMode = false
  get speedModeLabel () {
    if (this.speedMode === 'travel') return this.stockMode ? String(this.$t('app.general.label.flow')) : u1t('Перемещения')
    return String(this.$t('app.general.label.speed'))
  }

  toggleSpeedMode () { this.speedMode = this.speedMode === 'print' ? 'travel' : 'print' }

  get speedPercent () {
    if (this.stockMode) {
      const move=this.$typedState.printer.printer.gcode_move
      const factor=this.speedMode==='travel'?move?.extrude_factor:move?.speed_factor
      return typeof factor==='number' && Number.isFinite(factor) ? Math.round(factor*100) : null
    }
    const speed = this.splitSpeed
    return speed && (this.speedMode === 'print' ? speed.printAvailable : speed.travelAvailable)
      ? speed[this.speedMode] : null
  }

  get formattedSpeedPercent () {
    if(this.speedMode==='print' && this.splitSpeed?.boost)return '🚀'
    return this.speedPercent === null ? '—' : new Intl.NumberFormat(this.$i18n.locale, {
      style: 'percent', maximumFractionDigits: 0
    }).format(this.speedPercent / 100)
  }

  canChangeSpeed (direction: -1 | 1) {
    if(this.speedMode==='print' && this.splitSpeed?.boost)return false
    const speed = this.speedPercent
    return !this.busy && this.telemetryAvailable && this.printing && speed !== null &&
      (this.stockMode ? (!!this.state?.currentJob && this.state.canPause && speed>=10 && speed<=200 &&
        speed+10*direction>=10 && speed+10*direction<=200) : !!this.splitSpeed?.job && /^[a-f0-9]{24}$/.test(this.splitSpeed.job)) &&
      this.$typedState.printer.printer.print_stats?.state === 'printing' &&
      (direction === 1 ? speed < 200 : speed > 10)
  }

  heatZones=['nozzle','bed'] as const
  get heatCopy () {
    const texts={
      en:{lock:'Lock target',hint:'Current print only. Switching tools releases the nozzle. Heater off always wins.',fail:'Target not confirmed. Check the print and active head.'},
      ru:{lock:'Фиксация',hint:'До конца печати. При смене головки фиксация сопла снимается. Выключение нагрева всегда в приоритете.',fail:'Принтер не подтвердил значение. Проверьте печать и головку.'},
      de:{lock:'Fixieren',hint:'Nur für diesen Druck. Werkzeugwechsel löst die Düsensperre. Abschalten hat Vorrang.',fail:'Temperatur nicht bestätigt. Druck und Kopf prüfen.'}
    }
    return texts[this.$i18n.locale.split('-')[0] as keyof typeof texts]||texts.en
  }
  heatName (zone:HeatZone) {return zone==='bed'?u1t('Температура стола, °C'):u1t('Температура сопла, °C')}
  canHeat (zone:HeatZone, delta:number) {
    const heat=this.splitSpeed?.heat, v=heat?.[zone]
    return !!v && !this.busy && this.telemetryAvailable && this.printing &&
      /^[a-f0-9]{24}$/.test(heat?.job||'') && v.target+delta>=v.min && v.target+delta<=v.max
  }
  async setHeat (zone:HeatZone, op:HeatAction, event?:Event) {
    const v=this.splitSpeed?.heat?.[zone]
    if(event?.target)(event.target as HTMLInputElement).checked=!!v?.locked
    const delta=op==='up'?1:op==='down'?-1:0
    if(!this.splitSpeed || !v || !this.canHeat(zone,delta))return
    this.action='heat'
    this.error=''
    try {
      this.splitSpeed=await adjustHeat(this.splitSpeed, zone, op)
    } catch {
      this.error=this.heatCopy.fail
    } finally {
      this.action=''
      void this.load()
    }
  }

  async changeSpeed (direction: -1 | 1) {
    if (!this.canChangeSpeed(direction)) return
    this.action='speed'
    this.error=''
    try {
      const updated=await adjustSpeed(this.splitSpeed, this.stockMode, this.state?.currentJob,
        this.speedMode, this.speedPercent, direction)
      if (updated) this.splitSpeed=updated
    } catch (error) {
      this.error = u1t((error as Error).message)
    } finally {
      this.action=''
      void this.load()
    }
  }

  state: State | null = null
  action = ''
  loading = false
  error = ''
  connectionError = ''
  notice = ''
  stopPolling: (() => void) | null = null
  reviewModel: {kind:string;material:string;tools:number[];rangeTenths?:number[]} | null = null
  async reviewCalibration (request: {filename:string; ready:{kind:string;material:string;tools:number[]}}) {
    if (this.busy || this.startOpen) return
    this.resetPlan()
    this.filename=request.filename
    this.mapping=[0,1,2,3]
    this.reviewModel=request.ready
    this.error=''
    this.startOpen=true
    if (this.state?.canStart) await this.prepare()
  }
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
  get phone () { return this.$vuetify.breakpoint.width<=600 }
  get phoneProgress () {
    const raw=this.state?.progress || 0
    const live=this.$typedState.printer.printer
    const p=live.display_status?.progress
    if (this.telemetryAvailable && (this.printing||this.paused) && live.print_stats?.filename===this.state?.filename &&
        typeof p==='number' && p>0 && p<=1 && (p<1 || raw>.95)) return p
    return Math.max(0,Math.min(1,raw))
  }
  get raceState () {return this.phone && this.state ? {...this.state,progress:this.phoneProgress} : this.state}
  get percent () {return this.phone ? Math.round(this.phoneProgress*1000)/10 : Math.round((this.state?.progress || 0)*100)}
  phoneEstimate:{key:string;seconds:number;retry:number}|null=null
  get estimateKey () {return JSON.stringify([this.state?.filename,this.state?.currentJob])}
  async readPhoneEstimate () {
    const key=this.estimateKey, filename=this.state?.filename
    if (!filename || (!this.printing && !this.paused)) {
      this.phoneEstimate = null
      return
    }
    if (!this.phone || (this.phoneEstimate?.key === key && Date.now() < this.phoneEstimate.retry)) return
    // A replacement G-code can reuse both the filename and a missing history ID.
    const request = { key, seconds: 0, retry: Date.now() + 30000 }
    this.phoneEstimate = request
    try {
      const metadata = await printerApi.metadata(filename, { fresh: true })
      const seconds = Number(metadata?.estimated_time)
      if (this.phoneEstimate === request && this.estimateKey === key && seconds > 0 && Number.isFinite(seconds)) {
        this.phoneEstimate = { key, seconds, retry: Infinity }
      }
    } catch { /* Retry on a later status refresh. */ }
  }
  get stateLabel () { if (this.connectionError || !this.state?.ready) return u1t("Нет готового соединения с принтером"); return ({ standby: u1t("Готов к печати"), complete: u1t("Печать завершена"), cancelled: u1t("Печать отменена"), printing: u1t("Печать"), paused: u1t("Пауза"), error: u1t("Ошибка") } as Record<string, string>)[this.state.state] || this.state.state }
  get elapsed () { const s = Math.max(0, Math.floor(this.state?.duration || 0)); return Math.floor(s / 3600) + ':' + String(Math.floor(s % 3600 / 60)).padStart(2, '0') + ':' + String(s % 60).padStart(2, '0') }
  grams (value: number) { return value.toLocaleString(this.$i18n.locale, { maximumFractionDigits: 1 }) }
  planRevision = 0
  resetPlan () { this.planRevision++; this.filesLoading = false; this.plan = null; this.confirmed = false }
  stopStream: (() => void) | null = null
  reconcileTimer: number | null = null
  refreshPending = false
  profileRevision = 0
  progressRevision = 0

  updateProgress () {
    if (!this.state) return
    const values = displayProgress(this.state, printerStream.status)
    if (values) Object.assign(this.state, values)
  }

  updateProfile (info?: ProfileStatus) {
    if (info?.capabilities) modules.state.capabilities = info.capabilities
    this.stockMode = stockControls(info)
    this.splitSpeed = info?.split_speed ?? null
    if (this.flowSession) this.flowSession.active = !!this.splitSpeed?.boost
  }

  reconcile () {
    if (this.loading) { this.refreshPending=true; return }
    if (this.reconcileTimer !== null || document.hidden) return
    this.reconcileTimer = window.setTimeout(() => {
      this.reconcileTimer=null
      if (!document.hidden && !this.busy) void this.load()
    }, 100)
  }

  async load () {
    if (this.busy) return
    if (this.loading) { this.refreshPending=true; return }
    this.loading = true
    const revision = this.profileRevision
    const progressRevision = this.progressRevision
    const session = printerStream.session
    try {
      const state = await u1DataRequest<State>('print_player_state', {panel:true}, 12000)
      if(this.busy || this.refreshPending || session !== printerStream.session) return
      if (this.state && state.duration < this.state.duration) {
        this.phoneEstimate = null
        // History may be unavailable across a same-file restart missed by the stream.
        if (this.flowSession?.started && state.filename === this.state.filename &&
            (!state.currentJob || !this.state.currentJob) &&
            ['printing', 'paused'].includes(this.state.state) && ['printing', 'paused'].includes(state.state)) {
          this.flowSession.reset()
        }
      }
      this.state = state
      const live = printerStream.status.print_stats
      const alreadyLive = live?.filename === state.filename && (live.state === 'printing' || live.state === 'paused')
      this.flowSession?.observeSnapshot(state.state, state.currentJob, state.filename, alreadyLive)
      if (progressRevision !== this.progressRevision) this.updateProgress()
      void this.readPhoneEstimate()
      this.updateProfile(revision === this.profileRevision ? state.profile :
        printerStream.status.u1_filament_profiles ?? state.profile)
      this.connectionError = ''
    } catch (error) {
      if (this.busy || this.refreshPending) return
      this.connectionError = (error as Error).message
      this.phoneEstimate = null
      this.stockMode = false
      this.state = this.splitSpeed = null
    } finally {
      this.loading=false
      if(this.refreshPending) {
        this.refreshPending=false
        if(this.stopPolling!==null && !document.hidden) void this.load()
      }
    }
  }
  play () { if (this.paused) this.confirm(this.state?.canAcknowledgeFault ? 'ack_fault' : this.state?.canAcknowledgeBed ? 'ack_bed' : 'resume'); else this.openStart() }
  confirm (action: 'resume' | 'cancel' | 'ack_bed' | 'ack_fault') { this.error = ''; this.pendingAction = action; this.faultResolved = false; this.pendingFaultToken = this.state?.pauseFaultToken || null; this.pendingJob = this.state?.currentJob || null; this.confirmOpen = true }
  chooseFavorite (filename: string) { return this.openStart(filename) }
  async openStart (favorite?: string) {
    if (this.busy) return
    this.reviewModel = null
    this.startOpen = true
    this.error = ''
    this.resetPlan()
    const revision = this.planRevision
    this.filesLoading = true
    this.files = []
    this.filename = ''
    try {
      const files = await printerApi.files()
      if (!this.startOpen || revision !== this.planRevision) return
      this.files = files
      const selected = favorite || this.state?.filename
      if (selected && files.includes(selected)) this.filename = selected
    } catch (error) {
      if (this.startOpen && revision === this.planRevision) this.error = (error as Error).message
    } finally {
      if (revision === this.planRevision) this.filesLoading = false
    }
  }
  async prepare () {
    if (!this.startOpen || this.filesLoading || this.busy || !this.filename || !this.state?.canStart) return
    this.action = 'prepare'; this.error = ''; this.resetPlan()
    const revision = this.planRevision
    try {
      const plan = await u1DataRequest<Plan>('print_player_prepare', { ...(this.reviewModel ? {ready:this.reviewModel} : {}), filename: this.filename, mapping: this.mapping, bedLevel: this.bedLevel, flowCalibration: this.flowCalibration })
      if (!this.startOpen || revision !== this.planRevision) return
      if (plan.filename !== this.filename) throw Error(u1t('План изменился. Обновите окно.'))
      this.plan = plan
    } catch (error) {
      if (this.startOpen && revision === this.planRevision) this.error = (error as Error).message
    } finally { this.action = '' }
  }
  async start () {
    if (!this.startOpen || !this.plan || this.plan.filename !== this.filename || !this.confirmed || this.busy || !this.state?.canStart) return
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
  mounted () {
    this.stopStream = printerStream.subscribe(changes => {
      if (changes.has('reset') || changes.has('restart')) this.flowSession?.reset()
      if (changes.has('reset') || changes.has('connected') || changes.has('job')) {
        // Privileges and job IDs come exclusively from a fresh Companion snapshot.
        const stats = printerStream.status.print_stats
        // A whole job can pass while the tab is hidden and polling is suspended.
        const patch = printerStream.printPatch
        this.flowSession?.observeStream(patch?.state, patch?.filename, changes.has('newJob'))
        if (changes.has('reset') || changes.has('newJob') ||
            (stats?.state && stats.state !== 'printing' && stats.state !== 'paused')) this.phoneEstimate = null
        if (changes.has('reset') || changes.has('newJob') || !stats || this.state?.filename !== stats.filename ||
            this.state?.state !== stats.state) {
          this.state = null
          this.stockMode = false
          this.splitSpeed = null
          this.confirmOpen = false
          this.resetPlan()
        }
        if (changes.has('reset') || changes.has('connected') || !this.state) this.startPolling(false)
        this.reconcile()
        return
      }
      if (document.hidden) return
      if (changes.has('progress')) {
        this.progressRevision++
        this.updateProgress()
      }
      if (changes.has('profile') && !this.busy && !this.reconcileTimer && !this.refreshPending) {
        this.profileRevision++
        if (this.state) this.updateProfile(printerStream.status.u1_filament_profiles)
      }
    })
    this.startPolling(true)
  }
  startPolling (immediate:boolean) {
    this.stopPolling?.()
    this.stopPolling = pollWhileVisible(() => this.load(), () => {
      const active = this.printing || this.paused
      const live = printerStream.status
      if (this.state && live.print_stats?.state === this.state.state &&
          (!active || (live.print_stats.filename === this.state.filename && live.virtual_sdcard &&
            live.u1_filament_profiles))) return active ? 10000 : 20000
      return active ? 1500 : 3500
    }, { immediate, enabled: () => !this.loading && !this.busy })
  }
  beforeDestroy () {
    this.stopStream?.()
    if (this.reconcileTimer !== null) window.clearTimeout(this.reconcileTimer)
    this.stopPolling?.()
    this.stopPolling=null
  }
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
.player-telemetry .pc-heat {align-content:center;row-gap:5px}
.pc-heat .heat-steps,.pc-heat label {grid-column:1/-1;display:flex;align-items:center;justify-content:space-between;gap:3px;min-width:0;font-size:12px}
.pc-heat .heat-steps button {color:var(--companion-accent,#ffd75a);border:1px solid #546e88;border-radius:6px;min-width:26px;height:28px;font-size:18px}
.pc-heat label {justify-content:flex-start;overflow-wrap:anywhere;line-height:1.15;font-size:11px;cursor:pointer}
.pc-heat input {appearance:auto;accent-color:var(--companion-accent,#ffd75a);width:14px;height:14px;flex-shrink:0}
.pc-heat button:disabled,.pc-heat label:has(input:disabled){opacity:.5;cursor:default}
@container(max-width:550px){.player-telemetry{grid-template-columns:repeat(2,minmax(0,1fr))}}
</style>

<style scoped>
@media(max-width:600px){
  .player-overview { grid-template-columns:minmax(0,1fr) }
  .player-preview { display:none }
  .phone-monitor { display:grid; grid-auto-columns:minmax(0,1fr); grid-auto-flow:column; gap:8px }
  .phone-model { display:grid; grid-template-columns:minmax(0,1fr) auto; align-items:center; justify-items:center; gap:6px; padding:10px 8px; border:1px solid #446077; border-radius:14px; background:radial-gradient(ellipse at top left,color-mix(in srgb,var(--companion-accent) 15%,#102334),#091624 80%); min-height:108px }
  .phone-model img { width:100%; min-width:0; height:65px; object-fit:contain }
  .phone-model b { font-size:15px; font-variant-numeric:tabular-nums; color:#f5f8ff }
  .phone-model span { grid-column:1/-1; color:#d5e5f0; font-size:12px; text-align:center; overflow-wrap:anywhere; line-height:1.2 }
  .player-buttons { align-self:stretch; justify-content:space-between }
  .player-progress{margin:0 0 4px}
  .player-body .race{margin:2px 0}
  .player-body .race >>> .score{font-size:12px}
  .player-telemetry .pc-heat{padding:5px}
  .player-progress strong{white-space:nowrap}
  .player-telemetry>div:nth-child(4) strong{font-size:clamp(11px,3vw,13px);line-height:1.3;word-break:normal;overflow-wrap:normal}
}
</style>
