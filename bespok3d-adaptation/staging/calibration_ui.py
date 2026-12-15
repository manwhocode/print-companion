"""Build the calibration hub without modifying the upstream checkout."""
from pathlib import Path
import re
import shutil

HERE = Path(__file__).parent

def apply(src):
    components = src/'components'
    for name in ('calHelp.ts','calHelp.json'):
        shutil.copyfile(HERE/name,src/'utils'/name)
    for height in (15,20,30,40):
        name=f'flow-{height}.png'
        shutil.copyfile(HERE/name,components/name)
    shutil.copyfile(HERE/'CalHelp.vue',components/'CalHelp.vue')
    view = src/'views/U1Filaments.vue'
    text = view.read_text('utf8')
    start = text.index('class="machine-calibrations"')
    end = text.index('</v-expansion-panels>',start)
    panels = text[start:end]
    panels = ''.join(line for line in panels.splitlines(True) if 'calibrationSection === 3' not in line and '<u1-print-profiles ' not in line)
    for tag in ('calibration-lab','print-checks'):
        panels = panels.replace('<'+tag+' ', '<'+tag+' @review="reviewCalibration" ')
    panels = panels.replace('$u1t("Калибровки филамента")','calLabels.k')
    indices = iter(range(8))
    def info(match):
        title = match[1].replace('"',"'")
        return match[0]+f'<cal-help :index="{next(indices)}" :title="{title}" />'
    panels,count = re.subn(r'<v-expansion-panel-header>\{\{ (.+?) \}\}</v-expansion-panel-header>',info,panels)
    assert count == 8 and panels.count('@review="reviewCalibration"') == 5
    text = text[:start]+panels+text[end:]
    text = text.replace("import U1PrintProfiles from '@/components/U1PrintProfiles.vue'\n","").replace('U1PrintProfiles, ','')
    text = text.replace('  openFavoritePrint (',"""  async reviewCalibration (request: {filename:string; ready:{kind:string; material:string; tools:number[]}}) {
    const player=this.$refs.printPlayer as U1PrintPlayer
    if (!player || player.busy || player.startOpen) return
    const maintenance=this.$refs.maintenance as U1Maintenance
    maintenance.opened=false
    await this.$nextTick()
    await player.reviewCalibration(request)
  }
  openFavoritePrint (""")
    text = text.replace('import U1Calibration from',"""import CalHelp from '@/components/CalHelp.vue'
import { helpCopy } from '@/utils/calHelp'
import U1Calibration from""")
    text = text.replace('U1Calibration, CalibrationLab,','CalHelp, U1Calibration, CalibrationLab,')
    getter = '  get calLabels () { return helpCopy(this.$i18n.locale) }\n'
    text = text.replace('  calibrationSection: number',getter+'  calibrationSection: number')
    view.write_text(text,'utf8')

    path = components/'U1PrintPlayer.vue'
    text = path.read_text('utf8')
    text = text.replace('  startOpen = false',"""  reviewModel: {kind:string;material:string;tools:number[];rangeTenths?:number[]} | null = null
  async reviewCalibration (request: {filename:string; ready:{kind:string;material:string;tools:number[]}}) {
    if (this.busy || this.startOpen) return
    this.resetPlan()
    this.filename=request.filename
    this.mapping=[0,1,2,3]
    this.reviewModel=request.ready
    this.error=''
    this.startOpen=true
    if (this.state?.canStart) await this.prepare()
  }
  startOpen = false""")
    text = text.replace('    this.startOpen = true; this.error', '    this.reviewModel=null\n    this.startOpen = true; this.error')
    text = text.replace('<v-autocomplete v-model="filename"', '''<div v-if="reviewModel" class="pc-review mb-3" style="overflow-wrap:anywhere">
          <strong>{{ filename }}</strong>
          <div v-if="reviewModel.kind==='flow' && reviewModel.rangeTenths && reviewModel.rangeTenths[1]>320" style="color:#ffcb78">Standard · 0.4 mm <strong>⚠ 35 &gt; 32 mm³/s</strong></div>
          <div v-if="reviewModel.kind.endsWith('hf')" style="color:#ffcb78">High Flow · 0.4 mm <strong v-if="reviewModel.rangeTenths && reviewModel.rangeTenths[1]>550">⚠ 60 &gt; 55 mm³/s</strong></div>
          <div v-if="reviewModel.rangeTenths">{{ reviewModel.rangeTenths[0]/10 }} → {{ reviewModel.rangeTenths[1]/10 }} mm³/s · +{{ reviewModel.rangeTenths[2]/10 }} / mm</div>
          <div>{{ reviewModel.material }} · {{ $u1t("Головка") }} {{ reviewModel.tools.map(t=>t+1).join(', ') }} · 0.4 mm · PEI</div>
          <p v-if="!state?.canStart">{{ state?.reason || stateLabel }}</p>
        </div>
        <v-autocomplete v-else v-model="filename"''')
    text = text.replace('<v-row dense><v-col v-for="(_, i) in mapping"', '<v-row v-if="!reviewModel" dense><v-col v-for="(_, i) in mapping"')
    text = text.replace("u1DataRequest<Plan>('print_player_prepare', { filename:", "u1DataRequest<Plan>('print_player_prepare', { ...(this.reviewModel ? {ready:this.reviewModel} : {}), filename:")
    text = text.replace('<v-btn outlined :disabled="busy || !filename', '<v-btn v-if="!reviewModel || !plan" outlined :disabled="busy || !filename')
    text = text.replace('<strong>{{ plan.filename }}</strong>','<strong v-if="!reviewModel">{{ plan.filename }}</strong>')
    assert 'this.reviewModel=null' in text and 'ready:this.reviewModel' in text
    path.write_text(text,'utf8')

    path = components/'U1Calibration.vue'
    text = path.read_text('utf8')
    text = re.sub(r' *<p>.*?в окне «Профили печати».*?</p>\n','\n',text)
    text = text[:text.index('      <v-card-title class="calibration-title"')]+"""
      <v-card-title v-if="!inline" class="calibration-title">{{ calLabels.k }}</v-card-title>
      <v-card-text>
        <div class="pc-k-nav">
          <button type="button" v-for="(label,i) in calLabels.tabs" :key="i" :aria-pressed="tab===i"
            :disabled="busy" @click="changeTab(i)">{{ label }}</button>
        </div>
        <u1-calibration-runner v-if="tab===0 && opened" inline @finished="finished" />
        """+text[text.index('<v-alert v-if="message"'):]
    start = text.index('          <v-switch v-model="individual"')
    end = text.index('          <v-alert v-if="selectedId',start)
    switch = text[start:end].replace('v-model="individual"','v-model="modeDraft"').replace(' @change="fillValues"','')
    text = text[:start]+text[end:]
    text = text.replace('<template v-if="ready">','''<div v-if="ready && tab===2" class="pc-k-storage">
          <p>{{ calLabels.tabs[2] }} · <strong>{{ individual ? calLabels.spool : calLabels.shared }}</strong></p>
'''+switch+'''          <v-btn color="primary" :disabled="busy || individual===modeDraft" :loading="saving" @click="saveMode">{{ $u1t("Сохранить") }}</v-btn>
        </div>
        <template v-if="ready && tab===1">''')
    text = text.replace('<v-card-actions class="calibration-actions">','<v-card-actions v-if="tab===1" class="calibration-actions">')
    text = text.replace('{{ record.name }}</strong>', '{{ record.name }}</strong> · {{ record.manufacturer }}')
    text = text.replace("import Vue from 'vue'", """import Vue from 'vue'
import { helpCopy } from '@/utils/calHelp'
import U1CalibrationRunner from './U1CalibrationRunner.vue'""")
    text = text.replace('components:{U1SettingsContent}', 'components:{U1SettingsContent,U1CalibrationRunner}')
    text = text.replace('  showInfo = false',getter+"""  tab = 0
  modeDraft = false
  changeTab (tab: number) {
    if (this.busy || this.tab === tab) return
    this.tab = tab
    this.resetConfirm = false
    this.message = ''
    this.failed = false
    if (tab === 1) this.openFor(this.kind, this.selectedId, tab)
    if (tab === 2) this.modeDraft = this.individual
  }
  finished () {
    this.$emit('saved')
    if (this.tab === 0) this.openFor(this.kind, this.selectedId, 0)
  }
  async saveMode () {
    if (this.busy || this.individual === this.modeDraft) return
    this.saving = true
    this.failed = false
    this.message = ''
    try {
      await u1DataRequest('calibration_mode', {individual: this.modeDraft, revision: this.inventory.revision})
      this.$emit('saved')
      await this.openAfterReset(this.calLabels.saved)
    } catch (error) { this.failed = true; this.message = String(error) } finally { this.saving = false }
  }""")
    text = text.replace("id = '') {\n    if (this.busy) return\n    this.opened", """id = '', tab = id ? 1 : 0) {
    if (this.busy) return
    this.tab = tab
    this.opened""")
    text = text.replace('this.individual = this.inventory.individualCalibration', 'this.individual = this.modeDraft = this.inventory.individualCalibration')
    text = text.replace('      this.ready = true\n      this.fillValues()',"""      this.ready = true
      if (this.kind === 'spool' && !this.selectedId) this.selectedId = this.inventory.heads.find(Boolean) || ''
      this.fillValues()""")
    text = text.replace('  async openAfterReset () {','  async openAfterReset (notice = "") {')
    text = text.replace('    this.fillValues()\n    this.message = u1t("Сохранённая',"""    this.individual = this.modeDraft = this.inventory.individualCalibration === true
    this.fillValues()
    this.message = notice || u1t("Сохранённая""")
    text = text.replace('      this.opened = false',"""      if (this.inline) await this.openAfterReset(this.calLabels.saved)
      else this.opened = false""")
    text = text.replace('this.method = value?.method ||',"""this.method = value?.method === 'Штатная калибровка U1 (K)' ? this.methods[1] : value?.method ||""")
    text = text.replace('method: this.method.trim(),',"""method: this.method.trim() === this.methods[1] ? 'Штатная калибровка U1 (K)' : this.method.trim(),""")
    text = text.replace('          pressureAdvance }','          pressureAdvance }\n        if (!this.notes.trim()) delete value.notes')
    text = text.replace('<style scoped>',"""<style scoped>
.pc-k-nav {display:flex;flex-wrap:wrap;gap:6px;margin:6px 0 16px}
.pc-k-nav button {flex:1 1 74px;border:1px solid #54718c;border-radius:9px;min-height:44px;padding:6px;font-weight:600;overflow-wrap:anywhere;color:inherit}
.pc-k-nav button[aria-pressed=true] {background:var(--u1-dialog-accent,#bdff36);color:#091422}
.pc-k-nav button:focus-visible {outline:2px solid currentColor}
""")
    assert 'this.tab = tab\n    this.opened' in text
    path.write_text(text,'utf8')

    path = components/'U1CalibrationRunner.vue'
    text = path.read_text('utf8').replace('<v-card-title v-if="!machineKind">','<v-card-title v-if="!machineKind && !inline">')
    text = text.replace('import Vue from',"""import { helpCopy } from '@/utils/calHelp'
import Vue from""")
    text = text.replace('  get idle ()',"""  resultLabel (row: { saved: string; warning: string; filament?: string; scope?: string }) {
    const l=helpCopy(this.$i18n.locale)
    const raw=row.saved || ''
    const label=row.filament || raw.match(/«(.+)»/)?.[1] || ''
    const mode=row.scope || (raw.includes('общей карточке') ? 'color' : raw.includes('для катушки') ? 'spool' : '')
    const target=mode==='color' ? l.shared : mode==='spool' ? l.spool : l.native
    const warning=row.warning?.startsWith('Нет привязанной катушки') ? l.unassigned : row.warning
    return [label, warning || target].filter(Boolean).join(' · ')
  }
  get idle ()""")
    text = text.replace('{{ row.warning || row.saved }}','{{ resultLabel(row) }}')
    path.write_text(text,'utf8')
