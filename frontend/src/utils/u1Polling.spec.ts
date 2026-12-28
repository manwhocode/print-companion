import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { pollWhileVisible } from './u1Polling'

let hidden = false
let stop = () => {}
function visibility (value: boolean) {
  hidden = value
  document.dispatchEvent(new Event('visibilitychange'))
}

beforeEach(() => {
  vi.useFakeTimers()
  hidden = false
  vi.spyOn(document, 'hidden', 'get').mockImplementation(() => hidden)
})
afterEach(() => {
  stop()
  vi.restoreAllMocks()
  vi.useRealTimers()
})

it('stops network polls in hidden tabs and refreshes once on return', async () => {
  const refresh = vi.fn()
  stop = pollWhileVisible(refresh, 1500)
  await vi.advanceTimersByTimeAsync(3000)
  expect(refresh).toHaveBeenCalledTimes(3)
  visibility(true)
  await vi.advanceTimersByTimeAsync(60000)
  expect(refresh).toHaveBeenCalledTimes(3)
  visibility(false)
  expect(refresh).toHaveBeenCalledTimes(4)
})

it('never overlaps a slow poll or resurrects a disposed timer', async () => {
  let finish = () => {}
  const refresh = vi.fn(() => new Promise<void>(resolve => { finish = resolve }))
  stop = pollWhileVisible(refresh, 500)
  visibility(true)
  visibility(false)
  await vi.advanceTimersByTimeAsync(8000)
  stop()
  finish()
  visibility(false)
  await vi.advanceTimersByTimeAsync(5000)
  expect(refresh).toHaveBeenCalledTimes(1)
  expect(vi.getTimerCount()).toBe(0)
})

it('defers initial reads for closed dialogs and respects a changing interval', async () => {
  visibility(true)
  const refresh = vi.fn()
  let open = false
  stop = pollWhileVisible(refresh, () => open ? 500 : 3000, {
    immediate: false, enabled: () => open
  })
  visibility(false)
  await vi.advanceTimersByTimeAsync(3000)
  expect(refresh).not.toHaveBeenCalled()
  open = true
  await vi.advanceTimersByTimeAsync(3500)
  expect(refresh).toHaveBeenCalledTimes(2)
})
