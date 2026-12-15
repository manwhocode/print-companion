"""Build a separate U1 frontend. Never patch the developer's checkout in place."""
from pathlib import Path
import re
import shutil
import subprocess


def cut(text, start, end, replacement=""):
    first = text.index(start)
    last = text.index(end, first + len(start))
    return text[:first] + replacement + text[last:]


def write(path, text):
    path.write_text(text, encoding="utf-8", newline="\n")


def namespaces(text):
    return (text.replace("'fluidd'", "'b3_print_companion'")
            .replace("namespace=fluidd", "namespace=b3_print_companion")
            .replace("'u1_addon_requests'", "'b3_pc_requests'")
            .replace("'u1_addon_results'", "'b3_pc_results'"))


def floating_palette(text):
    """Keep the color chooser out of the grid's shared row height."""
    first = text.index('<v-btn small outlined class="palette-toggle"')
    end = text.index('</v-btn>', first) + len('</v-btn>')
    start_grid = text.index('<div v-show="paletteExpanded[slot]"', end)
    end_grid = text.index('</div>', start_grid) + len('</div>')
    button = cut(text[first:end], ' :aria-expanded=', '>{{', ' v-bind="attrs" v-on="on"')
    colors = text[start_grid:end_grid].replace(' v-show="paletteExpanded[slot]"', '').replace('palette my-3','palette')
    menu = f'''<v-menu offset-y left :max-width="320" max-height="min(340px, 70vh)" content-class="pc-head-palette">
                <template #activator="{{ on, attrs }}">
                  {button}
                </template>
                {colors}
              </v-menu>'''
    text = text[:first] + menu + text[end:start_grid] + text[end_grid:]
    text = text.replace('  paletteExpanded = [false, false, false, false]', '')
    return cut(text, '.palette {', '.palette button[aria-pressed=', '''
.palette { width: min(320px, calc(100vw - 32px)); display: grid; grid-template-columns: repeat(6,minmax(0,1fr)); gap: 7px; padding: 12px; background: #102338; border: 1px solid #456581; border-radius: 12px; color: white; box-sizing: border-box }
.palette button { width: 100%; max-width: 40px; aspect-ratio: 1; justify-self: center; border: 1px solid #aebdcc; border-radius: 50% }
.palette button:focus-visible { outline: 2px solid white; outline-offset: 2px }
''')


