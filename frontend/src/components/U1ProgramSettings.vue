<template>
<div>
  <v-btn class="companion-settings-button" :aria-label="$u1t('Настройки дополнения')" :title="$u1t('Настройки дополнения')" color="primary" depressed @click="open"><v-icon size="28">$cog</v-icon><span class="settings-button-label">{{ $u1t("Настройки") }}</span></v-btn>
  <v-dialog v-model="opened" eager content-class="u1-dialog u1-unified-dialog" max-width="620" scrollable>
    <v-card>
      <u1-dialog-close @close="opened = false" />
      <v-card-title>{{ $u1t("Настройки дополнения") }}<v-spacer /></v-card-title>
      
      <v-card-text class="settings-content">
        <v-btn v-if="moduleOn('maintenance')" outlined class="settings-maintenance" aria-haspopup="dialog" @click="openMaintenance">
          <v-icon left small>{{ wrenchIcon }}</v-icon>{{ $u1t("Обслуживание U1") }}
        </v-btn>
        <slot name="appearance" />
        <v-expansion-panels v-model="section" accordion flat class="settings-accordion" @change="selectSection"><v-expansion-panel><v-expansion-panel-header>{{ sectionNames[0] }}</v-expansion-panel-header><v-expansion-panel-content><section v-show="section === 0"><slot name="connection" /></section></v-expansion-panel-content></v-expansion-panel><v-expansion-panel><v-expansion-panel-header>{{ sectionNames[1] }}</v-expansion-panel-header><v-expansion-panel-content><section v-show="section === 1"><slot name="data" :active="opened && section === 1" /></section></v-expansion-panel-content></v-expansion-panel><v-expansion-panel v-show="moduleOn('night')"><v-expansion-panel-header>{{ sectionNames[2] }}</v-expansion-panel-header><v-expansion-panel-content><u1-night-mode v-if="opened && moduleOn('night') && section === 2" /></v-expansion-panel-content></v-expansion-panel><v-expansion-panel><v-expansion-panel-header>{{ $u1t("О программе") }}</v-expansion-panel-header><v-expansion-panel-content><u1-about v-if="opened && section === 3" /></v-expansion-panel-content></v-expansion-panel><v-expansion-panel v-show="moduleOn('telegram')"><v-expansion-panel-header>Telegram</v-expansion-panel-header><v-expansion-panel-content><u1-telegram-settings v-if="opened && section === 4 && moduleOn('telegram')" /></v-expansion-panel-content></v-expansion-panel><v-expansion-panel v-show="moduleOn('voice')"><v-expansion-panel-header>Alexa</v-expansion-panel-header>
        <v-expansion-panel-content><u1-public-voice-control v-if="opened && section === 5 && moduleOn('voice')" /></v-expansion-panel-content>
        </v-expansion-panel><v-expansion-panel v-show="moduleOn('feeders')"><v-expansion-panel-header>{{ sectionNames[4] }}</v-expansion-panel-header><v-expansion-panel-content><section v-show="section === 6">
        <h3>{{ $u1t("Входы податчиков U1") }}</h3>
        <p>{{ $u1t("Меняет соответствие входов и головок в printer.cfg. Используйте для подключения сушилки с переставленными трубками.") }}</p>
        <v-alert v-if="message" dense :type="failed ? 'error' : 'info'">{{ message }}</v-alert>
        <v-btn small outlined :disabled="busy" @click="load">{{ $u1t("Обновить настройки") }}</v-btn>
        <template v-if="state">
          <v-alert v-if="!state.canWrite" type="info" dense>printer.cfg · {{ $u1t("Только чтение") }}</v-alert>
          <v-checkbox v-model="swap12" :label="$u1t('Поменять входы 1 ↔ 2')" :disabled="!state.canWrite || busy" hide-details @change="acknowledged = false" />
          <v-checkbox v-model="swap34" :label="$u1t('Поменять входы 3 ↔ 4')" :disabled="!state.canWrite || busy" hide-details @change="acknowledged = false" />
          <p class="mt-3">{{ swap12 ? $u1t("Левый податчик: входы 1 и 2 переставлены.") : $u1t("Левый податчик: исходная схема.") }}</p>
          <p>{{ swap34 ? $u1t("Правый податчик: входы 3 и 4 переставлены.") : $u1t("Правый податчик: исходная схема.") }}</p>
          <v-alert v-if="state.pendingRestart" dense type="warning">{{ $u1t("Сохранённые настройки податчиков отличаются от текущих в Klipper. Для применения нужен перезапуск.") }}</v-alert>
          <p>{{ $u1t("Сейчас в Klipper: 1↔2 —") }} {{ active(state.activeSwap12) }}; 3↔4 — {{ active(state.activeSwap34) }}.</p>
          <v-btn small outlined :disabled="!state.canWrite || busy" @click="swap12 = false; swap34 = false; acknowledged = false">{{ $u1t("Исходная схема") }}</v-btn>
          <template v-if="state.preloadLeft != null || state.preloadRight != null">
            <v-divider class="my-3" />
            <h3 class="mb-2">{{ $u1t("Длина предварительной подачи") }}</h3>
            <p>{{ $u1t("Заводское значение для каждого податчика — {p0} мм.", { p0: state.factoryPreload }) }}</p>
            <div class="feeder-lengths">
              <v-text-field
                v-if="state.preloadLeft != null"
                v-model="preloadLeft"
                :label="$u1t('Левый податчик')"
                :hint="activeLength(state.activePreloadLeft)"
                persistent-hint outlined dense
                type="number" step="any"
                :min="state.minPreload" :max="state.maxPreload"
                :suffix="$u1t('мм')" :disabled="!state.canWrite || busy"
                @input="acknowledged = false"
              />
              <v-text-field
                v-if="state.preloadRight != null"
                v-model="preloadRight"
                :label="$u1t('Правый податчик')"
                :hint="activeLength(state.activePreloadRight)"
                persistent-hint outlined dense
                type="number" step="any"
                :min="state.minPreload" :max="state.maxPreload"
                :suffix="$u1t('мм')" :disabled="!state.canWrite || busy"
                @input="acknowledged = false"
              />
            </div>
            <p v-if="!validPreload" class="error--text">{{ $u1t("Введите длину от {p0} до {p1} мм.", { p0: state.minPreload, p1: state.maxPreload }) }}</p>
            <v-btn small outlined :disabled="!state.canWrite || busy" @click="resetPreload">{{ $u1t("Сбросить длину к заводской") }}</v-btn>
          </template>
          <v-divider class="my-3" />
          <p>{{ $u1t("Перед записью сохраняется копия printer.cfg. Применение настроек перезапустит Klipper.") }}</p>
          <v-checkbox v-model="acknowledged" :label="$u1t('Принтер свободен, нагрев выключен. Разрешаю сохранить настройки и перезапустить Klipper.')" :disabled="!state.canWrite || busy || !validPreload || (!changed && !state.pendingRestart)" />
          <p v-if="backup">{{ $u1t("Бэкап:") }} {{ backup }}</p>
        </template>
        </section></v-expansion-panel-content></v-expansion-panel><v-expansion-panel v-show="moduleOn('feeders')"><v-expansion-panel-header>{{ quietLabel }}</v-expansion-panel-header>
        <v-expansion-panel-content><quiet-motion v-if="opened && section === 7 && moduleOn('feeders')" /></v-expansion-panel-content>
        </v-expansion-panel><v-expansion-panel v-show="moduleOn('assistant')"><v-expansion-panel-header>{{ $u1t('Управление через GPT') }}</v-expansion-panel-header>
        <v-expansion-panel-content><b3-advisor settings-only v-if="opened && section === 8 && moduleOn('assistant')" /></v-expansion-panel-content>
        </v-expansion-panel><v-expansion-panel v-show="moduleOn('speedtest')"><v-expansion-panel-header>{{ speedLabel }}</v-expansion-panel-header>
        <v-expansion-panel-content><internet-speed v-if="opened && section === 9 && moduleOn('speedtest')" /></v-expansion-panel-content>
        </v-expansion-panel>
        <v-expansion-panel>
          <v-expansion-panel-header>{{ modulesTitle }}</v-expansion-panel-header>
          <v-expansion-panel-content><u1-modules v-if="opened && section === 10" /></v-expansion-panel-content>
        </v-expansion-panel>
        <v-expansion-panel>
          <v-expansion-panel-header class="diagnostics-title">{{ diagnosticTitle }}</v-expansion-panel-header>
          <v-expansion-panel-content><u1-diagnostics v-if="opened && section === 11" /></v-expansion-panel-content>
        </v-expansion-panel>
        </v-expansion-panels></v-card-text>
      <v-card-actions class="settings-actions">
        <v-btn v-if="section === 6" color="primary" :loading="busy" :disabled="busy || !state?.canWrite || !validPreload || !acknowledged || (!changed && !state.pendingRestart)" @click="apply">{{ changed ? $u1t("Сохранить и применить") : $u1t("Применить сохранённое") }}</v-btn>
        
      </v-card-actions>
    </v-card>
  </v-dialog>
