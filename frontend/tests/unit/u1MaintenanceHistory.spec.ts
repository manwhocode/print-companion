import { beforeEach, describe, expect, it, vi } from 'vitest'
import Maintenance from '@/components/U1Maintenance.vue'
import { u1DataRequest } from '@/utils/u1DataClient'

vi.mock('@/utils/u1DataClient', () => ({ u1DataRequest: vi.fn() }))
vi.mock('@/plugins/i18n', () => ({ u1t: (source: string) => source }))

describe('calibration history deletion', () => {
  beforeEach(() => vi.mocked(u1DataRequest).mockReset())

  it('only opens confirmation until the user deletes, then sends row ID and current revision', async () => {
    const maintenance = new Maintenance()
    maintenance.state = { value: { revision: 'r1', history: [{ id: 'bed1', kind: 'bed' }] } } as any
    maintenance.askDelete('bed1')
    expect(maintenance.deleteOpen).toBe(true)
    expect(u1DataRequest).not.toHaveBeenCalled()
    vi.mocked(u1DataRequest).mockResolvedValue({ value: { revision: 'r2', history: [] } })
    await maintenance.deleteHistory()
    expect(u1DataRequest).toHaveBeenCalledWith('maintenance_change', {
      revision: 'r1', action: 'delete_history', id: 'bed1', confirmed: true
    })
    expect(maintenance.state?.value?.history).toEqual([])
    expect(maintenance.deleteOpen).toBe(false)
  })

  it('keeps the row and dialog on failure so the user sees the error', async () => {
    const maintenance = new Maintenance()
    maintenance.state = { value: { revision: 'r1', history: [{ id: 'bed1', kind: 'bed' }] } } as any
    maintenance.askDelete('bed1')
    vi.mocked(u1DataRequest).mockRejectedValue(new Error('Revision changed'))
    await maintenance.deleteHistory()
    vi.mocked(u1DataRequest).mockReset()
    expect(maintenance.deleteOpen).toBe(true)
    expect(maintenance.state?.value?.history).toHaveLength(1)
    expect(maintenance.error).toBe('Revision changed')
  })
})

it('opens both shortcuts independently and clears the previous selection on return', () => {
  const vm = new Maintenance()
  vi.spyOn(vm, 'load').mockResolvedValue()
  const clear = vi.fn()
  vm.$on('reset-calibrations', clear)
  vm.open('calibrations')
  expect(vm.opened && vm.showCalibrations).toBe(true)
  clear.mockClear()
  vm.showSection('service')
  expect(clear).toHaveBeenCalledOnce()
  expect(vm.showCalibrations).toBe(false)
  vm.showSection('calibrations')
  vm.opened = false
  vm.open()
  expect(vm.opened).toBe(true)
  expect(vm.showCalibrations).toBe(false)
  vm.$destroy()
})
