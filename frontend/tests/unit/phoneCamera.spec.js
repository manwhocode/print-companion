import { afterEach, expect, it, vi } from 'vitest'
import { Blob as NodeBlob } from 'node:buffer'
import U1PrinterCamera from '@/components/U1PrinterCamera.vue'
import { mediaFetch } from '@/utils/b3Media'

vi.mock('@/utils/b3Media', () => ({ mediaFetch: vi.fn() }))
it.each([true, false])('pins the gallery to its original mount while open, inline=%s', async inline => {
  const vm = new U1PrinterCamera({ propsData: { inline } })
  vm.loadState = vi.fn()
  const placement = vi.fn()
  vm.$on('dialog', placement)
  vm.tab = 1
  vm.opened = true
  await vm.$nextTick()
  expect(placement).toHaveBeenLastCalledWith(inline)
  vm.opened = false
  await vm.$nextTick()
  expect(placement).toHaveBeenLastCalledWith(null)
  vm.$destroy()
})
afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
  vi.useRealTimers()
  mediaFetch.mockReset()
})

it.each(['stall', 'close', 'error'])('releases the gallery during ZIP transfer on %s', async mode => {
  vi.useFakeTimers()
  const vm = new U1PrinterCamera()
  vm.cameraState.token = 'valid'
  vm.selected = ['a']
  mediaFetch.mockImplementationOnce(async (url, opts) => ({
    ok: true, blob: () => new Promise((resolve, reject) => {
      if (mode === 'error') reject(Error('offline'))
      opts.signal.addEventListener('abort', () => reject(Error('aborted')))
    })
  }))
  const download = vm.download()
  await vi.advanceTimersByTimeAsync(100)
  if (mode === 'close') vm.stop()
  await vi.advanceTimersByTimeAsync(mode === 'close' ? 100 : 120000)
  expect(vm.busy).toBe(false)
  await download
  expect(mediaFetch).toHaveBeenCalledTimes(1)
  expect(!!vm.error).toBe(mode !== 'close')
  vm.$destroy()
})

// ZIP_STORED, one entry named U1-a.jpg.
const zip = Uint8Array.from(atob('UEsDBBQAAAAAAAAAIQARzYLtBAAAAAQAAAAIAAAAVTEtYS5qcGdhYmNkUEsBAhQAFAAAAAAAAAAhABHNgu0EAAAABAAAAAgAAAAAAAAAAAAAAIABAAAAAFUxLWEuanBnUEsFBgAAAAABAAEANgAAACoAAAAAAA=='), c => c.charCodeAt(0))

// Same file, streamed by Python zipfile with a trailing data descriptor.
const streamed = Uint8Array.from(atob('UEsDBBQACAAAAAAAIQAAAAAAAAAAAAAAAAAIAAAAVTEtYS5qcGdhYmNkUEsHCBHNgu0EAAAABAAAAFBLAQIUABQACAAAAAAAIQARzYLtBAAAAAQAAAAIAAAAAAAAAAAAAACAAQAAAABVMS1hLmpwZ1BLBQYAAAAAAQABADYAAAA6AAAAAAA='), c => c.charCodeAt(0))

it.each([['fixed',zip],['streamed',streamed]])('accepts a complete %s ZIP and rejects every truncated prefix', async (_, bytes) => {
  const vm = new U1PrinterCamera()
  await vm.validateArchive(new NodeBlob([bytes]), ['a'])
  for (let i=0; i<bytes.length; i++) {
    await expect(vm.validateArchive(new NodeBlob([bytes.slice(0,i)]), ['a'])).rejects.toThrow()
  }
  vm.$destroy()
})

it.each([0,6,8,14,26,30,38,42,46,50,54,58,74,78,100])('does not save a ZIP with damaged byte %i', async index => {
  const vm = new U1PrinterCamera()
  vm.cameraState.token = 'valid'
  vm.selected = ['a']
  const bytes = streamed.slice()
  bytes[index] ^= 255
  vi.stubGlobal('URL', {createObjectURL:vi.fn()})
  mediaFetch.mockResolvedValueOnce({ok:true, blob:async () => new NodeBlob([bytes])})
  await vm.download()
  expect(URL.createObjectURL).not.toHaveBeenCalled()
  expect(vm.error).toBeTruthy()
  expect(vm.busy).toBe(false)
  vm.$destroy()
})

