import type { TaskConfig } from './u1Filament'
import type { Cover } from './u1CoverFans'
import type { ProfileStatus } from './u1PrintControls'

type Stats = { state?: string; filename?: string; print_duration?: number; exception?: unknown }
export type HeadStatus = {
  print_stats: { state: string }
  print_task_config: TaskConfig
} & Partial<Record<'extruder' | 'extruder1' | 'extruder2' | 'extruder3', {pressure_advance?: number}>>

type Telemetry = Omit<Partial<HeadStatus>, 'print_stats'> & {
  print_stats?: Stats
  virtual_sdcard?: { progress?: number }
  purifier?: Cover
  u1_filament_profiles?: ProfileStatus
  webhooks?: {state?: string}
}
type Topic = 'reset' | 'connected' | 'newJob' | 'restart' | 'job' | 'progress' | 'profile' | 'fans' | 'heads' | 'pressure' | 'sensors'
type Listener = (changes: ReadonlySet<Topic>) => void
const jobFields: Record<string, string[]> = {
  print_stats: ['state', 'filename', 'exception'],
  webhooks: ['state'],
  pause_resume: ['is_paused'],
  machine_state_manager: ['main_state', 'action_code'],
  exception_manager: ['exceptions'],
  toolhead: ['homed_axes'],
  purifier: ['power_detected']
}
const feed = ['filament_type', 'filament_edit', 'filament_color_rgba', 'filament_exist', 'filament_vendor']
const hasAny = (fields: string[], patch: object) => fields.some(key => Object.prototype.hasOwnProperty.call(patch, key))
const activePrint = (state?: string) => state === 'printing' || state === 'paused'

/**
 * Follow the existing Fluidd subscription. One event per accepted Moonraker frame.
 * Values are for display only. Never use these records as permission to execute.
 */
export class PrinterStream {
  private listeners = new Set<Listener>()
  private lastFrame = -Infinity
  private data: Telemetry = {}
  // Lifecycle consumers must not pair a new state with the previous file (or vice versa).
  printPatch?: Readonly<Stats>
  private online = false
  private conditions = new Map<string,unknown>()
  session = 0

  get fresh () { return this.online && performance.now() - this.lastFrame < 8000 }
  get status (): Readonly<Telemetry> { return this.fresh ? this.data : {} }

  subscribe (fn: Listener) {
    this.listeners.add(fn)
    return () => { this.listeners.delete(fn) }
  }

  private notify (changes: Set<Topic>) {
    if (!changes.size) return
    for (const fn of this.listeners) {
      try { fn(changes) } catch (error) { console.error('Companion display update failed', error) }
    }
  }

  reset () {
    this.online = false
    this.conditions.clear()
    this.data = {}
    this.printPatch = undefined
    this.session++
    this.notify(new Set(['reset']))
  }

  start (snapshot: object) {
    if (this.online) this.reset()
    this.online = true
    this.data = {}
    this.update(snapshot, true)
  }

  update (frame: object, initial = false) {
    if (!this.online) return
    this.lastFrame = performance.now()
    this.printPatch = (frame as Telemetry).print_stats
    const changed = new Set<Topic>()
    const previous = this.data.print_stats
    if (initial) changed.add('connected')
    for (const [key, patch] of Object.entries(frame) as Array<[string, Record<string, unknown>]>) {
      if (!patch || typeof patch !== 'object') continue
      if (Object.prototype.hasOwnProperty.call(jobFields, key)) {
        for (const field of jobFields[key]) {
          if (!Object.prototype.hasOwnProperty.call(patch, field)) continue
          const id = key+'.'+field
          const raw = patch[field]
          const value = typeof raw === 'object' ? JSON.stringify(raw) : raw
          if (this.conditions.get(id) !== value) {
            changed.add('job')
            this.conditions.set(id, value)
          }
        }
      }
      if (key === 'print_stats') {
        const old = previous?.print_duration
        if (activePrint(previous?.state) && typeof old === 'number' && typeof patch.print_duration === 'number' && patch.print_duration < old) {
          changed.add('restart')
          changed.add('newJob')
        }
        changed.add('progress')
      } else if (key === 'virtual_sdcard') {
        changed.add('progress')
      } else if (key === 'purifier') {
        changed.add('fans')
      } else if (key === 'u1_filament_profiles') {
        if (!hasAny(['state','split_speed','capabilities'], patch)) continue
        changed.add('profile')
      } else if (key === 'print_task_config') {
        if (!hasAny(feed, patch)) continue
        changed.add('heads')
      } else if (/^extruder[123]?$/.test(key)) {
        if (!('pressure_advance' in patch)) continue
        changed.add('pressure')
      } else if (key !== 'webhooks') {
        if (/^filament_(motion_sensor|feed) /.test(key) || key === 'idle_timeout' && 'state' in patch) changed.add('sensors')
        continue
      }
      // Moonraker sends partial objects. A changed field (including an array or null)
      // replaces the entire previous field, not just the elements it contains.
      const objects = this.data as Record<string, object>
      objects[key] = {...objects[key], ...patch}
    }
    const stats = this.data.print_stats
    if (!initial && previous?.filename !== stats?.filename) changed.add('newJob')
    // A completed print's timer can reset several frames after the next start.
    const starting = !initial && !activePrint(previous?.state) && activePrint(stats?.state)
    if (starting || changed.has('newJob')) {
      if (stats && this.printPatch?.print_duration === undefined) delete stats.print_duration
      changed.add('job')
      if (!('virtual_sdcard' in frame)) delete this.data.virtual_sdcard
      if (!changed.has('profile')) delete this.data.u1_filament_profiles
    }
    this.notify(changed)
  }
}

export const printerStream = new PrinterStream()

export function displayProgress (
  current: { state:string; filename:string; progress:number; duration:number },
  live: Readonly<Telemetry>
) {
  const stats = live.print_stats
  if (!stats || stats.filename !== current.filename || stats.state !== current.state || !activePrint(stats.state)) return null
  const p = live.virtual_sdcard?.progress
  const t = stats.print_duration
  return {
    progress: typeof p === 'number' && Number.isFinite(p) && p >= 0 && p <= 1 ? p : current.progress,
    duration: typeof t === 'number' && Number.isFinite(t) && t >= 0 ? t : current.duration
  }
}
