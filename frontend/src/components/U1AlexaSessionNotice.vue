<template>
  <v-alert v-if="visible" dense type="warning" dismissible :close-label="$u1t('Закрыть')" class="mt-2 mb-1" @input="dismiss">
    {{ $u1t('Сессия Alexa истекла. Подключите Amazon заново.') }}
    <v-btn small text @click="$emit('settings')">{{ $u1t('Настройки') }}</v-btn>
  </v-alert>
</template>
<script lang="ts">
import Vue from 'vue'
import { Component } from 'vue-property-decorator'
import { u1DataRequest } from '@/utils/u1DataClient'
import { dismissedAlexaSession, dismissAlexaSession, showAlexaSessionNotice, type AlexaSessionState } from '@/utils/u1AlexaSessionNotice'

@Component
export default class U1AlexaSessionNotice extends Vue {
  state: AlexaSessionState | null = null
  dismissed = ''
  pending = false
  disposed = false
  timer: ReturnType<typeof setInterval> | null = null
  get storageKey () { return 'u1-alexa-dismissed-session:' + this.$typedState.config.apiUrl }
  get visible () { return showAlexaSessionNotice(this.state, this.dismissed) }
  onVisibility = () => { if (document.visibilityState === 'visible') void this.check() }
  onState (state: AlexaSessionState) { this.state = state }
  mounted () {
    this.dismissed = dismissedAlexaSession(localStorage, this.storageKey)
    void this.check()
    this.timer = setInterval(() => { if (document.visibilityState === 'visible') void this.check() }, 30000)
    document.addEventListener('visibilitychange', this.onVisibility)
    this.$root.$on('u1-alexa-state', this.onState)
  }
  beforeDestroy () {
    this.disposed = true
    if (this.timer) clearInterval(this.timer)
    document.removeEventListener('visibilitychange', this.onVisibility)
    this.$root.$off('u1-alexa-state', this.onState)
  }
  dismiss () {
    this.dismissed = this.state?.sessionIssueId || ''
    dismissAlexaSession(localStorage, this.storageKey, this.dismissed)
  }
  async check () {
    if (this.pending) return
    this.pending = true
    try {
      const state = await u1DataRequest<AlexaSessionState>('alexa_state', {}, 12000)
      if (!this.disposed) this.onState(state)
    } catch { /* A transport failure does not mean the Amazon session has expired. */ } finally { this.pending = false }
  }
}
</script>
