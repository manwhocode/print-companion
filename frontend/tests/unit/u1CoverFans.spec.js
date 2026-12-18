import { afterEach, expect, it, vi } from 'vitest'
import { setCoverFan } from '@/utils/u1CoverFans'
import { printerApi } from '@/utils/u1PrinterApi'
vi.mock('@/utils/u1PrinterApi', () => ({printerApi:{fan:vi.fn()}}))
vi.mock('@/plugins/i18n', () => ({u1t:s=>s}))
const cover = {power_detected:true, mode:1, desired_chamber_temp:42, critical_chamber_temp:45,
  inner_fan:{speed:0,delay:0}, exhaust_fan:{speed:.6,speed_threshold:.6}}
const ready = {purifier:cover, webhooks:{state:'ready'}, exception_manager:{exceptions:[]},
  'temperature_sensor cavity':{temperature:35}}
afterEach(() => vi.resetAllMocks())

it('zero only changes exhaust speed after checking dynamic protection', async () => {
  printerApi.fan.mockResolvedValue({state:'success'})
  await setCoverFan(ready,'exhaust',0)
  expect(printerApi.fan.mock.calls).toEqual([['exhaust',0]])
})
it('sends only lid fan and percent without configuration writes', async () => {
  printerApi.fan.mockResolvedValue({state:'success'})
  await setCoverFan(ready,'inner',0)
  await setCoverFan({...ready,purifier:{...cover,mode:0}},'exhaust',50)
  expect(printerApi.fan.mock.calls).toEqual([['inner',0],['exhaust',50]])
})
it('rejects unsafe modes, invalid temperatures, faults and input before calling the printer', async () => {
  for (const p of [{power_detected:false},{mode:2},{desired_chamber_temp:NaN},{critical_chamber_temp:42}]) {
    await expect(setCoverFan({...ready,purifier:{...cover,...p}},'exhaust',0)).rejects.toThrow()
  }
  for (const t of [undefined,0,42,45,NaN]) {
    await expect(setCoverFan({...ready,'temperature_sensor cavity':{temperature:t}},'exhaust',0)).rejects.toThrow()
  }
  await expect(setCoverFan({...ready,exception_manager:{exceptions:[{}]}},'inner',0)).rejects.toThrow()
  for (const n of [-1,101,NaN,1.5]) await expect(setCoverFan(ready,'inner',n)).rejects.toThrow()
  expect(printerApi.fan).not.toHaveBeenCalled()
})
