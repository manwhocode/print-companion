import { FlowSession } from '@/utils/temporaryFlow'
import { printerApi, printerStream } from '@/utils/u1PrinterApi'
import { afterEach, expect, it, vi } from 'vitest'
import U1PrintPlayer from '@/components/U1PrintPlayer.vue'
import U1DataBackup from '@/components/U1DataBackup.vue'
import { u1DataRequest } from '@/utils/u1DataClient'
import { snapmakerReferralUrl } from '@/utils/snapmakerReferral'
import { SocketActions } from '@/api/socketActions'
import { Waits } from '@/globals'
vi.mock('@/utils/u1DataClient', () => ({ u1DataRequest: vi.fn() }))
afterEach(() => { vi.restoreAllMocks(); vi.mocked(u1DataRequest).mockReset() })
function player () {
  const vm = new U1PrintPlayer()
  vm.$vuetify = { breakpoint: { width: 1280 } }
  return vm
}
it.each([null, 'stable'])('checks a same-file restart when job ID is %s', async currentJob => {
  const flowSession = new FlowSession()
  const vm = new U1PrintPlayer({ propsData: { flowSession } })
  vm.readPhoneEstimate = vi.fn()
  for (const duration of [900, 920, 20, 40]) {
    u1DataRequest.mockResolvedValueOnce({ state: 'printing', filename: 'same.gcode', currentJob, duration })
    await vm.load()
    if (duration === 900) flowSession.set(0, { head: 0, once: true, limit: 41 })
    expect(flowSession.rows.length).toBe(duration >= 900 || currentJob ? 1 : 0)
  }
  vm.$destroy()
})
it.each([true, false])('keeps calibration selected when favorites finish first=%s', async first => {
  const vm = player()
  vm.state = { ready: true, state: 'standby', canStart: true }
  let list, checked
  vi.spyOn(printerApi, 'files').mockReturnValueOnce(new Promise(resolve => { list = resolve }))
  const favorite = vm.chooseFavorite('favorite.gcode')
  await vm.prepare()
  expect(u1DataRequest).not.toHaveBeenCalled()
  vm.startOpen = false
  const filename = 'calibration.gcode'
  vi.mocked(u1DataRequest).mockReturnValueOnce(new Promise(resolve => { checked = resolve }))
  const review = vm.reviewCalibration({ filename, ready: { kind: 'flow', tools: [0], material: 'PLA' } })
  if (first) { list(['favorite.gcode']); await favorite }
  checked({ token: 'calibration', filename, rows: [] })
  await review
  if (!first) { list(['favorite.gcode']); await favorite }
  expect([vm.filename, vm.plan.filename, vm.confirmed]).toEqual([filename, filename, false])
  vm.confirmed = true
  vm.filename = 'different.gcode'
  await vm.start()
  expect(u1DataRequest).toHaveBeenCalledTimes(1)
  vm.$destroy()
})

const paused = () => ({ ready: true, state: 'paused', filename: 'a.gcode', progress: 0.5, duration: 100, currentJob: 'job-a', reason: '', canStart: false, canPause: false, canResume: true, canCancel: true })

it.each([[390, 0, 0, '0:00'], [1280, 0, 0, '0:00'], [1280, 1, 0.02, '3600s'],
  [1280, 2, 0.00001, '3600s'], [1280, 3, 0.05, '3000s']])('guards startup ETA at width %i, layer %i', (width, layer, progress, expected) => {
  const vm = player()
  vm.$vuetify.breakpoint.width = width
  vm.state = { ...paused(), state: 'printing', progress }
  Object.defineProperty(vm, '$typedState', { value: { printer: { printer: {} } } })
  Object.defineProperty(vm, '$typedGetters', { value: {
    'socket/getConnectionState': true, 'printer/getKlippyReady': true,
    'printer/getPrintLayer': layer, 'printer/getPrintLayers': 1473,
    'printer/getFileRelativePrintProgress': progress,
    'printer/getTimeEstimates': { eta: Date.now() + (progress < 0.01 || layer === 1 ? 843 * 3600 : 3000) * 1000, slicerLeft: 3600, actualLeft: 0 }
  } })
  Object.defineProperty(vm, '$filters', { value: { formatCounterSeconds: seconds => seconds + 's' } })
  expect(vm.remaining).toBe(expected)
  vm.$destroy()
})

