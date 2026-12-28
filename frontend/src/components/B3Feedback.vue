<template>
  <v-dialog :value="true" @input="!$event && $emit('close')" max-width="610" scrollable content-class="u1-dialog u1-unified-dialog">
    <v-card class="pc-feedback">
      <u1-dialog-close @close="$emit('close')" />
      <v-card-title>{{ title }}</v-card-title>
      <v-card-text>
        <div v-if="receipt" ref="receiptBlock" tabindex="-1" @keydown.esc.stop="$emit('close')">
          <v-alert type="success" role="status">{{ tr(7) }} · {{ receipt }}</v-alert>
        </div>
        <template v-else>
        <p>{{ tr(6) }}</p>
        <v-text-field outlined dense type="email" required maxlength="254" autocomplete="email" :label="tr(9)+' *'" v-model="email" :disabled="sending" :error-messages="email && !validEmail ? [tr(9)+' · name@example.com'] : []" />
        <v-textarea :disabled="sending" v-model="message" rows="4" outlined counter maxlength="4000" :label="tr(bug?2:3)" />
        <v-checkbox :disabled="sending" v-if="bug" v-model="include" class="mt-0" hide-details :label="tr(4)" @change="diagnose" />
        <v-progress-linear v-if="busy" indeterminate class="my-2"/>
        <details v-if="include && log" open class="my-3">
          <summary>U1 · {{ $u1t('История ошибок') }}</summary><pre>{{ log }}</pre>
          <v-btn small outlined :href="'data:text/plain;charset=utf-8,'+encode(log)" download="Print-Companion-U1.log">↓ U1.log</v-btn>
        </details>
        <v-file-input :disabled="sending" outlined dense show-size clearable class="mt-4" accept="image/jpeg,image/png,image/webp" :label="tr(5)+' · JPG, PNG, WebP ≤ 10 MB'" @change="photo" />
        <v-alert dense type="warning" v-if="error">{{ error }}</v-alert>
        <img v-if="preview" :src="preview" alt="Preview" class="preview"/>
        <v-btn block color="primary" :disabled="!ready" :loading="sending" @click="send">{{ $u1t('Отправить') }}</v-btn>
      </template>
        <div v-if="history.length" class="mt-4">
          <strong>{{ tr(10) }}</strong>
          <div v-for="item in history" :key="item.id" class="my-2">
            <v-btn outlined small @click="loadReplies(item.id)">№ {{ item.id.slice(0,8) }} · {{ tr(10) }}</v-btn>
            <a :href="'https://manwhocode.github.io/print-companion-feedback/#reply-'+item.id" rel="noreferrer noopener" target="_blank" class="ml-2">{{ tr(12) }}</a>
            <div v-if="selected===item.id" role="status" style="white-space:pre-wrap;overflow-wrap:anywhere">{{ replies }}</div>
          </div>
        </div>
      </v-card-text>
    </v-card>
  </v-dialog>
