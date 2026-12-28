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
      <div class="chat-tools">
        <v-btn outlined small :disabled="busy || !!plan" @click="fresh">＋ {{ ui.newChat }}</v-btn>
        <v-btn text small :disabled="busy || !!plan || !current" @click="remove">{{ ui.remove }}</v-btn>
        <select v-if="threads.length" :aria-label="ui.history" v-model="current" :disabled="busy || !!plan" @change="switchThread">
          <option value="">{{ ui.newChat }}</option>
          <option v-for="item in threads" :key="item.id" :value="item.id">{{ item.turns[0].q.slice(0,55) }}</option>
        </select>
      </div>
      <small>{{ ui.scope }}</small>
      <div v-if="turns.length" ref="messages" class="transcript" aria-live="polite">
        <article v-for="(row,i) in turns" :key="i">
          <p>{{ row.q }}</p><b>GPT</b><div>{{ row.a }}</div>
        </article>
      </div>
      <v-text-field class="mt-3" v-model="model" :label="$u1t('Модель OpenAI')" maxlength="120" outlined dense :disabled="busy" />
      <v-text-field v-model="key" type="password" :label="$u1t('API-ключ OpenAI')" autocomplete="off" maxlength="503" outlined dense :disabled="busy" />
      <v-checkbox hide-details class="mb-3" v-model="reuse" :disabled="busy" :label="ui.remember" />
      <v-textarea v-model="question" :label="$u1t('Сообщение GPT')" rows="3" maxlength="1500" counter outlined :disabled="busy" />
      <v-checkbox v-model="status" :label="$u1t('Текущая печать') + ' · % · °C'" hide-details :disabled="busy" />
      <v-checkbox v-model="consent" :label="$u1t('Разрешаю отправлять сообщения и выбранные данные U1 в OpenAI')" :disabled="busy" />
      <details class="bot-access" @toggle="checkBot">
        <summary>Telegram · /gpt</summary>
        <p>{{ ui.botHelp }}</p>
        <small v-if="botFailed">{{ ui.botError }}</small>
        <v-btn v-if="botSeconds>0" outlined small :disabled="busy" @click="bot('stop')">{{ ui.stop }} · {{ Math.ceil(botSeconds/60) }} min</v-btn>
        <v-btn v-else outlined small :disabled="!credentials || busy" @click="bot('start')">{{ ui.start }}</v-btn>
      </details>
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
import i18n from '@/plugins/i18n'
import { Component } from 'vue-property-decorator'
import { integrationRequest } from '@/utils/u1DataClient'
import { chatLabels } from '@/utils/companionChat'
interface Thread {id:string;turns:{q:string;a:string}[]}
const historyKey='u1-gpt-threads-v1'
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
  get ui () {return chatLabels(i18n.locale)}
  threads:Thread[]=[]
  current=''
  reuse=false
  botFailed=false
  botSeconds=0
  botClock=0
  botQuery=0
  get turns () {return this.threads.find(t=>t.id===this.current)?.turns || []}
  mounted () {
    try {
      const rows=JSON.parse(sessionStorage.getItem(historyKey)||'[]')
      if(Array.isArray(rows))this.threads=rows.filter(t=>typeof t?.id==='string' && Array.isArray(t.turns) && t.turns.length && t.turns.every((m:Thread['turns'][0])=>typeof m?.q==='string'&&typeof m.a==='string')).slice(0,8)
      this.current=this.threads[0]?.id||''
    } catch {this.threads=[]}
    this.scrollChat()
  }
  scrollChat () {
    this.$nextTick(()=>{const el=this.$refs.messages as HTMLElement|undefined;if(el)el.scrollTop=el.scrollHeight})
  }
  persist () {
    try {sessionStorage.setItem(historyKey,JSON.stringify(this.threads))} catch { /* Memory-only tab. */ }
  }
  switchThread () {
    this.consent=false
    this.question=''
    this.answer=''
    this.failed=false
    this.scrollChat()
  }
  fresh () {this.current=''; this.switchThread()}
  remove () {
    this.threads=this.threads.filter(t=>t.id!==this.current)
    this.persist()
    this.fresh()
  }
  checkBot (e:Event) {
    if((e.target as HTMLDetailsElement).open && !this.busy)void this.bot('state')
  }
  async bot (action:'state'|'start'|'stop') {
    if(this.busy || (action==='start' && !this.credentials))return
    const seq=++this.botQuery
    if(action!=='state')this.busy=true
    this.botFailed=false
    try {
      const payload=action==='start'?{key:this.key,model:this.model,status:this.status,consent:true}:{}
      const r=await integrationRequest<{seconds:number}>('advisor_bot_'+action,payload,()=>this.$el.isConnected)
      if(seq!==this.botQuery)return
      this.botSeconds=r.seconds
      window.clearInterval(this.botClock)
      if(r.seconds>0){
        const expiry=Date.now()+1000*r.seconds
        this.botClock=window.setInterval(()=>{
          this.botSeconds=Math.max(0,Math.ceil((expiry-Date.now())/1000))
          if(!this.botSeconds)window.clearInterval(this.botClock)
        },1000)
      }
    } catch {if(seq===this.botQuery)this.botFailed=true}
    finally {
      if(action!=='state')this.busy=false
      if(action==='start'){if(!this.reuse)this.key='';this.consent=false}
    }
  }
  beforeDestroy () {this.key='';this.botQuery++;window.clearInterval(this.botClock);window.clearInterval(this.timer)}
  busy = false
  failed = false
  answer = ''
  get valid () {return this.credentials && !this.busy && !this.plan && !!this.question.trim() && !this.question.includes(this.key)}
  get credentials () {
    return this.secure && this.consent &&
      /^[a-zA-Z0-9._:-]{1,120}$/.test(this.model) && /^sk-[a-zA-Z0-9_-]{12,500}$/.test(this.key)
  }
  async ask () {
    if (!this.valid) return
    this.busy = true
    this.failed = false
    this.answer = ''
    const q=this.question
    const history=this.control?[]:this.turns.slice(-3)
    const body = JSON.stringify({model:this.model,key:this.key,question:q,status:this.status,consent:true,control:this.control,history})
    if(!this.reuse)this.key = ''
    this.consent = false
    try {
      const {answer,plan} = await this.post('advisor_ask',body)
      if (typeof answer !== 'string' || !answer || !this.$el.isConnected) throw new Error()
      const id=this.current || crypto.randomUUID()
      const thread={id,turns:[...this.turns,{q,a:answer}].slice(-20)}
      this.threads=[thread,...this.threads.filter(t=>t.id!==id)].slice(0,8)
      this.current=id
      this.question=''
      this.persist()
      this.scrollChat()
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
    return integrationRequest<{answer?:string;plan?:Plan;message?:string}>(action, JSON.parse(body), () => this.$el.isConnected)
  }
}
</script>
<style scoped>
.chat-tools{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:8px}
.chat-tools select{flex:1 1 200px;min-width:0;color:inherit;background:#102338;padding:6px;border:1px solid #536e84;border-radius:8px}
.transcript{max-height:34vh;overflow:auto;overflow-wrap:anywhere;white-space:pre-wrap}
.transcript article{padding:10px 0}
.transcript p{margin-left:10%;background:#213b4e;border-radius:12px;padding:10px}
.transcript b,.bot-access summary{color:var(--companion-accent)}
.bot-access{margin:0 0 16px}.bot-access summary{cursor:pointer;padding:8px 0}
.bot-access small{display:block;margin-bottom:8px}
</style>
