<template>
  <div class="printer-camera-launcher">
    <div v-if="inline" ref="preview" class="camera-preview">
      <button type="button" class="preview-open" :aria-label="$u1t('Камера принтера')" @click="tab = 0; opened = true">
        <img v-if="frameUrl && !failed" :src="frameUrl" alt="">
        <v-icon v-else>{{ failed ? refreshIcon : cameraIcon }}</v-icon>
        <span>{{ $u1t('Камера принтера') }}</span>
      </button>
      <button type="button" class="preview-light" :aria-label="$u1t('Освещение')" :aria-pressed="cameraState.light"
        :disabled="busy || !cameraState.token" @click="perform('light')">
        <v-icon size="20">{{ lightIcon }}</v-icon>
      </button>
      <small v-if="error" role="alert">{{ error }}</small>
    </div>
    <v-btn v-else icon outlined class="printer-camera-button" :title="$u1t('Камера принтера')" :aria-label="$u1t('Камера принтера')" :aria-expanded="opened" @click="opened = true"><v-icon size="26">{{ cameraIcon }}</v-icon></v-btn>
    <v-dialog v-model="opened" max-width="1100" scrollable content-class="u1-dialog u1-unified-dialog printer-camera-dialog">
      <v-card>
        <u1-dialog-close @close="opened = false" />
        <v-card-title>{{ $u1t('Камера принтера') }}</v-card-title>
        <v-card-text>
          <div class="camera-actions">
            <v-btn outlined :disabled="busy || !frameUrl" :loading="busy" @click="perform('capture')">{{ $u1t('Сделать фото') }}</v-btn>
            <v-btn outlined :color="cameraState.light ? 'primary' : undefined" :aria-pressed="cameraState.light" :disabled="busy" @click="perform('light')"><v-icon left>{{ lightIcon }}</v-icon>{{ $u1t('Освещение') }}</v-btn>
          </div>
          <v-switch :input-value="cameraState.finishPhoto" :disabled="busy" :label="$u1t('Фото в конце печати перед опусканием стола')" @change="perform('settings', { finishPhoto: $event })" />

          <v-alert v-if="error" dense type="error" dismissible @input="error = ''">{{ error }}</v-alert>
          <v-alert v-if="cameraState.lastError" dense type="warning">{{ $u1t('Не удалось сохранить автоматическое фото.') }}</v-alert>
          <v-tabs v-model="tab" class="mb-3 camera-tabs"><v-tab>{{ $u1t('Камера принтера') }}</v-tab><v-tab>{{ $u1t('Галерея') }} · {{ cameraState.photos.length }}</v-tab></v-tabs>
          <template v-if="tab === 0">
          <div v-if="loading" class="camera-loading"><v-progress-circular indeterminate size="24" /><span>{{ $u1t('Подключение к камере…') }}</span></div>
          <v-alert v-if="failed" type="warning" dense>{{ $u1t('Нет изображения с камеры. Повторное подключение…') }}</v-alert>
          <img v-if="opened && frameUrl" :src="frameUrl" :alt="$u1t('Камера принтера')" class="printer-camera-image">
          </template>
          <template v-else>
            <div class="camera-actions gallery-actions"><v-checkbox :input-value="allSelected" :indeterminate="selected.length > 0 && !allSelected" :label="$u1t('Выбрать всё')" hide-details :disabled="busy || !cameraState.photos.length" @change="selectAll" /><span>{{ selected.length }} / {{ cameraState.photos.length }}</span><v-btn outlined :disabled="busy || !selected.length" @click="download">{{ $u1t('Скачать выбранные') }}</v-btn><v-btn outlined color="error" :disabled="busy || !selected.length" @click="deletePhotos">{{ $u1t('Удалить') }}</v-btn><v-btn icon :title="$u1t('Обновить')" :aria-label="$u1t('Обновить')" :disabled="busy" @click="loadState"><v-icon>{{ refreshIcon }}</v-icon></v-btn></div>
            <p v-if="!cameraState.photos.length" class="mt-4">{{ $u1t('Фотографий пока нет.') }}</p>
            <div class="camera-gallery"><v-card v-for="photo in pagePhotos" :key="photo.id" outlined><button type="button" class="gallery-preview" :aria-label="photo.filename + ' · ' + date(photo.createdAt)" @click="previewPhoto = photo.id"><img :src="photoUrl(photo.id)" loading="lazy" :alt="date(photo.createdAt)"></button><v-checkbox :input-value="selected.includes(photo.id)" :label="date(photo.createdAt)" hide-details class="mx-3 my-2" @change="togglePhoto(photo.id, $event)" /><p class="mx-3 photo-filename">{{ photo.filename }}</p></v-card></div>
            <v-pagination v-if="pages > 1" v-model="page" :length="pages" :total-visible="5" class="mt-3" />
          </template>
        </v-card-text>
      </v-card>
    </v-dialog>
    <v-dialog :value="opened && !!previewPhoto" max-width="1100" content-class="u1-dialog u1-unified-dialog" @input="!$event && (previewPhoto = '')"><v-card><u1-dialog-close @close="previewPhoto = ''" /><v-card-title>{{ $u1t('Галерея') }}</v-card-title><v-card-text><img v-if="opened && previewPhoto" :src="photoUrl(previewPhoto)" :alt="$u1t('Камера принтера')" class="printer-camera-image"></v-card-text></v-card></v-dialog>
  </div>
