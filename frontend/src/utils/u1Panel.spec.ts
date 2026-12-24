import { afterEach, expect, it, vi } from 'vitest'
import { readU1Item, u1DataRequest } from './u1DataClient'
import { project, type Plan } from './calibrationModel'
import { adjustHeat, adjustSpeed, stockControls, type SplitSpeed } from './u1PrintControls'

const mocks = vi.hoisted(() => ({post: vi.fn(), get: vi.fn(), item: vi.fn(), script: vi.fn()}))
vi.mock('@/api/httpClientActions', () => ({
  httpClientActions: { post: mocks.post, get: mocks.get, serverDatabaseItemGet: mocks.item }
}))
vi.mock('@/plugins/i18n', () => ({u1t:(text:string) => text}))
vi.mock('@/utils/u1LocaleMessages', () => ({localizeU1Result: (value:unknown) => value}))
vi.mock('@/api/socketActions', () => ({SocketActions:{printerGcodeScript:mocks.script}}))
vi.mock('@/globals', () => ({Waits:{onSetSpeed:'speed'}}))

function rpc () {
  const calls: unknown[] = []
  vi.stubGlobal('fetch', async (_:string, options:{body:string}) => {
    const body = JSON.parse(options.body) as {operation?:string}
    if (body.operation) calls.push(body)
    return {ok:true, status:200, json:async () => ({
      challenge:'a'.repeat(64), token:'b'.repeat(64), ok:true, value:{}
    })}
  })
  return calls
}
const job = 'a'.repeat(24)
it('exports 3MF for flow independently and for a tower with on-demand geometry', async () => {
  const plan:Plan = {kind:'flow', tools:[0], material:'PLA', start:5, end:20, step:1}
  expect(project(plan).size).toBeGreaterThan(1000)
  const tower:Plan = {...plan, kind:'temp', start:220, end:200, step:5}
  expect(() => project(tower)).toThrow('Missing tower geometry')
  const data = (await import('./temperatureTower.json')).default
  expect(project(tower,data).size).toBeGreaterThan(1000)
})

const profile:SplitSpeed = {
  job, directControls:true, printAvailable:true, travelAvailable:true, print:100, travel:100,
  heat:{job, nozzle:{target:215, min:180, max:250, head:0, locked:false}}
}
afterEach(() => {
  vi.unstubAllGlobals()
  vi.resetAllMocks()
  delete document.documentElement.dataset.companion
})

it('shares identical panel snapshots but never shares actions or the basic status', async () => {
  const calls = rpc()
  const panel = () => u1DataRequest('print_player_state', {panel:true}, 12000)
  const action = () => u1DataRequest('print_player_action', {action:'pause'})
  await Promise.all([panel(), panel(), u1DataRequest('print_player_state'), action(), action(), panel()])
  expect(calls).toHaveLength(5)
})

it('does not reuse outstanding inventory reads across a write', async () => {
  rpc()
  let reads = 0
  let release = () => {}
  const hold = new Promise<void>(resolve => { release = resolve })
  mocks.item.mockImplementation(async (_: string, key: string) => {
    if (key === 'inventory') {
      const current = ++reads
      if (current === 1) await hold
      return {data:{result:{value:current}}}
    }
    return {data:{result:{value:{state:'ready', revision:'a'}}}}
  })
  const before = readU1Item<number>('inventory')
  expect(readU1Item('inventory')).toBe(before)
  await vi.waitFor(() => expect(reads).toBe(1))
  await u1DataRequest('inventory', {value:{}})
  const after = readU1Item<number>('inventory')
  expect((await after).data.result.value).toBe(2)
  release()
  await before
})

it('does not repeat an ambiguous heat or speed adjustment on the fallback socket', async () => {
  mocks.post.mockRejectedValue(new Error('timeout'))
  await expect(adjustHeat(profile, 'nozzle', 'up')).rejects.toThrow('timeout')
  await expect(adjustSpeed(profile, false, job, 'print', 100, 1)).rejects.toThrow('timeout')
  expect(mocks.post).toHaveBeenCalledTimes(2)
  expect(mocks.script).not.toHaveBeenCalled()
})

it('checks the job and actual heat target after a change', async () => {
  mocks.post.mockResolvedValue({data:{result:{state:'success', speed:profile}}})
  await expect(adjustHeat(profile, 'nozzle', 'up')).rejects.toThrow('Unconfirmed')
  await expect(adjustHeat({...profile,heat:{...profile.heat,job:'bad'}}, 'nozzle', 'down')).rejects.toThrow('Invalid job')
  expect(mocks.post).toHaveBeenCalledTimes(1)
})

it('uses the stock speed and flow path only when the managed adapter advertises it', async () => {
  const calls = rpc()
  document.documentElement.dataset.companion='standalone'
  expect(stockControls({state:'unsupported'})).toBe(false)
  document.documentElement.dataset.companion='bespok3d'
  expect(stockControls({state:'unsupported'})).toBe(true)
  expect(stockControls({state:'unsupported', split_speed:profile})).toBe(false)
  expect(stockControls({state:'prepared', split_speed:{...profile, motionAvailable:false}})).toBe(true)
  expect(stockControls({state:'prepared', split_speed:{...profile, motionAvailable:true}})).toBe(false)
  await adjustSpeed(null,true,job,'travel',100,-1)
  expect(calls).toEqual([expect.objectContaining({operation:'print_player_action', payload:{
    action:'stock_flow', currentJob:job, previous:100, delta:-10
  }})])
  expect(mocks.script).not.toHaveBeenCalled()
})
