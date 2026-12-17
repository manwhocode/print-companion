<template>
  <div class="printer-camera-launcher">
    <v-btn icon outlined class="printer-camera-button" :title="$u1t('Камера принтера')" :aria-label="$u1t('Камера принтера')" :aria-expanded="opened" @click="opened = true"><v-icon size="26">{{ cameraIcon }}</v-icon></v-btn>
    <v-dialog v-model="opened" max-width="1100" scrollable content-class="u1-dialog u1-unified-dialog printer-camera-dialog">
      <v-card>
        <u1-dialog-close @close="opened = false" />
        <v-card-title>{{ $u1t('Камера принтера') }}</v-card-title>
        <v-card-text>
          <div class="camera-actions">
            <v-btn outlined :disabled="busy || !frameUrl" :loading="busy" @click="perform('capture')">{{ $u1t('Сделать фото') }}</v-btn>
            <v-btn outlined :color="cameraState.light ? 'primary' : undefined" :aria-pressed="cameraState.light" :disabled="busy" @click="perform('light', { enabled: !cameraState.light })"><v-icon left>{{ lightIcon }}</v-icon>{{ $u1t('Освещение') }}</v-btn>
          </div>
          <v-switch :input-value="cameraState.finishPhoto" :disabled="busy" :label="$u1t('Фото в конце печати перед опусканием стола')" @change="perform('settings', { finishPhoto: $event })" />

          <v-alert v-if="error" dense type="error" dismissible @input="error = ''">{{ error }}</v-alert>
          <v-alert v-if="cameraState.lastError" dense type="warning">{{ $u1t('Не удалось сохранить автоматическое фото.') }}</v-alert>
          <v-tabs v-model="tab" class="mb-3"><v-tab>{{ $u1t('Камера принтера') }}</v-tab><v-tab>{{ $u1t('Галерея') }} · {{ cameraState.photos.length }}</v-tab></v-tabs>
          <template v-if="tab === 0">
          <div v-if="loading" class="camera-loading"><v-progress-circular indeterminate size="24" /><span>{{ $u1t('Подключение к камере…') }}</span></div>
          <v-alert v-if="failed" type="warning" dense>{{ $u1t('Нет изображения с камеры. Повторное подключение…') }}</v-alert>
          <img v-if="opened && frameUrl" :src="frameUrl" :alt="$u1t('Камера принтера')" class="printer-camera-image">
          </template>
          <template v-else>
            <div class="camera-actions gallery-actions"><v-checkbox :input-value="allSelected" :indeterminate="selected.length > 0 && !allSelected" :label="$u1t('Выбрать всё')" hide-details :disabled="busy || !cameraState.photos.length" @change="selectAll" /><span>{{ selected.length }} / {{ cameraState.photos.length }}</span><v-btn outlined :disabled="busy || !selected.length" @click="download">{{ $u1t('Скачать выбранные') }}</v-btn><v-btn outlined color="error" :disabled="busy || !selected.length" @click="deletePhotos">{{ $u1t('Удалить') }}</v-btn><v-btn icon :title="$u1t('Обновить')" :aria-label="$u1t('Обновить')" :disabled="busy" @click="loadState"><v-icon>{{ refreshIcon }}</v-icon></v-btn></div>
            <p v-if="!cameraState.photos.length" class="mt-4">{{ $u1t('Фотографий пока нет.') }}</p>
            <div class="camera-gallery"><v-card v-for="photo in pagePhotos" :key="photo.id" outlined><img :src="photoUrl(photo.id)" loading="lazy" :alt="date(photo.createdAt)" @click="previewPhoto = photo.id"><v-checkbox :input-value="selected.includes(photo.id)" :label="date(photo.createdAt)" hide-details class="mx-3 my-2" @change="togglePhoto(photo.id, $event)" /><p class="mx-3 photo-filename">{{ photo.filename }}</p></v-card></div>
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
import { mediaFetch } from '@/utils/b3Media'
import { Component, Watch } from 'vue-property-decorator'
import { mdiCamera, mdiLightbulbOnOutline, mdiRefresh } from '@mdi/js'
import { u1t } from '@/plugins/i18n'

interface Photo { id: string; createdAt: number; source: string; filename: string }
interface TelegramState { enabled: boolean; tokenStored: boolean; chatId: string; status: string; controlEnabled?: boolean; controlAvailable?: boolean }
interface CameraState { token: string; light: boolean; finishPhoto: boolean; lastError: boolean; photos: Photo[]; telegram?: TelegramState }

@Component
export default class U1PrinterCamera extends Vue {
  cameraIcon = mdiCamera
  lightIcon = mdiLightbulbOnOutline
  refreshIcon = mdiRefresh
  opened = false
  frameUrl = ''
  failed = false
  loading = false
  timer: number | null = null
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