</div>
</template>

<script lang="ts">
import { plus } from '@/utils/companionPlus'
import { modules, moduleLabels } from '@/utils/u1Modules'
import { u1DataRequest, printerApi } from '@/utils/u1PrinterApi'
import { u1t } from '@/plugins/i18n'

import InternetSpeed, { speedTitle } from '@/components/InternetSpeed.vue'
import Vue from 'vue'
import { mdiWrenchOutline } from '@mdi/js'
import { Component } from 'vue-property-decorator'
interface FeederState {
  canWrite: boolean
  swap12: boolean
  swap34: boolean
  hash: string
  pendingRestart: boolean
  activeSwap12: boolean | null
  activeSwap34: boolean | null
  preloadLeft: number | null
  preloadRight: number | null
  activePreloadLeft: number | null
  activePreloadRight: number | null
  factoryPreload: number
  minPreload: number
  maxPreload: number
  backup?: string
}
@Component({ components: {
  U1Diagnostics: () => import('@/components/U1Diagnostics.vue'),
  U1Modules: () => import('@/components/U1Modules.vue'),
  InternetSpeed,
  QuietMotion: () => import('@/components/QuietMotion.vue'),
  U1TelegramSettings: () => import('@/components/U1TelegramSettings.vue'),
  U1About: () => import('@/components/U1About.vue'),
  U1NightMode: () => import('@/components/U1NightMode.vue'),
  U1PublicVoiceControl: () => import('@/components/U1PublicVoiceControl.vue'),
  B3Advisor: () => import('@/components/B3Advisor.vue')
} })
export default class U1ProgramSettings extends Vue {
  wrenchIcon = mdiWrenchOutline
  moduleOn = modules.on
  get diagnosticTitle () { return plus(this.$i18n.locale).diag }
  get modulesTitle () { return moduleLabels(this.$i18n.locale).title }
  get sectionNames () { return [u1t("Подключение и ярлык"), u1t("Данные и резервные копии"), u1t("Ночной режим"), 'Alexa', u1t("Податчики"), u1t("Управление через GPT"), u1t("Внешний доступ")] }
  selectSection (index: number | null | undefined) {
    this.section = index ?? null
    this.$nextTick(() => {
      if (!this.opened || document.activeElement !== document.body) return
      const card = document.querySelector('.v-dialog--active .settings-content')
      card?.querySelector<HTMLElement>('.settings-accordion > .v-expansion-panel--active > button')?.focus({ preventScroll: true })
    })
    if (index === 6 && modules.on('feeders')) void this.load()
  }

