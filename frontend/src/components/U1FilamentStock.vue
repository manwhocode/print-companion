<template>
  <div class="stock-launcher">
    <v-btn @click="open">{{ $u1t('Получить остатки') }}</v-btn>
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
              <th>{{ $u1t('Цвет') }} / HEX</th><th>{{ $u1t('Катушка') }}</th>
              <th>{{ $u1t('Производитель') }}</th><th>{{ $u1t('Материал') }}</th>
              <th class="text-right">{{ $u1t('Остаток, г') }}</th><th>{{ $u1t('Головка') }}</th>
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

interface StockInventory { spools: Spool[]; heads: (string | null)[] }

@Component
export default class U1FilamentStock extends Vue {
  opened = false
  loading = false
  ready = false
  error = ''
  search = ''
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
    })).sort((a, b) => [a.manufacturer, a.material, a.name].join(' ').localeCompare([b.manufacturer, b.material, b.name].join(' '), i18n.locale))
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
.stock-tools { display: flex; align-items: center; gap: 12px }
.stock-tools .v-input { min-width: 0 }
.stock-table { overflow-x: auto }
.stock-table :deep(table) { min-width: 680px }
.stock-color { white-space: nowrap; font-family: monospace }
.stock-color span { display: inline-block; width: 20px; height: 20px; border: 1px solid #999; border-radius: 50%; vertical-align: middle; margin-right: 8px }
.stock-weight { white-space: nowrap; font-variant-numeric: tabular-nums }
@media (max-width: 480px) { .stock-tools { flex-wrap: wrap } .stock-tools .v-input { flex-basis: 100% } }
</style>
