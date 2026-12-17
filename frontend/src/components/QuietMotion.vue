<template>
  <section class="quiet-motion">
    <p>{{ t.about }}</p>
    <div v-if="state">
      <strong>{{ state.pending ? t.pending : state.enabled ? t.on : t.off }}</strong>
      <dl>
        <div v-for="row in rows" :key="row[0]">
          <dt>{{ row[1] }}</dt>
          <dd>{{ value(state.active[row[0]]) }} → <b>{{ value((state.pending ? state.current : state.target)[row[0]]) }}</b></dd>
        </div>
      </dl>
      <p>{{ t.note }}</p>
      <v-alert dense type="warning">{{ t.warn }}</v-alert>
      <v-alert v-if="blocked" dense type="info">{{ blocked }}</v-alert>
      <template v-else>
        <label><input v-model="confirmed" type="checkbox" :disabled="busy">{{ t.confirm }}</label>
        <button class="apply" type="button" :disabled="busy || !confirmed" @click="apply">{{ state.pending ? t.restart : state.enabled ? t.restore : t.enable }}</button>
      </template>
    </div>
    <p role="status" v-if="message">{{ message }}</p>
    <button type="button" :disabled="busy" @click="load">{{ t.refresh }}</button>
    <a target="_blank" rel="noopener noreferrer" href="https://www.reddit.com/r/snapmaker/comments/1rl1qcd/guide_making_the_u1_significantly_quieter/">u/tanvach · Reddit ↗</a>
  </section>
