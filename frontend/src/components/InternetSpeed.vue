<template>
  <section class="pc-internet" :aria-label="t.title">
    <div class="summary">
      <div class="speed-top">
        <span>{{ t.down }}</span>
        <strong v-if="grade >= 0" :style="{color:colors[grade]}">{{ t.levels[grade] }}</strong>
        <span v-else>U1 · Cloudflare</span>
      </div>
      <div class="number">{{ number(result.down) }} <small>{{ t.unit }}</small></div>
      <div class="bands" aria-hidden="true">
        <i v-for="(c,i) in colors" :key="i" :style="{background:c,opacity:grade===-1||grade===i?1:0.46}" />
        <span v-if="grade >= 0" class="pointer" :style="{left:marker+'%'}" />
      </div>
      <div class="labels">
        <span v-for="(name,i) in t.levels" :key="i" :class="{best:grade===i}">{{ name }}<b>{{ ['< 5','5–20','20–100','100+'][i] }}</b></span>
      </div>
      <div class="speed-details">
        <div><span>{{ t.up }}</span><strong>{{ number(result.up) }} <small>{{ t.unit }}</small></strong></div>
        <div><span>{{ t.latency }}</span><strong>{{ number(result.latency) }} <small>{{ t.ms }}</small></strong></div>
      </div>
    </div>
    <div class="statusline" role="status" aria-live="polite">
      <span v-if="lost" class="warn">{{ t.lost }}</span>
      <span v-else-if="result.phase==='error'" class="warn">{{ error }}</span>
      <span v-else-if="result.running && result.retrying">{{ t.retry }} · {{ result.progress }}%</span>
      <span v-else-if="result.running">{{ stage }} · {{ result.progress }}%</span>
      <span v-else-if="result.finished">{{ t.done }} · {{ date }}<template v-if="result.retries"><br>{{ t.unstable }} · {{ result.retries }}</template></span>
      <span v-else-if="working">{{ t.connect }}</span>
      <span v-else>{{ t.hint }}</span>
    </div>
    <v-progress-linear v-if="result.running && !lost" :value="result.progress" color="primary" height="4" rounded class="mb-3" />
    <v-btn block :outlined="result.running" color="primary" :disabled="working || (!lost && !result.running && wait>0)" @click="toggle">
      {{ lost ? t.check : result.running ? t.stop : result.finished ? t.again : t.run }}{{ !lost && !result.running && wait ? ' ('+wait+')' : '' }}
    </v-btn>
    <p>{{ t.note }}</p>
  </section>
</template>

<script lang="ts">
import Vue from 'vue'
import { Component } from 'vue-property-decorator'
import { u1DataRequest } from '@/utils/u1DataClient'

const copy = {
  ru: {
    unstable:'Перебои связи с Cloudflare. Пропущено запросов', retry:'Повторное подключение к Cloudflare', title:'Скорость интернета', down:'Загрузка', up:'Отдача', latency:'Задержка TCP', levels:['Плохо','Средне','Хорошо','Отлично'],
    unit:'Мбит/с', ms:'мс', run:'Запустить тест', again:'Проверить ещё раз', stop:'Остановить', done:'Последний замер', connect:'Проверяем связь с U1…', check:'Обновить статус',
    note:'Тест идёт на U1 через Cloudflare. Передаются только тестовые данные, до 72 МБ за запуск. При начале печати тест остановится.',
    hint:'Шкала оценивает скорость загрузки из интернета на принтер.',
    lost:'Нет ответа от U1. Проверь подключение к принтеру.',
    busy:'Нужен свободный принтер. Дождись завершения печати или калибровки.', stopped:'Тест остановлен.', timeout:'Не удалось завершить замер с Cloudflare. Проверь подключение U1.',
    blocked:'Cloudflare отклонил тест. Повтори позже.', dns:'Принтер не смог найти speed.cloudflare.com. Проверь DNS и фильтры.', tls:'Не удалось установить HTTPS-соединение. Проверь часы принтера и сертификаты.',
    network:'U1 не завершил тест. Проверь доступ к speed.cloudflare.com.', missing:'В прошивке нет curl. Тест недоступен.'
  },
  en: {
    unstable:'Intermittent connection to Cloudflare. Missed requests', retry:'Reconnecting to Cloudflare', title:'Internet speed', down:'Download', up:'Upload', latency:'TCP latency', levels:['Poor','Fair','Good','Excellent'],
    unit:'Mbps', ms:'ms', run:'Start test', again:'Test again', stop:'Stop test', done:'Last test', connect:'Connecting to U1…', check:'Refresh status',
    note:'The U1 tests its connection to Cloudflare using up to 72 MB of test data. Starting a print stops the test.',
    hint:'The scale rates the printer’s internet download speed.',
    lost:'No response from the U1. Check your printer connection.', busy:'Wait for printing or calibration to finish.', stopped:'Test stopped.', timeout:'Cloudflare test timed out. Check the U1 connection.',
    blocked:'Cloudflare declined the test. Try later.', dns:'The U1 could not resolve speed.cloudflare.com. Check DNS and filters.', tls:'HTTPS failed. Check the printer clock and certificates.',
    network:'The test did not finish. Check access to speed.cloudflare.com.', missing:'This firmware does not include curl.'
  },
  de: {
    unstable:'Verbindungsprobleme mit Cloudflare. Fehlgeschlagene Anfragen', retry:'Verbindung zu Cloudflare wird erneut aufgebaut', title:'Internetgeschwindigkeit', down:'Download', up:'Upload', latency:'TCP-Latenz', levels:['Schwach','Mittel','Gut','Sehr gut'],
    unit:'Mbit/s', ms:'ms', run:'Test starten', again:'Erneut testen', stop:'Test stoppen', done:'Letzte Messung', connect:'Verbinde mit U1…', check:'Status aktualisieren',
    note:'Der U1 verwendet bis zu 72 MB Testdaten pro Messung mit Cloudflare. Bei Druckbeginn stoppt der Test.',
    hint:'Die Skala bewertet die Downloadgeschwindigkeit des Druckers aus dem Internet.',
    lost:'Der U1 antwortet nicht. Prüfe die Verbindung zum Drucker.', busy:'Warte, bis Druck oder Kalibrierung beendet sind.', stopped:'Test gestoppt.', timeout:'Zeitüberschreitung beim Cloudflare-Test. Prüfe die U1-Verbindung.',
    blocked:'Cloudflare hat den Test abgelehnt. Bitte später erneut versuchen.', dns:'Der U1 konnte speed.cloudflare.com nicht auflösen. Prüfe DNS und Filter.', tls:'HTTPS fehlgeschlagen. Prüfe Uhrzeit und Zertifikate am Drucker.',
    network:'Test nicht abgeschlossen. Prüfe den Zugriff auf speed.cloudflare.com.', missing:'In dieser Firmware ist curl nicht verfügbar.'
  }
}
type Data = { retries?:number; retrying?:boolean; phase:string; running:boolean; progress:number; wait:number; down?:number; up?:number; latency?:number; finished?:number; reason?:string }
export function speedTitle (locale:string) { return language(locale).title }
function language (locale:string) { return copy[locale.split('-')[0] as keyof typeof copy] || copy.en }

