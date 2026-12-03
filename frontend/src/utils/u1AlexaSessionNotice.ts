export interface AlexaSessionState { phase: string; sessionIssueId?: string | null }

export function showAlexaSessionNotice (state: AlexaSessionState | null, dismissed: string): boolean {
  return state?.phase === 'login_required' && !!state.sessionIssueId && state.sessionIssueId !== dismissed
}

export function dismissedAlexaSession (storage: Pick<Storage, 'getItem'>, key: string): string {
  try { return storage.getItem(key) || '' } catch { return '' }
}

export function dismissAlexaSession (storage: Pick<Storage, 'setItem'>, key: string, issue: string): void {
  try { storage.setItem(key, issue) } catch { /* Still close this notice for the current page. */ }
}
