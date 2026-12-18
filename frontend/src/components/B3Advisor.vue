<template>
  <div>
    <v-progress-linear v-if="mode === 'loading'" indeterminate color="primary" />
    <U1AI v-else-if="mode === 'chat'" :settings-only="settingsOnly" />
    <b3-https v-else-if="mode === 'http'" :section="settingsOnly ? 'gpt' : 'chat'" />
    <B3SingleQuestion v-else-if="mode === 'single'" />
    <v-alert v-else type="warning">{{ $u1t('Сервис AI временно недоступен. Команды не повторяются автоматически.') }}
      <v-btn text @click="load">{{ $u1t('Обновить статус') }}</v-btn>
    </v-alert>
  </div>
</template>
<script lang="ts">
import Vue from 'vue'
import { Component, Prop } from 'vue-property-decorator'
import U1AI from '@/views/U1AI.vue'
import B3SingleQuestion from '@/components/B3SingleQuestion.vue'
@Component({components:{U1AI,B3SingleQuestion}})
export default class B3Advisor extends Vue {
  @Prop({default:false,type:Boolean}) readonly settingsOnly!: boolean
  mode='loading'
  mounted () { this.load() }
  async load () {
    if (location.protocol !== 'https:' || !window.isSecureContext) { this.mode='http'; return }
    if (document.documentElement.dataset.companion) { this.mode='single'; return }
    this.mode='loading'
    try {
      const r=await fetch('/print-companion/secure-chat.json',{cache:'no-store',redirect:'error'})
      this.mode = r.ok && (await r.json() as {host:string}).host === location.hostname ? 'chat' : 'single'
    } catch { this.mode='error' }
  }
}
</script>
