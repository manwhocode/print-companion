<template>
  <div class="mt-4 mb-5 b3-voice">
    <b3-https v-if="!secure" section="alexa" />
    <template v-else>
    <h3 class="mb-2">U1 Companion</h3>
    <v-alert v-if="error" dense type="warning">{{ error }}</v-alert>
    <div class="voice-guide">
      <details :open="!state?.linked && !state?.pending" class="voice-step">
        <summary><b>1</b>{{ $u1t('Как включить U1 Companion') }}</summary>
        <p>{{ $u1t('Установите Amazon Alexa из App Store или Google Play. Войдите в аккаунт Amazon, к которому привязана колонка Echo. Проверьте язык колонки.') }}</p>
        <div class="voice-links">
          <a href="https://apps.apple.com/app/amazon-alexa/id944011620" target="_blank" rel="noopener noreferrer">App Store ↗</a>
          <a href="https://play.google.com/store/apps/details?id=com.amazon.dee.app" target="_blank" rel="noopener noreferrer">Google Play ↗</a>
        </div>
        <p dir="ltr">English (US) · Deutsch (DE)</p>
        <p>{{ $u1t('В меню приложения откройте «Навыки и игры». Найдите U1 Companion и включите навык. Если видите «Отключить», он уже включён.') }}</p>
        <div class="voice-path" dir="ltr">
          <div>☰ → More → Skills &amp; Games → <strong>U1 Companion</strong> → Enable to Use</div>
          <div>☰ → Mehr → Skills und Spiele → <strong>U1 Companion</strong> → Skill aktivieren</div>
          <div>Alexa+ → More → Alexa+ Store → Browse Alexa Skills and Games</div>
        </div>
        <p class="voice-note">{{ $u1t('До публикации в магазине нужен доступ разработчика или приглашение на бета-тест. Тестерам нужно открыть ссылку из письма Amazon.') }}</p>
        <div class="voice-path" dir="ltr">Developer · Skills &amp; Games → Your Skills → Dev → U1 Companion → Enable to Use</div>
      </details>
      <section v-if="!state?.linked && !state?.revoking" class="voice-step voice-pair">
        <h4><b>2</b>{{ $u1t('Получите код здесь. Он действует 5 минут. Оставьте это окно открытым.') }}</h4>
        <p v-if="expired" role="status" class="voice-note">{{ $u1t('Код истёк. Получите новый.') }}</p>
        <v-btn v-if="!state?.pending || expired" class="voice-start" color="primary"
          :disabled="busy || !broker" @click="run('start', { broker })">
          {{ $u1t('Получить код привязки') }}
        </v-btn>
        <div v-else class="voice-pin" dir="ltr">
          <strong class="text-h5">{{ state.code }}</strong>
          <span v-if="countdown" role="timer">{{ countdown }}</span>
        </div>
      </section>
      <section v-if="!state?.revoking" class="voice-step voice-say">
        <p v-if="state?.linked" role="status" class="voice-note">✓ {{ $u1t('Аккаунт Alexa привязан') }}</p>
        <h4><b v-if="!state?.linked">3</b>{{ state?.linked ? $u1t('Проверьте связь. Скажите колонке') : $u1t('Выберите язык колонки и скажите') }}</h4>
        <div class="voice-language" dir="ltr">
          <label><input v-model="speech" type="radio" value="en"> English (US)</label>
          <label><input v-model="speech" type="radio" value="de"> Deutsch (DE)</label>
        </div>
        <div class="voice-phrase" dir="ltr" :lang="speech">{{ german ? 'Alexa, starte Druck Helfer.' : 'Alexa, open printer helper.' }}</div>
        <div v-if="state?.linked" class="voice-phrase" dir="ltr" :lang="speech">→ {{ german ? 'Druckerstatus.' : 'Printer status.' }}</div>
        <template v-else>
          <p>{{ $u1t('Дождитесь ответа Alexa. Скажите всю строку без паузы перед цифрами. Каждую цифру произнесите отдельно. Если Alexa переспросит, повторите всю строку.') }}</p>
          <div class="voice-phrase voice-read" v-if="spokenDigits" dir="ltr" :lang="speech">
            {{ german ? 'Mein Verbindungscode ist' : 'My pairing code is' }}
            <strong>{{ spokenDigits }}</strong>
          </div>
        </template>
      </section>
      <section v-if="!state?.linked && !state?.revoking" class="voice-step voice-confirm" aria-live="polite">
        <h4><b>4</b>{{ $u1t('Alexa назовёт четыре цифры. Сравните их с номером ниже. Подтвердите здесь только при совпадении. Иначе нажмите «Отмена».') }}</h4>
        <template v-if="state?.pending && !expired && state.verification">
          <div class="voice-verify" dir="ltr">{{ state.verification }}</div>
          <v-btn color="primary" class="voice-approve" :disabled="busy" @click="approve">
            {{ $u1t('Подтвердить привязку Alexa') }}
          </v-btn>
        </template>
      </section>
      <v-btn v-if="state?.pending || state?.linked || state?.revoking"
        class="voice-disconnect" outlined :disabled="busy" @click="run('disconnect')">
        {{ state?.pending ? $u1t('Отмена') : $u1t('Отключить навык Alexa') }}
      </v-btn>
    </div>
    <u1-alexa v-if="announcementsOn" />
    </template>
  </div>
</template>

<script lang="ts">
import Vue from 'vue'
import { Component } from 'vue-property-decorator'
import { voiceRequest } from '@/utils/voiceRequest'
import { modules } from '@/utils/u1Modules'
import U1Alexa from '@/components/U1Alexa.vue'

