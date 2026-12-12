<template>
  <div class="mt-4 mb-5">
    <h3 class="mb-2">{{ $u1t('Публичный навык U1 Companion') }}</h3>
    <p>{{ $u1t('Включите U1 Companion в приложении Alexa, затем привяжите его к этому принтеру.') }}</p>
    <v-alert v-if="error" dense type="warning">{{ error }}</v-alert>
    <v-text-field
      v-if="!state?.broker && !state?.pending"
      v-model.trim="broker"
      :label="$u1t('Адрес сервиса Alexa')"
      :disabled="busy"
      outlined dense
    />
    <p v-if="state?.linked">{{ $u1t('Аккаунт Alexa привязан') }}</p>
    <template v-if="state?.pending">
      <p class="mb-1">{{ $u1t('Произнесите восемь цифр в команде привязки Alexa.') }}</p>
      <p class="text-h5">{{ state.code }}</p>
      <p>EN: Link printer with code {{ state.code }}.<br>DE: Drucker verbinden mit {{ state.code }}.</p>
      <p v-if="state.verification">
        {{ $u1t('Подтвердите, только если Alexa назвала этот номер.') }}
        <strong>{{ state.verification }}</strong>
      </p>
      <v-btn v-if="state.verification" color="primary" :disabled="busy" @click="approve">
        {{ $u1t('Подтвердить привязку Alexa') }}
      </v-btn>
    </template>
    <v-btn
      v-if="!state?.pending && !state?.linked && !state?.revoking"
      outlined :disabled="busy || !broker" @click="run('start', { broker })"
    >
      {{ $u1t('Получить код привязки') }}
    </v-btn>
    <v-btn
      v-if="state?.pending || state?.linked || state?.revoking"
      class="ml-2" outlined :disabled="busy" @click="run('disconnect')"
    >
      {{ $u1t('Отключить навык Alexa') }}
    </v-btn>
  </div>
</template>

<script lang="ts">
import Vue from 'vue'
import { Component } from 'vue-property-decorator'
import { u1DataRequest } from '@/utils/u1DataClient'

interface PublicVoiceState {
  broker: string
  enabled: boolean
  linked: boolean
  revoking: boolean
  pending: boolean
  code: string
  verification?: string
}

@Component
export default class U1PublicVoiceControl extends Vue {
  state: PublicVoiceState | null = null
  broker = ''
  busy = false
  error = ''
  timer: ReturnType<typeof setInterval> | null = null

  async mounted () {
    this.timer = setInterval(() => {
      if (this.state?.pending && !this.busy) void this.run('check')
    }, 5000)
    await this.run('state')
    if (this.timer && (this.state?.linked || this.state?.pending)) await this.run('check')
  }

  beforeDestroy () {
    if (this.timer) clearInterval(this.timer)
    this.timer = null
  }

  approve () {
    if (this.state?.verification) void this.run('approve', { verification: this.state.verification })
  }

  async run (action: 'state' | 'start' | 'check' | 'approve' | 'disconnect', payload = {}) {
    this.busy = true
    this.error = ''
    try {
      this.state = await u1DataRequest<PublicVoiceState>('voice_public_' + action, payload, 12000)
      this.broker = this.state.broker || this.broker
    } catch (error) {
      this.error = String(error)
      if (action === 'disconnect') {
        try {
          this.state = await u1DataRequest<PublicVoiceState>('voice_public_state', {}, 5000)
        } catch { /* The disconnected state will be read when the printer reconnects. */ }
      }
    } finally {
      this.busy = false
    }
  }
}
</script>
