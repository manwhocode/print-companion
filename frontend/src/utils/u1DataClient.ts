import { localizeU1Result } from '@/utils/u1LocaleMessages'
import { u1t } from '@/plugins/i18n'
import axios from 'axios'
import { v4 as uuid } from 'uuid'
import { httpClientActions as http } from '@/api/httpClientActions'

interface Control { version: number; state: string; revision: string }
interface Result<T> { ok: boolean; value?: T; error?: string }

let controlPending: Promise<Control | null> | null = null
async function fetchControl () {
  try {
    return (await http.serverDatabaseItemGet<Control>('b3_print_companion', 'u1_data_storage_v1')).data.result.value
  } catch (error) {
    if (axios.isAxiosError(error) && error.response?.status === 404) return null
    throw error
  }
}

// Share only in-flight reads. Revision checks must still fetch fresh control
// after the item completes, so restores/imports cannot return mixed versions.
async function control () {
  if (!controlPending) controlPending = fetchControl().finally(() => { controlPending = null })
  return controlPending
}
const itemReads = new Map<string, Promise<unknown>>()
export function readU1Item<T> (key: string): Promise<Awaited<ReturnType<typeof fetchU1Item<T>>>> {
  const pending = itemReads.get(key)
  if (pending) return pending as Promise<Awaited<ReturnType<typeof fetchU1Item<T>>>>
  const request = fetchU1Item<T>(key).finally(() => { itemReads.delete(key) })
  itemReads.set(key, request)
  return request
}
async function fetchU1Item<T> (key: string) {
  const before = await control()
  if (before && before.state !== 'ready') throw new Error(u1t("Восстановление данных ещё выполняется. Повторите чтение позже."))
  const result = await http.serverDatabaseItemGet<T>('b3_print_companion', key)
  const after = await control()
  if (before?.revision !== after?.revision) throw new Error(u1t("Данные обновились во время чтения. Обновите список."))
  return result
}

// Same-origin RPC. The only database write in this transport is a one-use
// authorization proof. No command, payload or bearer token is stored there.
const endpoint = '/print-companion/api/'
let grant: Promise<string> | undefined
let validUntil = 0

type Reply<T> = Partial<Result<T>> & {challenge?:string;token?:string;renew?:boolean}
async function exchange<T> (action: 'challenge'|'open'|'call', data: unknown, timeout: number, token = ''):Promise<Reply<T>> {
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
    if (response.status===401 && action==='call' && reply.renew===true) return {renew:true}
    if (!response.ok || reply.renew || (action==='call' && typeof reply.ok!=='boolean')) throw new Error('RPC '+response.status)
    return reply
  } finally { clearTimeout(timer) }
}

async function authorize () {
  const {challenge} = await exchange('challenge',{},5000)
  if (typeof challenge!=='string' || !/^[0-9a-f]{64}$/.test(challenge)) throw new Error('Invalid challenge')
  await http.post('/server/database/item',{namespace:'b3_pc_grants',key:challenge,value:1},{timeout:6000})
  const {token} = await exchange('open',{challenge},6000)
  if (typeof token!=='string' || !/^[0-9a-f]{64}$/.test(token)) throw new Error('Invalid session')
  return token as string
}

function session () {
  if (!grant || Date.now() >= validUntil) {
    validUntil = Date.now()+540000
    grant = authorize().catch(error => { grant=undefined; throw error })
  }
  return grant
}

async function request<T> (operation: string, payload: unknown, timeoutMs: number, expiresAt?: number): Promise<T> {
  const id = uuid()
  const deadline = Math.min(Date.now()+timeoutMs, expiresAt===undefined ? Infinity : expiresAt*1000)
  const unavailable = () => new Error(u1t("Сервис пока не ответил. Обновите данные перед повторной записью. Запрос ") + id)
  for (let attempt=0;attempt<2;attempt++) {
    const auth = session()
    let result: Reply<T>
    try {
      const token = await auth
      const remaining = Math.min(operation==='recovery_resume' ? 1800000 : 300000, Math.floor(deadline-Date.now()))
      if (remaining<=0) throw unavailable()
      result = await exchange<T>('call',{id,operation,payload,timeoutMs:remaining},remaining,token)
    } catch { throw unavailable() }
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

// Only coalesce identical empty read requests in the current write epoch.
const reads = new Map<string,Promise<unknown>>()
const shared = new Set(['print_player_state','flow_state','night_state','calibration_run_state',
  'filament_unload_state','schedule_state','dryer_state','maintenance_state','companion_info'])
export function u1DataRequest<T> (operation:string, payload:unknown={}, timeoutMs=90000, expiresAt?:number):Promise<T> {
  if (!shared.has(operation) || expiresAt!==undefined || JSON.stringify(payload)!=='{}') {
    reads.clear()
    return request<T>(operation,payload,timeoutMs,expiresAt)
  }
  const key = operation+':'+timeoutMs
  const existing = reads.get(key)
  if (existing) return existing as Promise<T>
  const next = request<T>(operation,payload,timeoutMs).finally(() => {
    if (reads.get(key)===next) reads.delete(key)
  })
  reads.set(key,next)
  return next
}