it.each([['print', 1], ['travel', -1]])('adjusts only the %s factor by one step', async (mode, direction) => {
  const vm = player()
  vm.state = { ...paused(), state: 'printing' }
  vm.splitSpeed = { job: 'a'.repeat(24), printAvailable: true, travelAvailable: true, print: 110, travel: 90 }
  if (mode === 'travel') vm.toggleSpeedMode()
  vi.spyOn(vm, 'canChangeSpeed').mockReturnValue(true)
  vi.spyOn(vm, 'load').mockResolvedValue(undefined)
  const send = vi.spyOn(SocketActions, 'printerGcodeScript').mockResolvedValue('ok')

  await vm.changeSpeed(direction)

  expect(send).toHaveBeenCalledOnce()
  expect(send).toHaveBeenCalledWith(`PC_ADJUST_PRINT_SPEED MODE=${mode} DELTA=${direction * 10} JOB=${vm.splitSpeed.job}`, { wait: Waits.onSetSpeed })
  vm.$destroy()
})

it('does not send an adjustment without a valid job token', async () => {
  const vm = player()
  vm.state = { ...paused(), state: 'printing' }
  vm.splitSpeed = { job: 'wrong', printAvailable: true, travelAvailable: true, print: 100, travel: 100 }
  vi.spyOn(vm, 'canChangeSpeed').mockReturnValue(true)
  const send = vi.spyOn(SocketActions, 'printerGcodeScript').mockResolvedValue('ok')

  await vm.changeSpeed(1)

  expect(send).not.toHaveBeenCalled()
  vm.$destroy()
})

it('bed acknowledgement opens a separate manual confirmation without resuming', () => {
  const vm = player(); vm.state = { ...paused(), canResume: false, canAcknowledgeBed: true }
  vm.confirm('ack_bed')
  expect(vm.pendingAction).toBe('ack_bed'); expect(vm.pendingJob).toBe('job-a'); expect(vm.confirmOpen).toBe(true)
  expect(u1DataRequest).not.toHaveBeenCalled(); vm.$destroy()
})

it('play on a paused print opens confirmation without sending a command', () => {
  const vm = player(); vm.state = paused(); vm.play()
  expect(vm.confirmOpen).toBe(true); expect(vm.pendingAction).toBe('resume'); expect(vm.pendingJob).toBe('job-a')
  expect(u1DataRequest).not.toHaveBeenCalled(); vm.$destroy()
})
it('pause uses the captured job identity and the one-shot backend operation', async () => {
  const vm = player(); vm.state = { ...paused(), state: 'printing', canPause: true, canResume: false }
  vi.spyOn(vm, 'load').mockResolvedValue(undefined); vi.mocked(u1DataRequest).mockResolvedValue({ message: 'accepted' })
  await vm.send('pause')
  expect(u1DataRequest).toHaveBeenCalledWith('print_player_action', { action: 'pause', currentJob: 'job-a', confirmed: false })
  expect(vm.busy).toBe(false); vm.$destroy()
})
it('status refresh preserves selected file and preparation options', async () => {
  const vm = player(); vm.filename = 'next.gcode'; vm.mapping = [2, 1, 0, 3]; vm.confirmed = true
  vi.mocked(u1DataRequest).mockResolvedValue(paused()); await vm.load()
  expect(vm.filename).toBe('next.gcode'); expect(vm.mapping).toEqual([2, 1, 0, 3]); expect(vm.confirmed).toBe(true); vm.$destroy()
})
it('connection failure removes stale control availability', async () => {
  const vm = player(); vm.state = paused()
  vi.mocked(u1DataRequest).mockRejectedValue(new Error('offline')); await vm.load()
  expect(vm.state).toBe(null); expect(vm.connectionError).toBe('offline'); vm.$destroy()
})
it('changing export scope invalidates the previously prepared share file', () => {
  const vm = new U1DataBackup(); vm.exported = { format: 'full', version: 1, createdAt: '', data: {} }; vm.clearExport()
  expect(vm.exported).toBe(null); expect(vm.downloadUrl).toBe(''); vm.$destroy()
})
it('partner links preserve the product variant and other query parameters', () => {
  const url = new URL(snapmakerReferralUrl('https://eu.snapmaker.com/products/snapspeed-pla-filament?variant=46217784393867&utm_source=u1#color'))
  expect(url.hostname).toBe('snapmaker-eu.myshopify.com'); expect(url.searchParams.get('ref')).toBe('i_v')
  expect(url.searchParams.get('variant')).toBe('46217784393867'); expect(url.hash).toBe('#color')
  expect(() => snapmakerReferralUrl('https://example.com/')).toThrow()
})

