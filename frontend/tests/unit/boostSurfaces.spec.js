import { afterEach, expect, it, vi } from 'vitest'
import BoostPanel from '@/components/BoostPanel.vue'
import { u1DataRequest } from '@/utils/u1PrinterApi'

vi.mock('@/utils/u1PrinterApi', () => ({ u1DataRequest: vi.fn() }))
afterEach(() => vi.mocked(u1DataRequest).mockReset())

async function panel () {
  const options = [0, 1, 2, 3].map(head => ({
    head, id: 'spool-' + head, mode: 'high_flow', cap: 12, limit: 41, temp: 220
  }))
  const vm = new BoostPanel({ propsData: {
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

it.each([false, true])('sends both surface flags only after reconfirming (group %s)', async group => {
  const vm = await panel()
  vm.choose(group)
  vm.turbo = true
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

it('forgets visible surface choices on job change and keeps default payload compatible', async () => {
  const vm = await panel()
  vm.toggleSurface(2)
  expect(vm.surfaces).toBe(2)
  vm.turbo = true
  vm.speed = { ...vm.speed, boostJob: 'job-2' }
  vm.opened = false
  await vm.$nextTick()
  expect(vm.surfaces).toBe(0)
  vm.confirmed = true
  await vm.change(true)
  expect(vi.mocked(u1DataRequest).mock.calls[1][1]).not.toHaveProperty('surfaces')
  expect(vi.mocked(u1DataRequest).mock.calls[1][1]).not.toHaveProperty('turbo')
  vm.$destroy()
})