interface PublicVoiceState {
  broker: string
  enabled: boolean
  linked: boolean
  revoking: boolean
  pending: boolean
  code: string
  expires?: number
  verification?: string
}

@Component({ components: { U1Alexa } })
export default class U1PublicVoiceControl extends Vue {
  get announcementsOn () { return modules.on('notifications') }
  state: PublicVoiceState | null = null
  broker = ''
  busy = false
  error = ''
  timer: ReturnType<typeof setInterval> | null = null

  speech = this.$i18n.locale.toLowerCase().startsWith('de') ? 'de' : 'en'
  now = Date.now()
  clock: ReturnType<typeof setInterval> | null = null

  get german () { return this.speech === 'de' }

  get spokenDigits () {
    if (!this.state?.pending || this.expired || !/^\d{8}$/.test(this.state.code)) return ''
    const words = this.german
      ? 'null eins zwei drei vier fünf sechs sieben acht neun'
      : 'zero one two three four five six seven eight nine'
    const digits = words.split(' ')
    return this.state.code.split('').map(n => digits[Number(n)]).join(' ')
  }

  get remaining () {
    return Math.max(0, Math.ceil((this.state?.expires || 0) - this.now / 1000))
  }

  get expired () {
    return !!this.state?.expires && !this.state.linked && !this.state.revoking && (!this.state.pending || !this.remaining)
  }

  get countdown () {
    return this.remaining ? Math.floor(this.remaining / 60) + ':' + String(this.remaining % 60).padStart(2, '0') : ''
  }

  secure = window.location.protocol === 'https:' && window.isSecureContext
  async mounted () {
    if (!this.secure) return
    this.clock = setInterval(() => { this.now = Date.now() }, 1000)
    this.timer = setInterval(() => {
      if (this.state?.pending && !this.expired && !this.busy) void this.run('check')
    }, 5000)
    await this.run('state')
    if (this.timer && (this.state?.linked || this.state?.pending)) await this.run('check')
  }

  beforeDestroy () {
    if (this.clock) clearInterval(this.clock)
    if (this.timer) clearInterval(this.timer)
    this.timer = null
  }

  approve () {
    this.now = Date.now()
    if (!this.busy && !this.expired && this.state?.pending && this.state.verification) void this.run('approve', { verification: this.state.verification })
  }

  async run (action: 'state' | 'start' | 'check' | 'approve' | 'disconnect', payload = {}) {
    this.busy = true
    this.error = ''
    try {
      const previous = this.state
      this.state = await voiceRequest<PublicVoiceState>('voice_public_' + action, payload)
      this.now = Date.now()
      this.broker = this.state.broker || this.broker
      // Only move the view when a new step becomes actionable, never on a routine poll.
      const focus = action === 'start' ? '.voice-pair'
        : action === 'approve' && this.state.linked ? '.voice-say'
          : action === 'check' && this.state.pending && this.state.verification &&
            previous?.verification !== this.state.verification ? '.voice-confirm' : ''
      if (focus) {
        await this.$nextTick()
        this.$el.querySelector(focus)?.scrollIntoView({ block: focus === '.voice-confirm' ? 'center' : 'start' })
      }
    } catch (error) {
      this.error = String(error)
      if (action === 'disconnect') {
        try {
          this.state = await voiceRequest<PublicVoiceState>('voice_public_state', {})
        } catch { /* The disconnected state will be read when the printer reconnects. */ }
      }
    } finally {
      this.busy = false
    }
  }
}
</script>

<style scoped>
.voice-guide { display:grid; grid-template-columns:minmax(0,1fr); gap:10px; overflow-wrap:anywhere; }
.voice-step { scroll-margin-block:14px; padding:12px; border:1px solid #819fbb60; border-radius:12px; background:#0b1c2b55; }
.voice-step summary, .voice-step h4 { font-size:1rem; line-height:1.45; font-weight:600; }
.voice-step summary { cursor:pointer; }
.voice-step b { display:inline-grid; place-items:center; min-width:1.65em; height:1.65em; border-radius:50%; background:#809dbb40; margin-inline-end:8px; }
.voice-step p, .voice-step .v-btn { margin:10px 0 0; }
.voice-links, .voice-language, .voice-pin { display:flex; flex-wrap:wrap; gap:6px 12px; margin-top:8px; align-items:center; }
.voice-links a, .voice-language label { display:inline-flex; align-items:center; gap:6px; padding:8px 10px; border:1px solid #819fbb80; border-radius:9px; color:inherit!important; cursor:pointer; min-height:40px; }
.voice-language input { width:16px; height:16px; }
.voice-path, .voice-phrase { margin-top:8px; padding:10px; background:#08131e77; border-radius:8px; text-align:left; }
.voice-path { font-size:.91rem; line-height:1.5; }
.voice-path div + div { margin-top:6px; }
.voice-phrase { font-size:1.1rem; font-weight:600; }
.voice-phrase strong { display:block; font-weight:500; }
.voice-note { font-weight:600; }
.voice-pin, .voice-verify { font-variant-numeric:tabular-nums; justify-content:space-between; }
.voice-pin strong, .voice-verify { letter-spacing:.12em!important; font-size:1.5rem; }
.voice-verify { padding:8px 0 0; font-weight:700; }
.voice-guide .v-btn { max-width:100%; min-height:42px; height:auto!important; padding:9px 12px!important; white-space:normal; }
.voice-guide ::v-deep .v-btn__content { white-space:normal; flex:1 1 auto; line-height:1.3; }
.voice-disconnect { justify-self:start; }
</style>
