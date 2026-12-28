import Vue from 'vue'
import type { ProfileCapabilities } from './u1PrintControls'
import { serviceRequest } from './u1DataClient'
import { printerStream } from './u1Live'

export const integrations = ['camera', 'telegram', 'voice', 'assistant', 'notifications'] as const
export const equipment = ['schedule','recovery','calibration','models','maintenance','drying','night','magnets','feeders','speedtest'] as const
export const moduleKeys = [...integrations, ...equipment] as const
export type ModuleName = typeof moduleKeys[number]
export type ModuleState = Record<ModuleName, 'on'|'off'|'missing'|'failed'|'restart'|'dependency'|'incompatible'>
export type Selection = Partial<Record<ModuleName,boolean>>
export const presets: Record<string,ModuleName[]> = {
  Lite: [],
  Standard: ['camera', 'telegram', 'notifications'],
  Pro: ['camera', 'telegram', 'notifications', 'voice'],
  Full: [...integrations]
}

const state = Vue.observable({ current: null as ModuleState | null, capabilities: null as ProfileCapabilities | null, failed: false, blocked: false })
let sequence = 0

async function update (payload: object) {
  const id = ++sequence
  try {
    const next = await serviceRequest<ModuleState>('modules', payload, 15000)
    if (id !== sequence || !moduleKeys.every(key => ['on','off','missing','failed','restart','dependency','incompatible'].includes(next[key]))) return false
    state.current = next
    state.failed = false
    state.blocked = false
    return true
  } catch (error) {
    if (id === sequence) {
      state.blocked = error instanceof Error && error.message === 'module_busy'
      state.failed = !state.blocked
    }
    return false
  }
}

export const modules = {
  state,
  on: (key: ModuleName) => state.current?.[key] === 'on',
  refresh: () => update({}),
  save: (before:ModuleState, changes:Selection) => update({before, changes})
}

printerStream.subscribe(changes => {
  if (changes.has('reset')) {
    sequence++
    state.current = null
    state.capabilities = null
    state.failed = false
    state.blocked = false
  }
})

const labels = {
  en: {
    incompatible: 'Install the matching module version',
    dependency: 'Check the Node.js runtime module',
    restart: 'Restart the Companion service after the update',
    dryerUnavailable: 'Drying needs print start protection and chamber temperature monitoring from u1-base. You can still save profiles.',
    blocked:'A selected module is busy. Finish its task and save again. No switches changed.',
    printFeatures:'Automatic print controls', pressureAdvance:'Saved K', temperatures:'Temperature profiles', motion:'Max Boost', available:'Supported', unsupported:'Unavailable',
    services:'Integrations', equipment:'Printer modules', guard:'Finish active tasks before turning a module off. Presets only change integrations.',
    schedule:'Schedule and pause timer', recovery:'Print recovery', calibration:'Printer calibrations', models:'Calibration models', maintenance:'Maintenance',
    drying:'Filament drying', night:'Night mode', magnets:'Magnet pauses', feeders:'Feeders and quiet motion', speedtest:'Internet speed test',
    title:'Modules', camera:'Camera and gallery', notifications:'Automatic notifications',
    missing:'Not installed', failed:'Unavailable', custom:'Custom', test:'Send test message',
    info:'Only the selected services change. Printer controls, spools and linked accounts stay in place. Turning off notifications pauses Telegram alerts and Alexa announcements.',
    error:'Could not confirm the change. Refresh the status before trying again.'
  },
  ru: {
    incompatible: 'Установите версию модуля, совпадающую с ядром',
    dependency: 'Проверьте модуль Node.js',
    restart: 'После обновления перезапустите службу Companion',
    dryerUnavailable: 'Для сушки нужны блокировка старта печати и контроль температуры камеры в u1-base. Профили можно сохранять.',
    blocked:'Один из модулей занят. Завершите его задачу и повторите сохранение. Настройки не изменились.',
    printFeatures:'Автоматическое управление печатью', pressureAdvance:'Сохранённый K', temperatures:'Температурные профили', motion:'Максимальный буст', available:'Поддерживается', unsupported:'Недоступно',
    services:'Интеграции', equipment:'Модули принтера', guard:'Завершите активные задания перед отключением модуля. Готовые наборы меняют только интеграции.',
    schedule:'Расписание и таймер паузы', recovery:'Восстановление печати', calibration:'Калибровки принтера', models:'Модели калибровок', maintenance:'Обслуживание',
    drying:'Сушка филамента', night:'Ночной режим', magnets:'Паузы для магнитов', feeders:'Податчики и тихое движение', speedtest:'Скорость интернета',
    title:'Управление модулями', camera:'Камера и галерея', notifications:'Автоматические уведомления',
    missing:'Не установлен', failed:'Недоступен', custom:'Свой набор', test:'Отправить тестовое сообщение',
    info:'Управление принтером, катушки и привязки аккаунтов сохраняются. Отключение уведомлений приостанавливает автоматические сообщения Telegram и объявления Alexa.',
    error:'Изменение не подтверждено. Обновите статус перед повторной попыткой.'
  },
  de: {
    incompatible: 'Passende Modulversion installieren',
    dependency: 'Node.js-Laufzeitmodul prüfen',
    restart: 'Companion-Dienst nach dem Update neu starten',
    dryerUnavailable: 'Zum Trocknen benötigt u1-base eine Druckstartsperre und eine Überwachung der Kammertemperatur. Profile lassen sich weiterhin speichern.',
    blocked:'Ein Modul ist noch aktiv. Beende die Aufgabe und speichere erneut. Die Einstellungen blieben unverändert.',
    printFeatures:'Automatische Drucksteuerung', pressureAdvance:'Gespeicherter K-Wert', temperatures:'Temperaturprofile', motion:'Max Boost', available:'Unterstützt', unsupported:'Nicht verfügbar',
    services:'Integrationen', equipment:'Druckermodule', guard:'Beende laufende Aufgaben vor dem Ausschalten. Voreinstellungen ändern nur die Integrationen.',
    schedule:'Zeitplan und Pausentimer', recovery:'Druckwiederherstellung', calibration:'Druckerkalibrierung', models:'Kalibriermodelle', maintenance:'Wartung',
    drying:'Filamenttrocknung', night:'Nachtmodus', magnets:'Magnetpausen', feeders:'Zuführung und leiser Betrieb', speedtest:'Internetgeschwindigkeit',
    title:'Module verwalten', camera:'Kamera und Galerie', notifications:'Automatische Benachrichtigungen',
    missing:'Nicht installiert', failed:'Nicht verfügbar', custom:'Eigene Auswahl', test:'Testnachricht senden',
    info:'Druckersteuerung, Spulen und Kontoverknüpfungen bleiben erhalten. Ohne Benachrichtigungen pausieren automatische Telegram-Meldungen und Alexa-Ansagen.',
    error:'Änderung nicht bestätigt. Bitte erst den Status aktualisieren.'
  }
}
export function moduleLabels (locale: string) {
  return labels[locale.split('-')[0] as keyof typeof labels] || labels.en
}
