import { describe, expect, it } from 'vitest'
import { dismissedAlexaSession, dismissAlexaSession, showAlexaSessionNotice } from './u1AlexaSessionNotice'

describe('Alexa session expiry notice', () => {
  it('keeps dismissal after a page reload and shows the next expired session', () => {
    const values = new Map<string, string>()
    const storage = { getItem: (key: string) => values.get(key) || null, setItem: (key: string, value: string) => { values.set(key, value) } }
    const key = 'printer-1'
    const expired = { phase: 'login_required', sessionIssueId: 'one' }
    expect(showAlexaSessionNotice(expired, '')).toBe(true)
    dismissAlexaSession(storage, key, 'one')
    expect(showAlexaSessionNotice(expired, dismissedAlexaSession(storage, key))).toBe(false)
    expect(showAlexaSessionNotice({ ...expired, sessionIssueId: 'two' }, dismissedAlexaSession(storage, key))).toBe(true)
    expect(showAlexaSessionNotice(expired, dismissedAlexaSession(storage, 'printer-2'))).toBe(true)
  })
  it('does not confuse a service outage or an incomplete login with expiry', () => {
    for (const phase of ['offline', 'connecting', 'awaiting_login', 'connected', 'disconnected']) {
      expect(showAlexaSessionNotice({ phase, sessionIssueId: 'one' }, '')).toBe(false)
    }
    expect(showAlexaSessionNotice(null, '')).toBe(false)
    expect(showAlexaSessionNotice({ phase: 'login_required' }, '')).toBe(false)
  })
})
