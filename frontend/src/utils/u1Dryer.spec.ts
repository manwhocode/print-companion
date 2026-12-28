import { expect, it, vi } from 'vitest'
import { coverPower } from '@/utils/u1CoverFans'
import U1Dryer from '@/components/U1Dryer.vue'
import { u1DataRequest } from '@/utils/u1PrinterApi'

vi.mock('@/utils/u1PrinterApi', () => ({u1DataRequest:vi.fn()}))
vi.mock('@/plugins/i18n', () => ({u1t:(s:string) => s}))
vi.mock('@/utils/u1Modules', () => ({moduleLabels:() => ({})}))

it('blocks heat without cover, module or command support and keeps cancel available', async () => {
  const vm = new U1Dryer({render:h=>h('div')})
  vm.state = {available:false, commandVersion:3, state:'paused'} as NonNullable<typeof vm.state>
  vm.confirmed = true
  expect(vm.canHeat).toBe(false)
  await vm.action('start')
  await vm.action('resume')
  expect(u1DataRequest).not.toHaveBeenCalled()
  vm.state.available = true
  expect(vm.canHeat).toBe(false)
  await vm.action('start')
  await vm.action('resume')
  expect(u1DataRequest).not.toHaveBeenCalled()
  coverPower.connected = true
  expect(vm.canHeat).toBe(true)
  vm.state.commandVersion = 2
  vm.mode = 'chamber'
  expect(vm.canHeat).toBe(false)
  coverPower.connected = false
  vm.state.available = false
  await vm.action('cancel')
  expect(u1DataRequest).toHaveBeenCalledOnce()
  vm.$destroy()
})