</template>
<script lang="ts">
import Vue from 'vue'
import { Component, Prop } from 'vue-property-decorator'
import { readU1Item } from '@/utils/u1PrinterApi'
import translations from '@/locales/pc-feedback.json'
@Component
export default class B3Feedback extends Vue {
  @Prop({required:true}) readonly kind!: 'bug'|'idea'
  sending=false
  receipt=''
  failed=false
  converting=false
  previous=''
  requestId=''
  email=''
  message=''
  selected=''
  replies=''
  history: {id:string;time:number}[]=[]
  get storageKey () {return 'pc-feedback-'+this.kind}
  mounted () {
    try {
      const rows=JSON.parse(localStorage.getItem(this.storageKey)||'[]') as {id:string;time:number}[]
      this.history=rows.filter(v=>/^[a-f0-9]{32}$/.test(v.id)&&v.time>Date.now()-2592000000).slice(0,10)
    } catch { /* optional browser history */ }
  }
  async loadReplies (id:string) {
    this.selected=id;this.replies='…'
    try {
      const r=await fetch('https://print-companion-feedback.print-companion-u1.workers.dev/api/answers',{method:'POST',credentials:'omit',referrerPolicy:'no-referrer',redirect:'error',headers:{'Content-Type':'application/json'},body:JSON.stringify({id})})
      if(!r.ok)throw new Error()
      const data=await r.json() as {answers:{answer:string}[]}
      if(this.selected===id)this.replies=data.answers.map(a=>a.answer).join('\n\n')||this.tr(11)
    } catch {if(this.selected===id)this.replies=this.$u1t('Ошибка')}
  }
  get validEmail () { return /^[a-z0-9._+%-]{1,64}@[a-z0-9-]+(?:\.[a-z0-9-]+)+$/i.test(this.email.trim())&&!this.email.includes('..')&&this.email.length<=254 }
  include=false
  busy=false
  log=''
  logError=''
  photoError=''
  preview=''
  generation=0
  encode=encodeURIComponent
  get error () { return this.photoError || this.logError || (this.failed ? this.tr(8) : '') }
  get ready () {
    return this.validEmail && !!this.message.trim() && this.message.length<=4000 && !this.busy && !this.sending && !this.converting &&
      (!this.include || (!!this.log && !this.logError)) && !this.photoError
  }
  async send () {
    if (!this.ready || this.receipt) return
    this.sending=true;this.failed=false
    const controller=new AbortController()
    const timer=setTimeout(()=>controller.abort(),30000)
    try {
      const body={kind:this.kind,email:this.email.trim(),telegram:true,message:this.message.trim(),details:this.include?this.log:'',photo:this.preview}
      const fingerprint=JSON.stringify(body)
      if (fingerprint!==this.previous) {
        this.requestId=Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,'0')).join('')
        this.previous=fingerprint
      }
      const r=await fetch('https://print-companion-feedback.print-companion-u1.workers.dev/api/feedback',{
        method:'POST',credentials:'omit',referrerPolicy:'no-referrer',redirect:'error',signal:controller.signal,
        headers:{'Content-Type':'application/json'},body:JSON.stringify({...body,id:this.requestId})
      })
      if (!r.ok || (await r.json() as {id:string}).id!==this.requestId) throw new Error()
      this.history=[{id:this.requestId,time:Date.now()},...this.history].slice(0,10)
      try {localStorage.setItem(this.storageKey,JSON.stringify(this.history))} catch { /* receipt remains on screen */ }
      this.email=''
      this.receipt=this.requestId.slice(0,8)
      this.message='';this.previous='';this.resetPhoto();this.log=''
      this.$nextTick(() => (this.$refs.receiptBlock as HTMLElement | undefined)?.focus())
    } catch { this.failed=true }
    finally { clearTimeout(timer);this.sending=false }
  }
  get bug () { return this.kind==='bug' }
  tr (index:number) {
    const labels=translations as Record<string,string[]>
    return (labels[this.$i18n.locale] || labels[this.$i18n.locale.split('-')[0]] || labels.en)[index]
  }
  get title () { return this.tr(this.bug?0:1) }
  async diagnose () {
    this.log='';this.logError=''
    if (!this.include) return
    this.busy=true
    try {
      interface Entry { time:number;code:string }
      const result=await readU1Item<{errors?:Entry[]}>('u1_spool_usage_v1')
      const events=result.data.result.value.errors
      if (!Array.isArray(events)) throw new Error()
      const lines=events.filter(e=>Number.isFinite(e.time) && e.time>0 && e.time<1e11 && /^(?:[0-9]{4}(-[0-9]{4}){3}|PRINT_MESSAGE)$/.test(e.code))
        .sort((a,b)=>b.time-a.time).slice(0,10).map(e=>new Date(e.time*1000).toISOString()+' '+e.code)
      this.log=['Print Companion · U1 · B3 · 0.1.14-pre', 'UTC · '+lines.length, ...lines].join('\n')
    } catch { this.logError=this.$u1t('История ошибок')+' · '+this.$u1t('Ошибка') }
    finally { this.busy=false }
  }
  resetPhoto () {
    this.converting=false
    this.preview='';this.photoError=''
  }
  beforeDestroy () { this.generation++;this.resetPhoto() }
  async photo (file?:File) {
    const generation=++this.generation
    this.resetPhoto()
    if (!file) return
    this.converting=true
    try {
      if (!/^image\/(jpeg|png|webp)$/.test(file.type) || file.size>10*1024*1024) throw new Error()
      const bitmap=await createImageBitmap(file)
      const canvas=document.createElement('canvas')
      const scale=Math.min(1,1280/Math.max(bitmap.width,bitmap.height))
      canvas.width=Math.max(1,Math.round(bitmap.width*scale)); canvas.height=Math.max(1,Math.round(bitmap.height*scale))
      const context=canvas.getContext('2d')
      try { if (!context) throw new Error(); context.drawImage(bitmap,0,0,canvas.width,canvas.height) }
      finally { bitmap.close() }
      if (generation!==this.generation) return
      for (const q of [.84,.65,.45,.28]) {
        const data=canvas.toDataURL('image/jpeg',q)
        if (data.startsWith('data:image/jpeg;base64,') && data.length<=510000) { this.preview=data;return }
      }
      throw new Error()
    } catch { if (generation===this.generation) this.photoError=this.$u1t('Ошибка')+' · JPG, PNG, WebP ≤ 10 MB' }
    finally { if (generation===this.generation) this.converting=false }
  }
}
</script>
<style scoped>
.pc-feedback .v-card__title { padding-inline-end:118px;word-break:normal;overflow-wrap:anywhere;line-height:1.3 }
.pc-feedback pre { font-size:12px;line-height:1.6;overflow:auto;background:#081626;padding:10px;border-radius:8px }
.preview { display:block;object-fit:contain;max-height:180px;max-width:100%;margin:0 auto 12px;border-radius:9px }
.pc-feedback .v-btn { max-width:100%;white-space:normal;height:auto;min-height:40px;margin-bottom:6px;letter-spacing:normal;text-transform:none }
.pc-feedback >>> .v-btn__content { flex:1 1 auto;overflow-wrap:anywhere }

</style>
