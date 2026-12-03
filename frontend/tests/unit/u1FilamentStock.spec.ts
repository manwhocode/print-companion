import { beforeEach, describe, expect, it, vi } from 'vitest'
import Stock from '@/components/U1FilamentStock.vue'
import { readU1Item } from '@/utils/u1DataClient'
import keys from '@/locales/u1/keys.json'

vi.mock('@/utils/u1DataClient', () => ({ readU1Item: vi.fn(), u1DataRequest: vi.fn() }))
vi.mock('@/plugins/i18n', () => ({ default: { locale: 'en' }, u1t: (source: string) => source, getAllLocales: () => ['en'] }))

const spool = { id: 'one', name: 'Yellow roll', manufacturer: 'Snapmaker', material: 'ASA', hex: '#FFE800', grams: 1000, tare: 144, accountedGrams: 20 }
const response = (value: unknown) => ({ data: { result: { value } } })

describe('filament stock report', () => {
  beforeEach(() => vi.mocked(readU1Item).mockReset())

  it('uses net filament after recorded usage, keeps exhausted spools and supports metadata search', () => {
    const stock = new Stock()

    stock.inventory = { spools: [spool, { ...spool, id: 'two', name: 'Empty', grams: 0 }] as any, heads: ['one', null, 'one', null] }
    stock.totals = { one: 120, two: 200 }
    expect(stock.total).toBe(900)
    expect(stock.rows.find(row => row.id === 'one')).toMatchObject({ remaining: 900, heads: '1, 3' })
    expect(stock.rows.find(row => row.id === 'two')?.remaining).toBe(0)
    stock.search = 'snapmaker ASA FFE800 yellow'
    expect(stock.rows.map(row => row.id)).toEqual(['one'])
  })

  it('rereads both records on refresh and preserves the last report when a read fails', async () => {
    const stock = new Stock()

    vi.mocked(readU1Item).mockImplementation(async key => response(key.includes('inventory') ? { spools: [spool], heads: [] } : { totals: { one: 120 } }) as any)
    await stock.load()
    expect(stock.ready).toBe(true)
    expect(stock.total).toBe(900)
    await stock.load()
    expect(readU1Item).toHaveBeenCalledTimes(4)
    vi.mocked(readU1Item).mockImplementation(async () => { throw new Error('offline') })
    await stock.load()
    expect(stock.error).not.toBe('')
    vi.mocked(readU1Item).mockReset()
    expect(stock.total).toBe(900)
    expect(stock.loading).toBe(false)
  })

  it('sorts numeric weights and head numbers in both directions', () => {
    const stock = new Stock()
    stock.inventory = { spools: [spool, { ...spool, id: 'two', name: 'Another', grams: 90 }] as any, heads: ['two', 'one', null, null] }
    stock.sortBy('remaining')
    expect(stock.rows.map(row => row.id)).toEqual(['two', 'one'])
    stock.sortBy('remaining')
    expect(stock.rows.map(row => row.id)).toEqual(['one', 'two'])
    stock.sortBy('heads')
    expect(stock.rows.map(row => row.id)).toEqual(['two', 'one'])
    stock.sortBy('name')
    expect(stock.rows.map(row => row.name)).toEqual(['Another', 'Yellow roll'])
    stock.sortBy('name')
    expect(stock.rows.map(row => row.name)).toEqual(['Yellow roll', 'Another'])
  })

  it('has all report messages in every shipped language, preserving the total placeholder', () => {
    const catalogs = import.meta.glob('../../src/locales/u1/*.json', { eager: true, import: 'default' }) as Record<string, Record<string, string>>
    for (const [path, catalog] of Object.entries(catalogs)) {
      if (path.endsWith('/keys.json')) continue
      for (const source of ['Получить остатки', 'Остатки филамента', 'Остаток, г', 'Всего филамента: {p0} г', 'Не удалось загрузить остатки филамента.']) {
        const key = (keys as Record<string, string>)[source]
        expect(catalog[key], path + ': ' + source).toBeTruthy()
        if (source.includes('{p0}')) expect(catalog[key]).toContain('{p0}')
      }
    }
  })
})
