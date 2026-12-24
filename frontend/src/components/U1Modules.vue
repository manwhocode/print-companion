<template>
  <section class="pc-modules">
    <b3-https v-if="!secure" section="modules" />
    <p>{{ t.info }}</p>
    <div v-if="capabilities" class="capabilities">
      <h4>{{ t.printFeatures }}</h4>
      <div v-for="name in printFeatures" :key="name" class="module-row">
        <span>{{ t[name] }}</span>
        <small>{{ capabilities[name] ? t.available : t.unsupported }}</small>
      </div>
    </div>
    <v-alert v-if="failed" dense type="warning">{{ t.error }}</v-alert>
    <v-alert v-if="blocked" dense type="info">{{ t.blocked }}</v-alert>
    <template v-if="before">
      <h4>{{ t.services }}</h4>
      <div class="plans">
        <v-btn v-for="name in plans" :key="name" small :outlined="selected !== name" :color="selected === name ? 'primary' : undefined"
          :aria-pressed="selected === name" :disabled="locked" @click="choose(name)">{{ name }}</v-btn>
      </div>
      <small v-if="!selected">{{ t.custom }}</small>
      <template v-for="key in keys">
        <div v-if="key === 'schedule'" :key="'machine-heading'" class="mt-4">
          <h4>{{ t.equipment }}</h4>
          <p>{{ t.guard }}</p>
        </div>
      <div :key="key" class="module-row">
        <v-switch v-model="draft[key]" class="ma-0" dense hide-details :label="names[key]"
          :disabled="locked || !available(key)" />
        <small v-if="!available(key)">{{ reason(key) }}</small>
      </div>
      </template>
    </template>
    <div class="actions">
      <v-btn outlined small :disabled="busy" @click="load">{{ $u1t('Обновить статус') }}</v-btn>
      <v-btn v-if="secure" color="primary" depressed small :loading="busy" :disabled="locked || !changed" @click="save">
        {{ $u1t('Сохранить') }}
      </v-btn>
      <v-icon v-if="saved && !changed" color="success" role="status">$check</v-icon>
    </div>
  </section>
</template>
<script lang="ts">
import Vue from 'vue'
import { Component } from 'vue-property-decorator'
import { modules, moduleLabels, moduleKeys, presets, integrations } from '@/utils/u1Modules'
import type { ModuleName, ModuleState, Selection } from '@/utils/u1Modules'

@Component
export default class U1Modules extends Vue {
  before: ModuleState | null = null
  draft: Selection = {}
  busy = false
  saved = false
  keys = moduleKeys
  plans = Object.keys(presets)
  printFeatures = ['pressureAdvance','temperatures','motion'] as const
  get capabilities () { return modules.state.capabilities }
  get t () { return moduleLabels(this.$i18n.locale) }
  get names () { return { ...this.t, camera:this.t.camera, telegram:'Telegram', voice:'Alexa', assistant:'GPT', notifications:this.t.notifications } }
  get secure () { return location.protocol === 'https:' && window.isSecureContext }
  get blocked () { return modules.state.blocked }
  get failed () { return modules.state.failed }
  get locked () { return this.busy || this.failed || !this.secure }
  available (key:ModuleName) { return this.before?.[key] === 'on' || this.before?.[key] === 'off' }
  reason (key: ModuleName) {
    const status = this.before?.[key]
    return status && status !== 'on' && status !== 'off' ? this.t[status] : ''
  }
  get selected () {
    return this.plans.find(name => integrations.every(key => !!this.draft[key] === presets[name].includes(key)))
  }
  get changes () {
    const changes: Selection = {}
    for (const key of this.keys) {
      if (this.available(key) && this.draft[key] !== (this.before?.[key] === 'on')) changes[key] = !!this.draft[key]
    }
    return changes
  }
  get changed () { return Object.keys(this.changes).length > 0 }
  choose (name: string) {
    for (const key of integrations) if (this.available(key)) this.$set(this.draft, key, presets[name].includes(key))
  }
  sync () {
    this.before = modules.state.current
    for (const key of this.keys) this.$set(this.draft, key, this.before?.[key] === 'on')
  }
  mounted () { void this.load() }
  async load () {
    this.busy = true
    this.saved = false
    if (await modules.refresh()) this.sync()
    this.busy = false
  }
  async save () {
    if (!this.before || !this.changed || this.locked) return
    this.busy = true
    this.saved = await modules.save(this.before, this.changes)
    if (this.saved) this.sync()
    this.busy = false
  }
}
</script>
<style scoped>
.capabilities { margin-bottom:16px }
.capabilities .module-row { justify-content:space-between }
.pc-modules h4 { margin: 0 0 8px }
.pc-modules p { font-size: .9rem; line-height: 1.5 }
.module-row, .actions, .plans { display:flex; align-items:center; gap:8px; flex-wrap:wrap }
.plans .v-btn { flex:1; min-width:64px }
.module-row { min-height:50px; justify-content:space-between; border-bottom:1px solid #8199b733 }
.actions { margin-top:16px }
.module-row small { opacity:.8 }
.pc-modules .v-btn { letter-spacing:normal; text-transform:none }
</style>
