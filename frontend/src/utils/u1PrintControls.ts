import { httpClientActions as http } from '@/api/httpClientActions'
import { SocketActions } from '@/api/socketActions'
import { Waits } from '@/globals'
import { u1t } from '@/plugins/i18n'
import { u1DataRequest } from './u1DataClient'

export type HeatZone='nozzle'|'bed'
type HeatInfo={target:number;min:number;max:number;head:number;locked:boolean}
export interface SplitSpeed { directControls?:boolean; heat?:{job?:string; nozzle?:HeatInfo; bed?:HeatInfo}; gain?:number; boost?:{head:number;limit:number}; job: string | null; printAvailable: boolean; travelAvailable: boolean; print: number; travel: number }

export type HeatAction = 'up' | 'down' | 'lock' | 'unlock'
export type ProfileStatus = { state?: string; split_speed?: SplitSpeed }

export function stockControls (profile?: ProfileStatus) {
  return document.documentElement.dataset.companion === 'bespok3d' &&
    profile?.state === 'unsupported' && !profile?.split_speed
}

async function directAdjust (payload: Record<string, unknown>) {
  const {data} = await http.post<{result:{state:string;speed?:SplitSpeed}}>(
    '/printer/control/print_companion', payload, {timeout:4500})
  if (data.result?.state !== 'success' || !data.result.speed) {
    throw new Error(u1t('Дождитесь завершения штатной операции принтера.'))
  }
  return data.result.speed
}

// Transport selection is made before sending. A timeout must never replay a command.
export async function adjustHeat (profile: SplitSpeed, zone: HeatZone, op: HeatAction) {
  const heat = profile.heat
  const v = heat?.[zone]
  const job = heat?.job
  if (!v || !job || !/^[a-f0-9]{24}$/.test(job)) throw new Error('Invalid job')
  const locked = Number(v.locked)
  const delta = op === 'up' ? 1 : op === 'down' ? -1 : 0
  let status: SplitSpeed | undefined
  if (profile.directControls) {
    status = await directAdjust({mode:'heat',job,zone,head:v.head,from:v.target,locked,action:op})
  } else {
    const command = 'PC_PRINT_HEAT JOB='+job+' ZONE='+zone+' HEAD='+v.head+' FROM='+v.target+' LOCKED='+locked+' ACTION='+op
    await SocketActions.printerGcodeScript(command, {wait:Waits.onSetSpeed})
    const response = await http.get<{result:{status:{u1_filament_profiles?:ProfileStatus}}}>(
      '/printer/objects/query?u1_filament_profiles=state,split_speed')
    status = response.data.result.status.u1_filament_profiles?.split_speed
  }
  const next = status?.heat?.[zone]
  if (!next || status?.heat?.job !== job || next.head !== v.head || next.target !== v.target+delta ||
      next.locked !== (delta ? v.locked : op==='lock')) throw new Error('Unconfirmed heat change')
  return status
}

export async function adjustSpeed (
  profile: SplitSpeed | null, stock: boolean, currentJob: string | null | undefined,
  mode: 'print' | 'travel', previous: number | null, direction: -1 | 1
) {
  const delta = direction * 10
  if (stock) {
    await u1DataRequest('print_player_action', {
      action: mode === 'travel' ? 'stock_flow' : 'stock_speed', currentJob, previous, delta
    })
    return
  }
  const job = profile?.job
  if (!job || !/^[a-f0-9]{24}$/.test(job)) throw new Error('Invalid job')
  if (profile.directControls) return directAdjust({mode,job,previous,delta})
  await SocketActions.printerGcodeScript('PC_ADJUST_PRINT_SPEED MODE='+mode+' DELTA='+delta+' JOB='+job, {wait:Waits.onSetSpeed})
}