it('cancels while validating without saving or reporting an error', async () => {
  const vm = new U1PrinterCamera()
  vm.cameraState.token = 'valid'
  vm.selected = ['a']
  vi.stubGlobal('URL', {createObjectURL:vi.fn()})
  mediaFetch.mockResolvedValueOnce({ok:true,blob:async()=>new NodeBlob([streamed])})
  const validate = vm.validateArchive.bind(vm)
  vi.spyOn(vm,'validateArchive').mockImplementation((...args) => {
    vm.stop()
    return validate(...args)
  })
  await vm.download()
  expect(vm.validateArchive).toHaveBeenCalledOnce()
  expect(URL.createObjectURL).not.toHaveBeenCalled()
  expect(vm.error).toBe('')
  expect(vm.busy).toBe(false)
  vm.$destroy()
})

it.each(['truncated', 'missing photo', 'invalid directory'])('rejects a ZIP with %s before saving', async mode => {
  const vm = new U1PrinterCamera()
  vm.cameraState.token = 'valid'
  vm.selected = mode === 'missing photo' ? ['a', 'b'] : ['a']
  const bytes = mode === 'truncated' ? zip.slice(0, -1) : zip.slice()
  if (mode === 'invalid directory') bytes[42] = 0
  vi.stubGlobal('URL', {createObjectURL:vi.fn()})
  mediaFetch.mockResolvedValueOnce({ok:true, blob:async () => new NodeBlob([bytes])})
  await vm.download()
  expect(URL.createObjectURL).not.toHaveBeenCalled()
  expect(vm.error).toBeTruthy()
  expect(vm.busy).toBe(false)
  vm.$destroy()
})

it.each(['capture', 'settings', 'delete', 'download'])('recovers state before the first %s POST after an outage', async action => {
  const vm = new U1PrinterCamera()
  vm.cameraState.token = 'old'
  vm.selected = ['a']
  const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
  vi.stubGlobal('URL', { createObjectURL: vi.fn(() => 'blob:test'), revokeObjectURL: vi.fn() })
  mediaFetch.mockResolvedValueOnce({ ok: false, status: 503 })
  await vm.loadState()
  expect(vm.cameraState.token).toBe('')
  mediaFetch.mockImplementation(async url => url.endsWith('action=state')
    ? { ok: true, json: async () => ({ token: 'new', photos: [{ id: 'a' }] }) }
    : { ok: true, blob: async () => new NodeBlob([zip]) })
  if (action === 'download') await vm.download()
  else await vm.perform(action, action === 'delete' ? { ids: vm.selected } : action === 'settings' ? { finishPhoto: true } : {})
  const posts = mediaFetch.mock.calls.filter(([, opts]) => opts.method === 'POST')
  expect(posts).toHaveLength(1)
  expect(posts[0][0]).toContain('action=' + action)
  expect(posts[0][1].headers['X-U1-Camera-Token']).toBe('new')
  expect(click).toHaveBeenCalledTimes(action === 'download' ? 1 : 0)
  expect(vm.error).toBe('')
  expect(vm.busy).toBe(false)
  vm.$destroy()
})

for (const action of ['delete', 'download']) {
  it.each(['offline', 'missing photo', 'close', 'invalid token'])('does not send ' + action + ' after recovery with %s', async mode => {
    const vm = new U1PrinterCamera()
    vm.selected = ['a', 'b']
    mediaFetch.mockImplementationOnce(async () => {
      if (mode === 'offline') throw Error('offline')
      if (mode === 'close') vm.stop()
      const photos = mode === 'missing photo' ? [{ id: 'a' }] : [{ id: 'a' }, { id: 'b' }]
      return { ok: true, json: async () => ({ token: mode === 'invalid token' ? ' ' : 'new', photos }) }
    })
    if (action === 'download') await vm.download()
    else await vm.perform('delete', { ids: vm.selected })
    expect(mediaFetch).toHaveBeenCalledTimes(1)
    expect(mediaFetch.mock.calls[0][0]).toContain('action=state')
    expect(vm.busy).toBe(false)
    expect(!!vm.error).toBe(mode !== 'close')
    if (mode === 'missing photo') expect(vm.selected).toEqual(['a'])
    vm.$destroy()
  })
}

