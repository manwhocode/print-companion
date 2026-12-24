import { afterEach, expect, it, vi } from 'vitest'
import BoostPanel from '@/components/BoostPanel.vue'
import HeadTurboLimit from '@/components/HeadTurboLimit.vue'
import { FlowSession } from '@/utils/temporaryFlow'
import { u1DataRequest } from '@/utils/u1PrinterApi'

vi.mock('@/utils/u1PrinterApi', () => ({ u1DataRequest: vi.fn() }))
afterEach(() => {
  vi.useRealTimers()
  vi.mocked(u1DataRequest).mockReset()
})

async function panel (temporary = []) {
  const options = [0, 1, 2, 3].map(head => ({
    head, id: 'spool-' + head, mode: 'high_flow', cap: 12, limit: 41, temp: 220
  }))
  for (const row of temporary) options[row.head] = { ...row, cap: 12 }
  const vm = new BoostPanel({ propsData: {
    temporary,
    state: { state: 'printing', filename: 'test.gcode' },
    speed: { turboAvailable: true, surfaceBoost: true, boostJob: 'job-1', print: 100, caps: { 0: 12 }, boostType: 'high_flow' }
  } })
  vi.mocked(u1DataRequest).mockResolvedValueOnce({
    options, heads: options, items: options, inventory: 'i', revision: 'r'
  })
  await vm.show()
  await vm.$nextTick()
  return vm
}

it.each([
  [false, 220, 1, true], [false, 210, 1, false], [false, 220, 2, false],
  [true, 220, 2, true], [true, 210, 2, false], [true, 220, 1, false]
])('checks delayed Turbo confirmation for group=%s, temperature=%i, heads=%i', async (group, temp, count, valid) => {
  vi.useFakeTimers()
  const vm = await panel()
  vm.choose(group)
  if (group) vm.chosen = [0, 1]
  vm.confirmed = true
  u1DataRequest.mockResolvedValueOnce({ waiting: true })
  const pending = vm.change(true)
  await vi.advanceTimersByTimeAsync(50)
  const heads = [{head: 0, temp, limit: 41}, {head: 1, temp: 220, limit: 41}].slice(0, count)
  vm.speed = { ...vm.speed, boost: { ...heads[0], heads: heads.reverse(), turbo: true } }
  await vi.advanceTimersByTimeAsync(62000)
  await pending
  expect(u1DataRequest.mock.calls.filter(([op]) => op === 'flow_boost')).toHaveLength(1)
  expect(vm.opened).toBe(!valid)
  expect(!!vm.message).toBe(!valid)
  vm.$destroy()
})

it.each([true, false])('ignores late success after switching jobs, enabling=%s', async enabled => {
  const vm = await panel()
  vm.confirmed = true
  let release
  u1DataRequest.mockImplementationOnce(() => new Promise(resolve => { release = resolve }))
    .mockResolvedValueOnce({ ...vm.ctx, revision: 'new-job' })
  const pending = vm.change(enabled)
  await vm.change(enabled)
  vm.speed = { ...vm.speed, boostJob: 'job-2' }
  await vm.$nextTick()
  release({ok:true})
  await pending
  expect(vm.opened).toBe(true)
  expect(vm.confirmed).toBe(false)
  expect(vm.ctx.revision).toBe('new-job')
  expect(u1DataRequest.mock.calls.map(([op,p]) => [op,p.job])).toEqual([
    ['flow_state','job-1'], ['flow_boost','job-1'], ['flow_state','job-2']
  ])
  vm.$destroy()
})

it.each(['timeout','waiting','success','invalid'])('checks the complete Turbo reply on %s', async mode => {
  vi.useFakeTimers()
  const vm = await panel()
  vm.confirmed = true
  if (mode === 'timeout') u1DataRequest.mockRejectedValueOnce(Error('timeout'))
  else u1DataRequest.mockResolvedValueOnce({waiting:mode==='waiting',ok:mode==='success'})
  const pending = vm.change(true)
  const row = {head:0,limit:41,temp:220}
  if (mode === 'timeout' || mode === 'waiting') {
    vm.speed = {...vm.speed,boost:{...row,temp:210,turbo:true,heads:[row]}}
  }
  await vi.advanceTimersByTimeAsync(62000)
  await pending
  expect(vm.opened).toBe(mode !== 'success')
  expect(!!vm.message).toBe(mode !== 'success')
  expect(vm.busy || vm.waiting).toBe(false)
  expect(u1DataRequest.mock.calls.filter(([op])=>op==='flow_boost')).toHaveLength(1)
  vm.$destroy()
})

