/** A single timer per visible panel. Never queue another tick behind a slow read. */
export function pollWhileVisible (
  refresh: () => void | Promise<unknown>,
  delay: number | (() => number),
  options: { immediate?: boolean; enabled?: () => boolean } = {}
): () => void {
  let timer: number | undefined
  let disposed = false
  let pending = false

  function clear () {
    if (timer !== undefined) window.clearTimeout(timer)
    timer = undefined
  }
  function schedule () {
    if (!disposed && !document.hidden) {
      timer = window.setTimeout(tick, typeof delay === 'number' ? delay : delay())
    }
  }
  async function tick (force = false) {
    clear()
    if (disposed || document.hidden || pending) return
    pending = true
    try {
      if (force || !options.enabled || options.enabled()) await refresh()
    } finally {
      pending = false
      schedule()
    }
  }
  let first = options.immediate !== false
  function visibility () {
    clear()
    if (!document.hidden) {
      void tick(first)
      first = false
    }
  }
  document.addEventListener('visibilitychange', visibility)
  if (first) visibility()
  else schedule()
  return () => {
    disposed = true
    clear()
    document.removeEventListener('visibilitychange', visibility)
  }
}