it.each([390,1280])('uses a reliable estimate if layer telemetry stays at zero at width %i', width => {
  const vm=player()
  vm.$vuetify.breakpoint.width=width
  vm.state={...paused(),state:'printing',duration:1800}
  vm.phoneEstimate={key:vm.estimateKey,seconds:3600}
  Object.defineProperty(vm,'$typedState',{value:{printer:{printer:{print_stats:{print_duration:1800}}}}})
  Object.defineProperty(vm,'$typedGetters',{value:{
    'socket/getConnectionState':true,'printer/getKlippyReady':true,
    'printer/getPrintLayer':0,'printer/getPrintLayers':100,'printer/getFileRelativePrintProgress':0.5,
    'printer/getTimeEstimates':{eta:Date.now()+1800000}
  }})
  Object.defineProperty(vm,'$i18n',{value:{locale:'en'}})
  Object.defineProperty(vm,'$filters',{value:{formatCounterSeconds:s=>s+'s'}})
  expect(vm.remaining).toBe(width===390?'≈ 1800s':'1800s')
  vm.$destroy()
})

it('expires used limits on newJob even without history IDs and preserves a pre-print draft', () => {
  const flowSession = new FlowSession()
  flowSession.set(0,{head:0,limit:30})
  const vm = new U1PrintPlayer({propsData:{flowSession}})
  let change
  vi.spyOn(printerStream,'subscribe').mockImplementation(fn=>{change=fn;return ()=>{}})
  vm.startPolling=vi.fn()
  vm.reconcile=vi.fn()
  vm.$options.mounted.forEach(fn=>fn.call(vm))
  change(new Set(['job','newJob']))
  expect(flowSession.rows).toHaveLength(1)
  flowSession.observe('printing',null)
  change(new Set(['job','newJob']))
  expect(flowSession.rows).toEqual([])
  vm.$destroy()
})

it.each([
  ['a.gcode', 1800, 0.004, 0.5, '≈ 1800s'],
  ['b.gcode', 1800, 0.004, 0.5, '0:00'],
  ['a.gcode', 0, 0.004, 0.5, '0:00'],
  ['a.gcode', 1800, 0.5, 0.004, '0:00']
])('uses mobile progress for the same file at layer zero (%s, %i s, %f, %f)', (filename, duration, progress, display, expected) => {
  const vm = player()
  vm.$vuetify.breakpoint.width = 390
  vm.state = {...paused(), state:'printing', duration, progress}
  vm.phoneEstimate = {key:vm.estimateKey, seconds:3600}
  Object.defineProperty(vm,'$typedState',{value:{printer:{printer:{print_stats:{filename},display_status:{progress:display}}}}})
  Object.defineProperty(vm,'$typedGetters',{value:{
    'socket/getConnectionState':true,'printer/getKlippyReady':true,'printer/getPrintLayer':0
  }})
  Object.defineProperty(vm,'$i18n',{value:{locale:'en'}})
  Object.defineProperty(vm,'$filters',{value:{formatCounterSeconds:s=>s+'s'}})
  expect(vm.remaining).toBe(expected)
  vm.$destroy()
})

function phonePlayer () {
  const vm = player()
  vm.$vuetify.breakpoint.width = 390
  Object.defineProperty(vm, '$typedGetters', { value: {
    'socket/getConnectionState': true, 'printer/getKlippyReady': true,
    'printer/getPrintLayer': 5, 'printer/getPrinterFile': { estimated_time: 1800 }
  } })
  Object.defineProperty(vm, '$typedState', { value: { printer: { printer: {
    print_stats: { filename: 'a.gcode' }, display_status: { progress: 0.5 }
  } } } })
  Object.defineProperty(vm, '$i18n', { value: { locale: 'ru' } })
  return vm
}

