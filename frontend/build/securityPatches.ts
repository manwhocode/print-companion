import type { Plugin } from 'vite'

// Vuetify 2 has no upstream fixes for these two advisories. Keep the compatible
// UI API, patch the actual modules during builds, and fail if their shape changes.
export function patchVuetify (code: string, id: string): string | null {
  const file = id.replace(/\\/g, '/').split('?')[0]
  if (file.endsWith('/vuetify/lib/util/helpers.js')) {
    const unsafe = 'export function mergeDeep(source = {}, target = {}) {\n  for (const key in target) {'
    if (!code.includes(unsafe)) throw new Error('Review Vuetify mergeDeep security patch after dependency change')
    return code.replace(unsafe, 'export function mergeDeep(source = {}, target = {}) {\n  for (const key of Object.keys(target)) {\n    if (key === "__proto__" || key === "constructor" || key === "prototype") continue;')
      .replace('const sourceProperty = source[key];', 'const sourceProperty = Object.prototype.hasOwnProperty.call(source, key) ? source[key] : undefined;')
      .replace('const targetProperty = target[key];', 'const targetProperty = target[key];\n    if (isObject(targetProperty) && !Array.isArray(targetProperty) && !isObject(sourceProperty)) { source[key] = mergeDeep({}, targetProperty); continue; }')
  }
  if (file.endsWith('/vuetify/lib/components/VDatePicker/VDatePickerTitle.js')) {
    const unsafe = "innerHTML: this.date || '&nbsp;'"
    if (!code.includes(unsafe)) throw new Error('Review Vuetify date title security patch after dependency change')
    return "import DOMPurify from 'dompurify';\n" + code.replace(unsafe,
      "innerHTML: DOMPurify.sanitize(this.date || '&nbsp;', { ALLOWED_TAGS: ['br'], ALLOWED_ATTR: [] })")
  }
  return null
}

export default function securityPatches (): Plugin {
  const applied = new Set<string>()
  return {
    name: 'print-companion-security-patches',
    enforce: 'pre',
    transform (code, id) {
      const patched = patchVuetify(code, id)
      if (patched !== null) applied.add(id.replace(/\\/g, '/').split('?')[0])
      return patched === null ? null : { code: patched, map: null }
    },
    buildEnd (error) {
      if (!error && ![...applied].some(id => id.endsWith('/vuetify/lib/util/helpers.js'))) {
        throw new Error('Vuetify security patch was not applied to the production build')
      }
    }
  }
}
