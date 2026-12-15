def apply(src):
    view=src/'views/U1Filaments.vue'
    v=view.read_text('utf8')
    v=v.replace('import CalHelp from',"""import OrcaGuide from '@/components/OrcaGuide.vue'
import flowText from '@/utils/flowText.json'
import CalHelp from""").replace('CalHelp, U1Calibration,','OrcaGuide, CalHelp, U1Calibration,')
    v=v.replace('  themes = themes',"""  raceStyle=(()=>{try{return localStorage.getItem('pc.u1.race')||'false'}catch{return 'false'}})()
  get raceLabels () {return flowText[this.$i18n.locale.split('-')[0] as keyof typeof flowText]||flowText.en}
  saveRace (style:string,on:boolean) {
    this.raceStyle=on?style:'false'
    try {localStorage.setItem('pc.u1.race',this.raceStyle)} catch { /* local only */ }
  }
  themes = themes""")
    v=v.replace(':accent-color="accentColor"',':race-style="raceStyle" :accent-color="accentColor"',1)
    k=v.index('</fieldset>',v.index('<fieldset class="theme-options">'))
    v=v[:k]+"""  <v-switch class="race-toggle" :input-value="raceStyle==='true'" :label="'🏁 '+raceLabels.race" hide-details @change="saveRace('true',$event)" />
              <v-switch class="winter-toggle" :input-value="raceStyle==='winter'" :label="'🎄 '+raceLabels.winter" hide-details @change="saveRace('winter',$event)" />
            """+v[k:]
    start=v.index('class="machine-calibrations"')
    end=v.index('</v-expansion-panels>',start)
    panels=v[start:end]
    assert panels.count('</v-expansion-panel-content>')==8
    for i in range(8):
        panels=panels.replace('</v-expansion-panel-content>',f'<orca-guide :index="{i}"/>@@END@@',1)
    v=v[:start]+panels.replace('@@END@@','</v-expansion-panel-content>')+v[end:]
    view.write_text(v,'utf8')
    footer=src/'components/U1Support.vue'
    links=footer.read_text('utf8')
    assert links.count('class="support-socials"')==1
    links=links.replace('import { mdiInstagram,','import { mdiYoutube, mdiInstagram,').replace('  instagramIcon =','  youtubeIcon = mdiYoutube\n  instagramIcon =')
    links=links.replace('>Instagram</v-btn>', '''>Instagram</v-btn>
        <v-btn small outlined href="https://www.youtube.com/@Snapmaker-U1-Companion" target="_blank" rel="noopener noreferrer"><v-icon left small>{{ youtubeIcon }}</v-icon>YouTube</v-btn>''')
    assert 'youtubeIcon = mdiYoutube' in links and '@Snapmaker-U1-Companion' in links
    footer.write_text(links,'utf8')
    player=src/'components/U1PrintPlayer.vue'
    v=player.read_text('utf8')
    assert v.count('U1_ADJUST_PRINT_SPEED')==1
    v=v.replace('U1_ADJUST_PRINT_SPEED','PC_ADJUST_PRINT_SPEED')
    v=v.replace('import U1MagnetPause from',"""import FlowRace from './FlowRace.vue'
import BoostPanel from './BoostPanel.vue'
import U1MagnetPause from""").replace('components: { U1MagnetPause,','components: { FlowRace, BoostPanel, U1MagnetPause,')
    v=v.replace('  @Prop({ type: String, default:', '  @Prop({type:String}) readonly raceStyle!:string\n  @Prop({ type: String, default:',1)
    v=v.replace('<div class="player-progress">','''<flow-race v-if="raceStyle==='true'||raceStyle==='winter'" :winter="raceStyle==='winter'" :state="state" :gain="splitSpeed?.gain || 0"/>
      <div v-else class="player-progress">''')
    v=v.replace('  <u1-magnet-pause>', '  <boost-panel :state="state" :speed="splitSpeed" @refresh="load"/>\\n  <u1-magnet-pause>'.replace('\\n','\n'))
    v=v.replace('interface SplitSpeed { job:', 'interface SplitSpeed { gain?:number; boost?:{head:number;limit:number}; job:')
    v=v.replace('    const speed = this.speedPercent\n    return !this.busy',"""    if(this.speedMode==='print' && this.splitSpeed?.boost)return false
    const speed = this.speedPercent
    return !this.busy""")
    v=v.replace('    return this.speedPercent === null',"""    if(this.speedMode==='print' && this.splitSpeed?.boost)return '🚀'
    return this.speedPercent === null""")
    assert '<boost-panel' in v and 'FlowRace, BoostPanel,' in v and 'readonly raceStyle' in v
    k=v.index('        <div><v-icon small>{{ icons.nozzle }}')
    end=v.index('        <div><v-icon small>{{ icons.layers }}',k)
    v=v[:k]+'''        <div v-for="zone in heatZones" :key="zone" class="pc-heat">
          <v-icon small>{{ icons[zone] }}</v-icon>
          <strong>{{ zone==='bed'?bedTemperature:nozzleTemperature }}</strong>
          <small>{{ heatName(zone) }}</small>
          <div class="heat-steps">
            <button type="button" :aria-label="heatName(zone)+' −1 °C'" :disabled="!canHeat(zone,-1)" @click="setHeat(zone,'down')"><v-icon small>{{ icons.down }}</v-icon></button>
            <b>{{ splitSpeed?.heat?.[zone]?.target ?? '—' }}°</b>
            <button type="button" :aria-label="heatName(zone)+' +1 °C'" :disabled="!canHeat(zone,1)" @click="setHeat(zone,'up')"><v-icon small>{{ icons.up }}</v-icon></button>
          </div>
          <label :title="heatCopy.hint"><input type="checkbox" :checked="!!splitSpeed?.heat?.[zone]?.locked"
            :disabled="!canHeat(zone,0)" @change="setHeat(zone,splitSpeed?.heat?.[zone]?.locked?'unlock':'lock',$event)"/>{{ heatCopy.lock }}</label>
        </div>
'''+v[end:]
    v=v.replace('interface SplitSpeed { gain?',"""type HeatZone='nozzle'|'bed'
type HeatInfo={target:number;min:number;max:number;head:number;locked:boolean}
interface SplitSpeed { heat?:{job?:string; nozzle?:HeatInfo; bed?:HeatInfo}; gain?""")
    v=v.replace('  async changeSpeed (',"""  heatZones=['nozzle','bed'] as const
  get heatCopy () {
    const texts={
      en:{lock:'Lock target',hint:'Current print only. Switching tools releases the nozzle. Heater off always wins.',fail:'Target not confirmed. Check the print and active head.'},
      ru:{lock:'Фиксация',hint:'До конца печати. При смене головки фиксация сопла снимается. Выключение нагрева всегда в приоритете.',fail:'Принтер не подтвердил значение. Проверьте печать и головку.'},
      de:{lock:'Fixieren',hint:'Nur für diesen Druck. Werkzeugwechsel löst die Düsensperre. Abschalten hat Vorrang.',fail:'Temperatur nicht bestätigt. Druck und Kopf prüfen.'}
    }
    return texts[this.$i18n.locale.split('-')[0] as keyof typeof texts]||texts.en
  }
  heatName (zone:HeatZone) {return zone==='bed'?u1t('Температура стола, °C'):u1t('Температура сопла, °C')}
  canHeat (zone:HeatZone, delta:number) {
    const heat=this.splitSpeed?.heat, v=heat?.[zone]
    return !!v && !this.busy && this.telemetryAvailable && this.printing &&
      /^[a-f0-9]{24}$/.test(heat?.job||'') && v.target+delta>=v.min && v.target+delta<=v.max
  }
  async setHeat (zone:HeatZone, op:'up'|'down'|'lock'|'unlock', event?:Event) {
    const heat=this.splitSpeed?.heat, v=heat?.[zone]
    if(event?.target)(event.target as HTMLInputElement).checked=!!v?.locked
    const delta=op==='up'?1:op==='down'?-1:0
    if(!heat || !v || !this.canHeat(zone,delta))return
    this.action='heat'
    this.error=''
    try {
      const command='PC_PRINT_HEAT JOB='+heat.job+' ZONE='+zone+' HEAD='+v.head+' FROM='+v.target+' LOCKED='+Number(v.locked)+' ACTION='+op
      await SocketActions.printerGcodeScript(command,{wait:Waits.onSetSpeed})
      const status=await this.loadSplitSpeed(), next=status?.heat?.[zone]
      this.splitSpeed=status
      if(!next || status?.heat?.job!==heat.job || next.head!==v.head || next.target!==v.target+delta ||
         next.locked!==(delta?v.locked:op==='lock'))this.error=this.heatCopy.fail
    } catch {this.error=this.heatCopy.fail} finally {this.action=''}
  }

  async changeSpeed (""")
    v=v.replace('</style>',""".player-telemetry .pc-heat {align-content:center;row-gap:5px}
.pc-heat .heat-steps,.pc-heat label {grid-column:1/-1;display:flex;align-items:center;justify-content:space-between;gap:3px;min-width:0;font-size:12px}
.pc-heat .heat-steps button {color:var(--companion-accent,#ffd75a);border:1px solid #546e88;border-radius:6px;min-width:26px;height:28px;font-size:18px}
.pc-heat label {justify-content:flex-start;overflow-wrap:anywhere;line-height:1.15;font-size:11px;cursor:pointer}
.pc-heat input {appearance:auto;accent-color:var(--companion-accent,#ffd75a);width:14px;height:14px;flex-shrink:0}
.pc-heat button:disabled,.pc-heat label:has(input:disabled){opacity:.5;cursor:default}
@container(max-width:550px){.player-telemetry{grid-template-columns:repeat(2,minmax(0,1fr))}}
</style>""")
    v=v.replace('      this.splitSpeed = splitSpeed', '      if(this.action==="heat") return\n      this.splitSpeed = splitSpeed')
    player.write_text(v,'utf8')