it('allows only turning off the paused plan with its own job ID', async () => {
  const vm = await panel()
  vm.state = { state: 'paused', filename: 'test.gcode' }
  vm.speed = { print: 100, boost: { head: 0, limit: 41, temp: 220 }, boostOffJob: 'job-1' }
  await vm.$nextTick()
  vi.mocked(u1DataRequest).mockClear().mockResolvedValueOnce({ ok: true })
  vm.confirmed = true
  await vm.change(true)
  expect(u1DataRequest).not.toHaveBeenCalled()
  await vm.change(false)
  expect(u1DataRequest.mock.calls[0][1]).toMatchObject({ enabled: false, job: 'job-1' })
  vm.speed = { ...vm.speed, boostOffJob: null }
  await vm.change(false)
  expect(u1DataRequest).toHaveBeenCalledTimes(1)
  vm.$destroy()
})

it('closes after delayed Turbo cancellation on the same paused file only', async () => {
  vi.useFakeTimers()
  const vm = await panel()
  vm.state = { state: 'paused', filename: 'test.gcode' }
  vm.speed = { print: 100, boost: { head: 0, limit: 41, temp: 220 }, boostOffJob: 'job-1' }
  await vm.$nextTick()
  vi.mocked(u1DataRequest).mockClear().mockResolvedValueOnce({ waiting: true })
  const done = vm.change(false)
  await vi.advanceTimersByTimeAsync(10)
  expect(vm.opened).toBe(true)
  vm.speed = { ...vm.speed, boost: null }
  await vi.advanceTimersByTimeAsync(1000)
  await done
  expect(vm.opened).toBe(false)
  await vm.change(false)
  expect(u1DataRequest).toHaveBeenCalledTimes(1)
  vm.$destroy()
})

it.each([true, false])('invalidates head inspection on disconnect, response pending=%s', async pending => {
  const session = new FlowSession()
  const spool = { id: 's', name: 'Red', material: 'PLA', hex: '#FF0000' }
  const card = new HeadTurboLimit({ propsData: { head: 0, spool, session } })
  const data = { heads: [spool], items: [], nozzle: { nozzle_volume_type: 'high_flow', nozzle_diameter: 0.4, target: 220 } }
  vi.mocked(u1DataRequest).mockResolvedValueOnce(data).mockResolvedValueOnce(data)
  const inspection = card.toggle()
  if (!pending) { await inspection; card.limit = 30; expect(card.valid).toBe(true) }
  session.reset()
  card.apply()
  await inspection
  await card.$nextTick()
  expect(card.opened).toBe(false)
  expect(session.rows).toHaveLength(0)
  await card.toggle()
  card.limit = 30
  card.apply()
  expect(session.rows[0].limit).toBe(30)
  card.$destroy()
})

it('uses a head draft once, including when mixed with a saved limit', async () => {
  const session = new FlowSession()
  const spool = { id: 'spool-1', name: 'Red', material: 'PLA', hex: '#FF0000' }
  const card = new HeadTurboLimit({ propsData: { head: 1, spool, session } })
  vi.mocked(u1DataRequest).mockResolvedValueOnce({
    heads: [null, spool], items: [], nozzle: { nozzle_volume_type: 'high_flow', nozzle_diameter: 0.4, target: 220 }
  })
  await card.toggle()
  card.limit = 56
  card.apply()
  expect(session.rows).toHaveLength(0)
  card.limit = 30
  card.apply()
  expect(session.rows[0]).toMatchObject({ head: 1, id: spool.id, limit: 30, once: true, temp: 220 })
  const vm = await panel(session.rows)
  vm.speed = { ...vm.speed, caps: { 0: 12, 1: 12 } }
  vm.head = 1
  vm.selectHead()
  await vm.$nextTick()
  expect(vm.allowed).toBe(true)
  await vm.save()
  vm.confirmed = true
  await vm.change(true)
  expect(vi.mocked(u1DataRequest).mock.calls.at(-1)[1]).toMatchObject({ confirmedLimit: 30, once: true, head: 1 })
  vm.choose(true)
  vm.chosen = [0, 1]
  vm.confirmed = true
  await vm.change(true)
  const group = vi.mocked(u1DataRequest).mock.calls.at(-1)[1]
  expect(group.heads.map(r => r.limit)).toEqual([41, 30])
  expect(group.heads[1].once).toBe(true)
  expect(vi.mocked(u1DataRequest).mock.calls.map(c => c[0])).toEqual(['flow_state', 'flow_state', 'flow_boost', 'flow_boost'])
  card.reset()
  expect(session.rows).toEqual([])
  card.$destroy()
  vm.$destroy()
})