it.each([false,true])('refreshes an expired gallery token without replay, switching tabs=%s', async switching => {
  const vm = new U1PrinterCamera()
  if (switching) vm.tab = 1
  vm.cameraState.token = 'old'
  vm.selected = ['a']
  mediaFetch.mockResolvedValueOnce({ok:false, status:403})
    .mockResolvedValueOnce({ok:true, json:async () => ({token:'new',photos:[{id:'a'}]})})
    .mockResolvedValueOnce({ok:false, status:503})
  await vm.download()
  expect(mediaFetch).toHaveBeenCalledTimes(2)
  expect(vm.busy).toBe(false)
  await vm.download()
  expect(mediaFetch.mock.calls[2][1].headers['X-U1-Camera-Token']).toBe('new')
  vm.$destroy()
})

it('ignores a late 403 when a newer camera session is already loaded', async () => {
  const vm = new U1PrinterCamera()
  vm.selected = ['a']
  vm.cameraState.token = 'old'
  mediaFetch.mockImplementationOnce(async () => {
    vm.cameraState.token = 'new'
    return {ok:false,status:403}
  })
  await vm.download()
  expect(vm.cameraState.token).toBe('new')
  expect(mediaFetch).toHaveBeenCalledTimes(1)
  expect(vm.busy).toBe(false)
  vm.$destroy()
})

it('keeps a slow ZIP download alive while data arrives, then releases the gallery', async () => {
  vi.useFakeTimers()
  vi.stubGlobal('Blob', NodeBlob)
  const vm = new U1PrinterCamera()
  vm.cameraState.token = 'valid'
  vm.selected = ['a']
  const click = vi.spyOn(HTMLAnchorElement.prototype,'click').mockImplementation(() => {})
  const create = vi.fn(() => 'blob:zip')
  vi.stubGlobal('URL', {createObjectURL:create, revokeObjectURL:vi.fn()})
  let start = 0
  mediaFetch.mockImplementationOnce(async (url,opts) => ({
    ok:true,body:{getReader:() => ({
      read:async () => {
        await new Promise(resolve => window.setTimeout(resolve,8000))
        if (opts.signal.aborted) throw Error('timeout')
        if (start >= zip.length) return {done:true}
        const value = zip.slice(start, start + 32)
        start += value.length
        return {done:false,value}
      },
      releaseLock:vi.fn()
    })}
  }))
  const download = vm.download()
  await vi.advanceTimersByTimeAsync(41000)
  await download
  expect(vm.busy).toBe(false)
  expect(vm.error).toBe('')
  expect(create.mock.calls[0][0].size).toBe(zip.length)
  expect(click).toHaveBeenCalledTimes(1)
  vm.$destroy()
})

it.each(['enter', 'leave', 'hidden', 'close', 'tab'])('handles preview %s during an open gallery download', async mode => {
  vi.useFakeTimers()
  const hidden = vi.spyOn(document, 'hidden', 'get').mockReturnValue(false)
  const vm = new U1PrinterCamera({ propsData: { inline: true } })
  mediaFetch.mockResolvedValue({ok:true,json:async()=>({token:'token',photos:[{id:'a'}]})})
  vm.tab = 1
  vm.opened = true
  await vi.advanceTimersByTimeAsync(1)
  vm.selected = ['a']
  vm.inView = mode === 'leave'
  vi.stubGlobal('URL', {createObjectURL:vi.fn(()=>'blob:test'),revokeObjectURL:vi.fn()})
  const click = vi.spyOn(HTMLAnchorElement.prototype,'click').mockImplementation(()=>{})
  let release
  const body = new Promise(resolve => { release = resolve })
  mediaFetch.mockResolvedValueOnce({ok:true,blob:()=>body})
  const pending = vm.download()
  await vi.advanceTimersByTimeAsync(1)
  const signal = vm.downloadController.signal
  if (mode === 'close') vm.opened = false
  else if (mode === 'tab') vm.tab = 0
  else {
    hidden.mockReturnValue(mode === 'hidden')
    vm.inView = mode === 'enter'
    vm.syncPreview()
  }
  await vm.$nextTick()
  release(new NodeBlob([streamed]))
  await pending
  const cancelled = mode === 'close' || mode === 'tab'
  expect(signal.aborted).toBe(cancelled)
  expect(click).toHaveBeenCalledTimes(cancelled ? 0 : 1)
  expect(vm.busy).toBe(false)
  expect(vm.error).toBe('')
  vm.$destroy()
})

