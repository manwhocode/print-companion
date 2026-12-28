import type VueI18n from 'vue-i18n'
import keys from '@/locales/u1/keys.json'
import russian from '@/locales/u1/ru.json'

const sourceKeys = keys as Record<string, string>
const escape = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
const patterns = Object.entries(russian).filter(([, text]) => /\{p\d+\}/.test(text) && /[А-Яа-яЁё]/.test(text)).map(([key, text]) => {
  const names: string[] = []
  const expression = text.split(/(\{p\d+\})/).map(part => {
    if (!/^\{p\d+\}$/.test(part)) return escape(part)
    names.push(part.slice(1, -1)); return '([\\s\\S]+?)'
  }).join('')
  return { key, names, expression: new RegExp('^' + expression + '$') }
}).sort((a, b) => b.expression.source.length - a.expression.source.length)

export function translateU1 (i18n: VueI18n, source: unknown, values: Record<string, unknown> = {}): string {
  if (typeof source !== 'string') return source == null ? '' : String(source)
  // Historical native events can contain an English envelope around a Russian reason.
  if (source.startsWith('Magnet pause: ')) return translateU1(i18n, 'Паузы для магнитов') + ': ' + translateU1(i18n, source.slice(14))
  const cover = source.match(/^(T[1-4] · .{1,32} · )(Подключение верхнего кожуха не подтверждено\.)$/)
  if (cover) return cover[1] + translateU1(i18n, cover[2])
  const legacyFilament = source.match(/^(T[1-4])(: материал\/цвет файла не совпадает с головкой \d+\.)$/)
  if (legacyFilament) return legacyFilament[1] + translateU1(i18n, legacyFilament[2])
  let key = sourceKeys[source]
  if (!key && /[А-Яа-яЁё]/.test(source)) {
    for (const pattern of patterns) {
      const match = source.match(pattern.expression)
      if (match) { key = pattern.key; values = Object.fromEntries(pattern.names.map((name, i) => [name, match[i + 1]])); break }
    }
  }
  if (!key && /[А-Яа-яЁё]/.test(source)) {
    // Legacy scheduler errors append the head number to an already translated prefix.
    const numbered = Object.entries(sourceKeys).find(([prefix]) => prefix.length >= 16 &&
      source.startsWith(prefix) && /^\d+\.?$/.test(source.slice(prefix.length)))
    if (numbered) return translateU1(i18n, numbered[0]) + source.slice(numbered[0].length)
    const prefix = Object.entries(russian).filter(([, text]) => text.length >= 16 && /[:：]\s*$/.test(text) && source.startsWith(text)).sort((a, b) => b[1].length - a[1].length)[0]
    if (prefix && source !== prefix[1]) return translateU1(i18n, prefix[1]) + translateU1(i18n, source.slice(prefix[1].length))
  }
  if (!key) return source
  const path = 'app.u1.' + key
  if (!i18n.te(path, i18n.locale) && !i18n.te(path, 'en')) return source
  return String(i18n.t(path, values))
}

const actionLabels: Record<string, string> = {
  'Поставить печать на паузу': 'Пауза печати',
  'Удалить план пауз по слоям': 'Отменить будущие паузы',
  'Восстановить печать из контрольной точки': 'Восстановление печати',
  'Пауза с продолжением по таймеру': 'Пауза с таймером',
  'Отменить таймер продолжения': 'Отменить только таймер',
  'Отменить отложенный запуск': 'Отменить расписание',
  'Запланировать печать': 'Отложенный запуск',
  'Паузы по слоям текущей печати': 'Паузы по слоям · магниты',
  'Изменить вентилятор крышки': 'Вентиляторы крышки'
}
const actionRequirements = [
  'подтвердите свободный стол и разрешение автоматического старта по таймеру',
  'подтвердите, что модель прочно закреплена и контрольная точка подходит',
  'зона движения стола свободна; продолжение после вставки магнитов вручную'
]
export function localizeU1AIAction (summary: string, translate: (source: unknown) => string): string {
  const requirement = actionRequirements.find(text => summary.endsWith(' — ' + text))
  const body = requirement ? summary.slice(0, -requirement.length - 3) : summary
  const separator = body.indexOf(' · ')
  const label = separator < 0 ? body : body.slice(0, separator)
  return translate(actionLabels[label] || label) + (separator < 0 ? '' : body.slice(separator)) +
    (requirement ? ' — ' + translate(requirement) : '')
}

// Provider prose and filenames stay untouched. Localize the application's own
// paragraphs, including old stored chats, and action descriptions separately.
export function localizeU1AIMessage (content: string, translate: (source: unknown) => string): string {
  const prefixes = ['Действие не подготовлено:',
    'Приложение подтвердило выполнение команды без отдельного подтверждения:',
    'Не удалось подтвердить выполнение команды. Повтор автоматически не отправляется:']
  const notices = ['Ответ ограничен размером. Уточните вопрос или увеличьте лимит ответа.',
    'Достигнут лимит шагов помощника. Неподтверждённые действия не выполнялись.',
    'Ответ не содержит текста. Предложения действий показаны отдельно.', 'Запрос отклонён моделью.']
  return content.split('\n\n').map(part => {
    const prefix = prefixes.find(text => part.startsWith(text + ' '))
    if (prefix) {
      const detail = part.slice(prefix.length + 1)
      return translate(prefix) + ' ' + (prefix === prefixes[1] ? localizeU1AIAction(detail, translate) : translate(detail))
    }
    if (part === 'Принтер ещё не получил команду. Проверьте файл и подтвердите действие кнопкой ниже.') return translate('Это предложение. Принтер ещё не получил команду.')
    return notices.includes(part) ? translate(part) : part
  }).join('\n\n')
}

// Translate status/error text only. Inventory names, notes, codes and addresses stay intact.
export function localizeU1Result<T> (value: T, translate: (source: unknown) => string): T {
  function walk (item: unknown, field = ''): unknown {
    if (/^(data|config|payload|inventory|records|library|exported|spools|colors|entries|notes|texts|templates)$/.test(field)) return item
    if (typeof item === 'string') return /^(message|error|reason|notice|warnings)$/.test(field) ? translate(item) : item
    if (Array.isArray(item)) return item.map(v => walk(v, field))
    if (item && typeof item === 'object') return Object.fromEntries(Object.entries(item).map(([k, v]) => [k, walk(v, k)]))
    return item
  }
  return walk(value) as T
}
