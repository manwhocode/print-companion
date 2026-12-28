import { SocketActions } from '@/api/socketActions'
import { Waits } from '@/globals'
/** Shared Companion entry point for Moonraker, the local RPC and live telemetry. */
import { httpClientActions as http } from '@/api/httpClientActions'
import { printerStream, type HeadStatus } from './u1Live'
import type { CalibrationStatus } from './u1CalibrationRun'
import type { ProfileStatus, SplitSpeed } from './u1PrintControls'
import type { TaskConfig } from './u1Filament'
import type { CoverStatus } from './u1CoverFans'
import { invalidateReads } from './u1DataClient'

export { readU1Item, u1DataRequest } from './u1DataClient'
export { printerStream }

const calibrationObjects = [
  'webhooks', 'print_stats', 'idle_timeout', 'machine_state_manager', 'exception_manager',
  'print_task_config', 'extruder', 'extruder1', 'extruder2', 'extruder3',
  'filament_feed left', 'filament_feed right',
  ...[0,1,2,3].map(i => 'filament_motion_sensor e' + i + '_filament')
].map(encodeURIComponent).join('&')

// Always re-read preconditions. Neither the live feed nor an earlier request
// can authorize a write, even if a panel already shows the same values.
async function query<T> (objects: string, timeout = 10000): Promise<T> {
  const session = printerStream.session
  const {data} = await http.get<{result:{status:T}}>('/printer/objects/query?' + objects, { timeout })
  if (printerStream.session !== session) throw new Error('Printer connection changed')
  return data.result.status
}

const files = new Map<string,Promise<unknown>>()
function invalidateFileReads () { files.clear() }
printerStream.subscribe(changes => {
  if (changes.has('reset') || changes.has('connected')) invalidateFileReads()
})

function sharedFile<T> (path:string, fresh = false):Promise<T> {
  const old = !fresh && files.get(path)
  if (old) return old as Promise<T>
  const session = printerStream.session
  const pending = http.get<{result:T}>(path, {timeout:30000}).then(({data}) => {
    if (session !== printerStream.session) throw new Error('Printer connection changed')
    return data.result
  }).finally(() => { if (files.get(path) === pending) files.delete(path) })
  // A fresh ETA read must not replace the ordinary in-flight read for this path.
  if (!fresh) files.set(path, pending)
  return pending
}

async function command<T> (path:string, payload:unknown, timeout:number) {
  invalidateReads()
  const session = printerStream.session
  try {
    const {data} = await http.post<{result:T}>(path, payload, {timeout})
    if (session !== printerStream.session) throw new Error('Printer connection changed')
    return data.result
  } finally {
    invalidateReads()
  }
}

export const printerApi = {
  restart: () => SocketActions.printerRestart(),
  adjustScript: (script:string) => SocketActions.printerGcodeScript(script, {wait:Waits.onSetSpeed}),
  heads: () => query<HeadStatus>('print_stats&print_task_config&extruder&extruder1&extruder2&extruder3'),
  headMaterials: () => query<{print_task_config:TaskConfig}>('print_task_config=filament_type,filament_color_rgba,filament_exist'),
  calibration: () => query<CalibrationStatus>(calibrationObjects),
  job: () => query<{print_stats:{state:string}}>('print_stats'),
  idle: () => query<{print_stats:{state:string};idle_timeout:{state:string}}>('print_stats&idle_timeout'),
  async pressure (slot:number) {
    if (!Number.isInteger(slot) || slot < 0 || slot > 3) throw new Error('Invalid head')
    const key = slot === 0 ? 'extruder' : 'extruder' + slot
    const status = await query<Record<string,{pressure_advance?:number}>>(key)
    return status[key]?.pressure_advance
  },
  profiles: <T = ProfileStatus>(controlsOnly = false) =>
    query<{u1_filament_profiles?:T}>('u1_filament_profiles' + (controlsOnly ? '=state,split_speed' : '')),
  cover: () => query<CoverStatus>('purifier&temperature_sensor%20cavity=temperature&webhooks=state&exception_manager=exceptions', 3500),
  fan: (fan:'inner'|'exhaust', speed:number) =>
    command<{state:string}>('/printer/control/purifier', {fan,speed}, 4500),
  adjust: (payload: Record<string,unknown>) =>
    command<{state:string;speed?:SplitSpeed}>('/printer/control/print_companion', payload, 4500),
  filamentScript: (script:string) => command<unknown>('/printer/gcode/script', {script}, 30000),
  async history<T> () {
    const session = printerStream.session
    const {data} = await http.get<{result:{jobs:T[]}}>('/server/history/list?limit=50&order=desc', {timeout:6000})
    if (session !== printerStream.session) throw new Error('Printer connection changed')
    return data.result.jobs
  },
  async files (includeShort = false) {
    const paths = await sharedFile<{path:string}[]>('/server/files/list?root=gcodes')
    const filter = includeShort ? /\.(gcode|gco|g)$/i : /\.gcode$/i
    return paths.map(item => item.path).filter(path => filter.test(path))
  },
  metadata: <T = {estimated_time?:number}>(filename:string, { fresh = false } = {}) =>
    sharedFile<T>('/server/files/metadata?filename=' + encodeURIComponent(filename), fresh)
}