it('keeps the normal camera button idle until opened', async () => {
  const vm = new U1PrinterCamera()
  await vm.refreshFrame()
  expect(mediaFetch).not.toHaveBeenCalled()
  vm.$destroy()
})

it('stops preview requests off screen and on a hidden tab without changing the light', () => {
  vi.useFakeTimers()
  const vm = new U1PrinterCamera({ propsData: { inline: true } })
  const hidden = vi.spyOn(document, 'hidden', 'get').mockReturnValue(false)
  mediaFetch.mockImplementation(() => new Promise(() => {}))
  vm.inView = true
  vm.syncPreview()
  const first = vm.controller.signal
  expect(first.aborted).toBe(false)
  vm.inView = false
  vm.syncPreview()
  expect(first.aborted).toBe(true)
  vm.inView = true
  vm.syncPreview()
  const second = vm.controller.signal
  hidden.mockReturnValue(true)
  vm.syncPreview()
  expect(second.aborted).toBe(true)
  expect(mediaFetch.mock.calls.every(([, options]) => !options.method)).toBe(true)
  vm.$destroy()
})

it.each(['error', 'timeout'])('recovers the light token after a state read %s without sending a command', async mode => {
  vi.useFakeTimers()
  vi.spyOn(document,'hidden','get').mockReturnValue(false)
  const vm=new U1PrinterCamera({propsData:{inline:true}})
  vm.inView=true
  let reads=0
  mediaFetch.mockImplementation(async (url, opts)=>{
    if(url.includes('action=state')){
      if(++reads===1) {
        if(mode==='error') throw Error('offline')
        return new Promise((resolve,reject)=>opts.signal?.addEventListener('abort',()=>reject(Error('timeout'))))
      }
      return {ok:true,json:async()=>({token:'restored',photos:[]})}
    }
    return {ok:true,headers:{get:()=> 'image/jpeg'},blob:async()=>new Blob()}
  })
  vi.stubGlobal('URL',class extends URL {static createObjectURL(){return 'blob:test'} static revokeObjectURL(){}})
  try {
    vm.syncPreview()
    await vi.advanceTimersByTimeAsync(61000)
    expect(vm.cameraState.token).toBe('restored')
    expect(vm.error).toBe('')
    expect(reads).toBe(2)
    expect(mediaFetch.mock.calls.every(([, options])=>!options.method)).toBe(true)
  } finally { vm.$destroy(); vi.unstubAllGlobals() }
})

it.each(['restart','external','timeout','expired'])('reconciles light state on %s without replaying POST', async mode => {
  vi.useFakeTimers()
  const vm = new U1PrinterCamera()
  vm.cameraState.token = 'first'
  let token = mode === 'restart' ? 'second' : 'first'
  let light = mode === 'external'
  const sent = []
  mediaFetch.mockImplementation(async (url, opts) => {
    if (url.includes('action=state')) return {ok:true, json:async () => ({token, light, photos:[]})}
    sent.push([opts.headers['X-U1-Camera-Token'], JSON.parse(opts.body).enabled])
    if (mode === 'timeout') return new Promise((resolve, reject) => {
      opts.signal?.addEventListener('abort', () => reject(Error('timeout')))
    })
    if (mode === 'expired') { token = 'third'; return {ok:false, status:403} }
    light = !light
    return {ok:true}
  })
  try {
    const operation = vm.perform('light')
    await vi.advanceTimersByTimeAsync(15000)
    expect(vm.busy).toBe(false)
    await operation
    expect(sent).toEqual([[mode === 'restart' ? 'second' : 'first', mode !== 'external']])
    expect(vm.cameraState.token).toBe(token)
    expect(vm.cameraState.light).toBe(light)
    expect(!!vm.error).toBe(['timeout','expired'].includes(mode))
  } finally { vm.$destroy() }
})