it('keeps the open dialog draft after resume but requires confirmation again', async () => {
  const vm = await panel([{head:0, id:'spool-0', mode:'high_flow', temp:220, limit:30, once:true}])
  vm.ctx.items = []
  const speed = vm.speed
  vm.confirmed = true
  vm.speed = null
  await vm.$nextTick()
  vm.speed = speed
  await vm.$nextTick()
  expect(vm.confirmed).toBe(false)
  expect(vm.allowed).toBe(true)
  expect(vm.once).toBe(true)
  expect(vm.selectedLimit).toBe(30)
  vm.limit = 30.01
  expect(vm.valid).toBe(false)
  vm.$destroy()
})

it('preserves a manually entered one-print limit only for the same job', async () => {
  const vm = await panel()
  vm.ctx.items = []
  const speed = vm.speed
  vm.limit = 27
  vm.temp = 220
  vm.once = true
  await vm.$nextTick()
  vm.confirmed = true
  vm.state = { ...vm.state, state: 'paused' }
  vm.speed = null
  await vm.$nextTick()
  vm.state = { ...vm.state, state: 'printing' }
  vm.speed = speed
  await vm.$nextTick()
  expect(vm.confirmed).toBe(false)
  expect(vm.once).toBe(true)
  expect(vm.selectedLimit).toBe(27)
  expect(vm.allowed).toBe(true)
  u1DataRequest.mockResolvedValueOnce({ ...vm.ctx, revision: 'new' })
  vm.speed = { ...speed, boostJob: 'other' }
  await vi.waitFor(() => expect(vm.ctx?.revision).toBe('new'))
  expect(vm.once).toBe(false)
  expect(vm.limit).toBe('')
  expect(u1DataRequest.mock.calls.map(([op]) => op)).toEqual(['flow_state', 'flow_state'])
  vm.$destroy()
})

it.each([true, false])('discards late Turbo data and reloads only when still open (%s)', async open => {
  const vm = await panel()
  const context = vm.ctx
  let reply
  u1DataRequest.mockReset().mockImplementationOnce(() => new Promise(resolve => { reply = resolve }))
    .mockResolvedValueOnce({ ...context, revision: 'latest' })
  const opening = vm.show()
  vm.speed = { ...vm.speed, boostJob: 'intermediate' }
  await vm.$nextTick()
  vm.speed = { ...vm.speed, boostJob: 'last' }
  vm.opened = open
  await vm.$nextTick()
  reply(context)
  await opening
  await vm.$nextTick()
  expect(vm.opened).toBe(open)
  expect(vm.busy).toBe(false)
  expect(vm.confirmed).toBe(false)
  expect(vm.ctx?.revision).toBe(open ? 'latest' : undefined)
  expect(u1DataRequest.mock.calls.map(([op,p]) => [op,p.job])).toEqual(open
    ? [['flow_state','job-1'],['flow_state','last']] : [['flow_state','job-1']])
  vm.$destroy()
})

it.each(['late', 'timeout', 'closed', 'offline'])('refreshes changed Turbo limits without repeating a command / %s', async mode => {
  const vm = await panel()
  const ctx = vm.ctx
  let finish
  u1DataRequest.mockReset().mockImplementationOnce(() => new Promise((resolve, reject) => {
    finish = () => mode === 'late' ? resolve(ctx) : reject(Error('timeout'))
  }))
  if (mode === 'offline') u1DataRequest.mockRejectedValueOnce(Error('offline'))
  else u1DataRequest.mockResolvedValueOnce({ ...ctx, revision:'latest' })
  const opening = vm.show()
  vm.temporary = [{ ...ctx.options[0], once:true }]
  await vm.$nextTick()
  vm.temporary = []
  if (mode === 'closed') vm.opened = false
  await vm.$nextTick()
  finish()
  await opening
  expect(vm.busy || vm.confirmed).toBe(false)
  expect(u1DataRequest.mock.calls.map(([op]) => op)).toEqual(mode === 'closed' ? ['flow_state'] : ['flow_state','flow_state'])
  if (mode === 'closed' || mode === 'offline') {
    expect(vm.opened).toBe(false)
    if (mode === 'offline') expect(vm.message).toBeTruthy()
  } else {
    expect(vm.opened && vm.allowed).toBe(true)
    expect(vm.ctx.revision).toBe('latest')
    expect(vm.once).toBe(false)
  }
  vm.$destroy()
})

