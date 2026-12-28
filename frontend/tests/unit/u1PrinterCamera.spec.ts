import { afterEach, describe, expect, it, vi } from 'vitest'
import Camera from '@/components/U1PrinterCamera.vue'

describe('printer camera popup', () => {
  afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); vi.useRealTimers() })

  it('does not request images when closed', async () => {
    const fetch = vi.fn()
    vi.stubGlobal('fetch', fetch)
    const camera = new Camera()
    await camera.refreshFrame()
    expect(fetch).not.toHaveBeenCalled()
  })

  it('aborts pending images, releases the image and cancels refresh on close', async () => {
    vi.useFakeTimers()
    vi.spyOn(document, 'hidden', 'get').mockReturnValue(false)
    const revoke = vi.fn()
    vi.stubGlobal('URL', { revokeObjectURL: revoke })
    const camera = new Camera({ propsData: { inline: true } })
    camera.inView = true
    vi.spyOn(camera, 'loadState').mockResolvedValue(true)
    const refresh = vi.spyOn(camera, 'refreshFrame').mockResolvedValue()
    camera.syncPreview()
    await vi.advanceTimersByTimeAsync(3100)
    expect(refresh).toHaveBeenCalledTimes(2)
    const controller = new AbortController()
    camera.controller = controller
    camera.frameUrl = 'blob:frame'
    camera.stop()
    expect(controller.signal.aborted).toBe(true)
    expect(revoke).toHaveBeenCalledWith('blob:frame')
    await vi.advanceTimersByTimeAsync(60000)
    expect(refresh).toHaveBeenCalledTimes(2)
    expect(camera.frameUrl).toBe('')
    camera.$destroy()
  })
})