it('drops cached time after failed polling without a socket reset or a new ID', async () => {
  const vm = phonePlayer()
  const job = { ...paused(), state: 'printing', currentJob: null }
  vi.spyOn(printerApi, 'metadata').mockResolvedValueOnce({ estimated_time: 1800 })
    .mockResolvedValueOnce({ estimated_time: 3600 })
  u1DataRequest.mockResolvedValueOnce(job).mockRejectedValueOnce(Error('offline'))
    .mockResolvedValueOnce({ ...job, duration: 60 })
  await vm.load()
  expect(vm.remaining).toBe('≈ 15 мин')
  await vm.load()
  expect(vm.state).toBeNull()
  await vm.load()
  expect(vm.remaining).toBe('≈ 30 мин')
  vm.$destroy()
})

it('expires a draft when the whole job runs on a hidden tab', () => {
  const flowSession = new FlowSession()
  flowSession.set(1, { head: 1, limit: 30 })
  const vm = new U1PrintPlayer({ propsData: { flowSession } })
  vi.spyOn(document, 'hidden', 'get').mockReturnValue(true)
  vm.startPolling = vi.fn()
  vm.$options.mounted.forEach(fn => fn.call(vm))
  try {
    printerStream.start({ print_stats: { filename: 'a', state: 'printing' } })
    printerStream.update({ print_stats: { state: 'paused' } })
    expect(flowSession.rows).toHaveLength(1)
    printerStream.update({ print_stats: { state: 'complete' } })
    expect(flowSession.rows).toEqual([])
    flowSession.set(1, { head: 1, limit: 25 })
    printerStream.update({ print_stats: { state: 'standby' } })
    printerStream.update({ print_stats: { filename: 'b', state: 'printing' } })
    expect(flowSession.rows[0].limit).toBe(25)
  } finally { vm.$destroy(); printerStream.reset() }
})

it.each(['complete', 'cancelled', 'standby', 'error'])('reloads a replaced file without history IDs after %s', async state => {
  const vm = phonePlayer()
  const metadata = vi.spyOn(printerApi, 'metadata')
    .mockResolvedValueOnce({ estimated_time: 1800 })
    .mockResolvedValueOnce({ estimated_time: 3600 })
  const job = { ...paused(), state: 'printing', currentJob: null }
  const load = async state => {
    u1DataRequest.mockResolvedValueOnce({ ...job, state })
    await vm.load()
  }
  await load('printing')
  expect(vm.remaining).toBe('≈ 15 мин')
  await load('paused')
  await load('printing')
  expect(vm.remaining).toBe('≈ 15 мин')
  await load(state)
  await load('printing')
  expect(vm.remaining).toBe('≈ 30 мин')
  expect(metadata).toHaveBeenCalledTimes(2)
  vm.$destroy()
})

it('rejects a late response from the previous print with the same filename and no ID', async () => {
  const vm = phonePlayer()
  let change, finish
  vi.spyOn(printerStream, 'subscribe').mockImplementation(fn => { change = fn; return () => {} })
  vm.startPolling = vi.fn()
  vm.reconcile = vi.fn()
  vm.$options.mounted.forEach(fn => fn.call(vm))
  vi.spyOn(printerApi, 'metadata')
    .mockImplementationOnce(() => new Promise(resolve => { finish = resolve }))
    .mockResolvedValueOnce({ estimated_time: 3600 })
  vm.state = { ...paused(), state: 'printing', currentJob: null }
  const old = vm.readPhoneEstimate()
  change(new Set(['job', 'newJob']))
  vm.state = { ...paused(), state: 'printing', currentJob: null }
  await vm.readPhoneEstimate()
  expect(vm.remaining).toBe('≈ 30 мин')
  finish({ estimated_time: 1800 })
  await old
  expect(vm.remaining).toBe('≈ 30 мин')
  vm.$destroy()
})

it('detects a restart from the duration when the stream missed the job change', async () => {
  const vm = phonePlayer()
  const metadata = vi.spyOn(printerApi, 'metadata')
    .mockResolvedValueOnce({ estimated_time: 1800 })
    .mockResolvedValueOnce({ estimated_time: 3600 })
  const job = { ...paused(), state: 'printing', currentJob: null }
  for (const duration of [900, 920, 20, 40]) {
    u1DataRequest.mockResolvedValueOnce({ ...job, duration })
    await vm.load()
    expect(vm.remaining).toBe(duration >= 900 ? '≈ 15 мин' : '≈ 30 мин')
  }
  expect(metadata).toHaveBeenCalledTimes(2)
  vm.$destroy()
})

