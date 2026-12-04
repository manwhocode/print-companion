<template>
  <div class="stock-launcher">
    <v-btn @click="open"><v-icon>$filamentSpool</v-icon>{{ $u1t('Получить остатки') }}</v-btn>
    <v-dialog v-model="opened" content-class="u1-dialog u1-unified-dialog" max-width="1000" scrollable>
      <v-card>
        <u1-dialog-close @close="opened = false" />
        <v-card-title>{{ $u1t('Остатки филамента') }}</v-card-title>
        <v-card-text>
          <v-alert v-if="error" type="error" dense>{{ error }}</v-alert>
          <div class="stock-tools">
            <v-text-field v-model="search" :label="$u1t('Найти катушку')" outlined dense clearable hide-details />
            <v-btn outlined :loading="loading" :disabled="loading" @click="load">{{ $u1t('Обновить') }}</v-btn>
          </div>
          <v-progress-linear v-if="loading" indeterminate class="my-3" />
          <p v-if="ready" class="mt-3">{{ $u1t('Всего филамента: {p0} г', { p0: grams(total) }) }}</p>
          <v-simple-table v-if="ready" class="stock-table">
            <thead><tr>
              <th v-for="column in columns" :key="column.key" :class="column.key === 'remaining' ? 'text-right' : ''" :aria-sort="sortKey === column.key ? (sortDescending ? 'descending' : 'ascending') : 'none'">
                <button type="button" class="stock-sort" @click="sortBy(column.key)">{{ column.label }} <span aria-hidden="true">{{ sortKey === column.key ? (sortDescending ? '▼' : '▲') : '↕' }}</span></button>
              </th>
            </tr></thead>
            <tbody>
              <tr v-for="row in rows" :key="row.id">
                <td class="stock-color"><span :style="{ backgroundColor: row.hex }" aria-hidden="true" />{{ row.hex }}</td>
                <td>{{ row.name }}</td><td>{{ row.manufacturer || '—' }}</td><td>{{ row.material }}</td>
                <td class="text-right stock-weight">{{ grams(row.remaining) }}</td><td>{{ row.heads || '—' }}</td>
              </tr>
              <tr v-if="!rows.length"><td colspan="6">{{ $u1t('Катушки не найдены. Попробуйте другое название.') }}</td></tr>
            </tbody>
          </v-simple-table>
        </v-card-text>
      </v-card>
    </v-dialog>
  </div>
</template>

<script lang="ts">
import Vue from 'vue'
import { Component } from 'vue-property-decorator'
import axios from 'axios'
import i18n, { u1t } from '@/plugins/i18n'
import { readU1Item } from '@/utils/u1DataClient'
import { remainingGrams, type Spool } from '@/components/U1SpoolInventory.vue'

type StockSortKey = 'hex' | 'name' | 'manufacturer' | 'material' | 'remaining' | 'heads'
interface StockInventory { spools: Spool[]; heads: (string | null)[] }

@Component
export default class U1FilamentStock extends Vue {
  opened = false
  loading = false
  ready = false
  error = ''
  search = ''
  sortKey: StockSortKey = 'manufacturer'
  sortDescending = false

  get columns () {
    return [
      { key: 'hex', label: u1t('Цвет') + ' / HEX' }, { key: 'name', label: u1t('Катушка') },
      { key: 'manufacturer', label: u1t('Производитель') }, { key: 'material', label: u1t('Материал') },
      { key: 'remaining', label: u1t('Остаток, г') }, { key: 'heads', label: u1t('Головка') }
    ] as { key: StockSortKey; label: string }[]
  }

  sortBy (key: StockSortKey) {
    this.sortDescending = this.sortKey === key ? !this.sortDescending : false
    this.sortKey = key
  }
  inventory: StockInventory = { spools: [], heads: [] }
  totals: Record<string, number> = {}

  grams (value: number) { return new Intl.NumberFormat(i18n.locale, { maximumFractionDigits: 3 }).format(value) }

  get rows () {
    const words = (this.search || '').trim().toLocaleLowerCase().split(/\s+/).filter(Boolean)
    return this.inventory.spools.filter(spool => {
      const text = [spool.name, spool.manufacturer, spool.material, spool.hex].join(' ').toLocaleLowerCase()
      return words.every(word => text.includes(word))
    }).map(spool => ({
      ...spool,
      remaining: remainingGrams(spool, this.totals),
      heads: this.inventory.heads.flatMap((id, index) => id === spool.id ? [index + 1] : []).join(', ')
    })).sort((a, b) => {
      const key = this.sortKey
      const comparison = key === 'remaining' ? a.remaining - b.remaining
        : key === 'heads' ? (Number(a.heads.split(',')[0]) || 99) - (Number(b.heads.split(',')[0]) || 99)
          : String(a[key] || '').localeCompare(String(b[key] || ''), i18n.locale, { numeric: true, sensitivity: 'base' })
      return (comparison || a.name.localeCompare(b.name, i18n.locale) || a.id.localeCompare(b.id)) * (this.sortDescending ? -1 : 1)
    })
  }

  get total () { return this.rows.reduce((sum, row) => sum + row.remaining, 0) }

  open () { this.search = ''; this.opened = true; void this.load() }

  async load () {
    if (this.loading) return
    this.loading = true
    this.error = ''
    try {
      const readOrEmpty = async <T,>(key: string, empty: T): Promise<T> => {
        try { return (await readU1Item<T>(key)).data.result.value } catch (error) {
          if (axios.isAxiosError(error) && error.response?.status === 404) return empty
          throw error
        }
      }
      const [inventory, usage] = await Promise.all([
        readOrEmpty<StockInventory>('u1_spool_inventory_v1', { spools: [], heads: [] }),
        readOrEmpty<{ totals: Record<string, number> }>('u1_spool_usage_v1', { totals: {} })
      ])
      if (!Array.isArray(inventory.spools) || !Array.isArray(inventory.heads) || !usage.totals) throw new Error('Invalid stock data')
      this.inventory = inventory
      this.totals = usage.totals
      this.ready = true
    } catch { this.error = u1t('Не удалось загрузить остатки филамента.') } finally { this.loading = false }
  }
}
</script>

<style scoped>
.stock-launcher { display: contents }
.stock-launcher > .v-btn { grid-column: 1 / -1; justify-self: start }
.stock-sort { width: 100%; text-align: inherit; color: inherit; font: inherit; font-weight: inherit; padding: 12px 0; cursor: pointer }
.stock-sort:focus-visible { outline: 2px solid currentColor; outline-offset: 3px }
.stock-sort span { margin-inline-start: 4px }
.stock-tools { display: flex; align-items: center; gap: 12px }
.stock-tools .v-input { min-width: 0 }
.stock-table { overflow-x: auto }
.stock-table :deep(table) { min-width: 680px }
.stock-color { white-space: nowrap; font-family: monospace }
.stock-color span { display: inline-block; width: 20px; height: 20px; border: 1px solid #999; border-radius: 50%; vertical-align: middle; margin-right: 8px }
.stock-weight { white-space: nowrap; font-variant-numeric: tabular-nums }
@media (max-width: 480px) { .stock-tools { flex-wrap: wrap } .stock-tools .v-input { flex-basis: 100% } }
</style>