def stage(checkout, dest):
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=checkout, text=True).strip()
    if head != "aa2e814ea773d2e4abe0868cbfe7647e097f06f7":
        raise RuntimeError("Review frontend compatibility before changing the beta.9 baseline")
    files = subprocess.check_output(["git", "ls-files", "-z", "frontend"], cwd=checkout)
    for name in files.decode().split("\0"):
        if not name:
            continue
        path = dest / Path(name).relative_to("frontend")
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(checkout / name, path)
    src = dest / "src"
    shutil.copyfile(Path(__file__).with_name("B3Https.vue"), src / "components/B3Https.vue")
    main = src / 'main.ts'
    write(main, main.read_text('utf8').replace("import U1DialogClose from",
          "import B3Https from '@/components/B3Https.vue'\nVue.component('B3Https', B3Https)\nimport U1DialogClose from"))
    i18n = src / "plugins/i18n.ts"
    locale = i18n.read_text("utf-8")
    locale = cut(locale, "  const navigatorLocale =", "\n}\n\nconst startingLocale", """  for (const language of getNavigatorLocales()) {
    const tag = language.replace(/_/g, '-').toLowerCase()
    const exact = SupportedLocales.find(l => l.code.toLowerCase() === tag)
    if (exact) return exact.code
    const primary = tag.split('-')[0]
    if (primary === 'zh') return /-(hant|hk|tw|mo)(-|$)/.test(tag) ? 'zh-HK' : 'zh-CN'
    if (SupportedLocales.some(l => l.code === primary)) return primary
  }
  return import.meta.env.VUE_APP_I18N_LOCALE || 'en'""")
    write(i18n, locale)
    client = src / "utils/u1DataClient.ts"
    text = namespaces(client.read_text("utf-8"))
    # Expire requests even when a disconnected client closes before a restart.
    text = text.replace("{ operation, payload, expiresAt }", "{ operation, payload, expiresAt: expiresAt ?? (Date.now() + timeoutMs) / 1000 }")
    write(client, text)
    nfc = src / "utils/nfcFilament.ts"
    write(nfc, nfc.read_text("utf-8").replace("/u1-filaments-ui/#", "/print-companion/#")
          .replace(r"\/u1-filaments-ui\/", r"\/(?:u1-filaments-ui|print-companion)\/"))
    view = src / "views/U1Filaments.vue"
    text = view.read_text("utf-8")
    text = floating_palette(text)
    text = text.replace('<div class="companion-main-menu"><u1-update-check compact />',
                        '<div class="companion-tools"><div class="companion-main-menu">')
    text = text.replace('<u1-printer-camera /></div>',
                        '<u1-printer-camera /></div><small class="b3-channel">Bespok3d · Staging</small></div>')
    # Reserve space for the product image beside the buttons even at tablet widths.
    text = text.replace("url('../assets/print-companion-hero.webp') right clamp(130px, 17%, 250px) top 6px / auto 134px no-repeat,", "")
    text = text.replace(' @gpt="openGpt"', "").replace("<u1-update-notice />", "")
    text = cut(text, "<template #installer>", "<template #connection>")
    panel = "<v-expansion-panel><v-expansion-panel-header>"
    text = cut(text, panel + '{{ $u1t("Установить сертификат")', panel + '{{ $u1t("Добавить ярлык")')
    text = cut(text, panel + '{{ $u1t("Открыть HTTPS")', "</v-expansion-panels>")
    text = text.replace('<v-expansion-panels accordion flat class="connection-sections">',
                        '<b3-https section="connection" /><v-expansion-panels accordion flat class="connection-sections">')
    text = text.replace('  async mounted () {', '''  async mounted () {
    const setup = this.$route.query.pcSetup
    const sections: Record<string,number> = { connection:0, telegram:4, alexa:5, gpt:7 }
    if (location.protocol === 'https:' && window.isSecureContext && typeof setup === 'string' &&
        Object.prototype.hasOwnProperty.call(sections, setup)) {
      const settings = this.$refs.programSettings as U1ProgramSettings
      settings.open()
      settings.selectSection(sections[setup])
      const query = { ...this.$route.query }
      delete query.pcSetup
      this.$router.replace({ query }).catch(() => {})
    }''', 1)
    # Keep the dashboard shortcut, but only mount the B3 client while the dialog is open.
    text = cut(text, '<v-btn icon outlined class="main-gpt-button"', "<u1-printer-camera", """
        <v-btn outlined class="main-gpt-button px-0" title="GPT" :aria-label="$u1t('Открыть чат GPT')"
               aria-haspopup="dialog" :aria-expanded="gptOpen" @click="openGpt">GPT</v-btn>
        """)
    text = cut(text, "<u1-alexa-session-notice", "</v-card>")
    text = text.replace("import U1AI from '@/views/U1AI.vue'", "import B3Advisor from '@/components/B3Advisor.vue'")
    text = text.replace('U1AI, QrcodeVue', 'B3Advisor, QrcodeVue')
    text = text.replace('<U1AI v-if="gptVisited" />', '<b3-advisor v-if="gptOpen" />')
    text = cut(text, "  openAlexaSettings ()", "  @Watch('$route.query.gpt'", """  gptOpen = false
  openGpt () { this.gptOpen = true }
""")
    text = cut(text, "  get httpsUrl ()", "  scanning =")
    text = cut(text, "  get isHttps ()", "  get cameraAvailable ()")
    for name in ("U1UpdateCheck", "U1UpdateNotice", "U1AlexaSessionNotice"):
        text = re.sub("^import " + name + " from .*\n", "", text, flags=re.M)
        text = text.replace(name + ", ", "")
    write(view, text)
    settings = src / "components/U1ProgramSettings.vue"
    text = settings.read_text("utf-8")
    feeders = text[text.index(panel + "{{ sectionNames[4]"):text.index(panel + "{{ sectionNames[5]")]
    feeders = feeders.replace("section === 4", "section === 6").replace(':disabled="busy', ':disabled="!state.canWrite || busy')
    feeders = feeders.replace(':disabled="!state.canWrite || busy" @click="load"', ':disabled="busy" @click="load"')
    feeders = feeders.replace('<template v-if="state">', '''<template v-if="state">
          <v-alert v-if="!state.canWrite" type="info" dense>printer.cfg · {{ $u1t("Только чтение") }}</v-alert>''')
    text = cut(text, panel + "{{ sectionNames[3]", panel + '{{ $u1t("О программе")')
    text = text.replace("section === 4", "section === 6").replace("index === 4", "index === 6")
    text = text.replace("busy || !state || !validPreload", "busy || !state?.canWrite || !validPreload")
    text = text.replace("interface FeederState {", "interface FeederState {\n  canWrite: boolean")
    text = text.replace("section === 9", "section === 4")
    text = text.replace("</v-expansion-panels>", panel + """Alexa</v-expansion-panel-header>
        <v-expansion-panel-content><u1-public-voice-control v-if="opened && section === 5" /></v-expansion-panel-content>
        </v-expansion-panel>""" + feeders + panel + """{{ $u1t('Управление через GPT') }}</v-expansion-panel-header>
        <v-expansion-panel-content><b3-advisor v-if="opened && section === 7" /></v-expansion-panel-content>
        </v-expansion-panel></v-expansion-panels>""", 1)
    text = text.replace('section === 8', 'section === 3')
    text = cut(text, "import U1RemoteAccess", "import U1About", "import U1PublicVoiceControl from '@/components/U1PublicVoiceControl.vue'\n")
    text = re.sub(r"^import U1Alexa .*\n|^  openAlexa .*\n", "", text, flags=re.M)
    text = text.replace("U1RemoteAccess, U1NightMode, U1Alexa, U1AI", "U1NightMode, U1PublicVoiceControl, B3Advisor")
    text = text.replace("import Vue from", "import B3Advisor from '@/components/B3Advisor.vue'\nimport Vue from")
    shutil.copyfile(Path(__file__).with_name("B3Advisor.vue"), src / "components/B3Advisor.vue")
    # Vuetify may drop focus onto body when an accordion panel is replaced.
    text = text.replace("    this.section = index ?? null", """    this.section = index ?? null
    this.$nextTick(() => {
      if (!this.opened || document.activeElement !== document.body) return
      const card = document.querySelector('.v-dialog--active .settings-content')
      card?.querySelector<HTMLElement>('.settings-accordion > .v-expansion-panel--active > button')?.focus({ preventScroll: true })
    })""")
    write(settings, text)
    shutil.copyfile(Path(__file__).with_name("media.ts"), src / "utils/b3Media.ts")
    voice = src / "components/U1PublicVoiceControl.vue"
    text = voice.read_text("utf-8").replace('<div class="mt-4 mb-5">', """<div class="mt-4 mb-5 b3-voice">
    <b3-https v-if="!secure" section="alexa" />
    <template v-else>""").replace("  </div>\n</template>", "    </template>\n  </div>\n</template>")
    text = cut(text, '      <v-text-field', '      <section v-if="!state?.linked')
    text = text.replace("import { u1DataRequest } from '@/utils/u1DataClient'", """import { voiceRequest } from '@/utils/voiceRequest'
import U1Alexa from '@/components/U1Alexa.vue'""")
    text = text.replace('@Component\n', '@Component({ components: { U1Alexa } })\n')
    text = text.replace('    </template>\n  </div>\n</template>', '    <u1-alexa />\n    </template>\n  </div>\n</template>')
    from notification_ui import adapt
    adapt(src)
    text = text.replace("async mounted () {", "secure = window.location.protocol === 'https:' && window.isSecureContext\n  async mounted () {\n    if (!this.secure) return")
    text = text.replace("u1DataRequest<PublicVoiceState>", "voiceRequest<PublicVoiceState>").replace(", payload, 12000)", ", payload)").replace(", {}, 5000)", ", {})")
    write(voice, text)
    for name in ("U1PrinterCamera", "U1TelegramSettings"):
        component = src / "components" / (name + ".vue")
        text = component.read_text("utf-8").replace("import Vue from 'vue'", "import Vue from 'vue'\nimport { mediaFetch } from '@/utils/b3Media'")
        text = text.replace("/webcam/?", "/print-companion/camera/?").replace("/u1-camera/?", "/print-companion/camera/?")
        text = text.replace("await fetch('/print-companion/camera/", "await mediaFetch('/print-companion/camera/")
        if name == "U1TelegramSettings":
            text = cut(text, '<v-switch v-model="telegramGPT"', "<p>{{ $u1t('После включения", "")
            text = cut(text, '<v-alert v-if="!secureContext"', '            <p>', """<b3-https v-if="!secureContext" section="telegram" />
          <template v-else>
""")
            text = text.replace('</div>\n</template>', '</template>\n</div>\n</template>', 1)
            text = cut(text, '  get secureContext ()', '  get telegram ()', "  get secureContext () { return window.location.protocol === 'https:' && window.isSecureContext }\n")
            text = text.replace("  telegramGPT = false", "  errorsEnabled = false")
            text = text.replace("gptEnabled?: boolean", "errorsEnabled?: boolean")
            text = text.replace("this.telegramGPT = this.telegram.gptEnabled", "this.errorsEnabled = this.telegram.errorsEnabled")
            text = text.replace("gptEnabled: this.telegramGPT", "errorsEnabled: this.errorsEnabled")
            text = text.replace('            <v-switch v-model="telegramControl"', """            <v-switch v-model="errorsEnabled" :label="$u1t('Ошибки печати') + ' · Telegram 📷'" :disabled="!secureContext || busy || !telegramChat" />
            <v-switch v-model="telegramControl" """)
            text = text.replace("    try { await this.loadState();", "    if (!this.secureContext) return\n    try { await this.loadState();")
        write(component, text)
    # Do not let an offline worker keep the plugin active after uninstall.
    sw = src / "components/common/RegisterServiceWorker.vue"
    write(sw, cut(sw.read_text("utf-8"), "  async mounted ()", "\n}\n</script>"))
    router = src / "router/index.ts"
    write(router, re.sub(r"^.*path: '/u1-ai'.*\n", "", router.read_text("utf-8"), flags=re.M))
    from chat_ui import chat_ui
    chat_ui(src)
    from https_i18n import locales
    locales(src/'locales/u1')
    add_calibration_lab(src)
    # Keep the stock numbered geometry outside the main PWA chunk.
    vite=src.parent/'vite.config.ts'
    cfg=vite.read_text('utf8')
    anchor='export default defineConfig({'
    assert cfg.count(anchor)==1
    write(vite,cfg.replace(anchor,anchor+"""
  build: { rollupOptions: { output: {
    manualChunks(id) { if (id.endsWith('/temperatureTower.json')) return 'temperature-tower' }
  } } },"""))