</template>

<script lang="ts">
import Vue from 'vue'
import { validateCameraArchive } from '@/utils/cameraArchive'
import { mediaFetch } from '@/utils/b3Media'
import { pollWhileVisible } from '@/utils/u1Polling'
import { Component, Watch, Prop } from 'vue-property-decorator'
import { mdiCamera, mdiLightbulbOnOutline, mdiRefresh } from '@mdi/js'
import { u1t } from '@/plugins/i18n'

interface Photo { id: string; createdAt: number; source: string; filename: string }
interface TelegramState { enabled: boolean; tokenStored: boolean; chatId: string; status: string; controlEnabled?: boolean; controlAvailable?: boolean }
interface CameraState { token: string; light: boolean; finishPhoto: boolean; lastError: boolean; photos: Photo[]; telegram?: TelegramState }

@Component
export default class U1PrinterCamera extends Vue {
  @Prop({ type: Boolean, default: false }) readonly inline!: boolean
  inView = false
  observer: IntersectionObserver | null = null
  get wantsFrame () { return this.opened ? this.tab === 0 : this.inline && this.inView }
  mounted () {
    if (!this.inline) return
    this.observer = new IntersectionObserver(([entry]) => {
      this.inView = entry.isIntersecting
      this.syncPreview()
    })
    this.observer.observe(this.$refs.preview as Element)
    document.addEventListener('visibilitychange', this.syncPreview)
  }
  syncPreview () {
    // The gallery owns its requests until onTab, onOpened or beforeDestroy
    // stops them. Visibility changes only control the live preview.
    if (this.opened && this.tab !== 0) return
    if (document.hidden || !this.wantsFrame) { this.stop(); return }
    if (this.stopFrames) return
    this.error = ''
    void this.loadState()
    this.stopFrames = pollWhileVisible(() => this.refreshFrame(), () => this.failed ? 5000 : this.opened ? 1000 : 3000)
  }
  cameraIcon = mdiCamera
  lightIcon = mdiLightbulbOnOutline
  refreshIcon = mdiRefresh
  opened = false
  frameUrl = ''
  failed = false
  loading = false
  stopFrames: (() => void) | null = null
  controller: AbortController | null = null
  cameraState: CameraState = { token: '', light: false, finishPhoto: false, lastError: false, photos: [] }
  busy = false
  error = ''
  tab = 0
  selected: string[] = []
  previewPhoto = ''
  page = 1
  get pages () { return Math.max(1, Math.ceil(this.cameraState.photos.length / 20)) }
  get pagePhotos () { return this.cameraState.photos.slice((this.page - 1) * 20, this.page * 20) }
  get allSelected () { return this.cameraState.photos.length > 0 && this.selected.length === this.cameraState.photos.length }
  selectAll (enabled: boolean) { this.selected = enabled ? this.cameraState.photos.map(photo => photo.id) : [] }
  togglePhoto (id: string, enabled: boolean) { this.selected = enabled ? [...new Set([...this.selected, id])] : this.selected.filter(value => value !== id) }
  date (time: number) { return new Date(time * 1000).toLocaleString(this.$i18n.locale) }
  photoUrl (id: string) { return '/print-companion/camera/?action=photo&id=' + encodeURIComponent(id) }

