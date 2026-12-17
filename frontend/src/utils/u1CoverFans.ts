import { u1t } from '@/plugins/i18n'
import { httpClientActions as http } from '@/api/httpClientActions'

export type Fan = 'exhaust' | 'inner'
type Level = {speed:number; delay:number; speed_threshold:number}
export interface Cover {
  power_detected:boolean
  mode:number
  desired_chamber_temp:number
  critical_chamber_temp:number
  exhaust_fan:Level
  inner_fan:Level
}
interface Status {
  purifier:Cover
  'temperature_sensor cavity'?:{temperature:number}
  webhooks?:{state:string}
  exception_manager?:{exceptions:unknown[]}
}

export async function coverStatus () {
  const {data} = await http.get<{result:{status:Status}}>(
    '/printer/objects/query?purifier&temperature_sensor%20cavity=temperature&webhooks=state&exception_manager=exceptions',
    {timeout:3500})
  const status = data.result.status
  if (!status.purifier || status.webhooks?.state!=='ready') throw new Error(u1t('Нет готового соединения с принтером'))
  return status
}

// U1's native control/purifier accepts integer percent, not a 0..1 duty cycle.
// Do not change the mode, delay, work counter, minimum fan speed or thermal limits.
export async function setCoverFan (status:Status, fan:Fan, percent:number) {
  const p = status.purifier
  if (!p.power_detected) throw new Error(u1t('Крышка не подключена.'))
  if (!['inner','exhaust'].includes(fan) || !Number.isInteger(percent) || percent<0 || percent>100) {
    throw new Error(u1t('Скорость должна быть от 0 до 100%.'))
  }
  if (![0,1].includes(p.mode)) throw new Error(u1t('Во время прогрева камеры управление остаётся штатным.'))
  if (status.webhooks?.state!=='ready' || status.exception_manager?.exceptions?.length!==0) {
    throw new Error(u1t('Нет готового соединения с принтером'))
  }
  const current = (fan==='inner'?p.inner_fan:p.exhaust_fan).speed
  if (!Number.isFinite(current) || current<0 || current>1) throw new Error(u1t('Нет готового соединения с принтером'))
  if (p.mode===1 && fan==='exhaust' && (percent===0 || percent<current*100)) {
    const t = status['temperature_sensor cavity']?.temperature
    const desired = p.desired_chamber_temp
    const alarm = p.critical_chamber_temp
    if (typeof t!=='number' || !Number.isFinite(t) || !Number.isFinite(desired) || !Number.isFinite(alarm) ||
        t<=0 || t>=desired || desired>=alarm) throw new Error(u1t('Не подтверждены температурные защиты камеры.'))
  }
  const {data} = await http.post<{result:{state:string}}>('/printer/control/purifier',
    { fan, speed:percent },{timeout:4500})
  if (data.result?.state!=='success') throw new Error('Rejected')
}
