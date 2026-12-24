import { afterEach, expect, it, vi } from 'vitest'
import { mergeCatalog, paletteFor, snapmakerCatalog } from '@/utils/snapmakerCatalog'
import Library from '@/components/U1FilamentLibrary.vue'
import { u1DataRequest } from '@/utils/u1PrinterApi'

vi.mock('@/utils/u1DataClient', () => ({ u1DataRequest: vi.fn() }))
afterEach(() => { vi.useRealTimers(); u1DataRequest.mockReset() })

const row = { id: '999999', handle: 'snapspeed-pla-filament', name: 'PLA', color: 'Stellar', material: 'PLA', hex: ['#AA0099'] }
it.each([['US','us'], ['AU','au'], ['CA','shop'], ['JP','shop'], ['GB','shop'], ['NCI','shop'], ['GLOBAL','shop']])('isolates %s products and links', async (region, subdomain) => {
  const vm = new Library()
  vm.onlyNew = true
  vm.catalogSearch = 'old'
  u1DataRequest.mockResolvedValueOnce({ region, busy: false, failed: false, updated: 1, rows: [row], retryAfter: 0 })
  await vm.loadCatalog(false, region)
  expect(u1DataRequest.mock.calls[0][1]).toEqual({ action: 'select', region })
  expect(vm.region).toBe(region)
  expect(vm.visibleCatalog).toHaveLength(1)
  expect(vm.visibleCatalog[0].variants).toHaveLength(1)
  expect(vm.shopUrl(vm.catalog[0].url)).toBe('https://' + subdomain + '.snapmaker.com/products/' + row.handle)
  expect(vm.storeUrl).toContain(subdomain + '.snapmaker.com/collections/')
  const product = new URL(vm.productUrl(vm.catalog[0].url, row.id))
  expect(product.searchParams.get('variant')).toBe(subdomain === 'shop' ? row.id : null)
  expect(paletteFor(vm.catalog).map(c => c.id)).toEqual([row.id])
  expect(paletteFor([])).toEqual([])
  vm.$destroy()
})
it('clears EU results while loading a different store and keeps the selected region after a failure', async () => {
  vi.useFakeTimers()
  const vm = new Library()
  u1DataRequest.mockResolvedValueOnce({ busy: true, region: 'AU' }).mockResolvedValueOnce({
    region: 'AU', busy: false, failed: true, updated: 0, rows: [], retryAfter: 15
  })
  await vm.loadCatalog(false, 'AU')
  expect(vm.catalog).toEqual([])
  await vi.advanceTimersByTimeAsync(1500)
  expect(vm.region).toBe('AU')
  expect(vm.catalogError).toBe(true)
  expect(vm.catalogCount).toBe(0)
  expect(vm.storeUrl).toContain('au.snapmaker.com')
  vm.$destroy()
})
it('merges by Shopify variant, preserving bundles, manual colors and the offline catalog', () => {
  const before = JSON.stringify(snapmakerCatalog)
  const { catalog, addedIds } = mergeCatalog([row, row, { ...row, id: '46217784262795', hex: [''] },
    { ...row, id: '998', handle: 'new-pla-filament', hex: ['#000000', '#FFFFFF'] },
    { ...row, id: '997', handle: '../path' }])
  expect(addedIds.size).toBe(2)
  expect(paletteFor(catalog).filter(c => c.id === row.id)).toHaveLength(1)
  expect(paletteFor(catalog).find(c => c.id === '46217784262795').hex).toBe('#FFC0CB')
  expect(catalog.at(-1).variants[0]).toEqual(['998', 'Stellar', '#000000', '#FFFFFF'])
  expect(catalog.filter(f => f.fullSpectrum)).toEqual(snapmakerCatalog.filter(f => f.fullSpectrum))
  expect(JSON.stringify(snapmakerCatalog)).toBe(before)
})

it('refreshes only on request, polls locally and never saves to My colors automatically', async () => {
  vi.useFakeTimers()
  const vm = new Library()
  vm.entries = [{ id: 'mine', name: 'Custom' }]
  vm.persist = vi.fn()
  u1DataRequest.mockResolvedValueOnce({ busy: true }).mockResolvedValueOnce({
    busy: false, failed: false, updated: 1, rows: [row], retryAfter: 0
  })
  await vm.loadCatalog(true)
  await vm.loadCatalog(true)
  await vi.advanceTimersByTimeAsync(1500)
  expect(u1DataRequest.mock.calls.map(args => args[1])).toEqual([{ action: 'refresh' }, {}])
  expect(vm.catalogAddedCount).toBe(1)
  vm.onlyNew = true
  expect(vm.visibleCatalog.flatMap(f => f.variants.map(v => v[0]))).toEqual([row.id])
  expect(vm.entries[0].name).toBe('Custom')
  expect(vm.persist).not.toHaveBeenCalled()
  u1DataRequest.mockRejectedValueOnce(Error('offline'))
  await vm.loadCatalog(true)
  expect(vm.catalogError).toBe(true)
  expect(vm.catalogAddedCount).toBe(1)
  vm.$destroy()
})