  async loadState () {
    try {
      const response = await mediaFetch('/print-companion/camera/?action=state', { cache: 'no-store', credentials: 'same-origin' })
      if (!response.ok) throw new Error('Camera unavailable')
      this.cameraState = await response.json() as CameraState
      this.selected = this.selected.filter(id => this.cameraState.photos.some(photo => photo.id === id))
      this.page = Math.min(this.page, this.pages)
    } catch { this.error = u1t('Не удалось выполнить действие камеры.') }
  }

  async request (action: string, payload: object) {
    const response = await mediaFetch('/print-companion/camera/?action=' + encodeURIComponent(action), { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json', 'X-U1-Camera-Token': this.cameraState.token }, body: JSON.stringify(payload) })
    if (!response.ok) throw new Error('Camera action failed')
    return response
  }

  async perform (action: string, payload: object = {}) {
    if (this.busy) return
    this.busy = true; this.error = ''
    try { await this.request(action, payload); await this.loadState() } catch { this.error = action.startsWith('telegram_') ? u1t('Не удалось подключить Telegram. Проверьте токен и нажмите Start в боте.') : u1t('Не удалось выполнить действие камеры.') } finally { this.busy = false }
  }

  async download () {
    if (this.busy || !this.selected.length) return
    this.busy = true; this.error = ''
    try {
      const response = await this.request('download', { ids: this.selected })
      const url = URL.createObjectURL(await response.blob())
      const link = document.createElement('a'); link.href = url; link.download = 'U1-photos.zip'
      document.body.appendChild(link); link.click(); link.remove()
      window.setTimeout(() => URL.revokeObjectURL(url), 30000)
    } catch { this.error = u1t('Не удалось выполнить действие камеры.') } finally { this.busy = false }
  }

  async deletePhotos () { if (this.selected.length && window.confirm(u1t('Удалить выбранные фотографии?'))) await this.perform('delete', { ids: this.selected }) }

  @Watch('tab')
  onTab () {
    this.stop()
    if (!this.opened) return
    if (this.tab === 0) { this.loading = true; void this.refreshFrame() } else void this.loadState()
  }

  @Watch('opened')
  onOpened () {
    if (this.opened) { this.error = ''; void this.loadState(); if (this.tab === 0) { this.loading = true; this.failed = false; void this.refreshFrame() } } else { this.stop(); this.previewPhoto = '' }
  }

  async refreshFrame () {
    if (!this.opened || this.tab !== 0 || this.controller) return
    const controller = new AbortController()
    this.controller = controller
    const timeout = window.setTimeout(() => controller.abort(), 10000)
    try {
      const response = await mediaFetch('/print-companion/camera/?action=snapshot&t=' + Date.now(), { cache: 'no-store', credentials: 'same-origin', signal: controller.signal })
      if (!response.ok || !response.headers.get('content-type')?.startsWith('image/')) throw new Error('Camera unavailable')
      const blob = await response.blob()
      if (!this.opened || this.tab !== 0 || controller.signal.aborted) return
      const previous = this.frameUrl
      this.frameUrl = URL.createObjectURL(blob)
      if (previous) URL.revokeObjectURL(previous)
      this.failed = false
    } catch {
      if (this.opened && this.controller === controller) this.failed = true
    } finally {
      window.clearTimeout(timeout)
      if (this.controller === controller) {
        this.controller = null
        this.loading = false
        if (this.opened && this.tab === 0) this.timer = window.setTimeout(() => { this.timer = null; void this.refreshFrame() }, this.failed ? 3000 : 1000)
      }
    }
  }

  stop () {
    if (this.timer !== null) window.clearTimeout(this.timer)
    this.timer = null
    const controller = this.controller
    this.controller = null
    controller?.abort()
    if (this.frameUrl) URL.revokeObjectURL(this.frameUrl)
    this.frameUrl = ''
    this.loading = false
    this.failed = false
  }

  beforeDestroy () { this.stop() }
}
</script>

<style scoped>
.printer-camera-launcher { flex:0 0 auto }
.printer-camera-button { width:44px !important;height:44px !important;min-width:44px !important;min-height:44px !important;border-radius:6px }
.printer-camera-image { display:block;width:100%;max-height:calc(100dvh - 280px);object-fit:contain;background:#000;border-radius:6px }
.camera-loading { display:flex;align-items:center;justify-content:center;gap:12px;padding:24px }
.camera-actions { display:flex;align-items:center;gap:8px;flex-wrap:wrap }
.gallery-actions { margin-bottom:16px }
.gallery-actions .v-input { margin:0;padding:0;flex:0 1 auto }
.camera-gallery { display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:12px }
.camera-gallery img { width:100%;height:145px;object-fit:contain;display:block;background:#000;cursor:zoom-in }
.photo-filename { font-size:12px;overflow-wrap:anywhere;margin-bottom:8px }
</style>