def add_calibration_lab(src):
    import json
    shutil.copyfile(Path(__file__).with_name("grinch.png"), src / "components/grinch.png")
    for file in ("CalibrationLab.vue", "FlowHistory.vue", "BoostPanel.vue", "FlowResult.vue", "FlowRace.vue", "OrcaGuide.vue", "flowText.json", "PrintChecks.vue", "ReadyModel.vue", "ironingResults.ts", "calibrationModel.ts", "calibrationSlice.ts",
                 "calibrationChecks.ts", "calibrationMeshes.json", "calibrationGuide.json",
                 "temperatureTower.json", "calibrationStock.json", "calibrationCopy.json"):
        folder = "components" if file.endswith(".vue") else "utils"
        shutil.copyfile(Path(__file__).with_name(file), src / folder / file)
    loc = src / 'locales/u1'
    labels = json.loads((src / 'utils/calibrationCopy.json').read_text('utf8'))
    guide = json.loads((src / 'utils/calibrationGuide.json').read_text('utf8'))
    for lang in labels:
        labels[lang].update(guide[lang])
    for model in ('xyz','quality'):
        shutil.copyfile(Path(__file__).parent / 'cad' / (model+'.png'),src / 'assets' / ('pc-'+model+'.png'))
    keys = ('flowTitle', 'towerTitle', 'quality', 'ironing', 'xyz')
    for file in loc.glob("*.json"):
        data = json.loads(file.read_text('utf8'))
        for key in keys:
            if file.stem == 'keys':
                data[labels['ru'][key]] = 'pcLab' + key
            else:
                data['pcLab' + key] = labels.get(file.stem,labels['en'])[key]
        write(file,json.dumps(data,ensure_ascii=False))
    for name,item in [('U1SpoolInventory','spool'),('U1FilamentLibrary','entry')]:
        path=src/'components'/(name+'.vue')
        body=path.read_text('utf8')
        anchor='<div>{{ spoolCalibration(spool) }}</div>' if item=='spool' else '<p>{{ entry.material }}'
        call='ironingText(spool)' if item=='spool' else 'ironingText(entry,true)'
        assert anchor in body
        body=body.replace(anchor, '<div v-if="'+call+'" class="pc-ironing-value">{{ $u1t("Глажка верхней поверхности") }} · {{ '+call+' }}</div>'+anchor,1)
        body=body.replace('<script lang="ts">','<script lang="ts">\nimport { ironingText, refreshIroning } from "@/utils/ironingResults"',1)
        body=body.replace('  async load () {','  ironingText = ironingText\n  async load () {\n    void refreshIroning()',1)
        write(path,body)
    view = src / 'views/U1Filaments.vue'
    text = view.read_text('utf8').replace('import U1CalibrationRunner from',
        "import PrintChecks from '@/components/PrintChecks.vue'\nimport CalibrationLab from '@/components/CalibrationLab.vue'\nimport U1CalibrationRunner from")
    text = text.replace('U1Calibration, U1CalibrationRunner,', 'U1Calibration, CalibrationLab, PrintChecks, U1CalibrationRunner,')
    insert = text.index('</v-expansion-panels>', text.index('class="machine-calibrations"'))
    panels = ''
    for index,key in enumerate(keys,5):
        body = (f'<calibration-lab :heads="heads" :flow="{str(index==5).lower()}" />' if index<7
                else f'<print-checks :heads="heads" :inventory="spoolInventory" :assigned="assignedSpools" kind="{key}" />')
        panels += f'''<v-expansion-panel class="lab-{index}"><v-expansion-panel-header>{{{{ $u1t("{labels['ru'][key]}") }}}}</v-expansion-panel-header>
          <v-expansion-panel-content>{body}</v-expansion-panel-content>
          </v-expansion-panel>
          '''
    write(view,text[:insert]+panels+text[insert:])
    from calibration_ui import apply
    apply(src)
    import boost_ui
    boost_ui.apply(src)


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    target = root / "outputs/b3-u1-078/ui-build/frontend"
    stage(root / "publication/voice-beta8-work", target)
    subprocess.run(["node", "../node_modules/vite/bin/vite.js", "build"], cwd=target, check=True)