it('discards late state responses after reopening the camera', async () => {
  const vm = new U1PrinterCamera()
  let respond
  mediaFetch.mockImplementationOnce(() => new Promise(resolve => { respond = resolve }))
  const first = vm.loadState()
  vm.stop()
  mediaFetch.mockResolvedValueOnce({ ok: true, json: async () => ({ token: 'new', photos: [] }) })
  await vm.loadState()
  respond({ ok: true, json: async () => ({ token: 'old', photos: [] }) })
  await first
  expect(vm.cameraState.token).toBe('new')
  expect(mediaFetch.mock.calls[0][1].signal.aborted).toBe(true)
  vm.$destroy()
})

it('releases the shared session after a stalled handshake without replaying the request', async () => {
  vi.useFakeTimers()
  const client = await import('@/utils/u1DataClient')
  const media = await vi.importActual('@/utils/b3Media')
  vi.spyOn(client, 'u1DataRequest').mockResolvedValue({ ticket:'ticket', proof:'proof' })
  const fetch = vi.fn()
    .mockImplementationOnce((url, opts) => new Promise((resolve,reject) => {
      opts.signal?.addEventListener('abort', () => reject(Error('timeout')))
    }))
    .mockResolvedValueOnce({ok:true,headers:{get:()=> 'proof'}})
    .mockResolvedValueOnce({ok:true})
  vi.stubGlobal('fetch', fetch)
  try {
    const url='/print-companion/camera/?action=state'
    const failed=media.mediaFetch(url,{}).then(()=>false,()=>true)
    await vi.advanceTimersByTimeAsync(15000)
    expect(fetch.mock.calls[0][1].signal?.aborted).toBe(true)
    expect(await failed).toBe(true)
    expect(fetch).toHaveBeenCalledTimes(1)
    expect((await media.mediaFetch(url,{})).ok).toBe(true)
    expect(fetch).toHaveBeenCalledTimes(3)
  } finally { vi.unstubAllGlobals() }
})

// Valid archives with the same number of entries can still contain the wrong photos.
const reversed = Uint8Array.from(atob('UEsDBBQAAAAAAAAAIQARzYLtBAAAAAQAAAAIAAAAVTEtYi5qcGdhYmNkUEsDBBQAAAAAAAAAIQARzYLtBAAAAAQAAAAIAAAAVTEtYS5qcGdhYmNkUEsBAhQAFAAAAAAAAAAhABHNgu0EAAAABAAAAAgAAAAAAAAAAAAAAIABAAAAAFUxLWIuanBnUEsBAhQAFAAAAAAAAAAhABHNgu0EAAAABAAAAAgAAAAAAAAAAAAAAIABKgAAAFUxLWEuanBnUEsFBgAAAAACAAIAbAAAAFQAAAAAAA=='), c => c.charCodeAt(0))
const repeated = Uint8Array.from(atob('UEsDBBQAAAAAAAAAIQARzYLtBAAAAAQAAAAIAAAAVTEtYS5qcGdhYmNkUEsDBBQAAAAAAAAAIQARzYLtBAAAAAQAAAAIAAAAVTEtYS5qcGdhYmNkUEsBAhQAFAAAAAAAAAAhABHNgu0EAAAABAAAAAgAAAAAAAAAAAAAAIABAAAAAFUxLWEuanBnUEsBAhQAFAAAAAAAAAAhABHNgu0EAAAABAAAAAgAAAAAAAAAAAAAAIABKgAAAFUxLWEuanBnUEsFBgAAAAACAAIAbAAAAFQAAAAAAA=='), c => c.charCodeAt(0))
it.each([
  ['same IDs in reverse order', reversed, ['a', 'b'], true],
  ['repeated entry', repeated, ['a', 'b'], false],
  ['different ID', zip, ['b'], false],
  ['matching streamed photo', streamed, ['a'], true]
])('checks the exact camera selection before saving / %s', async (_, bytes, ids, valid) => {
  const vm = new U1PrinterCamera()
  vm.cameraState.token = 'valid'
  vm.selected = ids
  const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
  vi.stubGlobal('URL', { createObjectURL: vi.fn(() => 'blob:test'), revokeObjectURL: vi.fn() })
  mediaFetch.mockResolvedValueOnce({ ok: true, blob: async () => new NodeBlob([bytes]) })
  await vm.download()
  expect(click).toHaveBeenCalledTimes(valid ? 1 : 0)
  expect(!!vm.error).toBe(!valid)
  expect(vm.busy).toBe(false)
  vm.$destroy()
})
