import Vue from 'vue'

export function flowCap (mode: string | null) { return mode === 'high_flow' ? 55 : 32 }

export function validProfile (mode: string | null, limit: unknown, temp: unknown) {
  return (mode === 'standard' || mode === 'high_flow') &&
    typeof limit === 'number' && limit >= 1 && limit <= flowCap(mode) &&
    typeof temp === 'number' && Number.isInteger(temp) && temp >= 150 && temp <= 300
}

// The manual controls use 0.1 steps. Preserve the exact calibrated value from storage.
export function validFlow (mode: string | null, limit: unknown, temp: unknown) {
  return validProfile(mode, limit, temp) && typeof limit === 'number' && Number.isInteger(limit * 10)
}

export interface TemporaryFlow {
  head: number
  id: string
  mode: 'standard' | 'high_flow'
  limit: number
  temp: number
  once: true
}

// A dashboard instance owns these drafts. No browser storage or inventory writes.
export class FlowSession {
  generation = 0
  rows: TemporaryFlow[] = []
  job: string | null = null
  filename = ''
  started = false
  active = false
  private awaitingStream = false

  constructor () {
    // Both the player and the head cards can receive this instance as a shallow prop.
    Vue.observable(this)
  }

  set (head: number, row?: TemporaryFlow) {
    this.rows = this.rows.filter(r => r.head !== head)
    if (row) this.rows.push(row)
  }

  observeSnapshot (state: string, job: string | null, filename: string, alreadyLive: boolean) {
    // The panel may be the first to identify a new print. Accept its matching
    // stream start once, without mistaking a later same-file restart for it.
    const first = !this.started || !this.filename
    const received = this.filename === filename && !this.awaitingStream
    this.observe(state, job, filename)
    if (alreadyLive) this.awaitingStream = false
    else if (first && this.started && filename) this.awaitingStream = !received
  }

  observeStream (state: string | undefined, filename: string | undefined, newJob: boolean) {
    // State, filename and the history ID may each arrive in a separate frame.
    const sameStart = this.awaitingStream && !!filename && (!this.filename || filename === this.filename)
    if (newJob && this.started && !sameStart) this.reset()
    if (filename && ((!state && !this.started) || sameStart)) {
      this.filename = filename
      this.awaitingStream = false
    }
    if (state) this.observe(state, null, filename)
    if (this.started && !this.filename) this.awaitingStream = true
  }

  observe (state: string, job: string | null, filename = '') {
    if (state === 'printing' || state === 'paused') {
      if ((this.started && filename && this.filename && filename !== this.filename) || (job && this.job && this.job !== job)) this.reset()
      this.started = true
      if (filename) this.filename = filename
      if (job) this.job = job
    } else {
      if (this.started || state === 'error') this.reset()
      else this.filename = ''
    }
  }

  reset () {
    this.generation++
    this.rows = []
    this.job = null
    this.filename = ''
    this.started = false
    this.awaitingStream = false
    this.active = false
  }
}
