import { afterEach, expect, it, vi } from 'vitest'
import { displayProgress, PrinterStream, printerStream } from './u1Live'
import { printerApi, u1DataRequest } from './u1PrinterApi'
import { coverPower, coverStatus, setCoverFan, watchCoverPower } from './u1CoverFans'
import U1PrintPlayer from '@/components/U1PrintPlayer.vue'

const mocks = vi.hoisted(() => ({get:vi.fn(), post:vi.fn()}))
vi.mock('@/api/httpClientActions', () => ({httpClientActions:mocks}))
vi.mock('@/api/socketActions', () => ({SocketActions:{}}))
vi.mock('@/globals', () => ({Waits:{}}))
vi.mock('@/plugins/i18n', () => ({u1t:(s:string) => s}))
vi.mock('@/utils/u1LocaleMessages', () => ({localizeU1Result:(r:unknown) => r}))
vi.mock('@/mixins/files', async () => ({default:(await import('vue')).default}))
vi.mock('@/components/FlowRace.vue', () => ({default:{}}))
vi.mock('@/components/BoostPanel.vue', () => ({default:{}}))
vi.mock('@/components/U1MagnetPause.vue', () => ({default:{}}))
vi.mock('@/components/U1CoverFans.vue', () => ({default:{}}))

const job = {state:'printing',filename:'a.gcode',duration:5,progress:0.1}
const frame = {
  print_stats:{filename:job.filename,state:job.state,print_duration:5},
  virtual_sdcard:{progress:0.1},
  purifier:{power_detected:true,mode:0,inner_fan:{speed:0.3},exhaust_fan:{speed:0.85}},
  webhooks:{state:'ready'}, exception_manager:{exceptions:[]},
  print_task_config:{filament_type:['PLA','PLA','PLA','ASA'],filament_exist:[true,true,true,true]}
}

afterEach(() => {
  printerStream.reset()
  vi.resetAllMocks()
  vi.unstubAllGlobals()
  vi.useRealTimers()
})

it('tracks optional cover power across unplug, replug and reconnect', () => {
  printerStream.start(frame)
  const stop = watchCoverPower()
  try {
    expect(coverPower.connected).toBe(true)
    printerStream.update({purifier:{power_detected:false}})
    expect(coverPower.connected).toBe(false)
    printerStream.update({purifier:{power_detected:true}})
    expect(coverPower.connected).toBe(true)
    printerStream.reset()
    expect(coverPower.connected).toBe(false)
  } finally { stop() }
})

it('merges partial frames, preserves stable fields and emits one change set per frame', () => {
  const stream=new PrinterStream()
  const changed=vi.fn()
  const stop=stream.subscribe(changed)
  stream.update(frame)
  expect(changed).not.toHaveBeenCalled()
  stream.start(frame)
  stream.update({print_stats:{print_duration:6},virtual_sdcard:{progress:0.25},
    purifier:{exhaust_fan:{speed:0}}, print_task_config:{filament_type:['PETG','PLA','PLA','ASA']}})
  expect(changed).toHaveBeenCalledTimes(2)
  expect(changed).toHaveBeenLastCalledWith(new Set(['progress','fans','heads']))
  expect(displayProgress(job,stream.status)).toEqual({duration:6,progress:0.25})
  expect(stream.status.purifier?.inner_fan.speed).toBe(0.3)
  expect(stream.status.purifier?.exhaust_fan.speed).toBe(0)
  expect(stream.status.print_task_config?.filament_exist[0]).toBe(true)
  expect(stream.status.print_task_config?.filament_type[0]).toBe('PETG')
  stop()
  stream.update({print_stats:{print_duration:7}})
  expect(changed).toHaveBeenCalledTimes(2)
})

it('invalidates old jobs even when the same filename is reused', () => {
  const stream=new PrinterStream()
  stream.start(frame)
  const changed=vi.fn()
  stream.subscribe(changed)
  stream.update({print_stats:{print_duration:0}})
  expect(changed).toHaveBeenLastCalledWith(new Set(['job','progress','newJob','restart']))
  expect(stream.status.virtual_sdcard).toBeUndefined()
  stream.update({print_stats:{filename:'b.gcode'}})
  expect(displayProgress(job,stream.status)).toBeNull()
  expect(stream.status.virtual_sdcard).toBeUndefined()
  stream.update({print_stats:{state:'paused'}})
  expect(changed).toHaveBeenLastCalledWith(new Set(['job','progress']))
})

it('expires silent telemetry and accepts no patches across a disconnect', () => {
  vi.useFakeTimers()
  const stream=new PrinterStream()
  stream.start(frame)
  vi.advanceTimersByTime(8001)
  expect(stream.fresh).toBe(false)
  expect(stream.status).toEqual({})
  stream.reset()
  stream.update({virtual_sdcard:{progress:0.75}})
  stream.start({print_stats:{state:'standby'}})
  expect(stream.status.purifier).toBeUndefined()
  expect(stream.status.virtual_sdcard).toBeUndefined()
})

it('keeps progress and fan events off the command channel', () => {
  printerStream.start(frame)
  for (let i=1;i<=240;i++) printerStream.update({
    print_stats:{print_duration:5+i/4},virtual_sdcard:{progress:i/250},
    purifier:{exhaust_fan:{speed:0.4}}
  })
  expect(displayProgress(job,printerStream.status)).toEqual({duration:65,progress:0.96})
  expect(mocks.get).not.toHaveBeenCalled()
  expect(mocks.post).not.toHaveBeenCalled()
})