  get speedLabel () { return speedTitle(this.$i18n.locale) }
  get quietLabel () {
    return ({ru:'Тихий режим U1',de:'Leiser Modus U1'} as Record<string,string>)[this.$i18n.locale.split('-')[0]] || 'U1 quiet mode'
  }
  section: number | null = null
  opened = false
  openMaintenance () {
    this.opened = false
    this.$nextTick(() => this.$emit('maintenance'))
  }
  busy = false
  swap12 = false
  swap34 = false
  preloadLeft = ''
  preloadRight = ''
  acknowledged = false
  state: FeederState | null = null
  message = ''
  failed = false
  backup = ''
  get preloadValues () {
    return {
      preloadLeft: this.state?.preloadLeft == null ? null : Number(this.preloadLeft),
      preloadRight: this.state?.preloadRight == null ? null : Number(this.preloadRight)
    }
  }
  get validPreload () {
    const state = this.state
    return !state || Object.values(this.preloadValues).every(value => value === null || (value >= state.minPreload && value <= state.maxPreload))
  }
  get changed () {
    return !!this.state && (this.swap12 !== this.state.swap12 || this.swap34 !== this.state.swap34 ||
      this.preloadValues.preloadLeft !== (this.state.preloadLeft ?? null) || this.preloadValues.preloadRight !== (this.state.preloadRight ?? null))
  }
  resetPreload () {
    if (!this.state) return
    this.preloadLeft = this.preloadRight = String(this.state.factoryPreload)
    this.acknowledged = false
  }
  activeLength (value: number | null) {
    return value == null ? u1t("не определено") : u1t("Сейчас в Klipper — {p0} мм.", { p0: value })
  }
  active (value: boolean | null) { return value === null ? u1t("не определено") : value ? u1t("переставлены") : u1t("исходная схема") }
  open () {
    void modules.refresh()
    this.section = null
    this.message = ''
    this.failed = false
    this.opened = true
  }
  async load () {
    if (this.busy) return
    this.busy = true
    this.acknowledged = false
    this.failed = false
    this.message = ''
    try {
      this.state = await u1DataRequest<FeederState>('feeder_state')
      this.swap12 = this.state.swap12
      this.swap34 = this.state.swap34
      this.preloadLeft = String(this.state.preloadLeft ?? '')
      this.preloadRight = String(this.state.preloadRight ?? '')
    } catch (error) { this.state = null; this.failed = true; this.message = error instanceof Error ? error.message : String(error) } finally { this.busy = false }
  }
  async apply () {
    if (this.busy || !this.state || !this.validPreload || !this.acknowledged) return
    this.busy = true
    this.failed = false
    let written = false
    try {
      if (this.changed) {
        const plan = await u1DataRequest<{previewId: string}>('feeder_prepare', {
          hash: this.state.hash, swap12: this.swap12, swap34: this.swap34, ...this.preloadValues
        })
        this.state = await u1DataRequest<FeederState>('feeder_apply', { previewId: plan.previewId })
        this.backup = this.state.backup || ''
        written = true
      }
      if (this.state.pendingRestart) {
        const checkedAt = Date.now()
        await u1DataRequest('feeder_restart_check', { hash: this.state.hash })
        if (Date.now() - checkedAt > 10000) throw new Error(u1t("Проверка перед перезапуском устарела. Обновите настройки и повторите применение."))
        // Physical restart is never persisted as a queued task or retried.
        await printerApi.restart()
        this.message = u1t("Перезапуск Klipper запрошен. После восстановления соединения нажмите «Обновить настройки» и проверьте значения.")
      } else this.message = u1t("Настройки уже применены.")
    } catch (error) {
      this.failed = true
      this.message = (written ? u1t("Файл сохранён; применение не подтверждено. После восстановления связи обновите настройки. ") : '') + (error instanceof Error ? error.message : String(error))
    } finally { this.busy = false; this.acknowledged = false }
  }
}
</script>
<style scoped>
.settings-maintenance.v-btn {
  width: 100%;
  min-height: 46px;
  justify-content: flex-start;
  margin-bottom: 8px;
  background: #192f46;
  font-weight: 600;
}
.settings-maintenance .v-icon { color: var(--u1-dialog-accent) }
.companion-settings-button { height:40px !important; min-width:40px !important; padding:0 12px !important; letter-spacing:0; text-transform:none }.settings-button-label { margin-left:6px }
@media(max-width:600px) { .companion-settings-button { width:40px !important; padding:0 !important }.settings-button-label { display:none } }
.settings-tabs { flex:0 0 44px !important;min-height:44px;max-height:44px }
.settings-tabs >>> .v-tab { font-size:12px;letter-spacing:0;text-transform:none;min-width:85px }
.settings-sections { display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px;flex:0 0 auto;padding:4px 12px 10px }
.settings-sections .settings-section { width:100%;min-width:0;height:auto;min-height:40px;padding:7px 8px;letter-spacing:0;text-transform:none;font-size:12px }
.settings-sections .settings-section >>> .v-btn__content { white-space:normal;line-height:1.25 }
.settings-sections .settings-section-active { color:var(--v-primary-base);border-color:var(--v-primary-base);background:rgba(154,205,50,.08) }

