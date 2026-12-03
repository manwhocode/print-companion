import { afterEach, describe, expect, it, vi } from 'vitest'
import Camera from '@/components/U1PrinterCamera.vue'

describe('printer camera popup', () => {
  afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks() })

  it('does not request images when closed', async () => {
    const fetch = vi.fn()
    vi.stubGlobal('fetch', fetch)
    const camera = new Camera()
    await camera.refreshFrame()
    expect(fetch).not.toHaveBeenCalled()
  })

  it('aborts pending images, releases the image and cancels refresh on close', () => {
    const revoke = vi.fn()
    vi.stubGlobal('URL', { revokeObjectURL: revoke })
    const camera = new Camera()
    const controller = new AbortController()
    camera.controller = controller
    camera.frameUrl = 'blob:frame'
    camera.timer = window.setTimeout(() => {}, 60000)
    camera.stop()
    expect(controller.signal.aborted).toBe(true)
    expect(revoke).toHaveBeenCalledWith('blob:frame')
    expect(camera.timer).toBeNull()
    expect(camera.frameUrl).toBe('')
  })
})
