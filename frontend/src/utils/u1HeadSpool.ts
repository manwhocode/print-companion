import type { FilamentPreset } from './u1Filament'
import type { NfcPreset } from './nfcFilament'

interface Spool extends FilamentPreset { id: string; name: string }
interface Inventory<T extends Spool> { heads: (string | null)[]; spools: T[] }
interface Head extends FilamentPreset { loaded: boolean; liveMaterial: string; liveHex: string }
interface HeadManufacturer { material: string; hex: string; manufacturer: string }

export function readHeadManufacturers (storage: Pick<Storage, 'getItem'>, key: string): (HeadManufacturer | null)[] {
  try {
    const value: unknown = JSON.parse(storage.getItem(key) || 'null')
    return Array.from({ length: 4 }, (_, slot) => {
      const item = Array.isArray(value) ? value[slot] : null
      return item && typeof item.material === 'string' && /^#[0-9A-F]{6}$/i.test(item.hex) &&
        typeof item.manufacturer === 'string' && item.manufacturer.length <= 80 ? item : null
    })
  } catch { return [null, null, null, null] }
}

export function rememberHeadManufacturer (storage: Pick<Storage, 'getItem' | 'setItem'>, key: string, slot: number, preset: FilamentPreset) {
  if (!Number.isInteger(slot) || slot < 0 || slot > 3) return
  const values = readHeadManufacturers(storage, key)
  values[slot] = { material: preset.material, hex: preset.hex.toUpperCase(), manufacturer: (preset.manufacturer || '').trim().slice(0, 80) }
  storage.setItem(key, JSON.stringify(values))
}

export function restoredHeadManufacturer (head: Head, spool?: Spool, saved?: HeadManufacturer | null): string {
  if (!head.loaded) return ''
  if (spool) return spool.manufacturer || ''
  return saved && saved.material === head.liveMaterial && saved.hex.toUpperCase() === head.liveHex.toUpperCase()
    ? saved.manufacturer : head.manufacturer || ''
}

export function assignedHeadSpool<T extends Spool> (head: Head, slot: number, inventory?: Inventory<T> | null): T | undefined {
  return head.loaded ? inventory?.spools.find(spool => spool.id === inventory.heads[slot] &&
    spool.material === head.liveMaterial && spool.hex.toUpperCase() === head.liveHex.toUpperCase()) : undefined
}

export function matchesHeadPreset (preset: FilamentPreset, head: FilamentPreset) {
  return preset.material === head.material && preset.hex.toUpperCase() === head.hex.toUpperCase() &&
    (preset.manufacturer || '') === (head.manufacturer || '')
}

// Applying unchanged head settings must retain the explicit physical-spool binding.
// Never infer a physical spool merely from its color: several spools can share it.
export function headReviewPreset (head: Head, choice: NfcPreset | null, assigned?: Spool): NfcPreset {
  if (choice && matchesHeadPreset(choice, head)) return choice
  if (assigned && matchesHeadPreset(assigned, head)) return { ...assigned, spoolId: assigned.id }
  return head
}
