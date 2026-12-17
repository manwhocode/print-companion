import { u1DataRequest } from '@/utils/u1DataClient'

const endpoint = '/print-companion/camera/'
let validUntil = 0
let pending: Promise<void> | null = null

async function openSession () {
  const grant = await u1DataRequest<{ticket:string; proof:string}>('camera_session', {}, 12000)
  const response = await fetch(endpoint + '?action=session', {
    method: 'POST', credentials: 'same-origin', cache: 'no-store', redirect: 'error',
    headers: { 'Content-Type': 'application/json', 'X-Companion-Ticket': grant.ticket }, body: '{}'
  })
  if (!response.ok || !grant.proof || response.headers.get('X-Companion-Proof') !== grant.proof) throw new Error('Camera authentication failed')
  validUntil = Date.now() + 840000
}

export async function mediaFetch (url: string, init: RequestInit) {
  if (!url.startsWith(endpoint + '?action=')) throw new Error('Invalid route')
  if (Date.now() >= validUntil) {
    if (!pending) pending = openSession().finally(() => { pending = null })
    await pending
  }
  const response = await fetch(url, { ...init, redirect: 'error', cache: 'no-store' })
  if (response.status === 403) validUntil = 0
  return response
}
