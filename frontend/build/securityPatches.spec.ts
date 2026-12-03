import { describe, expect, it } from 'vitest'
import { readFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import DOMPurify from 'dompurify'
import { patchVuetify } from './securityPatches'

const require = createRequire(import.meta.url)
describe('Vuetify compatibility security patches', () => {
  it('blocks nested and inherited prototype pollution while retaining normal preset merges', () => {
    const id = require.resolve('vuetify/lib/util/helpers.js')
    const result = patchVuetify(readFileSync(id, 'utf8'), id)!
    const body = result.slice(result.indexOf('export function mergeDeep(')).split('//# sourceMappingURL')[0]
    const functionBody = body.slice(0, body.indexOf('\nexport ', 1) < 0 ? undefined : body.indexOf('\nexport ', 1))
    const merge = new Function('isObject', functionBody.replace('export ', '') + ';return mergeDeep;')((v: unknown) => v !== null && typeof v === 'object')
    const input = JSON.parse('{"__proto__":{"polluted":true},"theme":{"constructor":{"prototype":{"polluted":true}},"dark":true}}')
    const resultPreset = merge({}, input)
    expect(({} as Record<string, unknown>).polluted).toBeUndefined()
    expect(resultPreset).toEqual({ theme: { dark: true } })
    // Recurse into an existing preset object too: this was the dangerous branch.
    expect(merge({ theme: {} }, input)).toEqual({ theme: { dark: true } })
    expect(merge({}, Object.create({ inherited: 'not a preset' }))).toEqual({})
  })

  it('sanitizes date title HTML and preserves line breaks', () => {
    const id = require.resolve('vuetify/lib/components/VDatePicker/VDatePickerTitle.js')
    const result = patchVuetify(readFileSync(id, 'utf8'), id)!
    const expression = result.match(/innerHTML: (DOMPurify\.sanitize\([^\n]+\))/)![1]
    const render = new Function('DOMPurify', 'return ' + expression)
    const title = render.call({ date: '<img src=x onerror=alert(1)>Nov<br onclick=alert(1)>29' }, DOMPurify)
    expect(title).toBe('Nov<br>29')
  })

  it('fails closed on an unreviewed upstream module shape', () => {
    expect(() => patchVuetify('changed', '/node_modules/vuetify/lib/util/helpers.js')).toThrow()
    expect(() => patchVuetify('changed', '/node_modules/vuetify/lib/components/VDatePicker/VDatePickerTitle.js')).toThrow()
  })
})