.companion-settings-button { min-height:40px; width:auto; border-radius:6px; letter-spacing:0 }
.settings-content { height:min(62vh,540px); overflow-y:auto; padding-top:12px !important }
.feeder-lengths { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,180px),1fr)); gap:8px }
.settings-actions { display:grid; grid-template-columns:minmax(0,1fr) auto; padding:10px 12px !important; gap:8px }
.settings-actions .v-btn { margin:0 !important; min-width:0; width:100%; min-height:44px; height:auto !important; padding:8px 12px; white-space:normal; letter-spacing:.02em; text-transform:none }
.settings-actions .v-btn:last-child { grid-column:2; min-width:88px }
@media (max-width:600px) { .settings-actions { padding:8px 5px !important } .settings-actions .v-btn { font-size:12px; padding-inline:8px } }
.settings-actions .v-btn >>> .v-btn__content { white-space: normal; line-height: 1.2 }
</style>

<style scoped>
.settings-content .settings-accordion >>> .v-expansion-panel {
  margin-bottom: 5px;
  border: 1px solid var(--u1-dialog-border);
  border-radius: 9px;
  background: #14283d;
}
.settings-content .settings-accordion >>> .v-expansion-panel--active {
  border-color: color-mix(in srgb, var(--u1-dialog-accent) 52%, #415870);
  background: linear-gradient(140deg, #1a344a, #102237);
}
.settings-content .settings-accordion >>> .v-expansion-panel-header {
  min-height: 48px;
  padding: 12px;
  font-weight: 600;
}
.settings-content .settings-accordion >>> .v-expansion-panel-header--active {
  color: var(--u1-dialog-accent);
}
.settings-content >>> .v-card {
  background: #192f46;
  border-color: var(--u1-dialog-border);
  color: var(--u1-dialog-ink);
}
.settings-content >>> .gpt-settings-section > .v-card--flat,
.settings-content >>> .u1-inline-settings-content > .v-card--flat {
  background: transparent;
}
.companion-settings-button { width:44px !important;height:44px !important;min-width:44px !important;min-height:44px !important;padding:0 !important }
.settings-button-label { display:none }
</style>
