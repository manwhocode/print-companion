import { ensureRemoteSession } from '@/utils/u1RemoteSession'
import { u1t } from '@/plugins/i18n'
import axios from 'axios'
import { u1DataRequest } from '@/utils/u1DataClient'

let session = ''
let expires = 0
let acquiring: Promise<void> | null = null
async function authorize () {
  if (session && Date.now() / 1000 < expires - 30) return
  if (!acquiring) acquiring = (async () => {
    if (location.protocol !== 'https:' || !window.isSecureContext) throw new Error('HTTPS')
    const grant = await u1DataRequest<{ticket:string;proof:string}>('camera_session',{},12000)
    const result = await fetch('/u1-ai/api/session', {method:'POST', cache:'no-store', redirect:'error',
      headers:{'Content-Type':'application/json','X-Companion-Ticket':grant.ticket},body:'{}'})
    if (!result.ok) throw new Error(u1t('Откройте AI Assistant через Print Companion.'))
    const value = await result.json() as {session:string;proof:string;expires:number}
    if (!grant.proof || grant.proof !== value.proof || !value.session) throw new Error('Invalid printer session')
    session = value.session; expires = value.expires
  })().finally(() => { acquiring = null })
  await acquiring
}

export async function aiRequest<T> (path: string, payload?: unknown): Promise<T> {
  if (!/^[a-z/-]+(?:[0-9a-f-]{36})?$/.test(path)) throw new Error(u1t("Неизвестный маршрут AI."))
  await ensureRemoteSession()
  await authorize()
  try {
    const result = await axios.request<{ok: boolean; value: T; error?: string}>({
      url: '/u1-ai/api/' + path, baseURL: window.location.origin,
      method: payload === undefined ? 'GET' : 'POST', data: payload, timeout: 30000,
      headers: { 'Content-Type': 'application/json', 'X-U1-AI-Session': session }
    })
    if (!result.data.ok) throw new Error(u1t(result.data.error || "Запрос AI не выполнен."))
    return result.data.value
  } catch (error) {
    if (axios.isAxiosError(error)) {
      if (error.response?.status === 403) { session = ''; expires = 0 }
      const message = error.response?.data?.error
      throw new Error(u1t(typeof message === 'string' ? message : "Нет подтверждённого ответа AI. Команда автоматически не повторяется."))
    }
    throw error
  }
}
