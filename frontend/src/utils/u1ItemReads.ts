import { printerStream } from './u1Live'
import axios from 'axios'
import { httpClientActions as http } from '@/api/httpClientActions'
import { u1t } from '@/plugins/i18n'

interface Control { version: number; state: string; revision: string }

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
  if (!controlPending) {
    const next = fetchControl().finally(() => { if (controlPending === next) controlPending = null })
    controlPending = next
  }
  return controlPending
}
const itemReads = new Map<string, Promise<unknown>>()
export function readU1Item<T> (key: string): Promise<Awaited<ReturnType<typeof fetchU1Item<T>>>> {
  const pending = itemReads.get(key)
  if (pending) return pending as Promise<Awaited<ReturnType<typeof fetchU1Item<T>>>>
  const request = fetchU1Item<T>(key).finally(() => { if (itemReads.get(key) === request) itemReads.delete(key) })
  itemReads.set(key, request)
  return request
}
async function fetchU1Item<T> (key: string) {
  const initial = printerStream.session
  const before = await control()
  if (before && before.state !== 'ready') throw new Error(u1t("Восстановление данных ещё выполняется. Повторите чтение позже."))
  const result = await http.serverDatabaseItemGet<T>('b3_print_companion', key)
  const after = await control()
  if (initial !== printerStream.session || before?.revision !== after?.revision || (after && after.state !== 'ready')) throw new Error(u1t("Данные обновились во время чтения. Обновите список."))
  return result
}

export function invalidateItemReads () {
  itemReads.clear()
  controlPending = null
}