it('retries unavailable metadata without displaying the stale file estimate', async () => {
  const vm = phonePlayer()
  vm.state = { ...paused(), state: 'printing', currentJob: null }
  const metadata = vi.spyOn(printerApi, 'metadata')
    .mockRejectedValueOnce(Error('offline'))
    .mockResolvedValueOnce({ estimated_time: 3600 })
  const now = vi.spyOn(Date, 'now').mockReturnValue(100000)
  await vm.readPhoneEstimate()
  await vm.readPhoneEstimate()
  expect(metadata).toHaveBeenCalledTimes(1)
  expect(vm.remaining).toBe('—')
  now.mockReturnValue(131000)
  await vm.readPhoneEstimate()
  expect(vm.remaining).toBe('≈ 30 мин')
  vm.$destroy()
})

function limitPlayer () {
  const flowSession = new FlowSession()
  const vm = new U1PrintPlayer({ propsData: { flowSession } })
  vm.startPolling = vm.reconcile = vm.readPhoneEstimate = vi.fn()
  vm.$options.mounted.forEach(fn => fn.call(vm))
  const start = { state:'printing', filename:'new.gcode' }
  const load = async currentJob => {
    u1DataRequest.mockResolvedValueOnce({ ...start, currentJob, duration:10 })
    await vm.load()
  }
  return { vm, flowSession, start, load }
}

// P = panel, S = state, F = filename, B = state and file together, D = timer reset, X = same file with a new timer.
for (const initial of ['standby', 'complete']) for (const id of ['job-b', null]) {
  it.each(['PSF','PFS','SFP','FSP','SPF','FPS','PB','BP','PSFD','SPDF','PDB','DPB','PX'])(
    'keeps one limit for a split start from ' + initial + ' with ID ' + id + ' / %s', async order => {
      const { vm, flowSession, start, load } = limitPlayer()
      const frames = { S:{state:start.state}, F:{filename:start.filename}, B:start,
        D:{print_duration:0}, X:{state:start.state, print_duration:10} }
      try {
        const filename = order.includes('X') ? start.filename : 'old.gcode'
        printerStream.start({ print_stats:{ state:initial, filename, print_duration:730 } })
        flowSession.set(0, { head:0, limit:30 })
        for (const event of order) {
          if (event === 'P') await load(id)
          else printerStream.update({ print_stats:frames[event] })
        }
        await load('job-b')
        expect(flowSession.rows[0]?.limit).toBe(30)
        expect(flowSession.job).toBe('job-b')
        printerStream.update({ print_stats:{print_duration:10} })
        printerStream.update({ print_stats:{...start, print_duration:0} })
        expect(flowSession.rows).toEqual([])
      } finally { vm.$destroy(); printerStream.reset() }
    }
  )
}

it.each(['snapshot first', 'stream first', 'other file', 'same file restarted', 'mounted mid-print', 'new job ID'])(
  'keeps one-print limits only for the matching start / %s', async order => {
    printerStream.start({ print_stats: order === 'mounted mid-print'
      ? { state: 'printing', filename: 'new.gcode', print_duration: 10 }
      : { state: 'standby', filename: 'old.gcode' } })
    const { vm, flowSession, start, load } = limitPlayer()
    flowSession.set(0, { head: 0, limit: 30 })
    const stats = { ...start, print_duration:10 }
    try {
      if (order === 'stream first') printerStream.update({ print_stats: stats })
      await load('job-b')
      expect(flowSession.job).toBe('job-b')
      if (order === 'new job ID') await load('job-c')
      else if (order === 'other file') printerStream.update({ print_stats: { ...stats, filename: 'other.gcode' } })
      else if (order !== 'stream first') printerStream.update({ print_stats: stats })
      if (order === 'same file restarted' || order === 'mounted mid-print') printerStream.update({ print_stats: { print_duration: 0 } })
      expect(flowSession.rows.length).toBe(order.endsWith('first') ? 1 : 0)
    } finally { vm.$destroy(); printerStream.reset() }
  }
)