it('coalesces G-code lists, preserves filters and encodes metadata paths', async () => {
  mocks.get.mockResolvedValue({data:{result:[{path:'a.GCODE'},{path:'b.gco'},{path:'c.txt'}]}})
  const lists=await Promise.all([printerApi.files(),printerApi.files(true)])
  expect(lists).toEqual([['a.GCODE'],['a.GCODE','b.gco']])
  expect(mocks.get).toHaveBeenCalledTimes(1)
  await printerApi.files()
  expect(mocks.get).toHaveBeenCalledTimes(2)
  await printerApi.metadata('A/1 + #?.gcode')
  expect(mocks.get.mock.calls[2][0]).toBe('/server/files/metadata?filename=A%2F1%20%2B%20%23%3F.gcode')
})

it('never uses live fan data to authorize a write', async () => {
  printerStream.start(frame)
  mocks.get.mockResolvedValue({data:{result:{status:{...frame,exception_manager:{exceptions:['fault']}}}}})
  await expect(setCoverFan(await coverStatus(),'exhaust',0)).rejects.toThrow()
  expect(mocks.post).not.toHaveBeenCalled()
  mocks.get.mockResolvedValue({data:{result:{status:frame}}})
  mocks.post.mockResolvedValue({data:{result:{state:'success'}}})
  await setCoverFan(await coverStatus(),'exhaust',0)
  expect(mocks.get).toHaveBeenCalledTimes(2)
  expect(mocks.post).toHaveBeenCalledExactlyOnceWith('/printer/control/purifier',{fan:'exhaust',speed:0},{timeout:4500})
})

it('rejects late replies from the previous printer session', async () => {
  printerStream.start(frame)
  mocks.get.mockResolvedValue({data:{result:{status:frame}}})
  const pending=printerApi.heads()
  printerStream.reset()
  await expect(pending).rejects.toThrow('Printer connection changed')
})

it('never dispatches a queued RPC after a disconnect during authorization', async () => {
  const fetch=vi.fn().mockResolvedValue({ok:true,status:200,json:async()=>({challenge:'a'.repeat(64)})})
  vi.stubGlobal('fetch',fetch)
  printerStream.start(frame)
  const pending=u1DataRequest('print_player_action',{action:'pause'})
  printerStream.reset()
  await expect(pending).rejects.toThrow()
  expect(fetch).toHaveBeenCalledTimes(1)
  expect(mocks.post).not.toHaveBeenCalled()
})

it('keeps the mounted player live for one minute and falls back on disconnect', async () => {
  vi.useFakeTimers()
  const profile={state:'ready',split_speed:{print:100,travel:100,job:'job1'}}
  const calls:string[]=[]
  vi.stubGlobal('fetch',async (_:string,options:{body:string}) => {
    const body=JSON.parse(options.body) as {operation?:string}
    if (body.operation) calls.push(body.operation)
    return {ok:true,status:200,json:async()=>({
      challenge:'a'.repeat(64),token:'b'.repeat(64),ok:true,
      value:{...job,ready:true,currentJob:'job1',profile}
    })}
  })
  printerStream.start({...frame,u1_filament_profiles:profile})
  const vm = new U1PrintPlayer({render:h=>h('div')})
  Object.defineProperty(vm,'$vuetify',{value:{breakpoint:{width:1200}}})
  vm.$mount()
  try {
    await vi.advanceTimersByTimeAsync(0)
    for (let i=1;i<=240;i++) {
      await vi.advanceTimersByTimeAsync(250)
      printerStream.update({print_stats:{print_duration:5+i/4},virtual_sdcard:{progress:i/250}})
    }
    expect(vm.state?.duration).toBe(65)
    expect(vm.state?.progress).toBe(0.96)
    expect(calls).toEqual(Array(7).fill('print_player_state'))
    printerStream.update({u1_filament_profiles:{split_speed:{...profile.split_speed,print:120}}})
    expect(vm.splitSpeed?.print).toBe(120)
    printerStream.reset()
    expect(vm.state).toBeNull()
    expect(vm.splitSpeed).toBeNull()
    await vi.advanceTimersByTimeAsync(100)
    expect(calls).toHaveLength(8)
    await vi.advanceTimersByTimeAsync(3500)
    expect(calls).toHaveLength(9)
  } finally { vm.$destroy() }
  await vi.advanceTimersByTimeAsync(15000)
  expect(calls).toHaveLength(9)
})

it('does not reuse an in-flight metadata request when a new print uses the same path', async () => {
  mocks.get.mockResolvedValueOnce({data:{result:{estimated_time:1800}}})
    .mockResolvedValueOnce({data:{result:{estimated_time:3600}}})
  const first = printerApi.metadata('repeat.gcode')
  const second = printerApi.metadata('repeat.gcode', { fresh: true })
  expect((await second).estimated_time).toBe(3600)
  expect((await first).estimated_time).toBe(1800)
  expect(mocks.get).toHaveBeenCalledTimes(2)
})

it('keeps ordinary metadata reads together across a separate fresh ETA read', async () => {
  let release!: () => void
  mocks.get.mockImplementationOnce(() => new Promise(resolve => {
    release = () => resolve({data:{result:{estimated_time:1800}}})
  })).mockResolvedValueOnce({data:{result:{estimated_time:3600}}})
  const first = printerApi.metadata('repeat.gcode')
  const fresh = printerApi.metadata('repeat.gcode', { fresh:true })
  expect(printerApi.metadata('repeat.gcode')).toBe(first)
  expect((await fresh).estimated_time).toBe(3600)
  expect(printerApi.metadata('repeat.gcode')).toBe(first)
  release()
  expect((await first).estimated_time).toBe(1800)
  expect(mocks.get).toHaveBeenCalledTimes(2)
})
