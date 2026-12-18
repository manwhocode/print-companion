import { afterEach, expect, it, vi } from 'vitest'
import { printerStream } from './u1Live'
import { equipment, modules } from './u1Modules'
import { integrationRequest } from './u1DataClient'
import { voiceRequest } from './voiceRequest'
import U1Modules from '@/components/U1Modules.vue'

vi.mock('@/api/httpClientActions', () => ({httpClientActions:{post:vi.fn()}}))
vi.mock('@/plugins/i18n', () => ({u1t:(s:string) => s}))
vi.mock('@/utils/u1LocaleMessages', () => ({localizeU1Result:(r:unknown) => r}))

const snapshot = {...Object.fromEntries(equipment.map(key=>[key,'on'])),camera:'on', telegram:'on', assistant:'missing', voice:'off', notifications:'on'}
function server (secure = true, busy = false) {
  vi.stubGlobal('isSecureContext', secure)
  vi.stubGlobal('location', {protocol:secure?'https:':'http:'})
  const calls: {mode:string; body:Record<string,unknown>}[] = []
  vi.stubGlobal('fetch', async (url:string, init:{headers:Record<string,string>; body:string}) => {
    expect(url).toBe('/print-companion/api/')
    const body = JSON.parse(init.body) as Record<string,unknown> & {changes?:Record<string,boolean>}
    const mode = init.headers['X-Companion-Action']
    calls.push({mode, body})
    if (busy && body.changes) return {ok:true,status:200,json:async()=>({ok:false,error:'module_busy'})}
    const value = body.changes ? {...snapshot, ...Object.fromEntries(
      Object.entries(body.changes).map(([k,v]) => [k,v?'on':'off'])
    )} : snapshot
    return {ok:true,status:200,json:async()=>({ok:true,challenge:'a'.repeat(64),token:'b'.repeat(64),value})}
  })
  return calls
}
afterEach(() => {
  printerStream.reset()
  vi.resetAllMocks()
  vi.unstubAllGlobals()
})

it('stages the preset, skips unavailable packages and only submits changed switches on save', async () => {
  const calls = server()
  const vm = new U1Modules({render:h=>h('div')})
  vm.$mount()
  try {
    await vi.waitFor(() => expect(vm.before).toEqual(snapshot))
    expect(vm.selected).toBe('Standard')
    vm.choose('Full')
    expect(vm.changes).toEqual({voice:true})
    expect(vm.draft.schedule).toBe(true)
    expect(modules.on('voice')).toBe(false)
    expect(calls.filter(c=>c.mode==='modules')).toHaveLength(1)
    await vm.save()
    expect(modules.on('voice')).toBe(true)
    expect(modules.on('assistant')).toBe(false)
    expect(calls[calls.length-1].body).toEqual({before:snapshot,changes:{voice:true}})
    expect(vm.changed).toBe(false)
  } finally { vm.$destroy() }
})

it('uses the same session for voice, Telegram and GPT without opening camera', async () => {
  const calls = server()
  await voiceRequest('voice_public_state', {})
  await integrationRequest('telegram_state', {})
  await integrationRequest('advisor_ask', {question:'demo'})
  expect(calls.map(c=>c.mode)).toEqual(['challenge','open','integration','integration','integration'])
  expect(calls.slice(2).map(c=>c.body.action)).toEqual(['voice_public_state','telegram_state','advisor_ask'])
})

it('allows viewing switches on HTTP but blocks edits and provider data before sending', async () => {
  const calls = server(false)
  expect(await modules.refresh()).toBe(true)
  expect(await modules.save(modules.state.current!, {voice:true})).toBe(false)
  await expect(integrationRequest('telegram_settings',{botToken:'dummy'})).rejects.toThrow('HTTPS')
  expect(calls.map(c=>c.mode)).toEqual(['challenge','open','modules'])
  expect(modules.on('voice')).toBe(false)
})

it('keeps the previous switches and allows a retry when a machine task is running', async () => {
  server(true,true)
  expect(await modules.refresh()).toBe(true)
  expect(await modules.save(modules.state.current!, {schedule:false, notifications:false})).toBe(false)
  expect(modules.state.blocked).toBe(true)
  expect(modules.state.failed).toBe(false)
  expect(modules.on('schedule')).toBe(true)
  expect(modules.on('notifications')).toBe(true)
  server()
  expect(await modules.save(modules.state.current!, {schedule:false})).toBe(true)
  expect(modules.state.blocked).toBe(false)
  expect(modules.on('schedule')).toBe(false)
})

it('explains unavailable packages and skips them when selecting all integrations', () => {
  const vm = new U1Modules({render:h=>h('div')})
  vm.before = {...snapshot, camera:'incompatible', voice:'dependency', telegram:'restart'} as typeof vm.before
  vm.choose('Full')
  expect(vm.draft.camera).toBeUndefined()
  expect(vm.draft.voice).toBeUndefined()
  expect(vm.draft.telegram).toBeUndefined()
  vm.$destroy()
})
