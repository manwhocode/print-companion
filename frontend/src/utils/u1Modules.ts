import Vue from 'vue'
import { serviceRequest } from './u1DataClient'
import { printerStream } from './u1Live'

export const moduleKeys = ['camera', 'telegram', 'voice', 'assistant', 'notifications'] as const
export type ModuleName = typeof moduleKeys[number]
export type ModuleState = Record<ModuleName, 'on'|'off'|'missing'|'failed'>
export type Selection = Partial<Record<ModuleName,boolean>>
export const presets: Record<string,ModuleName[]> = {
  Lite: [],
  Standard: ['camera', 'telegram', 'notifications'],
  Pro: ['camera', 'telegram', 'notifications', 'voice'],
  Full: [...moduleKeys]
}

const state = Vue.observable({ current: null as ModuleState | null, failed: false })
let sequence = 0

async function update (payload: object) {
  const id = ++sequence
  try {
    const next = await serviceRequest<ModuleState>('modules', payload, 15000)
    if (id !== sequence || !moduleKeys.every(key => ['on','off','missing','failed'].includes(next[key]))) return false
    state.current = next
    state.failed = false
    return true
  } catch {
    if (id === sequence) state.failed = true
    return false
  }
}

export const modules = {
  state,
  on: (key: ModuleName) => !state.current || state.current[key] === 'on',
  refresh: () => update({}),
  save: (before:ModuleState, changes:Selection) => update({before, changes})
}

printerStream.subscribe(changes => {
  if (changes.has('reset')) {
    sequence++
    state.current = null
    state.failed = false
  }
})

const labels = {
  en: {
    title:'Modules', camera:'Camera and gallery', notifications:'Automatic notifications',
    missing:'Not installed', failed:'Unavailable', custom:'Custom', test:'Send test message',
    info:'Only the selected services change. Printer controls, spools and linked accounts stay in place. Turning off notifications pauses Telegram alerts and Alexa announcements.',
    error:'Could not confirm the change. Refresh the status before trying again.'
  },
  ru: {
    title:'Управление модулями', camera:'Камера и галерея', notifications:'Автоматические уведомления',
    missing:'Не установлен', failed:'Недоступен', custom:'Свой набор', test:'Отправить тестовое сообщение',
    info:'Управление принтером, катушки и привязки аккаунтов сохраняются. Отключение уведомлений приостанавливает автоматические сообщения Telegram и объявления Alexa.',
    error:'Изменение не подтверждено. Обновите статус перед повторной попыткой.'
  },
  de: {
    title:'Module verwalten', camera:'Kamera und Galerie', notifications:'Automatische Benachrichtigungen',
    missing:'Nicht installiert', failed:'Nicht verfügbar', custom:'Eigene Auswahl', test:'Testnachricht senden',
    info:'Druckersteuerung, Spulen und Kontoverknüpfungen bleiben erhalten. Ohne Benachrichtigungen pausieren automatische Telegram-Meldungen und Alexa-Ansagen.',
    error:'Änderung nicht bestätigt. Bitte erst den Status aktualisieren.'
  }
}
export function moduleLabels (locale: string) {
  return labels[locale.split('-')[0] as keyof typeof labels] || labels.en
}