  stateRetryAt = 0
  stateController: AbortController | null = null
  async loadState () {
    this.stateController?.abort()
    const controller = new AbortController()
    this.stateController = controller
    this.stateRetryAt = 0
    const timeout = window.setTimeout(() => controller.abort(), 10000)
    try {
      const response = await mediaFetch('/print-companion/camera/?action=state', {
        cache: 'no-store', credentials: 'same-origin', signal: controller.signal
      })
      if (!response.ok) throw new Error('Camera unavailable')
      const state = await response.json() as CameraState
      if (this.stateController !== controller) return
      if (controller.signal.aborted || typeof state.token !== 'string' || !state.token.trim() || !Array.isArray(state.photos)) throw new Error('Invalid camera state')
      this.cameraState = state
      this.error = ''
      this.selected = this.selected.filter(id => this.cameraState.photos.some(photo => photo.id === id))
      this.page = Math.min(this.page, this.pages)
      return true
    } catch {
      if (this.stateController !== controller) return
      this.error = u1t('Не удалось выполнить действие камеры.')
      this.cameraState.token = ''
      this.stateRetryAt = Date.now() + 10000
    } finally {
      window.clearTimeout(timeout)
      if (this.stateController === controller) this.stateController = null
    }
  }

  async request (action: string, payload: object, controller = new AbortController()) {
    // Recover before the first POST. A failed POST may already have taken effect.
    if (!this.cameraState.token || this.stateController) {
      if (!await this.loadState() || controller.signal.aborted) return
      // Refresh can prune the selection. Never silently delete or export a subset.
      if ('ids' in payload && Array.isArray(payload.ids)) {
        const selected = new Set(this.selected)
        if (payload.ids.length !== selected.size || payload.ids.some(id => !selected.has(id))) {
          this.error = u1t('Не удалось выполнить действие камеры.')
          return
        }
      }
    }
    const timeout = window.setTimeout(() => controller.abort(), 10000)
    const token = this.cameraState.token
    try {
      const response = await mediaFetch('/print-companion/camera/?action=' + encodeURIComponent(action), {
        method: 'POST', credentials: 'same-origin', signal: controller.signal,
        headers: { 'Content-Type': 'application/json', 'X-U1-Camera-Token': token },
        body: JSON.stringify(payload)
      })
      // Refresh a rotated camera token for the next click. Never replay a POST.
      if (action === 'download' && response.status === 403 && this.cameraState.token === token) await this.loadState()
      if (!response.ok) throw new Error('Camera action failed')
      return response
    } finally { window.clearTimeout(timeout) }
  }

  async perform (action: string, payload: object = {}) {
    if (this.busy) return
    this.busy = true; this.error = ''
    try {
      if (action === 'light') {
        // The printer or Telegram may have changed the lamp since the last frame.
        if (!await this.loadState()) return
        payload = { enabled: !this.cameraState.light }
      }
      if (!await this.request(action, payload)) return
      await this.loadState()
    } catch {
      // The command might have reached the printer. Reconcile without replaying it.
      await this.loadState()
      this.error = action.startsWith('telegram_') ? u1t('Не удалось подключить Telegram. Проверьте токен и нажмите Start в боте.') : u1t('Не удалось выполнить действие камеры.')
    } finally { this.busy = false }
  }

  downloadController: AbortController | null = null
  async readArchive (response: Response, controller: AbortController) {
    // A large archive may take minutes. Limit idle time, not total transfer time.
    const reader = response.body?.getReader()
    const idle = () => window.setTimeout(() => controller.abort(), 30000)
    let timeout = idle()
    try {
      if (!reader) return await response.blob()
      const parts: BlobPart[] = []
      while (true) {
        const { done, value } = await reader.read()
        if (done) return new Blob(parts, { type: 'application/zip' })
        if (!value.byteLength) continue
        parts.push(value)
        window.clearTimeout(timeout)
        timeout = idle()
      }
    } finally {
      window.clearTimeout(timeout)
      reader?.releaseLock()
    }
  }

  validateArchive (archive: Blob, ids: readonly string[], signal?: AbortSignal) {
    return validateCameraArchive(archive, ids, signal)
  }

  async download () {
    if (this.busy || !this.selected.length) return
    this.busy = true; this.error = ''
    const controller = new AbortController()
    this.downloadController = controller
    try {
      const ids = [...new Set(this.selected)]
      const response = await this.request('download', { ids }, controller)
      if (!response) return
      const archive = await this.readArchive(response, controller)
      await this.validateArchive(archive, ids, controller.signal)
      if (controller.signal.aborted) throw new Error('Download cancelled')
      const url = URL.createObjectURL(archive)
      const link = document.createElement('a'); link.href = url; link.download = 'U1-photos.zip'
      document.body.appendChild(link); link.click(); link.remove()
      window.setTimeout(() => URL.revokeObjectURL(url), 30000)
    } catch {
      if (this.downloadController === controller) this.error = u1t('Не удалось выполнить действие камеры.')
    } finally {
      this.downloadController = null
      this.busy = false
    }
  }

  async deletePhotos () { if (this.selected.length && window.confirm(u1t('Удалить выбранные фотографии?'))) await this.perform('delete', { ids: this.selected }) }

