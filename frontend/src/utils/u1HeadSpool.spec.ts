import { expect, it } from 'vitest'
import { assignedHeadSpool, headReviewPreset, readHeadManufacturers, rememberHeadManufacturer, restoredHeadManufacturer } from './u1HeadSpool'

const spool = { id: 'asa-yellow', name: 'ASA Yellow', material: 'ASA', hex: '#FFE800', manufacturer: 'Snapmaker' }
const head = { ...spool, loaded: true, liveMaterial: 'ASA', liveHex: '#FFE800' }
const inventory = { heads: [spool.id, null, null, null], spools: [spool] }

it('restores the manufacturer from the explicitly assigned ASA spool after a page reload', () => {
  expect(assignedHeadSpool({ ...head, manufacturer: '' }, 0, inventory)?.manufacturer).toBe('Snapmaker')
  const otherBrand = { ...spool, manufacturer: 'Polymaker' }
  expect(assignedHeadSpool(head, 0, { ...inventory, spools: [otherBrand] })?.manufacturer).toBe('Polymaker')
})

it('keeps the physical spool when unchanged head settings are reapplied', () => {
  expect(headReviewPreset(head, null, spool).spoolId).toBe(spool.id)
})

it('keeps a manually selected manufacturer across a full reload without inventing a spool binding', () => {
  localStorage.clear()
  rememberHeadManufacturer(localStorage, 'printer-a', 0, head)
  const saved = readHeadManufacturers(localStorage, 'printer-a')[0]
  expect(restoredHeadManufacturer({ ...head, manufacturer: '' }, undefined, saved)).toBe('Snapmaker')
  expect(headReviewPreset(head, null).spoolId).toBeUndefined()
  expect(readHeadManufacturers(localStorage, 'printer-b')[0]).toBeNull()
  expect(restoredHeadManufacturer({ ...head, manufacturer: '', liveHex: '#FFFFFF' }, undefined, saved)).toBe('')
  expect(restoredHeadManufacturer({ ...head, loaded: false }, undefined, saved)).toBe('')
})

it('uses the physical spool manufacturer over a manual cached label and tolerates corrupt storage', () => {
  localStorage.setItem('broken', '{')
  expect(readHeadManufacturers(localStorage, 'broken')).toEqual([null, null, null, null])
  expect(restoredHeadManufacturer(head, { ...spool, manufacturer: 'Polymaker' }, { ...head, manufacturer: 'eSUN' })).toBe('Polymaker')
})

it('does not infer a binding from matching ASA colors or from an unloaded head', () => {
  expect(assignedHeadSpool(head, 1, inventory)).toBeUndefined()
  expect(assignedHeadSpool({ ...head, loaded: false }, 0, inventory)).toBeUndefined()
  expect(assignedHeadSpool({ ...head, liveHex: '#53565A' }, 0, inventory)).toBeUndefined()
  expect(headReviewPreset(head, null).spoolId).toBeUndefined()
})

it('uses a newly chosen spool and clears an old binding when its material data were edited', () => {
  const choice = { ...spool, spoolId: 'another-yellow' }
  expect(headReviewPreset(head, choice, spool).spoolId).toBe(choice.spoolId)
  expect(headReviewPreset({ ...head, hex: '#FFFFFF' }, choice, spool).spoolId).toBeUndefined()
  expect(headReviewPreset({ ...head, manufacturer: 'eSUN' }, null, spool).spoolId).toBeUndefined()
})
