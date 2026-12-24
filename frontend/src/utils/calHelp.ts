import messages from './calHelp.json'

export function helpCopy (locale: string) {
  return messages[locale as keyof typeof messages] || messages[locale.split('-')[0] as keyof typeof messages] || messages.en
}
