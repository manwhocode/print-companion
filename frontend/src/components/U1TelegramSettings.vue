<template>
<div class="u1-telegram-settings">
  <v-alert v-if="error" dense type="error" dismissible @input="error = ''">{{ error }}</v-alert>
  <v-alert v-if="!secureContext" dense type="info">{{ $u1t('Для безопасного входа откройте U1 через HTTPS и установите доверие сертификату на этом устройстве. Кнопка сертификата находится вверху страницы филаментов.') }} <v-btn outlined small :href="httpsUrl">{{ $u1t('Открыть HTTPS') }}</v-btn></v-alert>

            <p>{{ $u1t('Создайте бота через @BotFather (/newbot), вставьте токен и нажмите «Привязать чат».') }}</p>
            <v-text-field v-model="botToken" type="password" autocomplete="new-password" outlined dense :label="$u1t('Токен бота Telegram')" :hint="telegram.tokenStored ? $u1t('Токен сохранён. Пустое поле оставляет его без изменений.') : ''" persistent-hint :disabled="!secureContext || busy" />
            <v-text-field v-model="telegramChat" label="Chat ID" outlined dense :disabled="!secureContext || busy" />
            <div class="camera-actions mb-3"><v-btn outlined :disabled="!secureContext || busy || (!botToken && !telegram.tokenStored)" @click="pairTelegram">{{ $u1t('Привязать чат') }}</v-btn><v-btn v-if="telegramLink" outlined :href="telegramLink" target="_blank" rel="noopener noreferrer">{{ $u1t('Открыть бота и нажать Start') }}</v-btn><v-btn v-if="telegramLink" outlined :disabled="!secureContext || busy" @click="connectTelegram">{{ $u1t('Проверить привязку') }}</v-btn></div>
            <v-switch v-model="telegramEnabled" :label="$u1t('Отправлять фото после печати')" :disabled="!secureContext || busy || !telegramChat" />
            <v-switch v-model="telegramControl" :label="$u1t('Управление принтером через Telegram')" :disabled="!secureContext || busy || !telegramChat || telegramChat.startsWith('-') || telegram.controlAvailable === false" />
            <v-switch v-model="telegramGPT" :label="$u1t('GPT через Telegram')" :disabled="!secureContext || busy || !telegramChat || telegramChat.startsWith('-')" />
            <p>{{ $u1t('Пишите боту обычным текстом или через /gpt. Используются подключение, модель и разрешения GPT Компаньона.') }}</p>
            <p>{{ $u1t('После включения отправьте /start своему боту. Управление доступно только в привязанном личном чате; запуск, продолжение и остановка требуют подтверждения.') }}</p>
            <p>{{ $u1t('Автофото включится вместе с отправкой.') }}</p>
            <div class="camera-actions"><v-btn color="primary" :disabled="!secureContext || busy" @click="saveTelegram">{{ $u1t('Сохранить') }}</v-btn><v-btn outlined :disabled="!secureContext || busy || !telegram.chatId" @click="perform('telegram_test', { caption: $u1t('Тестовое фото') })">{{ $u1t('Отправить тестовое фото') }}</v-btn></div>
            <v-alert v-if="telegram.status === 'sent'" dense type="success" class="mt-3">{{ $u1t('Фото отправлено в Telegram.') }}</v-alert>
            <v-alert v-if="telegram.status === 'failed'" dense type="warning" class="mt-3">{{ $u1t('Не удалось отправить фото в Telegram. Оно сохранено в галерее.') }}</v-alert>
          
</div>
</template>
<script lang="ts">
import Vue from 'vue'
import { Component } from 'vue-property-decorator'
import { u1t } from '@/plugins/i18n'
interface TelegramState { enabled: boolean; tokenStored: boolean; chatId: string; status: string; controlEnabled?: boolean; controlAvailable?: boolean; gptEnabled?: boolean }
@Component
export default class U1TelegramSettings extends Vue {
  cameraState: { token: string; telegram?: TelegramState } = { token: '' }
  busy = false
  error = ''
  botToken = ''
  telegramChat = ''
  telegramEnabled = false
  telegramControl = false
  telegramGPT = false
  telegramLink = ''
  get secureContext () { return window.location.protocol === 'https:' }
  get httpsUrl () { const url = new URL(window.location.href); url.protocol = 'https:'; if (url.port === '80') url.port = ''; return url.href }
  get telegram (): TelegramState { return this.cameraState.telegram || { enabled: false, tokenStored: false, chatId: '', status: 'off' } }
  telegramDraft () { this.telegramChat = this.telegram.chatId || ''; this.telegramEnabled = this.telegram.enabled; this.telegramControl = this.telegram.controlEnabled === true; this.telegramGPT = this.telegram.gptEnabled === true }
  async saveTelegram () {
    await this.perform('telegram_settings', { botToken: this.botToken, chatId: this.telegramChat, enabled: this.telegramEnabled, controlEnabled: this.telegramControl, gptEnabled: this.telegramGPT, controlLanguage: this.$i18n.locale, caption: u1t('Печать завершена') })
    if (!this.error) { this.botToken = ''; this.telegramDraft() }
  }
  async pairTelegram () {
    if (this.busy) return
    this.busy = true; this.error = ''
    try {
      await this.request('telegram_settings', { botToken: this.botToken, chatId: '', enabled: false, controlEnabled: false, gptEnabled: false, controlLanguage: this.$i18n.locale, caption: u1t('Печать завершена') })
      this.botToken = ''
      this.telegramLink = (await (await this.request('telegram_pair', {})).json() as { url: string }).url
      await this.loadState(); this.telegramDraft()
    } catch { this.error = u1t('Не удалось подключить Telegram. Проверьте токен и нажмите Start в боте.') } finally { this.busy = false }
  }
  async connectTelegram () {
    await this.perform('telegram_connect')
    if (!this.error) { this.telegramLink = ''; this.telegramDraft() }
  }

  async loadState () {
    const response = await fetch('/webcam/?action=telegram_state', { cache: 'no-store', credentials: 'same-origin' })
    if (!response.ok) throw new Error('Telegram unavailable')
    const state = await response.json() as { token: string; telegram: TelegramState }
    this.cameraState = { token: state.token, telegram: state.telegram }
  }
  async request (action: string, payload: object) {
    if (!this.secureContext) throw new Error('HTTPS required')
    const response = await fetch('/u1-camera/?action=' + encodeURIComponent(action), { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json', 'X-U1-Camera-Token': this.cameraState.token }, body: JSON.stringify(payload) })
    if (!response.ok) throw new Error('Telegram action failed')
    return response
  }
  async perform (action: string, payload: object = {}) {
    if (this.busy) return
    this.busy = true; this.error = ''
    try { await this.request(action, payload); await this.loadState() } catch { this.error = u1t('Не удалось подключить Telegram. Проверьте токен и нажмите Start в боте.') } finally { this.busy = false }
  }
  async mounted () {
    try { await this.loadState(); this.telegramDraft() } catch { this.error = u1t('Не удалось подключить Telegram. Проверьте токен и нажмите Start в боте.') }
  }
  beforeDestroy () { this.botToken = '' }
}
</script>
<style scoped>
.camera-actions { display:flex;align-items:center;gap:8px;flex-wrap:wrap }
.camera-actions .v-btn { max-width:100%;height:auto;min-height:36px;padding:8px 12px;letter-spacing:0;text-transform:none }
.camera-actions .v-btn >>> .v-btn__content { white-space:normal;flex-shrink:1;text-align:center }
</style>
