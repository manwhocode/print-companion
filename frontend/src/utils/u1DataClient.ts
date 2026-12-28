import { printerStream } from './u1Live'
import { localizeU1Result } from '@/utils/u1LocaleMessages'
import { u1t } from '@/plugins/i18n'
import { invalidateItemReads } from './u1ItemReads'
export { readU1Item } from './u1ItemReads'
import { v4 as uuid } from 'uuid'
import { httpClientActions as http } from '@/api/httpClientActions'

interface Result<T> { ok: boolean; value?: T; error?: string }

// Same-origin RPC. The only database write in this transport is a one-use
// authorization proof. No command, payload or bearer token is stored there.
const endpoint = '/print-companion/api/'
let grant: Promise<string> | undefined
let validUntil = 0

type Reply<T> = Partial<Result<T>> & {challenge?:string;token?:string;renew?:boolean}
async function exchange<T> (action: 'challenge'|'open'|'call'|'modules'|'integration', data: unknown, timeout: number, token = ''):Promise<Reply<T>> {
  const guard = new AbortController()
  const timer = setTimeout(() => guard.abort(),timeout)
  try {
    const response = await fetch(endpoint, {
      method:'POST', credentials:'same-origin', cache:'no-store', redirect:'error', signal:guard.signal,
      headers:{'Content-Type':'application/json','X-Companion-Action':action,'X-Companion-Session':token},
      body:JSON.stringify(data)
    })
    const body:unknown = await response.json()
    if (!body || typeof body !== 'object' || Array.isArray(body)) throw new Error('Invalid RPC reply')
    const reply = body as Reply<T>
    if (response.status===401 && (action==='call' || action==='integration' || action==='modules') && reply.renew===true) return {renew:true}
    if (!response.ok || reply.renew || (action==='call' && typeof reply.ok!=='boolean')) throw new Error('RPC '+response.status)
    return reply
  } finally { clearTimeout(timer) }
}

async function authorize () {
  const initial = printerStream.session
  const {challenge} = await exchange('challenge',{},5000)
  if (typeof challenge!=='string' || !/^[0-9a-f]{64}$/.test(challenge)) throw new Error('Invalid challenge')
  if (initial !== printerStream.session) throw new Error('Printer connection changed')
  await http.post('/server/database/item',{namespace:'b3_pc_grants',key:challenge,value:1},{timeout:6000})
  if (initial !== printerStream.session) throw new Error('Printer connection changed')
  const {token} = await exchange('open',{challenge},6000)
  if (typeof token!=='string' || !/^[0-9a-f]{64}$/.test(token)) throw new Error('Invalid session')
  return token as string
}

function session () {
  if (!grant || Date.now() >= validUntil) {
    validUntil = Date.now()+540000
    const pending = authorize().catch(error => { if (grant === pending) grant=undefined; throw error })
    grant = pending
  }
  return grant
}

async function request<T> (operation: string, payload: unknown, timeoutMs: number, expiresAt?: number): Promise<T> {
  const id = uuid()
  const initial = printerStream.session
  const deadline = Math.min(Date.now()+timeoutMs, expiresAt===undefined ? Infinity : expiresAt*1000)
  const unavailable = () => new Error(u1t("Сервис пока не ответил. Обновите данные перед повторной записью. Запрос ") + id)
  for (let attempt=0;attempt<2;attempt++) {
    const auth = session()
    let result: Reply<T>
    try {
      const token = await auth
      const remaining = Math.min(operation==='recovery_resume' ? 1800000 : 300000, Math.floor(deadline-Date.now()))
      if (remaining<=0 || initial !== printerStream.session) throw unavailable()
      result = await exchange<T>('call',{id,operation,payload,timeoutMs:remaining},remaining,token)
    } catch { throw unavailable() }
    if (initial !== printerStream.session) throw unavailable()
    // A verified, pre-dispatch 401 is the only replay-safe response.
    if (result.renew===true) {
      if (grant===auth) grant=undefined
      continue
    }
    if (!result.ok) throw new Error(u1t(result.error) || u1t("Операция с данными не выполнена."))
    return localizeU1Result(result.value as T, u1t)
  }
  throw unavailable()
}

// Share display reads only while they are pending, never across writes.
const reads = new Map<string,Promise<unknown>>()
const shared = new Set(['print_player_state','flow_state','night_state','calibration_run_state',
  'filament_unload_state','schedule_state','dryer_state','maintenance_state','companion_info',
  'timed_pause_state','magnet_state','recovery_state'])
export function invalidateReads () {
  reads.clear()
  invalidateItemReads()
}
printerStream.subscribe(changes => {
  if (changes.has('reset')) {
    grant = undefined
    invalidateReads()
  } else if (changes.has('job') || changes.has('connected')) {
    reads.clear()
  }
})
export function u1DataRequest<T> (operation:string, payload:unknown={}, timeoutMs=90000, expiresAt?:number):Promise<T> {
  const shape = shared.has(operation) ? JSON.stringify(payload) : null
  const panel = operation === 'print_player_state' && shape === '{"panel":true}'
  if (shape !== '{}' && !panel) {
    invalidateReads()
    return request<T>(operation,payload,timeoutMs,expiresAt).finally(invalidateReads)
  }
  if (expiresAt !== undefined) return request<T>(operation,payload,timeoutMs,expiresAt)
  const key = operation+':'+timeoutMs+':'+shape
  const existing = reads.get(key)
  if (existing) return existing as Promise<T>
  const next = request<T>(operation,payload,timeoutMs).finally(() => {
    if (reads.get(key)===next) reads.delete(key)
  })
  reads.set(key,next)
  return next
}

// Integration credentials only travel over an authenticated HTTPS request.
// Do not cache values or replay writes on a timeout or transport failure.
export async function serviceRequest<T> (mode: 'modules'|'integration', data: object, timeout = 90000, connected = () => true): Promise<T> {
  if ((mode === 'integration' || Object.keys(data).length) &&
      (location.protocol !== 'https:' || !window.isSecureContext)) throw new Error('HTTPS required')
  const initial = printerStream.session
  for (let attempt = 0; attempt < 2; attempt++) {
    const auth = session()
    const token = await auth
    if (initial !== printerStream.session || !connected()) throw new Error('Connection changed')
    const result = await exchange<T>(mode, data, timeout, token)
    if (initial !== printerStream.session) throw new Error('Printer changed')
    if (result.renew) {
      if (grant === auth) grant = undefined
      continue
    }
    if (mode === 'modules' && !result.ok && result.error === 'module_busy') throw new Error('module_busy')
    if (!result.ok) throw new Error('Service unavailable')
    return result.value as T
  }
  throw new Error('Session expired')
}

export function integrationRequest<T> (action: string, payload: unknown, connected?: () => boolean) {
  return serviceRequest<T>('integration', { action, payload }, 90000, connected)
}