  @Watch('tab')
  onTab () {
    this.stop()
    if (!this.opened) return
    if (this.tab === 0) { this.loading = true; this.syncPreview() }
    else void this.loadState()
  }

  @Watch('opened')
  onOpened () {
    this.$emit('dialog', this.opened ? this.inline : null)
    this.onTab()
    if (!this.opened) { this.previewPhoto = ''; if (this.inline) this.syncPreview() }
  }

  async refreshFrame () {
    if (!this.wantsFrame || this.controller || (this.inline && document.hidden)) return
    const controller = new AbortController()
    this.controller = controller
    const timeout = window.setTimeout(() => controller.abort(), 10000)
    try {
      const response = await mediaFetch('/print-companion/camera/?action=snapshot&t=' + Date.now(), { cache: 'no-store', credentials: 'same-origin', signal: controller.signal })
      if (!response.ok || !response.headers.get('content-type')?.startsWith('image/')) throw new Error('Camera unavailable')
      const blob = await response.blob()
      if (!this.wantsFrame || controller.signal.aborted) return
      const previous = this.frameUrl
      this.frameUrl = URL.createObjectURL(blob)
      if (previous) URL.revokeObjectURL(previous)
      this.failed = false
      // Only retry state reads after the video connection recovers. Never replay a light command.
      if (this.stateRetryAt && Date.now() >= this.stateRetryAt && !this.busy) void this.loadState()
    } catch {
      if (this.wantsFrame && this.controller === controller) this.failed = true
    } finally {
      window.clearTimeout(timeout)
      if (this.controller === controller) {
        this.controller = null
        this.loading = false
      }
    }
  }

  stop () {
    this.downloadController?.abort()
    this.downloadController = null
    this.stateController?.abort()
    this.stateController = null
    this.stateRetryAt = 0
    this.stopFrames?.()
    this.stopFrames = null
    const controller = this.controller
    this.controller = null
    controller?.abort()
    if (this.frameUrl) URL.revokeObjectURL(this.frameUrl)
    this.frameUrl = ''
    this.loading = false
    this.failed = false
  }

  beforeDestroy () {
    if (this.opened) this.$emit('dialog', null)
    this.observer?.disconnect()
    document.removeEventListener('visibilitychange', this.syncPreview)
    this.stop()
  }
}
</script>

<style scoped>
.printer-camera-launcher { flex:0 0 auto }
.camera-preview { position:relative; height:100%; min-height:108px; border-radius:14px; overflow:hidden; background:#071321; border:1px solid #446077 }
.preview-open { position:absolute; inset:0; width:100%; color:#fff }
.preview-open img { width:100%; height:100%; object-fit:cover }
.preview-open span { position:absolute; bottom:0; left:0; right:0; padding:16px 8px 7px; text-align:left; font-size:11px; font-weight:600; background:linear-gradient(transparent,#000c) }
.preview-light { position:absolute; top:4px; right:4px; width:40px; height:40px; border-radius:50%; background:#051220ce; color:#fff }
.preview-light[aria-pressed=true] { color:#ffe176 }
.preview-light:disabled { opacity:.45 }
.preview-light .v-icon { color:inherit }
.camera-preview small { position:absolute; bottom:0; left:0; right:0; padding:5px; background:#561d22; pointer-events:none }
.printer-camera-button { width:44px !important;height:44px !important;min-width:44px !important;min-height:44px !important;border-radius:6px }
.printer-camera-image { display:block;width:100%;max-height:calc(100dvh - 280px);object-fit:contain;background:#000;border-radius:6px }
.camera-loading { display:flex;align-items:center;justify-content:center;gap:12px;padding:24px }
.camera-actions { display:flex;align-items:center;gap:8px;flex-wrap:wrap }
.gallery-actions { margin-bottom:16px }
.gallery-actions .v-input { margin:0;padding:0;flex:0 1 auto }
.camera-gallery { display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:12px }
.gallery-preview { display:block;width:100% }
.gallery-preview:focus-visible { outline:2px solid var(--u1-user-accent,#bbf928);outline-offset:-2px }
@media (max-width:600px) {
  .camera-actions .v-btn { min-height:44px;min-width:44px }
  .camera-tabs .v-tab { flex:1 1 50%; min-width:0; max-width:50%; padding:0 4px; white-space:normal; overflow-wrap:anywhere; text-transform:none; letter-spacing:normal; font-size:13px }
}
.camera-gallery img { width:100%;height:145px;object-fit:contain;display:block;background:#000;cursor:zoom-in }
.photo-filename { font-size:12px;overflow-wrap:anywhere;margin-bottom:8px }
</style>