</template>
<script lang="ts">
import Vue from 'vue'
import { Component } from 'vue-property-decorator'
import { u1DataRequest } from '@/utils/u1DataClient'
import { SocketActions } from '@/api/socketActions'
const copy={
  ru:{about:'Тише при печати и перемещениях. Сравни текущие значения с предлагаемыми. Профиль ограничивает скорость и ускорение, в том числе при бусте.',on:'Тихий режим включён',off:'Тихий режим выключен',pending:'Ожидается перезапуск Klipper',speed:'Скорость, мм/с',accel:'Ускорение, мм/с²',z:'Ускорение Z, мм/с²',corner:'На углах, мм/с',note:'999999 включает StealthChop на всех скоростях. В SHAKE_Z меняется только возврат ускорения Z. Токи моторов и экструдеры сохраняются.',warn:'Печать может идти дольше. StealthChop может снизить крутящий момент и точность. После перезапуска освободи стол и проверь парковку осей перед печатью.',confirm:'Стол свободен. Разрешаю сохранить профиль и перезапустить Klipper.',restart:'Применить сохранённое',enable:'Создать копию и включить',restore:'Вернуть прежние значения',refresh:'Обновить',idle:'Дождись завершения печати и выключения нагрева.',unsupported:'Текущая конфигурация не подходит для этого профиля.',read:'Нет доступа на запись в printer.cfg.',error:'Не удалось подтвердить настройки. Обнови состояние и проверь printer.cfg.',done:'Запрошен перезапуск Klipper. После подключения проверь состояние.'},
  en:{about:'Quieter printing and travel. Compare current and proposed settings. Motion limits also apply to boost.',on:'Quiet mode enabled',off:'Quiet mode disabled',pending:'Klipper restart pending',speed:'Speed, mm/s',accel:'Acceleration, mm/s²',z:'Z acceleration, mm/s²',corner:'Corner speed, mm/s',note:'999999 keeps StealthChop on at all speeds. Only the final Z acceleration reset changes in SHAKE_Z. Motor currents and extruders stay unchanged.',warn:'Printing can take longer. StealthChop may reduce torque and accuracy. Clear the plate and test homing after restart before printing.',confirm:'The plate is clear. Save settings and restart Klipper.',restart:'Apply saved settings',enable:'Back up and enable',restore:'Restore previous values',refresh:'Refresh',idle:'Wait until the printer is idle and heating is off.',unsupported:'Current configuration is incompatible.',read:'printer.cfg is read-only.',error:'Could not verify settings. Refresh and check printer.cfg.',done:'Klipper restart requested. Check status after reconnecting.'},
  de:{about:'Leiser drucken und verfahren. Vergleiche aktuelle und geplante Werte. Die Grenzen gelten auch beim Boost.',on:'Leiser Modus aktiv',off:'Leiser Modus aus',pending:'Klipper-Neustart ausstehend',speed:'Geschwindigkeit, mm/s',accel:'Beschleunigung, mm/s²',z:'Z-Beschleunigung, mm/s²',corner:'Ecken, mm/s',note:'999999 aktiviert StealthChop dauerhaft. In SHAKE_Z ändert sich nur das Zurücksetzen der Z-Beschleunigung. Motorströme und Extruder bleiben unverändert.',warn:'Drucke können länger dauern. StealthChop kann Drehmoment und Genauigkeit reduzieren. Nach dem Neustart das Bett räumen und die Referenzfahrt vor dem Druck prüfen.',confirm:'Das Bett ist frei. Einstellungen speichern und Klipper neu starten.',restart:'Gespeicherte Werte anwenden',enable:'Sichern und aktivieren',restore:'Vorherige Werte wiederherstellen',refresh:'Aktualisieren',idle:'Warte, bis der Drucker frei und die Heizung aus ist.',unsupported:'Konfiguration nicht kompatibel.',read:'printer.cfg ist schreibgeschützt.',error:'Einstellungen nicht bestätigt. Aktualisieren und printer.cfg prüfen.',done:'Neustart angefordert. Status nach der Verbindung prüfen.'}
}
type Values=Record<string,number|null>
interface QuietState {hash:string;enabled:boolean;pending:boolean;canWrite:boolean;supported:boolean;idle:boolean;active:Values;current:Values;target:Values}
@Component
export default class QuietMotion extends Vue {
  state:QuietState|null=null
  busy=false
  confirmed=false
  message=''
  get t () {return copy[this.$i18n.locale.split('-')[0] as keyof typeof copy]||copy.en}
  get rows () {return [['max_velocity',this.t.speed],['max_accel',this.t.accel],['max_z_accel',this.t.z],['square_corner_velocity',this.t.corner],['x','StealthChop X'],['y','StealthChop Y'],['z','StealthChop Z'],['reset','SHAKE_Z · Z']]}
  get blocked () {
    if(!this.state?.canWrite)return this.t.read
    if(!this.state.supported && !this.state.pending)return this.t.unsupported
    if(!this.state.idle || ['printing','paused'].includes(this.$typedState.printer.printer.print_stats?.state||''))return this.t.idle
    return ''
  }
  value(v:number|null) {return v==null?'—':v}
  mounted () {void this.load()}
  async load () {
    this.busy=true
    this.confirmed=false
    this.message=''
    this.state=null
    try {this.state=await u1DataRequest<QuietState>('quiet_state',{},10000)}
    catch {this.message=this.t.error}
    finally {this.busy=false}
  }
  async apply () {
    if(this.busy||!this.state||!this.confirmed||this.blocked)return
    this.busy=true
    this.confirmed=false
    const saved=this.state
    this.state=null
    try {
      const plan=saved.pending?saved:await u1DataRequest<{hash:string}>('quiet_apply',{hash:saved.hash,enabled:!saved.enabled,confirm:true},12000)
      await u1DataRequest('quiet_restart_check',{hash:plan.hash,confirm:true},8000)
      await SocketActions.printerRestart()
      this.message=this.t.done
    } catch {this.message=this.t.error}
    finally {this.busy=false}
  }
}
</script>
<style scoped>
.quiet-motion{margin:12px 0;color:#dce9f7;font-size:14px}
.quiet-motion dl{margin:12px 0}
.quiet-motion dl div{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:4px;padding:7px 0;border-bottom:1px solid #47607866}
.quiet-motion dd{white-space:nowrap;margin:0;font-variant-numeric:tabular-nums}
.quiet-motion b,.quiet-motion a{color:var(--companion-accent,#ffd65a)}
.quiet-motion input{appearance:auto;width:17px;height:17px;vertical-align:middle;margin-right:8px}
.quiet-motion button{color:inherit;border:1px solid #52718d;border-radius:9px;padding:8px 12px;margin:12px 10px 0 0}
.quiet-motion .apply{width:100%;background:var(--companion-accent,#ffd65a);color:#091422;font-weight:700}
.quiet-motion button:disabled{opacity:.5}
</style>