it('keeps drafts through preparation and pause but never for another job', () => {
  const session = new FlowSession()
  session.set(0, { head: 0, limit: 30 })
  session.observe('standby', null)
  session.observe('printing', 'first')
  session.observe('paused', 'first')
  expect(session.rows).toHaveLength(1)
  session.observe('printing', 'second')
  expect(session.rows).toEqual([])
  session.set(0, { head: 0, limit: 30 })
  session.observe('complete', null)
  expect(session.rows).toEqual([])
})

it('refreshes only the current job after a pending save, without replaying the write', async () => {
  const vm = await panel()
  let saved
  u1DataRequest.mockReset().mockImplementationOnce(() => new Promise(resolve => { saved = resolve }))
    .mockResolvedValueOnce({ ...vm.ctx, revision: 'new' })
  vm.limit = 29
  const pending = vm.save()
  vm.speed = { ...vm.speed, boostJob: undefined, job: 'second', printAvailable: true }
  await vm.$nextTick()
  saved({})
  await pending
  expect(vm.ctx.revision).toBe('new')
  expect(vm.confirmed).toBe(false)
  expect(u1DataRequest.mock.calls.map(([op,p]) => [op,p.job])).toEqual([
    ['flow_save',undefined],['flow_state','second']
  ])
  vm.$destroy()
})

it.each([false, true])('sends both surface flags only after reconfirming (group %s)', async group => {
  const vm = await panel()
  vm.choose(group)
  expect(vm.surfaces).toBe(0)
  vm.toggleSurface(1)
  expect(vm.surfaces).toBe(1)
  vm.confirmed = true
  vm.toggleSurface(2)
  await vm.change(true)
  expect(u1DataRequest).toHaveBeenCalledTimes(1)
  vm.confirmed = true
  await vm.change(true)
  expect(u1DataRequest).toHaveBeenCalledTimes(2)
  const [action, payload] = vi.mocked(u1DataRequest).mock.calls[1]
  expect(action).toBe('flow_boost')
  expect(payload).toMatchObject({ enabled: true, job: 'job-1', surfaces: 3, turbo: true })
  if (group) expect(payload.heads).toHaveLength(4)
  else expect(payload.head).toBe(0)
  vm.$destroy()
})

it('forgets visible surface choices on job change and always requests Turbo', async () => {
  const vm = await panel()
  vm.toggleSurface(2)
  expect(vm.surfaces).toBe(2)
  vm.speed = { ...vm.speed, boostJob: 'job-2' }
  vm.opened = false
  await vm.$nextTick()
  expect(vm.surfaces).toBe(0)
  vm.confirmed = true
  await vm.change(true)
  expect(vi.mocked(u1DataRequest).mock.calls[1][1]).not.toHaveProperty('surfaces')
  expect(vi.mocked(u1DataRequest).mock.calls[1][1]).toHaveProperty('turbo', true)
  vm.$destroy()
})

it('does not silently substitute another head for a rejected draft', async () => {
  const vm = new BoostPanel({propsData:{
    temporary:[{head:0,id:'a',limit:10}],state:{state:'printing'},
    speed:{turboAvailable:true,boostJob:'job',caps:{0:12,1:12},print:100}
  }})
  const rows=[{head:0,id:'a',reason:'low'},{head:1,id:'b',limit:35,cap:12}]
  vi.mocked(u1DataRequest).mockResolvedValueOnce({heads:rows,items:[],options:rows})
  await vm.show()
  expect(vm.options[0].reason).toBe('low')
  expect(vm.selected).toEqual([])
  expect(vm.groupReady).toBe(false)
  expect(vm.confirmed).toBe(false)
  vm.$destroy()
})

it('discards the previous file draft when the stream missed the job transition', () => {
  const session = new FlowSession()
  session.observe('printing',null,'a.gcode')
  session.set(0,{head:0,limit:30})
  session.observe('paused',null,'a.gcode')
  expect(session.rows).toHaveLength(1)
  session.observe('printing',null,'b.gcode')
  expect(session.rows).toEqual([])
})

it.each([30, 30.1, 30.01, 41.4])('preserves the saved flow %s in single and group Turbo', async limit => {
  const vm = await panel()
  vm.ctx.items[0].limit = limit
  vm.sync()
  vm.choose(false)
  expect(vm.allowed).toBe(true)
  expect(vm.selectedLimit).toBe(limit)
  vm.choose(true)
  expect(vm.groupReady).toBe(true)
  expect(vm.selected[0].limit).toBe(limit)
  vm.$destroy()
})
