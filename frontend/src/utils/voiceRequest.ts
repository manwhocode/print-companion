import { mediaFetch } from '@/utils/b3Media'
export async function voiceRequest<T> (action: string, payload: unknown): Promise<T> {
  const url = '/print-companion/camera/?action='
  const info = await mediaFetch(url + 'session_state', {credentials:'same-origin'})
  if (!info.ok) throw new Error('Alexa connection unavailable')
  const {token} = await info.json() as {token:string}
  if (!token) throw new Error('Invalid session')
  const response = await mediaFetch(url + action, {method:'POST', credentials:'same-origin',
    headers:{'Content-Type':'application/json','X-U1-Camera-Token':token}, body:JSON.stringify(payload)})
  if (!response.ok) throw new Error('Alexa connection unavailable')
  return await response.json() as T
}
