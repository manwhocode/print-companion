<template>
  <div class="b3-advisor">
    <v-switch v-if="secure" v-model="control" :disabled="busy || !!plan" :label="$u1t(control ? 'Управление с подтверждением' : 'Только чтение')" />
    <div v-if="!secure">
      <v-alert dense type="info">{{ $u1t('Для ввода API-ключа откройте доверенный HTTPS.') }}</v-alert>
      <details>
        <summary>GPT · SSH (U1)</summary>
        <code style="display:block;white-space:pre-wrap;overflow-wrap:anywhere;user-select:all">python3 -I -B {{ pairPath }} gpt</code>
      </details>
    </div>
    <template v-else>
      <v-text-field v-model="model" :label="$u1t('Модель OpenAI')" maxlength="120" outlined dense :disabled="busy" />
      <v-text-field v-model="key" type="password" :label="$u1t('API-ключ OpenAI') + ' · 1×'" autocomplete="off" maxlength="503" outlined dense :disabled="busy" />
      <v-textarea v-model="question" :label="$u1t('Сообщение GPT')" rows="3" maxlength="1500" counter outlined :disabled="busy" />
      <v-checkbox v-model="status" :label="$u1t('Текущая печать') + ' · % · °C'" hide-details :disabled="busy" />
      <v-checkbox v-model="consent" :label="$u1t('Разрешаю отправлять сообщения и выбранные данные U1 в OpenAI')" :disabled="busy" />
      <v-btn color="primary" :disabled="!valid" :loading="busy" @click="ask">{{ $u1t('Отправить') }}</v-btn>
      <v-alert v-if="failed" class="mt-3" dense type="error">GPT · {{ $u1t('Ошибка') }}{{ $u1t('. Автоматического повтора не будет; проверьте принтер.') }}</v-alert>
      <p class="mt-3" role="status" style="white-space:pre-wrap;overflow-wrap:anywhere">{{ answer }}</p>
      <v-alert v-if="plan" outlined color="warning" class="b3-plan">
        <div>{{ $u1t('Подтверждение действия') }} · {{ seconds }} s</div>
        <strong>{{ description }}</strong>
        <div style="overflow-wrap:anywhere">{{ plan.filename }}</div>
        <p v-if="plan.action === 'bed'">{{ $u1t('Освободите стол и установите печатную пластину. U1 выполнит штатную калибровку с нагревом стола до 55 °C и движениями. После успеха отметка сохранится автоматически. Окно можно закрыть.') }}</p>
        <v-checkbox v-model="checked" :disabled="busy" :label="$u1t(plan.action.startsWith('flow_') ? 'Зона движения свободна. Подтверждаю штатную загрузку при необходимости, нагрев и движения выбранных головок.' : 'Подтверждаю это действие; зона движения свободна')" />
        <v-btn class="mb-1" color="primary" :disabled="!checked || busy || !seconds" @click="finish(true)">{{ $u1t('Выполнить один раз') }}</v-btn>
        <v-btn text :disabled="busy" @click="finish(false)">{{ $u1t('Отмена') }}</v-btn>
      </v-alert>
    </template>
  </div>
</template>
<script lang="ts">
import Vue from 'vue'
import { Component } from 'vue-property-decorator'
import { mediaFetch } from '@/utils/b3Media'
interface Plan { id:string; action:string; filename:string }
@Component
export default class B3SingleQuestion extends Vue {
  readonly pairPath = document.documentElement.dataset.companion === 'standalone'
    ? '/usr/lib/print-companion-cli/current/files/pair.py'
    : '/userdata/bespok3d/usr/local/plugins/print-companion/files/pair.py'
  secure = window.location.protocol === 'https:'
  model = ''
  key = ''
  question = ''
  consent = false
  status = false
  control = false
  checked = false
  plan: Plan | null = null
  seconds = 0
  timer = 0
  get description () {
    const action = this.plan?.action || ''
    const labels: Record<string,string> = {pause:'Пауза',resume:'Продолжить печать',cancel:'Отменить печать',bed:'Калибровка стола'}
    if (action.startsWith('flow_')) return this.$u1t('Калибровка филамента') + ' · K ✓ · ' + (action === 'flow_all' ? '1–4' : action.slice(-1))
    if (action.startsWith('night_')) return this.$u1t('Ночной режим') + ' · ' + this.$u1t(action === 'night_on' ? 'Включён вручную' : 'Выключен')
    return action === 'vibration' ? 'Input Shaping · X / Y' : this.$u1t(labels[action])
  }
  beforeDestroy () { window.clearInterval(this.timer) }
  busy = false
  failed = false
  answer = ''
  get valid () {
    return this.secure && this.consent && !this.busy && !this.plan && this.question.trim() &&
      /^[a-zA-Z0-9._:-]{1,120}$/.test(this.model) && /^sk-[a-zA-Z0-9_-]{12,500}$/.test(this.key)
  }
  async ask () {
    if (!this.valid) return
    this.busy = true
    this.failed = false
    this.answer = ''
    const body = JSON.stringify({model:this.model,key:this.key,question:this.question,status:this.status,consent:true,control:this.control})
    this.key = ''
    this.consent = false
    try {
      const {answer,plan} = await this.post('advisor_ask',body)
      if (typeof answer !== 'string' || !answer || !this.$el.isConnected) throw new Error()
      this.answer = answer
      if (plan && this.control) {
        this.plan = plan
        this.checked = false
        const until = Date.now()+20000
        this.seconds = 20
        this.timer = window.setInterval(() => {
          this.seconds = Math.max(0,Math.ceil((until-Date.now())/1000))
          if (!this.seconds) { this.plan = null; window.clearInterval(this.timer) }
        },500)
      }
    } catch { this.failed = true } finally { this.busy = false }
  }
  async finish (confirm:boolean) {
    if (!this.plan || this.busy || (confirm && (!this.checked || !this.seconds))) return
    const id = this.plan.id
    this.plan = null
    window.clearInterval(this.timer)
    this.busy = true
    try {
      const result = await this.post('advisor_finish',JSON.stringify({id,confirm}))
      this.answer = confirm ? this.$u1t(result.message || 'Отправлено; проверьте результат на U1.') : ''
    } catch { this.failed = true } finally { this.busy = false }
  }
  async post (action:string,body:string) {
    const base = '/print-companion/camera/?action='
      const session = await mediaFetch(base + 'session_state', {credentials:'same-origin'})
      if (!session.ok) throw new Error()
      const { token } = await session.json() as {token:string}
      if (typeof token !== 'string' || !token || !this.$el.isConnected) throw new Error()
      const response = await mediaFetch(base + action, {credentials:'same-origin',method:'POST',
        headers:{'Content-Type':'application/json','X-U1-Camera-Token':token},body})
      if (!response.ok) throw new Error()
      return await response.json() as {answer?:string;plan?:Plan;message?:string}
  }
}
</script>
