import { u1t } from '@/plugins/i18n'
import { expect, it, vi } from 'vitest'
import { modules } from '@/utils/u1Modules'
import Settings from '@/components/U1ProgramSettings.vue'
import { u1DataRequest } from '@/utils/u1DataClient'
vi.mock('@/utils/u1DataClient', () => ({ u1DataRequest: vi.fn() }))
it('opens with all sections collapsed unless an action selects one explicitly', () => {
 const vm = new Settings(); const load = vi.spyOn(vm, 'load').mockResolvedValue()
 vm.open(); expect(vm.opened).toBe(true); expect(vm.section).toBeNull(); expect(load).not.toHaveBeenCalled()
 expect(vm.sectionNames).toHaveLength(7); expect(vm.sectionNames).not.toContain(u1t("Калибровки")); expect(vm.sectionNames[5]).toBe(u1t('Управление через GPT'))
 vm.selectSection(5); expect(vm.section).toBe(5); expect(load).not.toHaveBeenCalled()
 const available = vi.spyOn(modules, 'on').mockImplementation(name => name === 'feeders')
 vm.selectSection(4); expect(load).not.toHaveBeenCalled()
 vm.selectSection(6); expect(load).toHaveBeenCalledTimes(1)
 available.mockRestore()
 vm.opened = false
 vm.open(); expect(vm.section).toBeNull(); expect(load).toHaveBeenCalledTimes(1)
 vm.selectSection(5); expect(vm.section).toBe(5); expect(load).toHaveBeenCalledTimes(1)
 vm.$destroy()
})

it('resets just the preload lengths and sends them through the feeder configuration flow', async () => {
  const state = {
    swap12: true, swap34: false, hash: 'config', pendingRestart: false,
    preloadLeft: 1235, preloadRight: 1200, factoryPreload: 950,
    minPreload: 600, maxPreload: 1500
  }
  u1DataRequest.mockReset()
    .mockResolvedValueOnce(state)
    .mockResolvedValueOnce({ previewId: 'plan' })
    .mockResolvedValueOnce({ ...state, preloadLeft: 950, preloadRight: 950 })
  const vm = new Settings()
  await vm.load()
  expect(vm.changed).toBe(false)
  vm.preloadLeft = '1501'
  vm.acknowledged = true
  await vm.apply()
  expect(u1DataRequest).toHaveBeenCalledTimes(1)
  vm.resetPreload()
  expect(vm.acknowledged).toBe(false)
  expect(vm.swap12).toBe(true)
  vm.acknowledged = true
  await vm.apply()
  expect(u1DataRequest).toHaveBeenNthCalledWith(2, 'feeder_prepare', {
    hash: 'config', swap12: true, swap34: false, preloadLeft: 950, preloadRight: 950
  })
  expect(u1DataRequest).toHaveBeenNthCalledWith(3, 'feeder_apply', { previewId: 'plan' })
  vm.$destroy()
})