@Component
export default class InternetSpeed extends Vue {
  result:Data={phase:'idle',running:false,progress:0,wait:0}
  colors=['#ff777a','#ffbf53','#60c8ff','#66e4a4']
  working=false
  lost=false
  wait=0
  timer=0
  closed=false
  get t () {return language(this.$i18n.locale)}
  get grade () {
    const n=this.result.down
    return n==null ? -1 : n<5 ? 0 : n<20 ? 1 : n<100 ? 2 : 3
  }
  get marker () {
    const n=this.result.down || 0
    const i=Math.max(0,this.grade)
    const ticks=[0,5,20,100,500]
    return Math.max(1,Math.min(99,25*(i+(n-ticks[i])/(ticks[i+1]-ticks[i]))))
  }
  get date () { return new Date((this.result.finished || 0)*1000).toLocaleString(this.$i18n.locale) }
  get stage () { return this.result.phase==='latency' ? this.t.latency : this.result.phase==='up' ? this.t.up : this.t.down }
  get error () { return (this.t as Record<string,any>)[this.result.reason || 'network'] || this.t.network }
  number (v?:number) {return v==null ? '—' : v.toLocaleString(this.$i18n.locale,{maximumFractionDigits:v<1 ? 3 : 1})}
  mounted () { void this.fetchState('status') }
  beforeDestroy () { this.closed=true; window.clearTimeout(this.timer) }
  toggle () { void this.fetchState(this.lost ? 'status' : this.result.running ? 'stop' : 'start') }
  next () {
    if (this.closed || this.lost) return
    if (this.result.running) {
      this.timer=window.setTimeout(()=>{ void this.fetchState('status',true) },800)
    } else if (this.wait>0) {
      this.timer=window.setTimeout(()=>{this.wait--; this.next()},1000)
    }
  }
  sequence=0
  async fetchState (action:string,background=false) {
    if (this.working || this.closed) return
    const id=++this.sequence
    window.clearTimeout(this.timer)
    this.working=!background
    try {
      const data=await u1DataRequest<Data>('internet_speed',{action,confirm:action==='start'},9000)
      if (id!==this.sequence || this.closed) return
      this.result=data
      this.wait=data.wait || 0
      this.lost=false
    } catch { if(id===this.sequence) this.lost=true }
    finally { if (id===this.sequence && !this.closed) {this.working=false; this.next()} }
  }
}
</script>

<style scoped>
.pc-internet{padding:4px 0 2px;font-variant-numeric:tabular-nums;line-height:1.35}
.summary{border:1px solid #7ba0be61;background:#081827;color:#eff7ff;border-radius:15px;padding:16px}
.speed-top,.speed-details{display:flex;justify-content:space-between;font-size:14px;color:#c0d4e4;gap:6px;flex-wrap:wrap}
.number{font-size:clamp(32px,8vw,42px);line-height:1.25;font-weight:700;margin:4px 0 16px}
small{font-size:13px;font-weight:400;color:#bed3e5}
.bands,.labels{display:grid;grid-template-columns:repeat(4,1fr);gap:3px;position:relative;text-align:center}
.bands i{height:9px;border-radius:2px}
.pointer{position:absolute;height:21px;width:5px;top:-6px;background:white;border-radius:5px;transform:translateX(-50%);box-shadow:0 0 0 2px #081827;transition:left .35s}
.labels{margin:11px 0 16px;font-size:12px;color:#b5c7d7}
.labels .best {color:white;font-weight:700}
.labels b{display:block;font-size:11px;font-weight:400;margin-top:3px}
.speed-details{border-top:1px solid #36506b;padding-top:12px}
.speed-details strong{display:block;color:white;font-size:20px;margin-top:3px}
.statusline{font-size:14px;min-height:44px;padding:12px 0;overflow-wrap:anywhere}
.warn{color:inherit}
.pc-internet .v-btn{min-height:44px;text-transform:none;letter-spacing:normal}
.pc-internet p{font-size:13px;opacity:.82;margin:12px 0 4px;line-height:1.45}
@media(max-width:440px){.summary{padding:12px 8px}.labels,.labels b{font-size:10px}.speed-details,.speed-top{font-size:12px}.speed-details strong{font-size:17px}.speed-details small{font-size:11px}}
</style>
