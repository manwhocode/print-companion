<template>
<div>
  <v-btn icon class="cover-fan-button" :disabled="!power.connected" :aria-label="$u1t('Вентиляторы крышки')" :title="power.connected ? $u1t('Вентиляторы крышки') : $u1t('Крышка не подключена.')" @click="open"><v-icon>{{ fanIcon }}</v-icon></v-btn>
  <v-dialog v-model="opened" content-class="u1-dialog u1-unified-dialog" max-width="480" scrollable>
    <v-card>
      <u1-dialog-close @close="opened = false" />
      <v-card-title>{{ $u1t("Вентиляторы крышки") }}</v-card-title>
      <v-card-text>
        <v-alert v-if="error" dense type="error" dismissible @input="error = ''">{{ error }}</v-alert>
        <p>{{ $u1t("Только вентиляторы верхнего кожуха. Штатные защиты и автоматическое охлаждение сохраняются и могут повысить скорость, в том числе при выборе 0%.") }}</p>
        <p v-if="!cover && !busy && !error" role="status">{{ $u1t("Нет готового соединения с принтером") }}</p>
        <template v-if="cover">
          <p v-if="!power.connected || cover.power_detected !== true">{{ $u1t("Крышка не подключена.") }}</p>
          <div v-for="row in rows" :key="row.key" class="mb-5">
            <strong>{{ row.label }}</strong><span class="float-right">{{ $u1t("Сейчас") }} {{ actual(row.key) }}%</span>
            <v-slider v-model="values[row.key]" min="0" max="100" step="5" thumb-label :disabled="busy || !power.connected || cover.power_detected !== true" hide-details />
            <div class="cover-actions"><v-btn outlined :disabled="busy || !power.connected || cover.power_detected !== true" @click="apply(row.key, 0)">{{ $u1t("0% · выключить") }}</v-btn><v-btn color="primary" :disabled="busy || !power.connected || cover.power_detected !== true" :loading="busy" @click="apply(row.key, values[row.key])">{{ $u1t("Применить") }} {{ values[row.key] }}%</v-btn></div>
          </div>
          <p v-if="cover.inner_fan.delay">{{ $u1t("Задержка отключения внутреннего вентилятора:") }} {{ cover.inner_fan.delay }} {{ $u1t("с.") }}</p>
        </template>
        <p v-if="notice" role="status">{{ notice }}</p>
      </v-card-text>
    </v-card>
  </v-dialog>
</div>
</template>
<script lang="ts">
import { printerStream } from '@/utils/u1PrinterApi'
import { pollWhileVisible } from '@/utils/u1Polling'
import { u1t } from '@/plugins/i18n'

import Vue from 'vue'
import { Component } from 'vue-property-decorator'
import { mdiFan } from '@mdi/js'
import { coverPower, coverStatus, setCoverFan, type Fan, type Cover } from '@/utils/u1CoverFans'
@Component
export default class U1CoverFans extends Vue {
  power = coverPower
  fanIcon = mdiFan
  opened = false
  busy = false
  error = ''
  notice = ''
  cover: Cover | null = null
  values = { exhaust: 0, inner: 0 }
  get rows (): {key: 'exhaust' | 'inner'; label:string}[] { return [{ key: 'exhaust', label: u1t("Вытяжка") }, { key: 'inner', label: u1t("Циркуляция") }] }
  generation = 0
  stopPolling: (() => void) | null = null
  stopStream: (() => void) | null = null
  mounted () {
    this.stopStream = printerStream.subscribe(changes => {
      if (changes.has('reset')) { this.generation++; this.cover=null; return }
      if (!this.opened || this.busy || document.hidden || !changes.has('fans')) return
      const status = printerStream.status
      const current = status.purifier
      if (status.webhooks?.state === 'ready' && current?.exhaust_fan && current.inner_fan) {
        this.generation++
        this.cover = current
      }
    })
    this.stopPolling = pollWhileVisible(() => this.refresh(), () => this.cover && printerStream.status.purifier ? 12000 : 1500, {
      immediate: false, enabled: () => this.opened && !this.busy && !this.reading
    })
  }
  beforeDestroy () {
    this.generation++
    this.stopStream?.()
    this.stopPolling?.()
  }
  reading = false
  async refresh () {
    const generation = this.generation
    this.reading = true
    try {
      const current = await coverStatus()
      if (generation === this.generation && this.opened) this.cover = current.purifier
    } catch {
      if (generation===this.generation) this.cover=null
    } finally { this.reading=false }
  }
  actual (key: Fan) {
    return Math.round((this.cover?.[key==='inner'?'inner_fan':'exhaust_fan'].speed ?? 0)*100)
  }
  async open () {
    if (this.busy || !this.power.connected) return
    this.generation++
    this.opened=true
    this.busy=true
    this.error=''
    this.notice=''
    this.cover=null
    try {
      this.cover=(await coverStatus()).purifier
      this.values={exhaust:this.actual('exhaust'),inner:this.actual('inner')}
    } catch { this.error=u1t('Нет готового соединения с принтером') }
    finally { this.busy=false }
  }
  async apply (fan:Fan, percent:number) {
    if (this.busy || !this.opened || !this.power.connected) return
    const generation = ++this.generation
    this.busy=true
    this.error=''
    this.notice=''
    try {
      const status = await coverStatus()
      if (!this.opened || this.generation !== generation) return
      this.cover=status.purifier
      await setCoverFan(status,fan,percent)
      this.values[fan]=percent
      this.cover=(await coverStatus()).purifier
      this.notice=u1t("Запрошено {p0}%. Фактически {p1}%. Штатная автоматика и ночной режим имеют приоритет.", {p0:percent,p1:this.actual(fan)})
    } catch (e) {
      this.error=e instanceof Error && e.name==='Error' && e.message!=='Rejected' ? e.message :
        u1t("Не удалось подтвердить выполнение. Команда могла остаться в очереди U1; повторно автоматически не отправляется. ")
      // The visible poll will reconcile the next reading. Never resend a failed command.
      this.cover=null
    } finally { this.busy=false }
  }

}
</script>
<style scoped>
.cover-fan-button { width:40px;height:40px;border:1px solid rgba(127,127,127,.25);border-radius:50% }
.cover-actions { display:flex;gap:8px }.cover-actions > * { flex:1;min-width:0;font-size:12px;letter-spacing:0 }
</style>
