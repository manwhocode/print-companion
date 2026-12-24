import { describe, expect, it } from 'vitest'
import Vue from 'vue'
import VueI18n from 'vue-i18n'
import { translateU1, localizeU1Result, localizeU1AIMessage, localizeU1AIAction } from '@/utils/u1LocaleMessages'
import keys from '@/locales/u1/keys.json'
import en from '@/locales/u1/en.json'
import ru from '@/locales/u1/ru.json'
import de from '@/locales/u1/de.json'
Vue.use(VueI18n)
const instance = (locale: string) => new VueI18n({ locale, fallbackLocale: 'en', messages: { en: { app: { u1: en } }, ru: { app: { u1: ru } }, de: { app: { u1: de } } } })
describe('independent Print Companion catalogs', () => {
  it('localizes successful automatic commands and action cards in every supported locale', () => {
    const catalogs = import.meta.glob('../../src/locales/u1/*.json', { eager: true, import: 'default' }) as Record<string, Record<string, string>>
    for (const [path, catalog] of Object.entries(catalogs)) {
      const locale = path.split('/').pop()!.replace('.json', '')
      if (locale === 'keys') continue
      const i18n = new VueI18n({ locale, fallbackLocale: 'en', messages: { [locale]: { app: { u1: catalog } }, en: { app: { u1: en } } } })
      const translate = (source: unknown) => translateU1(i18n, source)
      const prefix = 'Приложение подтвердило выполнение команды без отдельного подтверждения:'
      const result = localizeU1AIMessage('Selected my-file.gcode.\n\n' + prefix + ' Запустить печать', translate)
      expect(result.startsWith('Selected my-file.gcode.\n\n')).toBe(true)
      if (locale !== 'ru') expect(result, locale).not.toContain(prefix)
      for (const label of ['Запустить печать', 'Поставить печать на паузу', 'Продолжить печать', 'Отменить печать', 'Пауза с опусканием стола', 'Удалить план пауз по слоям', 'Восстановить печать из контрольной точки', 'Пауза с продолжением по таймеру', 'Отменить таймер продолжения', 'Отменить отложенный запуск', 'Запланировать печать', 'Паузы по слоям текущей печати', 'Изменить вентилятор крышки']) {
        const localized = localizeU1AIAction(label, translate)
        if (!['ru', 'uk'].includes(locale)) expect(localized, locale + ': ' + label).not.toMatch(/[А-Яа-яЁё]/)
      }
    }
    const translate = (source: unknown) => translateU1(instance('en'), source)
    expect(localizeU1AIAction('Запланировать печать · файл.gcode — подтвердите свободный стол и разрешение автоматического старта по таймеру', translate)).toBe('Scheduled start · файл.gcode — confirm that the bed is clear and allow the scheduled automatic start')
  })
  it('translates appended GPT action failures without rewriting provider prose or filenames', () => {
    const text = 'Selected моя-модель.gcode.\n\nДействие не подготовлено: Привяжите подходящую «Мою катушку» к головке 1.'
    expect(localizeU1AIMessage(text, source => translateU1(instance('en'), source))).toBe('Selected моя-модель.gcode.\n\nAction not prepared: Assign a suitable My Spool to head 1.')
  })
  it('uses the selected Fluidd locale but owns its messages', () => {
    const i18n = instance('en')
    expect(translateU1(i18n, 'Закрыть')).toBe('Close')
    i18n.locale = 'de'; expect(translateU1(i18n, 'Закрыть')).toBe('Schließen')
    i18n.locale = 'ru'; expect(translateU1(i18n, 'Закрыть')).toBe('Закрыть')
  })
  it('preserves head numbers, measurements, names and native identifiers', () => {
    const i18n = instance('en')
    expect(translateU1(i18n, 'Головка {p0}: {p1}', { p0: 3, p1: 'NTAG216 #FFAABB' })).toBe('Head 3: NTAG216 #FFAABB')
    expect(translateU1(i18n, 'U1_MAGNET_PAUSE CONFIRM=1')).toBe('U1_MAGNET_PAUSE CONFIRM=1')
    expect(translateU1(i18n, 'https://192.168.1.100/#tag=12')).toBe('https://192.168.1.100/#tag=12')
  })
  it('can translate a formatted native status without sending printer commands', () => {
    const i18n = instance('en')
    expect(translateU1(i18n, 'Пауза перед слоем 12: установка магнитов.')).toBe('Pause before layer 12: insert magnets.')
  })
  it('translates scheduler spool-binding errors with an appended head number', () => {
    const source = 'Привяжите подходящую «Мою катушку» к головке 1.'
    expect(translateU1(instance('en'), source)).toBe('Assign a suitable My Spool to head 1.')
    expect(translateU1(instance('de'), source)).not.toMatch(/[А-Яа-яЁё]/)
    expect(translateU1(instance('ru'), source)).toBe(source)
  })
  it('translates the nested reason in historical mixed-language magnet events', () => {
    expect(translateU1(instance('en'), 'Magnet pause: Нет активной печати.')).toBe('Pauses for magnets: No active print.')
  })
  it('translates legacy mismatch errors and the actual materials in new errors', () => {
    const i18n = instance('en')
    expect(translateU1(i18n, 'T1: материал/цвет файла не совпадает с головкой 1.')).toBe('T1: file material/color does not match head 1.')
    expect(translateU1(i18n, 'T1: в файле ABS, а в головке 2 — PLA.')).toBe('T1: the file requires ABS, but head 2 contains PLA.')
    expect(translateU1(instance('de'), 'T1: в файле ABS, а в головке 2 — PLA.')).not.toMatch(/[А-Яа-яЁё]/)
  })
  it('does not translate or mutate inventory, exported data or Alexa message templates', () => {
    const value = { message: 'Нет активной печати.', filename: 'Закрыть.gcode', name: 'Закрыть', hex: '#FFFFFF', data: { message: 'Закрыть' }, config: { message: 'Печать завершена' }, records: [{ message: 'Ошибка' }] }
    const before = JSON.stringify(value); const i18n = instance('en')
    const result = localizeU1Result(value, source => translateU1(i18n, source))
    expect(result.message).toBe('No active print.')
    expect(result.name).toBe('Закрыть'); expect(result.filename).toBe('Закрыть.gcode'); expect(result.hex).toBe('#FFFFFF')
    expect(result.data.message).toBe('Закрыть'); expect(result.config.message).toBe('Печать завершена'); expect(result.records[0].message).toBe('Ошибка')
    expect(JSON.stringify(value)).toBe(before)
  })
  it('retains every interpolation parameter in completed catalogs', () => {
    const tokens = (s: string) => (s.match(/\{p\d+\}/g) || []).sort()
    expect(Object.keys(en).sort()).toEqual(Object.keys(ru).sort())
    expect(Object.keys(de).sort()).toEqual(Object.keys(ru).sort())
    for (const key of Object.keys(ru) as (keyof typeof ru)[]) {
      expect(tokens(en[key]), key).toEqual(tokens(ru[key])); expect(tokens(de[key]), key).toEqual(tokens(ru[key]))
    }
  })
})

it('includes every temporary flow label in each U1 catalog without fallback', () => {
  const catalogs = import.meta.glob('../../src/locales/u1/*.json', { eager: true, import: 'default' }) as Record<string, Record<string, string>>
  const sources = [
    'Временный лимит',
    'Задать на одну печать',
    'Только для текущей или следующей печати в этой вкладке. Профиль катушки не изменится. Включите Turbo отдельно.',
    'Чтобы изменить лимит, сначала выключите Turbo.',
    'Проверьте катушку и тип сопла 0,4 мм. Обновите данные принтера.',
    'Сбросить',
    'Температура сопла, °C',
  ] as const
  const locales = Object.entries(catalogs).filter(([path]) => !path.endsWith('/keys.json'))
  expect(locales).toHaveLength(21)
  for (const [path, catalog] of locales) {
    for (const source of sources) expect(catalog[keys[source]]?.trim(), path + ' ' + source).toBeTruthy()
  }
})
