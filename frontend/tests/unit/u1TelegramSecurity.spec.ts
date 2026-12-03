import { afterEach, describe, expect, it, vi } from 'vitest'
import Telegram from '@/components/U1TelegramSettings.vue'

vi.mock('@/plugins/i18n', () => ({ u1t: (source: string) => source }))

describe('Telegram secret transport', () => {
  afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks() })

  it('refuses HTTP before sending a bot token', async () => {
    const fetch = vi.fn()
    vi.stubGlobal('fetch', fetch)
    const settings = new Telegram()
    vi.spyOn(settings, 'secureContext', 'get').mockReturnValue(false)
    await expect(settings.request('telegram_settings', { botToken: 'test-secret' })).rejects.toThrow('HTTPS required')
    expect(fetch).not.toHaveBeenCalled()
  })

  it('uses the dedicated HTTPS gateway rather than the stock webcam route', async () => {
    const fetch = vi.fn().mockResolvedValue({ ok: true })
    vi.stubGlobal('fetch', fetch)
    const settings = new Telegram()
    vi.spyOn(settings, 'secureContext', 'get').mockReturnValue(true)
    settings.cameraState.token = 'camera-capability'
    await settings.request('telegram_settings', { botToken: 'test-secret' })
    expect(fetch).toHaveBeenCalledWith('/u1-camera/?action=telegram_settings', expect.objectContaining({
      method: 'POST', credentials: 'same-origin', headers: expect.objectContaining({ 'X-U1-Camera-Token': 'camera-capability' })
    }))
  })
})
