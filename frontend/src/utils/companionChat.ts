export function chatLabels (locale:string) {
  const language = locale.toLowerCase().split('-')[0]
  if (language === 'ru') return {
    newChat:'Новый диалог', remove:'Удалить', history:'История диалогов',
    scope:'Во вкладке остаются до 8 диалогов по 20 ответов. GPT получает три последние пары сообщений. В режиме управления история не передаётся.',
    remember:'Оставить ключ до закрытия окна GPT',
    botHelp:'Только для привязанного личного чата с управлением. Ключ хранится в памяти U1 один час. /gpt вопрос отправляет запрос в OpenAI с выбранными данными и тремя последними парами сообщений. Только ответы. /gpt reset очищает историю, /gpt off отключает доступ.',
    botError:'Проверьте привязку личного чата и включите управление через Telegram.',
    start:'Разрешить на час', stop:'Отключить'
  }
  if (language === 'de') return {
    newChat:'Neuer Chat', remove:'Löschen', history:'Chatverlauf',
    scope:'Dieser Tab behält 8 Chats mit je 20 Antworten. Nur die letzten 3 Fragen und Antworten gehen an GPT. Im Steuerungsmodus wird kein Verlauf gesendet.',
    remember:'Schlüssel bis zum Schließen des GPT-Fensters behalten',
    botHelp:'Nur im verknüpften Privatchat mit aktivierter Steuerung. Der U1 hält den Schlüssel eine Stunde im RAM. /gpt Frage sendet die gewählten Daten und die letzten drei Fragen und Antworten an OpenAI. Nur Antworten. /gpt reset löscht den Verlauf, /gpt off beendet den Zugriff.',
    botError:'Privatchat verknüpfen und Telegram-Steuerung einschalten.',
    start:'Eine Stunde erlauben', stop:'Ausschalten'
  }
  return {
    newChat:'New chat', remove:'Delete', history:'Chat history',
    scope:'This tab keeps 8 chats with 20 replies each. Only the last 3 questions and answers go to GPT. Control mode sends no history.',
    remember:'Keep the key until the GPT window closes',
    botHelp:'Only for the linked private chat with Telegram control enabled. U1 holds the key in memory for one hour. /gpt question sends the selected data and the last three questions and answers to OpenAI. Read only. Use /gpt reset to clear history or /gpt off to revoke access.',
    botError:'Check the private chat link and enable Telegram control.',
    start:'Allow for one hour', stop:'Disable'
  }
}
