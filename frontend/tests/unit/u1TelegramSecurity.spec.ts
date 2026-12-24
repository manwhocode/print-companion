import { afterEach, describe, expect, it, vi } from 'vitest'
import Telegram from '@/components/U1TelegramSettings.vue'

vi.mock('@/api/httpClientActions', () => ({httpClientActions:{post:vi.fn()}}))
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
    const fetch = vi.fn().mockResolvedValue({ ok: true, status: 200,
      json: async () => ({ ok:true, challenge:'a'.repeat(64), token:'b'.repeat(64), value:{} })
    })
    vi.stubGlobal('fetch', fetch)
    vi.stubGlobal('location', {protocol:'https:'})
    vi.stubGlobal('isSecureContext', true)
    const settings = new Telegram()
    await settings.request('telegram_settings', { botToken: 'test-secret' })
    expect(fetch).toHaveBeenCalledTimes(3)
    expect(JSON.stringify(fetch.mock.calls.slice(0,2))).not.toContain('test-secret')
    expect(fetch).toHaveBeenLastCalledWith('/print-companion/api/', expect.objectContaining({
      method: 'POST', credentials: 'same-origin', redirect:'error', cache:'no-store',
      headers: expect.objectContaining({ 'X-Companion-Action':'integration', 'X-Companion-Session':'b'.repeat(64) }),
      body: JSON.stringify({action:'telegram_settings', payload:{botToken:'test-secret'}})
    }))
    settings.$destroy()
  })
})
