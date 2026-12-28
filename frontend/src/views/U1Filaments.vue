<template>
  <div class="filament-page">
    <aside class="companion-rail">
      <div class="rail-brand"><img src="../assets/u1-companion.png" alt="" width="44" height="44"><strong>Print Companion</strong></div>
      <nav class="rail-nav" aria-label="Print Companion">
        <button v-for="item in navItems" :key="item.id" :aria-label="String(item.label)" type="button" :class="{ 'rail-selected': activeSection === item.id }"
          :aria-current="activeSection === item.id ? 'location' : undefined"
          :aria-haspopup="item.id === 'settings' ? 'dialog' : undefined" @click="navigate(item.id)">
          <v-icon size="20">{{ item.icon }}</v-icon><span>{{ shortNav(item.id,String(item.label)) }}</span>
        </button>
      </nav>
      <nav class="rail-nav rail-service" :aria-label="$u1t('Обслуживание U1')">
        <button type="button" :aria-label="$u1t('Обслуживание U1')" v-if="moduleOn('maintenance')" class="open-maintenance" aria-haspopup="dialog" @click="openMaintenance">
          <v-icon size="20">{{ icons.wrench }}</v-icon><span>{{ shortNav('service',$u1t("Обслуживание U1")) }}</span>
        </button>
        <button type="button" :aria-label="$u1t('Калибровки')" v-if="moduleOn('calibration') || moduleOn('models')" class="open-calibrations" aria-haspopup="dialog" @click="openCalibrations">
          <v-icon size="20">{{ icons.target }}</v-icon><span>{{ shortNav('cal',$u1t("Калибровки")) }}</span>
        </button>
      </nav>

      <nav class="rail-nav rail-feedback">
        <button type="button" :aria-label="feedbackTitle('bug')" class="report-error" aria-haspopup="dialog" @click="feedback = 'bug'">
          <v-icon size="20">{{ bugIcon }}</v-icon><span>{{ shortNav('bug',feedbackTitle('bug')) }}</span>
        </button>
        <button type="button" :aria-label="feedbackTitle('idea')" class="suggest-idea" aria-haspopup="dialog" @click="feedback = 'idea'">
          <v-icon size="20">{{ ideaIcon }}</v-icon><span>{{ shortNav('idea',feedbackTitle('idea')) }}</span>
        </button>
      </nav>
      <b3-feedback v-if="feedback" :kind="feedback" @close="feedback = null" />
      <div class="rail-status">
        <div><i class="connection-dot" :class="{ 'is-ready': printerReady }" />{{ connectionLabel }}</div>
      </div>
    </aside>
    <div class="companion-dashboard">
    <v-card dark outlined class="u1-maintenance-panel" :class="{ 'section-header': activeSection !== 'overview' }">
      <div class="hero-heading">
        <div class="companion-brand">
          <img class="companion-logo" src="../assets/u1-companion.png" alt="" width="64" height="64">
          <div>
          <h1>Print Companion</h1>
          <p>{{ $u1t("Катушки, печать и обслуживание вашего U1.") }}</p>
          </div>
        </div>
        <div class="companion-tools"><div class="companion-main-menu"><u1-program-settings ref="programSettings" class="companion-settings" @maintenance="openMaintenance">
          <template #appearance>
            <fieldset class="theme-options">
              <legend>{{ $u1t('Цвет темы') }}</legend>
              <div class="theme-options-grid">
                <button v-for="theme in themes" :key="theme.id" type="button" :aria-pressed="themeId === theme.id" @click="setTheme(theme.id)">
                  <span class="theme-swatch" :style="{ backgroundColor: theme.color }" aria-hidden="true" />
                  <span>{{ $u1t(theme.label) }}</span>
                </button>
              </div>
              <v-switch class="race-toggle" :input-value="raceStyle==='true'" :label="'🏁 '+raceLabels.race" hide-details @change="saveRace('true',$event)" />
              <v-switch class="winter-toggle" :input-value="raceStyle==='winter'" :label="'🎄 '+raceLabels.winter" hide-details @change="saveRace('winter',$event)" />
            </fieldset>
          </template>
          <template #connection>
<b3-https section="connection" /><v-expansion-panels accordion flat class="connection-sections">

<v-expansion-panel><v-expansion-panel-header>{{ $u1t("Добавить ярлык") }}</v-expansion-panel-header><v-expansion-panel-content><h3>iPhone</h3>
        <p>{{ $u1t("На этой странице в Safari откройте меню страницы → «Поделиться» → «На экран “Домой”» → «Добавить».") }}</p>
        <h3>Android</h3>
        <p>{{ $u1t("В Chrome откройте меню ⋮ → «Добавить на главный экран» → «Создать ярлык» → «Добавить». В некоторых версиях пункт называется «Установить и создать ярлык».") }}</p></v-expansion-panel-content></v-expansion-panel>
</v-expansion-panels>
</template>
          <template #data="{ active }"><u1-data-backup v-if="active" inline @imported="reloadUserData" /></template>
        </u1-program-settings>

        <v-btn v-if="moduleOn('assistant')" outlined class="main-gpt-button px-0" title="GPT" :aria-label="$u1t('Открыть чат GPT')"
               aria-haspopup="dialog" :aria-expanded="gptOpen" @click="openGpt">GPT</v-btn>
        <u1-printer-camera v-if="moduleOn('camera') && !inlineCamera" @dialog="cameraPlacement = $event" /></div><small class="b3-channel">{{ edition }}</small></div>
      </div>
      <u1-calibration ref="calibrations" hide-launcher @saved="reloadUserData" /><u1-maintenance v-if="moduleOn('maintenance') || moduleOn('calibration') || moduleOn('models')" :key="String(moduleOn('maintenance')) + String(moduleOn('calibration')) + String(moduleOn('models'))" ref="maintenance" @runtime="runtimeSeconds = $event" @reset-calibrations="calibrationSection = null">
        <template #calibrations>
          <v-expansion-panels v-model="calibrationSection" accordion flat class="machine-calibrations">
          <v-expansion-panel v-show="moduleOn('calibration')" class="bed-run"><v-expansion-panel-header>{{ $u1t("Калибровка стола") }}</v-expansion-panel-header><cal-help :index="0" :title="$u1t('Калибровка стола')" /><v-expansion-panel-content><u1-calibration-runner v-if="calibrationSection === 0" inline machine-kind="bed" @finished="reloadUserData" /><orca-guide :index="0"/></v-expansion-panel-content></v-expansion-panel>
          <v-expansion-panel v-show="moduleOn('calibration')" class="vibration-run"><v-expansion-panel-header>{{ $u1t("Компенсация вибраций X/Y") }}</v-expansion-panel-header><cal-help :index="1" :title="$u1t('Компенсация вибраций X/Y')" /><v-expansion-panel-content><u1-calibration-runner v-if="calibrationSection === 1" inline machine-kind="vibration" @finished="reloadUserData" /><orca-guide :index="1"/></v-expansion-panel-content></v-expansion-panel>
          <v-expansion-panel v-show="moduleOn('calibration')"><v-expansion-panel-header>{{ calLabels.k }}</v-expansion-panel-header><cal-help :index="2" :title="calLabels.k" /><v-expansion-panel-content><u1-calibration v-if="calibrationSection === 2" inline @saved="reloadUserData" /><orca-guide :index="2"/></v-expansion-panel-content></v-expansion-panel>
          <v-expansion-panel v-if="moduleOn('models')" class="lab-5"><v-expansion-panel-header>{{ $u1t("Максимальный объёмный расход") }}</v-expansion-panel-header><cal-help :index="3" :title="$u1t('Максимальный объёмный расход')" />
          <v-expansion-panel-content><calibration-heads v-if="calibrationSection === 3" :read-inventory="readCalibrationInventory" v-slot="live"><calibration-lab @review="reviewCalibration" :heads="live.heads" :assigned="live.assigned" :flow="true" /></calibration-heads><orca-guide :index="3"/></v-expansion-panel-content>
          </v-expansion-panel>
          <v-expansion-panel v-if="moduleOn('models')" class="lab-6"><v-expansion-panel-header>{{ $u1t("Температурные башни") }}</v-expansion-panel-header><cal-help :index="4" :title="$u1t('Температурные башни')" />
          <v-expansion-panel-content><calibration-heads v-if="calibrationSection === 4" :read-inventory="readCalibrationInventory" v-slot="live"><calibration-lab @review="reviewCalibration" :heads="live.heads" :assigned="live.assigned" :flow="false" /></calibration-heads><orca-guide :index="4"/></v-expansion-panel-content>
          </v-expansion-panel>
          <v-expansion-panel v-if="moduleOn('models')" class="lab-7"><v-expansion-panel-header>{{ $u1t("Комплексный тест печати") }}</v-expansion-panel-header><cal-help :index="5" :title="$u1t('Комплексный тест печати')" />
          <v-expansion-panel-content><calibration-heads v-if="calibrationSection === 5" :read-inventory="readCalibrationInventory" v-slot="live"><print-checks @review="reviewCalibration" :heads="live.heads" :inventory="live.inventory" :assigned="live.assigned" kind="quality" /></calibration-heads><orca-guide :index="5"/></v-expansion-panel-content>
          </v-expansion-panel>
          <v-expansion-panel v-if="moduleOn('models')" class="lab-8"><v-expansion-panel-header>{{ $u1t("Глажка верхней поверхности") }}</v-expansion-panel-header><cal-help :index="6" :title="$u1t('Глажка верхней поверхности')" />
          <v-expansion-panel-content><calibration-heads v-if="calibrationSection === 6" :read-inventory="readCalibrationInventory" v-slot="live"><print-checks @review="reviewCalibration" :heads="live.heads" :inventory="live.inventory" :assigned="live.assigned" kind="ironing" /></calibration-heads><orca-guide :index="6"/></v-expansion-panel-content>
          </v-expansion-panel>
          <v-expansion-panel v-if="moduleOn('models')" class="lab-9"><v-expansion-panel-header>{{ $u1t("Калибровочный куб XYZ") }}</v-expansion-panel-header><cal-help :index="7" :title="$u1t('Калибровочный куб XYZ')" />
          <v-expansion-panel-content><calibration-heads v-if="calibrationSection === 7" :read-inventory="readCalibrationInventory" v-slot="live"><print-checks @review="reviewCalibration" :heads="live.heads" :inventory="live.inventory" :assigned="live.assigned" kind="xyz" /></calibration-heads><orca-guide :index="7"/></v-expansion-panel-content>
          </v-expansion-panel>
          </v-expansion-panels>
        </template>
      </u1-maintenance>
      </v-card>
    <v-dialog v-if="moduleOn('assistant')" v-model="gptOpen" max-width="880" scrollable content-class="u1-dialog u1-unified-dialog"><v-card><u1-dialog-close @close="gptOpen = false" /><v-card-title>GPT</v-card-title><v-card-text><b3-advisor v-if="gptOpen" /></v-card-text></v-card></v-dialog>
    <div v-show="showsUsage" class="overview-grid">
      <u1-print-player ref="printPlayer" :flow-session="flowSession" :race-style="raceStyle" :accent-color="accentColor" @timer="openPauseTimer">
        <template #monitor>
          <u1-printer-camera v-if="inlineCamera && moduleOn('camera')" inline @dialog="cameraPlacement = $event" />
        </template>
        <template #supplies>
          <div class="phone-supplies">
            <button type="button" class="phone-spool" @click="navigate('heads')">
              <span>{{ $u1t('Головка') }} {{ activeHead >= 0 ? activeHead + 1 : '—' }}</span>
              <strong v-if="activeSpool"><i :style="{ background: validColor(activeSpool.hex) }" />{{ activeSpool.material }} · {{ activeSpool.grams.toLocaleString($i18n.locale, { maximumFractionDigits: 1 }) }} {{ $u1t('г') }}</strong>
              <strong v-else>{{ shortNav('heads', $u1t('Печатные головки')) }} →</strong>
              <small v-if="activeSpool">{{ activeSpool.name }}</small>
              <v-progress-linear v-if="spoolPercent !== null" :value="spoolPercent" :color="accentColor" height="4" rounded />
            </button>
            <div class="phone-chamber">
              <span>{{ $t('app.general.table.header.chamber_temp') }}</span>
              <strong>{{ chamberTemperature }}</strong>
              <small v-if="exhaustPercent !== null">{{ $u1t('Вытяжка') }} · {{ exhaustPercent }}%</small>
            </div>
          </div>
        </template>
        <div class="maintenance-tools"><u1-scheduler v-if="moduleOn('schedule')" /><u1-timed-pause v-if="moduleOn('schedule')" ref="pauseTimer" /><u1-recovery v-if="moduleOn('recovery')" /></div>
      </u1-print-player>
      <v-card dark outlined class="runtime-card">
        <div class="section-title">
          <h2><v-icon>{{ icons.chart }}</v-icon>{{ $t('app.general.title.stats') }}</h2>
          <v-btn icon small :aria-label="$u1t('Статистика расхода')" :title="$u1t('Статистика расхода')" @click="openUsageStats"><v-icon>{{ icons.chevron }}</v-icon></v-btn>
        </div>
        <div class="runtime-body">
          <div class="runtime-ring" :style="{ '--print-share': printShare + '%' }">
            <div><strong>{{ runtimeSeconds === null || !moduleOn('maintenance') ? (historyTotals ? hours(historyTotals.total_time) : '—') : hours(runtimeSeconds) }}</strong><small>{{ $u1t('Общая наработка') }}</small></div>
          </div>
          <dl class="runtime-lines">
            <div><dt><i class="runtime-key printing" />{{ $t('app.general.label.total_print_time') }}</dt><dd>{{ historyTotals ? hours(historyTotals.total_print_time) : '—' }}</dd></div>
            <div><dt>{{ $t('app.general.label.total_time') }}</dt><dd>{{ historyTotals ? hours(historyTotals.total_time) : '—' }}</dd></div>
            <div><dt>{{ $t('app.general.label.total_jobs') }}</dt><dd>{{ historyTotals ? historyTotals.total_jobs.toLocaleString($i18n.locale) : '—' }}</dd></div>
          </dl>
        </div>
      </v-card>
    </div>
    <div v-show="showsLibrary || showsUsage" class="workspace-panel" :class="{ 'workspace-single': activeSection !== 'overview' }">
      <v-card v-show="showsLibrary" dark outlined class="workspace-section">
        <h2><v-icon>{{ icons.library }}</v-icon>{{ $u1t("Библиотека") }}</h2>
        <div class="library-actions">
          <u1-filament-library ref="library" class="library-controls" @palette="palette = $event" @error-history="openErrorHistory('color', $event)" @calibration="openCalibration('color', $event)" @select="selectLibraryPreset" @write-tag="writeTag" @read-tag="readTag(null)" @entries="colors = $event" />
          <u1-spool-inventory ref="spools" class="library-controls" @error-history="openErrorHistory('spool', $event)" @calibration="openCalibration('spool', $event)" :colors="colors" :totals="usageTotals" :head-options="spoolHeadOptions" @inventory="spoolInventory = $event" @write-tag="writeTag" @choose="chooseHeadSpool" />
          <v-btn class="catalog-tile" @click="openCatalog"><v-icon>{{ icons.cube }}</v-icon>{{ $u1t("Каталог Snapmaker") }}</v-btn>
          <u1-filament-stock />
        </div>
      </v-card>
      <v-card v-show="showsUsage" dark outlined class="workspace-section">
        <h2><v-icon>{{ icons.chart }}</v-icon>{{ $u1t("Расход и печать") }}</h2>
        <div class="usage-actions-grid">
          <u1-dryer v-if="moduleOn('drying')" />
          <u1-favorite-models @choose="openFavoritePrint" />
          <u1-print-errors ref="errors" />
          <v-btn outlined color="primary" @click="openUsageStats">{{ $u1t("Статистика расхода") }}</v-btn>
          <u1-spool-usage class="usage-actions-stock" ref="usage" :spools="assignedSpools" @totals="usageTotals = $event" />
        </div>
      </v-card>
    </div>
    <u1-nfc ref="nfc" :lookup-remaining="lookupRemaining" @select="reviewTag" @add="addTag" />
    <section v-show="activeSection === 'overview' || activeSection === 'heads'" class="heads-section">
    <div class="heads-toolbar">
      <h2><v-icon>{{ icons.printer }}</v-icon>{{ $u1t("Печатные головки") }}</h2>
      <div class="hero-actions">
        <v-btn small text :disabled="busy" :aria-label="$u1t('Обновить с принтера')" @click="refresh">
          <span class="head-full">{{ $u1t("Обновить с принтера") }}</span>
          <span class="head-short"><v-icon size="18">{{ icons.refresh }}</v-icon>{{ $u1t("Обновить") }}</span>
        </v-btn>
        <v-btn small text :disabled="busy" :aria-label="$u1t('Добавить текущие цвета в библиотеку')" @click="importHeadColors">
          <span class="head-full">{{ $u1t("Добавить текущие цвета в библиотеку") }}</span>
          <span class="head-short"><v-icon size="18">{{ paletteIcon }}</v-icon>+ {{ $u1t("Цвета") }}</span>
        </v-btn>
        <v-btn small outlined :disabled="!canUnload || !heads.some(head => head.loaded)" :aria-label="$u1t('Выгрузить весь филамент')" @click="prepareUnload('all')">
          <span class="head-full"><v-icon small left>$unloadFilament</v-icon>{{ $u1t("Выгрузить весь филамент") }}</span>
          <span class="head-short"><v-icon size="18">$unloadFilament</v-icon>{{ $u1t("Выгрузить всё") }}</span>
        </v-btn>
      </div>
    </div>
    <v-alert v-if="message" :type="failed ? 'error' : 'info'">{{ message }}</v-alert>
    <v-alert v-if="unloadStatus && unloadStatus.state !== 'idle'" dense :type="unloadStatus.state === 'error' ? 'error' : 'info'">
      <template v-if="unloadStatus.state === 'unloading'">
        {{ $u1t("Выгрузка филамента · {p0}/{p1}", { p0: unloadStatus.completed.length, p1: unloadStatus.heads.length }) }}
      </template>
      <template v-else-if="unloadStatus.state === 'completed'">{{ $u1t("Выгрузка завершена. Вручную смотайте филамент, оставшийся в трубках.") }}</template>
      <template v-else>{{ $u1t(unloadStatus.message) }}</template>
    </v-alert>
    <div class="toolhead-grid">
        <v-card v-for="(head, slot) in heads" :key="slot" dark outlined class="head-card" :class="{ 'head-active': slot === activeHead }" :style="{ '--spool-color': validColor(head.hex) }">
          <div class="head-header">
            <span class="swatch" :style="{backgroundColor: validColor(head.hex)}" />
            <div>
              <h3>{{ $u1t("Головка") }} {{ slot + 1 }}</h3>
              <small>{{ head.loaded ? $u1t("Филамент установлен") : $u1t("Нет филамента") }} · {{ head.editable ? $u1t("Можно изменить") : $u1t("Изменение заблокировано") }}</small>
            </div>
            <v-btn icon small class="head-unload" :disabled="!canUnload || !head.loaded" :title="$u1t('Выгрузить филамент')" :aria-label="$u1t('Выгрузить филамент из головки {p0}', { p0: slot + 1 })" @click="prepareUnload(slot)">
              <v-icon small>$unloadFilament</v-icon>
            </v-btn>
          </div>
          <p v-if="assignedSpools[slot] && head.loaded">{{ $u1t("Привязана катушка «") }}{{ assignedSpools[slot].name }}» · {{ assignedSpools[slot].grams }} {{ $u1t("г") }}</p>
          <p>{{ assignedSpools[slot] ? savedCalibration(slot) : $u1t("Сохранённая калибровка: выберите катушку") }} {{ $u1t("(текущая") }} {{ livePressureAdvance[slot] ?? $u1t("нет данных") }})</p>
          <head-turbo-limit v-if="assignedSpools[slot]"
            :key="flowKeys[slot]" :head="slot" :spool="assignedSpools[slot]" :session="flowSession" />
          <p v-if="selectedSpools[slot]">{{ $u1t("Выбрана катушка «") }}{{ selectedSpools[slot].name }}{{ $u1t("» · подтвердите через «Проверить и применить»") }}</p>
          <div class="head-spool-picker">
            <button type="button" class="head-spool-trigger" aria-haspopup="dialog" :disabled="busy || !!pending" @click="openHeadSpoolPicker(slot)">
              <span>
                <span :class="{ 'spool-caption': headSpoolLabel(slot) }">{{ $u1t('Катушка для головки {p0}', { p0: slot + 1 }) }}</span>
                <span v-if="headSpoolLabel(slot)">{{ headSpoolLabel(slot) }}</span>
              </span>
              <v-icon small>{{ spoolChevronIcon }}</v-icon>
            </button>
            <v-btn outlined small color="primary" :disabled="busy || !!pending" @click="openHeadSpoolPicker(slot, true)">Full Spectrum</v-btn>
          </div>
          <div class="head-fields">
            <v-select v-model="head.material" :items="materials" :label="$u1t('Материал')" :disabled="busy" dense outlined hide-details />
            <v-combobox v-model="head.manufacturer" :items="manufacturers" :label="$u1t('Производитель')" :disabled="busy" dense outlined hide-details @change="rememberManufacturer(slot)" />
            <v-text-field v-model="head.hex" :label="$u1t('HEX цвета')" placeholder="#39FF14" :disabled="busy" maxlength="7" dense outlined hide-details />
            <div class="color-controls">
              <label class="color-input">
              {{ $u1t("Выбрать цвет") }}
              <span class="color-picker-swatch" :style="{ backgroundColor: validColor(head.hex) }">
                <input v-model="head.hex" type="color" :disabled="busy">
              </span>
              </label>
              <v-menu offset-y left :max-width="320" max-height="min(340px, 70vh)" content-class="pc-head-palette">
                <template #activator="{ on, attrs }">
                  <v-btn small outlined class="palette-toggle" :aria-label="$u1t('Быстрые цвета · головка ') + (slot + 1)" v-bind="attrs" v-on="on">{{ $u1t("Палитра") }}</v-btn>
                </template>
                <div :id="'head-palette-' + slot" class="palette" role="group" :aria-label="$u1t('Быстрые цвета SnapSpeed')">
            <button v-for="color in palette" :key="color.id" type="button" :title="color.name + ' · ' + color.hex"
              :aria-label="color.name + ' ' + color.hex" :aria-pressed="head.hex.toUpperCase() === color.hex"
              :style="{backgroundColor: color.hex}" :disabled="busy" @click="head.hex = color.hex" />
          </div>
              </v-menu>
            </div>
          </div>

          <div class="head-actions head-secondary-actions">
            <v-btn small outlined :disabled="busy" :aria-label="$u1t('NFC и QR · головка ') + (slot + 1)" :title="$u1t('NFC и QR')" @click="tagMenuSlot = slot"><v-icon>{{ qrIcon }}</v-icon></v-btn>
            <v-btn small outlined :disabled="busy" :aria-label="$u1t('Выбрать цвет · головка ') + (slot + 1)" :title="$u1t('Выбрать цвет')" @click="colorMenuSlot = slot"><v-icon>{{ paletteIcon }}</v-icon></v-btn>
            <v-btn small outlined :disabled="busy" :aria-label="$u1t('Сохранить цвет · головка ') + (slot + 1)" :title="$u1t('Сохранить цвет')" @click="saveToLibrary(slot)"><v-icon>{{ saveIcon }}</v-icon></v-btn>
            <v-btn small color="primary" :disabled="busy || !head.loaded || !head.editable" @click="review(slot)">{{ $u1t("Проверить и применить") }}</v-btn>
          </div>
        </v-card>
    </div>
    <v-dialog :value="!!unloadPlan" :persistent="unloadBusy" content-class="u1-dialog u1-unified-dialog" max-width="420" @input="!$event && (unloadPlan = null)">
      <v-card v-if="unloadPlan">
        <v-card-title>{{ $u1t("Выгрузить филамент") }}</v-card-title>
        <v-card-text>
          <p>{{ $u1t("Головки для выгрузки — {p0}.", { p0: unloadPlan.heads.join(', ') }) }}</p>
          {{ $u1t("Освободите зону движения. Принтер нагреет выбранные головки по очереди.") }}
        </v-card-text>
        <v-card-actions>
          <v-spacer />
          <v-btn text :disabled="unloadBusy" @click="unloadPlan = null">{{ $t('app.general.btn.cancel') }}</v-btn>
          <v-btn color="primary" :loading="unloadBusy" :disabled="!printerReady" @click="startUnload">{{ $u1t("Начать выгрузку") }}</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>
    </section>
    <u1-support v-show="activeSection === 'overview'" />
    <v-dialog :value="colorMenuSlot !== null" content-class="u1-dialog u1-unified-dialog" max-width="420" @input="!$event && (colorMenuSlot = null)">
      <v-card v-if="colorMenuSlot !== null" class="pa-4">
        <u1-dialog-close @close="colorMenuSlot = null" />
        <h2>{{ $u1t("Цвет · головка") }} {{ colorMenuSlot + 1 }}</h2>
        <div class="head-popup-actions">
          <v-btn outlined :disabled="busy" @click="chooseHeadColor('spools')">{{ $u1t("Из моих катушек") }}</v-btn>
          <v-btn outlined :disabled="busy" @click="chooseHeadColor('library')">{{ $u1t("Из библиотеки") }}</v-btn>
        </div>
      </v-card>
    </v-dialog>
    <v-dialog :value="tagMenuSlot !== null" content-class="u1-dialog u1-unified-dialog" max-width="420" @input="!$event && (tagMenuSlot = null)">
      <v-card v-if="tagMenuSlot !== null" class="pa-4">
        <u1-dialog-close @close="tagMenuSlot = null" />
        <h2>{{ $u1t("NFC и QR · головка") }} {{ tagMenuSlot + 1 }}</h2>
        <div class="head-popup-actions">
          <v-btn outlined :disabled="busy" @click="chooseHeadTag('qr')">{{ $u1t("QR-этикетка и сканирование") }}</v-btn>
          <v-btn outlined :disabled="busy" @click="chooseHeadTag('read')">{{ $u1t("Считать NFC-метку") }}</v-btn>
          <v-btn outlined :disabled="busy" @click="chooseHeadTag('write')">{{ $u1t("Записать NFC-метку") }}</v-btn>
        </div>
      </v-card>
    </v-dialog>
    <v-dialog content-class="u1-dialog u1-unified-dialog" :value="!!pending || !!spoolReview" max-width="520" @input="!$event && closeReview()">
      <v-card v-if="spoolReview" class="pa-5 spool-review">
        <u1-dialog-close @close="closeReview" />
        <h3>{{ $u1t('Катушка для головки {p0}', { p0: spoolReview.slot + 1 }) }}</h3>
        <v-alert v-if="spoolReview.error" class="mt-3 mb-0" type="error" role="alert">{{ spoolReview.error }}</v-alert>
        <v-progress-linear v-else indeterminate class="mt-3" />
      </v-card>
      <v-card v-else-if="pending" class="pa-5">
        <u1-dialog-close @close="pending = null" />
        <h2>{{ $u1t("Записать в головку") }} {{ pending.slot + 1 }}?</h2>
        <p>{{ pending.before }} → {{ pending.preset.material }} {{ pending.preset.hex }}</p>
        <p v-if="pending.name">{{ $u1t("Катушка «") }}{{ pending.name }}»</p>
        <p v-if="pending.spoolId">{{ pending.grams == null ? $u1t("Остаток филамента недоступен.") : $u1t("Остаток филамента: {p0} г", { p0: pending.grams }) }}</p>
        <p>{{ $u1t("Материал будет записан как Snapmaker / Basic — так же, как в Hub. Настройки температуры и подачи из слайсера это не меняет.") }}</p>
        <v-btn :disabled="busy" @click="pending = null">{{ $u1t("Отмена") }}</v-btn>
        <v-btn color="primary" :loading="busy" @click="apply">{{ $u1t("Сохранить на принтере") }}</v-btn>
      </v-card>
    </v-dialog>
    <v-dialog content-class="u1-dialog u1-unified-dialog" :value="qrSlot !== null" max-width="560" @input="closeQr">
      <v-card v-if="qrSlot !== null" class="pa-5">
        <u1-dialog-close @close="closeQr()" />
        <h2>{{ $u1t("QR · Головка") }} {{ qrSlot + 1 }}</h2>
        <p>{{ $u1t("Сохраните или распечатайте этикетку. Она содержит материал и HEX, работает без базы Hub.") }}</p>
        <v-combobox v-model="heads[qrSlot].manufacturer" :items="manufacturers" :label="$u1t('Производитель на этикетке')" @change="downloadQr" />
        <p>{{ $u1t("Чёрно-белая этикетка 7 × 7 см с рамкой для вырезания. QR содержит материал, цвет и производителя.") }}</p>
        <v-btn @click="downloadQr">{{ $u1t("Скачать QR PNG") }}</v-btn>
        <div v-if="labelPng" class="mt-3">
          <a :href="labelPng" :download="labelFilename">{{ $u1t("Сохранить готовую этикетку PNG") }}</a>
          <img :src="labelPng" :alt="$u1t('Готовая QR-этикетка PNG')" style="display:block;max-width:100%;margin-top:8px">
          <p>{{ $u1t("На iPhone и Android также можно удержать изображение и сохранить его через меню браузера.") }}</p>
        </div>
        <label class="d-block my-4 v-btn v-btn--outlined" for="u1-qr-photo-upload">{{ $u1t("Сканировать фото QR") }} <input id="u1-qr-photo-upload" style="display:none" type="file" accept="image/*" capture="environment" :disabled="photoBusy" @change="scanImage"></label>
        <p role="status">{{ $u1t(photoStatus) }}</p>
        <v-btn v-if="photoBusy" @click="photoAbort?.abort()">{{ $u1t("Отменить сканирование") }}</v-btn>
        <v-btn v-if="cameraAvailable" class="mb-3" @click="startCamera">{{ $u1t("Сканировать камерой") }}</v-btn>
        <p v-else>{{ $u1t("На HTTP используйте фото QR: браузер не разрешает прямой доступ к камере.") }}</p>
        <div v-show="scanning" class="camera-frame"><video ref="video" class="qr-video" muted playsinline /></div>
        <p v-if="scanning" role="status">{{ cameraStatus }}</p>
        <v-btn v-if="scanning" @click="stopCamera">{{ $u1t("Остановить камеру") }}</v-btn>
        <v-textarea v-model="qrText" :label="$u1t('Или вставьте содержимое QR')" />
        <v-btn @click="importQr(qrText)">{{ $u1t("Заполнить форму") }}</v-btn>

      </v-card>
    </v-dialog>


    </div>
    <nav v-if="phone" class="phone-dock" aria-label="Print Companion">
      <button v-for="item in phoneItems" :key="item.id" type="button"
        :aria-current="activeSection === item.id ? 'page' : undefined"
        @click="phoneNavigate(item.id)">
        <v-icon size="21">{{ item.icon }}</v-icon>
        <span>{{ shortNav(item.id, String(item.label)) }}</span>
      </button>
    </nav>
  </div>
</template>

<script lang="ts">
import { watchCoverPower } from '@/utils/u1CoverFans'
import { printerApi, printerStream, u1DataRequest } from '@/utils/u1PrinterApi'
import { pollWhileVisible } from '@/utils/u1Polling'
import { u1t } from '@/plugins/i18n'

import Vue from 'vue'
import {
  mdiWrenchOutline, mdiTarget, mdiChartBar, mdiChevronDown, mdiChevronRight, mdiCogOutline, mdiContentSaveOutline,
  mdiCubeOutline, mdiLayersTripleOutline, mdiPaletteOutline, mdiPrinter3d, mdiQrcodeScan, mdiRefresh, mdiViewDashboardOutline
} from '@mdi/js'
import { Component, Watch } from 'vue-property-decorator'
import QrcodeVue from 'qrcode.vue'
import QrScanner from '@/utils/reliableQrScanner'
import U1FilamentLibrary, { type Entry } from '@/components/U1FilamentLibrary.vue'
import U1Nfc from '@/components/U1Nfc.vue'
import U1SpoolInventory, { remainingGrams } from '@/components/U1SpoolInventory.vue'
import U1PrinterCamera from '@/components/U1PrinterCamera.vue'
import HeadTurboLimit from '@/components/HeadTurboLimit.vue'
import { FlowSession } from '@/utils/temporaryFlow'
import U1FilamentStock from '@/components/U1FilamentStock.vue'
import U1SpoolUsage from '@/components/U1SpoolUsage.vue'
import OrcaGuide from '@/components/OrcaGuide.vue'
import flowText from '@/utils/flowText.json'
import CalHelp from '@/components/CalHelp.vue'
import { helpCopy } from '@/utils/calHelp'
import U1Calibration from '@/components/U1Calibration.vue'
import CalibrationHeads from '@/components/CalibrationHeads.vue'
import { mdiBugOutline, mdiLightbulbOutline, mdiNfc } from '@mdi/js'
import { modules } from '@/utils/u1Modules'
import U1ProgramSettings from '@/components/U1ProgramSettings.vue'
import U1Dryer from '@/components/U1Dryer.vue'
import U1Maintenance from '@/components/U1Maintenance.vue'
import U1Scheduler from '@/components/U1Scheduler.vue'
import U1TimedPause from '@/components/U1TimedPause.vue'
import U1PrintPlayer from '@/components/U1PrintPlayer.vue'
import U1FavoriteModels from '@/components/U1FavoriteModels.vue'
import U1Recovery from '@/components/U1Recovery.vue'
import U1Support from '@/components/U1Support.vue'
import U1PrintErrors from '@/components/U1PrintErrors.vue'
import { calibrationSummary } from '@/utils/u1Calibration'
import { parseTag, type NfcPreset } from '@/utils/nfcFilament'
import { scanFilamentPhoto } from '@/utils/scanFilamentPhoto'
import { renderPlainQr } from '@/utils/plainQrLabel'
import { printPng } from '@/utils/pngPrintSize'
import { snapSpeedPalette } from '@/utils/snapmakerCatalog'
import { assertWritable, commands, materials, validatePreset, type FilamentPreset, type TaskConfig } from '@/utils/u1Filament'
import { assignedHeadSpool, headReviewPreset, matchesHeadPreset, readHeadManufacturers, rememberHeadManufacturer, restoredHeadManufacturer } from '@/utils/u1HeadSpool'

const themes = [
  { id: 'yellow', label: 'Жёлтый', color: '#ffd753' },
  { id: 'green', label: 'Зелёный', color: '#bbf928' },
  { id: 'blue', label: 'Синий', color: '#75baff' },
  { id: 'red', label: 'Красный', color: '#ff777d' },
  { id: 'white', label: 'Белый', color: '#f5f8ff' },
  { id: 'turquoise', label: 'Бирюзовый', color: '#4ce6df' },
  { id: 'purple', label: 'Фиолетовый', color: '#d3a0ff' }
] as const
const themeStorageKey = 'u1-companion-accent-v1'

interface UnloadState {
  state: 'idle' | 'unloading' | 'completed' | 'error'
  heads: number[]
  completed: number[]
  message: string
}
interface UnloadPlan { planId: string; heads: number[] }
@Component({ components: {
  HeadTurboLimit,
  U1PrinterCamera,
  U1FilamentStock,
  U1FavoriteModels,
  U1Support,
  B3Feedback: () => import('@/components/B3Feedback.vue'),
  B3Advisor: () => import('@/components/B3Advisor.vue'),
  QrcodeVue,
  U1FilamentLibrary,
  U1Nfc,
  U1SpoolInventory,
  U1SpoolUsage,
  U1DataBackup: () => import('@/components/U1DataBackup.vue'),
  OrcaGuide,
  CalHelp,
  U1Calibration,
  CalibrationLab: () => import('@/components/CalibrationLab.vue'),
  CalibrationHeads,
  PrintChecks: () => import('@/components/PrintChecks.vue'),
  U1CalibrationRunner: () => import('@/components/U1CalibrationRunner.vue'),
  U1ProgramSettings,
  U1PrintErrors,
  U1Dryer,
  U1Maintenance,
  U1Scheduler,
  U1TimedPause,
  U1PrintPlayer,
  U1Recovery
} })
export default class U1Filaments extends Vue {
  flowSession = new FlowSession()
  get flowKeys () {
    return this.assignedSpools.map(s => s && JSON.stringify([s.id, s.colorId, s.hex, s.material, s.manufacturer, s.name]))
  }
  @Watch('flowKeys')
  checkFlowBindings (keys: (string | undefined)[], previous: (string | undefined)[]) {
    for (const row of this.flowSession.rows) {
      if (keys[row.head] !== previous[row.head]) this.flowSession.set(row.head)
    }
  }
  readonly edition = document.documentElement.dataset.companion === 'standalone' ? 'Standalone · CLI' : 'Bespok3d · Staging'
  get calLabels () { return helpCopy(this.$i18n.locale) }
  calibrationSection: number | null = null
  raceChoice=(()=>{try{return localStorage.getItem('pc.u1.race')}catch{return null}})()
  get raceStyle () {
    return this.raceChoice ?? (this.$vuetify.breakpoint.width<=600 ? 'winter' : 'false')
  }
  shortNav (id:string, label:string) {
    if (this.$vuetify.breakpoint.width>600) return label
    const keys=['overview','library','usage','heads','settings','service','cal','bug','idea']
    const words:Record<string,string[]>={
      ru:['Главная','Библиотека','Расход','Головки','Настройки','Сервис','Калибровки','Ошибка','Идея'],
      en:['Home','Library','Usage','Heads','Settings','Service','Calibration','Report bug','Idea'],
      de:['Start','Bibliothek','Verbrauch','Köpfe','Optionen','Wartung','Kalibrierung','Fehler','Idee']
    }
    return words[this.$i18n.locale.split('-')[0]]?.[keys.indexOf(id)] || label
  }
  get raceLabels () {return flowText[this.$i18n.locale.split('-')[0] as keyof typeof flowText]||flowText.en}
  saveRace (style:string,on:boolean) {
    this.raceChoice=on?style:'false'
    try {localStorage.setItem('pc.u1.race',this.raceStyle)} catch { /* local only */ }
  }
  themes = themes
  themeId: (typeof themes)[number]['id'] = 'green'

  get accentColor () { return this.themes.find(theme => theme.id === this.themeId)?.color ?? '#bbf928' }

  applyTheme (id: string | null) {
    const theme = this.themes.find(option => option.id === id)
    if (theme) this.themeId = theme.id
    document.documentElement.style.setProperty('--u1-user-accent', this.accentColor)
  }

  setTheme (id: (typeof themes)[number]['id']) {
    this.applyTheme(id)
    try { localStorage.setItem(themeStorageKey, this.themeId) } catch { /* The current page can still use the selection. */ }
  }

  icons = { wrench: mdiWrenchOutline, target: mdiTarget, chart: mdiChartBar, chevron: mdiChevronRight, library: mdiLayersTripleOutline, cube: mdiCubeOutline, printer: mdiPrinter3d, refresh: mdiRefresh }
  runtimeSeconds: number | null = null
  get activeSection () {
    const panel = this.$route.query.panel
    return panel === 'library' || panel === 'usage' || panel === 'heads' ? panel : 'overview'
  }

  get showsLibrary () { return this.activeSection === 'overview' || this.activeSection === 'library' }
  get showsUsage () { return this.activeSection === 'overview' || this.activeSection === 'usage' }
  get navItems () {
    return [
      { id: 'overview', icon: mdiViewDashboardOutline, label: this.$t('app.general.title.home') },
      { id: 'library', icon: mdiLayersTripleOutline, label: u1t('Библиотека') },
      { id: 'usage', icon: mdiChartBar, label: u1t('Расход и печать') },
      { id: 'heads', icon: mdiPrinter3d, label: u1t('Печатные головки') },
      { id: 'settings', icon: mdiCogOutline, label: u1t('Настройки') }
    ]
  }

  get phone () { return this.$vuetify.breakpoint.width <= 600 }
  // Keep the dialog and its download mounted until the user closes it.
  cameraPlacement: boolean | null = null
  get inlineCamera () { return this.cameraPlacement ?? (this.phone && this.showsUsage) }
  get phoneItems () {
    const [home, library, , heads, settings] = this.navItems
    return [home, { id: 'nfc', icon: mdiNfc, label: 'NFC' }, library, heads, settings]
  }
  phoneNavigate (id: string) {
    if (id === 'nfc') { this.readTag(null); return }
    this.navigate(id)
    if (id !== 'settings') this.$el.scrollIntoView({ block: 'start' })
  }
  get activeSpool () { return this.assignedSpools[this.activeHead] }
  get spoolPercent () {
    const s = this.activeSpool
    if (!s) return null
    const grams = s.purchaseWeight ?? this.colors.find(c => c.id === s.colorId)?.purchaseWeight
    return grams && grams > 0 ? Math.min(100, 100 * s.grams / grams) : null
  }
  get chamberTemperature () {
    const value = this.$typedState.printer.printer['temperature_sensor cavity']?.temperature
    return this.printerReady && typeof value === 'number' && Number.isFinite(value) ? Math.round(value) + ' °C' : '—'
  }
  get exhaustPercent () {
    const speed = (this.$typedState.printer.printer as { purifier?: { exhaust_fan?: { speed?: number } } }).purifier?.exhaust_fan?.speed
    return this.printerReady && typeof speed === 'number' && speed >= 0 && speed <= 1 ? Math.round(speed * 100) : null
  }
  navigate (section: string) {
    if (section === 'settings') {
      void (this.$refs.programSettings as U1ProgramSettings).open()
      return
    }
    if (section !== this.activeSection) {
      const query = { ...this.$route.query }
      if (section === 'overview') delete query.panel
      else query.panel = section
      void this.$router.push({ path: this.$route.path, query })
    }
  }

  get printerReady () {
    return this.$typedGetters['socket/getConnectionState'] && this.$typedGetters['printer/getKlippyReady']
  }

  unloadStatus: UnloadState | null = null
  unloadPlan: UnloadPlan | null = null
  unloadBusy = false
  stopUnloadPoll: (() => void) | null = null
  unloadPollActive = false
  unloadStopped = false

  get canUnload () {
    const printState = this.$typedState.printer.printer.print_stats?.state ?? ''
    return this.printerReady && ['standby', 'complete', 'cancelled'].includes(printState) &&
      !this.busy && !this.unloadBusy && this.unloadStatus !== null && this.unloadStatus.state !== 'unloading'
  }

  @Watch('printerReady')
  async syncUnload () {
    if (this.unloadPollActive || this.unloadStopped || !this.printerReady) return
    this.unloadPollActive = true
    try {
      const previous = this.unloadStatus?.state
      this.unloadStatus = await u1DataRequest<UnloadState>('filament_unload_state', {}, 8000)
      if (previous === 'unloading' && this.unloadStatus.state !== 'unloading') await this.refresh()
    } catch { /* Retry only the status read after a lost connection. */ }
    finally { this.unloadPollActive = false }
  }

  async prepareUnload (target: number | 'all') {
    if (!this.canUnload) return
    this.unloadBusy = true
    this.message = ''
    try {
      this.unloadPlan = await u1DataRequest<UnloadPlan>('filament_unload_prepare', { target })
    } catch (error) { this.error(error) } finally { this.unloadBusy = false }
  }

  async startUnload () {
    if (!this.unloadPlan || this.unloadBusy || !this.printerReady) return
    this.unloadBusy = true
    try {
      this.unloadStatus = await u1DataRequest<UnloadState>('filament_unload_start', { planId: this.unloadPlan.planId }, 15000, Date.now() / 1000 + 15)
    } catch (error) { this.error(error) } finally {
      this.unloadPlan = null
      this.unloadBusy = false
      void this.syncUnload()
    }
  }

  get connectionLabel () {
    if (!this.printerReady) return u1t('Нет готового соединения с принтером')
    const state = this.$typedState.printer.printer.print_stats?.state
    if (state === 'printing') return u1t('Печать')
    if (state === 'paused') return u1t('Пауза')
    return u1t('Готов к печати')
  }

  get activeHead () {
    const status = this.$typedState.printer.printer
    if (!this.printerReady || !['printing', 'paused'].includes(status.print_stats?.state ?? '')) return -1
    const tool = /^extruder([1-3])?$/.exec(status.toolhead?.extruder ?? '')
    return tool ? Number(tool[1] ?? 0) : -1
  }

  get historyTotals () {
    if (!this.$typedGetters['socket/getConnectionState'] || !this.$typedGetters['server/componentSupport']('history')) return null
    return this.$typedState.history.job_totals
  }

  get printShare () {
    const totals = this.historyTotals
    return totals && totals.total_time > 0 ? Math.min(100, Math.max(0, totals.total_print_time / totals.total_time * 100)) : 0
  }

  hours (seconds: number) {
    return (seconds / 3600).toLocaleString(this.$i18n.locale, { maximumFractionDigits: 2 }) + ' ' + u1t('ч')
  }

  openMaintenance () { (this.$refs.maintenance as U1Maintenance).open() }
  openCalibrations () { (this.$refs.maintenance as U1Maintenance).open('calibrations') }
  feedback: 'bug' | 'idea' | null = null
  bugIcon = mdiBugOutline
  ideaIcon = mdiLightbulbOutline
  feedbackTitle (kind: 'bug' | 'idea') { return this.$u1t(kind === 'bug' ? 'Сообщить об ошибке' : 'Предложить идею') }
  moduleOn = modules.on
  gptOpen = false
  async openGpt () {
    if (!modules.on('assistant')) return
    if (location.protocol === 'http:') {
      try {
        const res = await fetch('/print-companion/secure-chat.json', { cache:'no-store', redirect:'error' })
        if (res.ok && (await res.json() as {host:string}).host === location.hostname) {
          const url = new URL(location.href)
          url.protocol = 'https:'
          url.hash = '/u1-filaments?gpt=1'
          location.assign(url.href)
          return
        }
      } catch { /* Optional local HTTPS extension absent. */ }
    }
    this.gptOpen = true
  }
  @Watch('gptOpen')
  cleanGptRoute (opened: boolean) {
    if (!opened && this.$route.query.gpt === '1') {
      const query = { ...this.$route.query }
      delete query.gpt
      this.$router.replace({ query }).catch(() => {})
    }
  }
  @Watch('$route.query.gpt')
  onGptQuery () { if (this.$route.query.gpt === '1') this.openGpt() }
  qrIcon = mdiQrcodeScan
  paletteIcon = mdiPaletteOutline
  saveIcon = mdiContentSaveOutline
  colorMenuSlot: number | null = null
  tagMenuSlot: number | null = null
  chooseHeadColor (kind: 'spools' | 'library') {
    const slot = this.colorMenuSlot; this.colorMenuSlot = null
    if (slot === null) return
    if (kind === 'spools') this.openSpools(slot)
    else this.openHeadLibrary(slot)
  }
  chooseHeadTag (kind: 'qr' | 'read' | 'write') {
    const slot = this.tagMenuSlot; this.tagMenuSlot = null
    if (slot === null) return
    if (kind === 'qr') this.openQr(slot)
    else if (kind === 'read') this.readTag(slot)
    else this.writeTag(this.heads[slot])
  }
  materials = materials
  palette = snapSpeedPalette

  heads = Array.from({ length: 4 }, () => ({ hex: '#FFFFFF', material: '', manufacturer: '', loaded: false, editable: false, liveHex: '', liveMaterial: '' }))
  spoolChoices: (NfcPreset | null)[] = [null, null, null, null]
  manufacturers = ['Snapmaker', 'Bambu Lab', 'eSUN', 'SUNLU', 'Polymaker', 'Creality', 'Elegoo', 'Anycubic']
  busy = false
  message = ''
  failed = false
  pending: { slot: number; preset: FilamentPreset; before: string; spoolId?: string; name?: string; grams?: number } | null = null
  colors: Entry[] = []
  spoolInventory: U1SpoolInventory['inventory'] | null = null
  usageTotals: Record<string, number> = {}
  get manufacturerStorageKey () { return 'u1-head-manufacturers:' + this.$typedState.config.apiUrl }
  rememberManufacturer (slot: number) {
    try { rememberHeadManufacturer(localStorage, this.manufacturerStorageKey, slot, this.heads[slot]) }
    catch (error) { this.error(error) }
  }
  spoolChevronIcon = mdiChevronDown
  spoolReview: { slot: number; error: string } | null = null
  closeReview () {
    this.spoolReview = null
    this.pending = null
  }
  headSpoolLabel (slot: number) {
    const spool = this.selectedSpools[slot] || this.assignedSpools[slot]
    return spool ? [spool.manufacturer, spool.name].filter(Boolean).join(' · ') : ''
  }
  openHeadSpoolPicker (slot: number, fullSpectrumOnly = false) {
    if (!this.busy && !this.pending && this.heads[slot]) this.openSpools(slot, fullSpectrumOnly)
  }
  async chooseHeadSpool (selection: { slot: number; preset: NfcPreset }) {
    await this.review(selection.slot, selection.preset, true)
  }
  get spoolHeadOptions () {
    return this.heads.map((head, slot) => ({
      slot,
      hex: this.validColor(head.hex),
      disabled: this.busy || !!this.pending || !head.loaded || !head.editable,
      description: !head.loaded ? u1t("Нет филамента") : !head.editable ? u1t("Изменение заблокировано") :
        [head.material, this.headSpoolLabel(slot) || head.hex].filter(Boolean).join(' · ')
    }))
  }
  livePressureAdvance: (number | null)[] = [null, null, null, null]
  async reviewCalibration (request: {filename:string; ready:{kind:string; material:string; tools:number[]}}) {
    const player=this.$refs.printPlayer as U1PrintPlayer
    if (!player || player.busy || player.startOpen) return
    const maintenance=this.$refs.maintenance as U1Maintenance
    maintenance.opened=false
    await this.$nextTick()
    await player.reviewCalibration(request)
  }
  openFavoritePrint (filename: string) { void (this.$refs.printPlayer as U1PrintPlayer).chooseFavorite(filename) }
  openPauseTimer () { (this.$refs.pauseTimer as U1TimedPause | undefined)?.open() }
  openUsageStats () { (this.$refs.usage as U1SpoolUsage).openStats() }
  openErrorHistory (kind: 'spool' | 'color', value: {id: string; name: string}) { (this.$refs.errors as U1PrintErrors).openFor(kind, value.id, value.name) }
  openCalibration (kind: 'spool' | 'color', id: string) { (this.$refs.calibrations as U1Calibration).openFor(kind, id) }
  savedCalibration (slot: number) {
    const spool = this.assignedSpools[slot]
    if (!spool) return ''
    const individual = this.spoolInventory?.individualCalibration === true
    const value = individual ? spool.calibration : this.colors.find(color => color.id === spool.colorId)?.calibration
    return u1t("{p0}: {p1}", { p0: individual ? u1t("Калибровка катушки") : u1t("Общая калибровка"), p1: calibrationSummary(value) })
  }
  get selectedSpools () {
    return this.heads.map((head, slot) => {
      const choice = this.spoolChoices[slot]
      return choice && matchesHeadPreset(choice, head) ? choice : null
    })
  }

  get assignedSpools () {
    const inventory = this.spoolInventory
    return this.heads.map((head, slot) => {
      const spool = assignedHeadSpool(head, slot, inventory)
        const basis = !spool ? undefined : spool.inheritPurchasePrice === false ? spool : this.colors.find(c => c.id === spool.colorId)
        const purchasePerGram = basis?.purchasePrice == null ? undefined : basis.purchasePrice / (basis.purchaseWeight ?? 1000)
        return spool ? { ...spool, purchasePerGram, grams: remainingGrams(spool, this.usageTotals) } : undefined
    })
  }
  @Watch('spoolInventory')
  restoreHeadManufacturers () {
    this.heads.forEach((head, slot) => {
      const spool = assignedHeadSpool(head, slot, this.spoolInventory)
      if (spool && !this.spoolChoices[slot] && head.hex === head.liveHex && head.material === head.liveMaterial) {
        head.manufacturer = spool.manufacturer || ''
      }
    })
  }
  qrSlot: number | null = null
  qrText = ''
  qrTheme = 'plain'
  labelPng = ''
  labelFilename = ''
  scanning = false
  photoBusy = false
  photoStatus = ''
  photoAbort: AbortController | null = null
  scanner: QrScanner | null = null
  cameraStatus = ''
  get cameraAvailable () { return !!navigator.mediaDevices?.getUserMedia && window.isSecureContext }
  get qrPayload () { const head = this.heads[this.qrSlot ?? 0]; return 'u1filament:' + JSON.stringify({ material: head.material, hex: head.hex, ...(head.manufacturer ? { manufacturer: head.manufacturer } : {}) }) }
  async openQr (slot: number) { this.qrSlot = slot; this.labelPng = ''; this.photoStatus = ''; await this.$nextTick(); await this.downloadQr() }
  async mounted () {
    void modules.refresh().then(() => { if (!this.unloadStopped) this.onGptQuery() })
    const setup = this.$route.query.pcSetup
    const sections: Record<string,number> = { connection:0, telegram:4, alexa:5, gpt:8, modules:10 }
    if (location.protocol === 'https:' && window.isSecureContext && typeof setup === 'string' &&
        Object.prototype.hasOwnProperty.call(sections, setup)) {
      const settings = this.$refs.programSettings as U1ProgramSettings
      settings.open()
      settings.selectSection(sections[setup])
      const query = { ...this.$route.query }
      delete query.pcSetup
      this.$router.replace({ query }).catch(() => {})
    }
    let savedTheme: string | null = null
    try { savedTheme = localStorage.getItem(themeStorageKey) } catch { /* Use the default theme. */ }
    this.applyTheme(savedTheme)
    window.addEventListener('u1-open-gpt', this.openGpt)
    this.stopCover = watchCoverPower()
    this.stopHeads = printerStream.subscribe(changes => {
      if (changes.has('reset')) {
        this.pending = null
        this.unloadPlan = null
        this.livePressureAdvance = [null,null,null,null]
        return
      }
      if (changes.has('connected')) void modules.refresh()
      if (changes.has('pressure') || changes.has('heads') || changes.has('connected')) this.updateLiveHeads()
    })
    document.addEventListener('visibilitychange', this.updateLiveHeads)
    await this.refresh()
    if (this.unloadStopped) return
    this.stopUnloadPoll = pollWhileVisible(() => this.syncUnload(), 2500, {
      enabled: () => this.unloadStatus?.state === 'unloading' || this.unloadStatus === null
    })
    this.onNfcRoute()
  }
  @Watch('$route.fullPath')
  onNfcRoute () {
    if (this.$route.query.tag !== '1') return
    const { tag, m, c, n, b, s, ...query } = this.$route.query
    const raw = window.location.href
    this.$router.replace({ path: this.$route.path, query }).catch(() => {})
    ;(this.$refs.nfc as U1Nfc).accept(raw, true)
  }
  writeTag (preset: NfcPreset) { (this.$refs.nfc as U1Nfc).writePreset(preset) }
  readTag (slot: number | null) { (this.$refs.nfc as U1Nfc).readPreset(slot) }
  async lookupRemaining (id: string) {
    const inventory = this.$refs.spools as U1SpoolInventory
    const spool = await inventory.findSpool(id)
    return spool ? inventory.readRemainingGrams(spool) : null
  }
  openSpools (slot: number, fullSpectrumOnly = false) { (this.$refs.spools as U1SpoolInventory).open('spools', slot, fullSpectrumOnly) }
  reviewTag ({ slot, preset }: { slot: number; preset: NfcPreset }) { this.review(slot, preset) }
  addTag (preset: NfcPreset) { (this.$refs.library as U1FilamentLibrary).addFromTag(preset) }
  beforeDestroy () {
    window.removeEventListener('u1-open-gpt', this.openGpt)
    this.unloadStopped = true
    this.stopCover?.()
    this.stopHeads?.()
    document.removeEventListener('visibilitychange', this.updateLiveHeads)
    this.stopUnloadPoll?.()
    this.closeQr()
  }
  validColor (hex: string) { return /^#[0-9a-f]{6}$/i.test(hex) ? hex : '#808080' }
  selectLibraryPreset ({ slot, preset }: { slot: number; preset: NfcPreset }) {
    if (this.busy) return
    try {
      const color = validatePreset(preset)
      Object.assign(this.heads[slot], { ...color, manufacturer: color.manufacturer || '' })
      this.$set(this.spoolChoices, slot, preset.spoolId ? { ...color, name: preset.name, spoolId: preset.spoolId } : null)
      this.failed = false; this.message = u1t("Цвет выбран для головки {p0}. Для записи нажмите «Проверить и применить».", { p0: slot + 1 })
    } catch (e) { this.error(e) }
  }
  saveToLibrary (slot: number) {
    try { (this.$refs.library as U1FilamentLibrary).addFromHead(this.heads[slot], slot) } catch (e) { this.error(e) }
  }
  importHeadColors () { (this.$refs.library as U1FilamentLibrary).addHeads(this.heads.filter(h => h.loaded)) }
  openHeadLibrary (slot: number) { (this.$refs.library as U1FilamentLibrary).openForHead(slot) }
  openCatalog () { (this.$refs.library as U1FilamentLibrary).openCatalog() }
  readCalibrationInventory () { return (this.$refs.spools as U1SpoolInventory).read() }
  async reloadUserData () {
    await Promise.all([
      (this.$refs.library as U1FilamentLibrary).load(),
      (this.$refs.spools as U1SpoolInventory).load(),
      (this.$refs.usage as U1SpoolUsage).loadUsage()
    ])
    await this.refresh()
  }
  error (e: unknown) { this.failed = true; this.message = e instanceof Error ? e.message : String(e) }
  stopCover: (() => void) | null = null
  stopHeads: (() => void) | null = null
  headsDirty = false
  @Watch('busy')
  @Watch('pending')
  resumeLiveHeads () {
    if (this.headsDirty && !this.busy && !this.pending) this.updateLiveHeads()
  }
  updateLiveHeads () {
    if (this.unloadStopped) return
    if (document.hidden || this.busy || this.pending) { this.headsDirty=true; return }
    this.headsDirty=false
    const live=printerStream.status
    const t=live.print_task_config
    if (t && [t.filament_type,t.filament_color_rgba,t.filament_edit,t.filament_exist]
      .every(v=>Array.isArray(v) && v.length===4)) this.applyHeads(t, true)
    const extruders=[live.extruder, live.extruder1, live.extruder2, live.extruder3]
    extruders.forEach((v,i) => {
      if (typeof v?.pressure_advance === 'number' && v.pressure_advance !== this.livePressureAdvance[i]) {
        this.$set(this.livePressureAdvance, i, v.pressure_advance)
      }
    })
  }
  applyHeads (t:TaskConfig, preserveDrafts:boolean) {
    const manufacturers = readHeadManufacturers(localStorage, this.manufacturerStorageKey)
    if (!preserveDrafts) this.spoolChoices = [null, null, null, null]
    this.heads = this.heads.map((head, i) => {
      const hex = '#' + (t.filament_color_rgba?.[i] || 'FFFFFF').slice(0, 6).toUpperCase()
      const material = t.filament_type?.[i] || ''
      const loaded = t.filament_exist?.[i] === true
      const editable = t.filament_edit?.[i] === true
      const same = hex === head.liveHex && material === head.liveMaterial
      if (preserveDrafts) {
        if (same && loaded === head.loaded && editable === head.editable) return head
        if (this.spoolChoices[i] || (head.liveHex && (head.hex !== head.liveHex || head.material !== head.liveMaterial))) {
          return {...head, loaded, editable, liveHex:hex, liveMaterial:material}
        }
      }
      const refreshed = {hex, material, manufacturer:same ? head.manufacturer || '' : '', loaded, editable, liveHex:hex, liveMaterial:material}
      refreshed.manufacturer = restoredHeadManufacturer(refreshed, assignedHeadSpool(refreshed, i, this.spoolInventory), manufacturers[i])
      return refreshed
    })
    if (!preserveDrafts) this.restoreHeadManufacturers()
  }
  async refresh () {
    this.busy = true
    try {
      const st = await printerApi.heads()
      this.livePressureAdvance = [st.extruder, st.extruder1, st.extruder2, st.extruder3].map(extruder => typeof extruder?.pressure_advance === 'number' ? extruder.pressure_advance : null)
      this.applyHeads(st.print_task_config, false)
    } catch (e) { this.error(e) } finally { this.busy = false }
  }
  async review (slot: number, tag?: NfcPreset, fromPicker = false) {
    if (this.busy || this.pending) return
    const check = fromPicker ? { slot, error: '' } : null
    this.spoolReview = check
    this.busy = true; this.message = ''
    try {
      const input: NfcPreset = tag || headReviewPreset(this.heads[slot], this.selectedSpools[slot], this.assignedSpools[slot])
      const { spoolId } = input
      const inventory = this.$refs.spools as U1SpoolInventory
      const spool = spoolId ? await inventory.findSpool(spoolId) : undefined
      if (spoolId && !spool) throw new Error(u1t("Катушка отсутствует в «Моих катушках»"))
      if ((!tag || fromPicker) && spool && (spool.material !== input.material || spool.hex !== input.hex ||
          (spool.manufacturer || '') !== (input.manufacturer || ''))) {
        throw new Error(u1t("Данные катушки изменились. Выберите её снова."))
      }
      const preset = validatePreset(spool || input)
      const grams = spool ? await inventory.readRemainingGrams(spool).catch(() => undefined) : undefined
      const st = await printerApi.heads()
      if (check && this.spoolReview !== check) return
      assertWritable(slot, st.print_stats.state, st.print_task_config)
      this.pending = { slot, preset, spoolId: spool?.id, name: spool?.name || tag?.name, grams, before: `${st.print_task_config.filament_type[slot]} #${st.print_task_config.filament_color_rgba[slot].slice(0, 6)}` }
      this.spoolReview = null
    } catch (e) {
      if (check) check.error = e instanceof Error ? e.message : String(e)
      else this.error(e)
    } finally { this.busy = false }
  }
  async apply () {
    if (!this.pending || this.busy) return
    const { slot, preset, spoolId } = this.pending
    this.busy = true
    try {
      const inventory = this.$refs.spools as U1SpoolInventory
      if (spoolId) {
        const spool = await inventory.findSpool(spoolId)
        if (!spool || spool.material !== preset.material || spool.hex !== preset.hex) {
          throw new Error(u1t("Данные катушки изменились. Выберите её снова."))
        }
      }
      const before = await printerApi.heads()
      assertWritable(slot, before.print_stats.state, before.print_task_config)
      // Export a recovery record before every write. Storage failure aborts the operation.
      const history = JSON.parse(localStorage.getItem('u1-filament-backups') || '[]') as unknown[]
      if (!Array.isArray(history)) throw new Error(u1t("Повреждён журнал резервных копий"))
      history.push({ time: new Date().toISOString(), printer: this.$typedState.config.apiUrl, slot, before })
      localStorage.setItem('u1-filament-backups', JSON.stringify(history))
      const scripts = commands(slot, preset)
      // A color-only change must preserve the existing SnapSpeed/subtype metadata.
      if (before.print_task_config.filament_type[slot] === preset.material && before.print_task_config.filament_vendor[slot] !== 'NONE') scripts.shift()
      for (const script of scripts) {
        const live = await printerApi.heads()
        assertWritable(slot, live.print_stats.state, live.print_task_config)
        await printerApi.filamentScript(script)
      }
      const after = (await printerApi.heads()).print_task_config
      if (after.filament_color_rgba[slot].toUpperCase() !== preset.hex.slice(1) + 'FF' || after.filament_type[slot] !== preset.material || after.filament_vendor[slot] === 'NONE') throw new Error(u1t("Принтер не подтвердил все данные. Возможна частичная запись — обновите состояние и проверьте экран U1."))
      this.heads[slot].manufacturer = preset.manufacturer || ''
      rememberHeadManufacturer(localStorage, this.manufacturerStorageKey, slot, preset)
      try { await inventory.assign(slot, spoolId || null) }
      catch (e) { throw new Error(u1t("Принтер подтвердил материал и цвет, но привязка катушки не сохранена. {p0}", { p0: String(e) })) }
      this.failed = false; this.message = u1t("Головка {p0}: {p1} {p2} — подтверждено принтером", { p0: slot + 1, p1: preset.material, p2: preset.hex })
    } catch (e) {
      this.error(e)
      if (spoolId) this.spoolReview = { slot, error: this.message }
    } finally { this.pending = null; this.busy = false; await this.refresh() }
  }
  importQr (raw: string) {
    try {
      const preset = parseTag(raw)
      if (this.qrSlot === null) return
      const { spoolId, name, ...color } = preset
      this.$set(this.spoolChoices, this.qrSlot, spoolId ? { ...color, name, spoolId } : null)
      Object.assign(this.heads[this.qrSlot], color)
      this.closeQr(); this.failed = false; this.message = u1t("QR прочитан. Проверьте материал и цвет, затем нажмите «Проверить и применить».")
    } catch (e) { this.photoStatus = e instanceof Error ? e.message : String(e); this.error(e) }
  }
  async downloadQr () {
    if (this.photoBusy) return
    const head = this.heads[this.qrSlot ?? 0]
    const payload = this.qrPayload
    const slot = this.qrSlot
    this.photoBusy = true; this.photoStatus = u1t("Создаю и проверяю этикетку…")
    try {
      const label = await renderPlainQr(payload, `${head.material} ${head.hex}`, head.manufacturer)
      const decoded = await QrScanner.scanImage(label, { returnDetailedScanResult: true })
      if (decoded.data !== payload) throw new Error(u1t("Этикетка не прошла проверку чтения."))
      this.labelPng = printPng(label)
      this.labelFilename = `U1-${head.material}-${head.hex.slice(1)}-70mm.png`
      this.photoStatus = u1t("QR проверен. Нажмите «Сохранить готовую этикетку PNG». Печатайте размером 7 × 7 см.")
    } catch (e) { this.photoStatus = String(e) } finally {
      this.photoBusy = false
      if (slot !== null && this.qrSlot === slot && this.qrPayload !== payload) this.downloadQr()
    }
  }
  async scanImage (event: Event) {
    const file = (event.target as HTMLInputElement).files?.[0]
    if (!file) return
    this.photoBusy = true
    this.photoAbort?.abort()
    const controller = new AbortController()
    this.photoAbort = controller
    const started = performance.now()
    const slot = this.qrSlot
    try {
      const result = await scanFilamentPhoto(file, text => { this.photoStatus = text }, controller.signal)
      if (controller.signal.aborted || this.qrSlot !== slot) return
      this.importQr(result)
      this.message += u1t(" ({p0} с)", { p0: ((performance.now() - started) / 1000).toFixed(1) })
      this.photoStatus = ''
    } catch (e) {
      this.photoStatus = e instanceof Error ? e.message : String(e)
    } finally { this.photoBusy = false; this.photoAbort = null }
    ;(event.target as HTMLInputElement).value = ''
  }
  async startCamera () {
    try {
      this.scanner?.destroy()
      this.scanning = true
      await this.$nextTick()
      this.cameraStatus = u1t("Запускаю заднюю камеру…")
      this.scanner = new QrScanner(this.$refs.video as HTMLVideoElement, result => {
        try { parseTag(result.data); this.importQr(result.data) }
        catch (e) { this.cameraStatus = e instanceof Error ? e.message : String(e) }
      }, {
        returnDetailedScanResult: true,
        preferredCamera: 'environment',
        maxScansPerSecond: 8,
        highlightScanRegion: true,
        highlightCodeOutline: true,
        calculateScanRegion: video => {
          const w = video.videoWidth || 1280; const h = video.videoHeight || 720
          const scale = Math.min(1, 960 / Math.max(w, h))
          return { x: 0, y: 0, width: w, height: h, downScaledWidth: Math.round(w * scale), downScaledHeight: Math.round(h * scale) }
        },
        onDecodeError: error => {
          if (String(error).includes('No QR code found')) return
          this.cameraStatus = u1t("Ошибка декодера: ") + String(error)
        }
      })
      this.scanner.setInversionMode('both')
      await this.scanner.start()
      this.cameraStatus = u1t("Камера работает. Поместите весь QR с белыми полями в кадр и держите неподвижно.")
    } catch (e) { this.stopCamera(); this.photoStatus = e instanceof Error ? e.message : String(e) }
  }
  stopCamera () { this.scanner?.destroy(); this.scanner = null; this.scanning = false }
  closeQr () { this.photoAbort?.abort(); this.scanner?.destroy(); this.scanner = null; this.scanning = false; this.qrSlot = null; this.qrText = ''; this.labelPng = '' }
}
</script>

<style scoped>
.filament-page {
  --companion-accent: var(--u1-user-accent, #bbf928);
  --companion-accent-text: #101522;
  --companion-border: #415870;
  --companion-muted: #aebdd0;
  display: grid;
  grid-template-columns: minmax(142px, 172px) minmax(0, 1fr);
  gap: 16px;
  max-width: 1680px;
  min-height: calc(100dvh - 84px);
  margin: 0 auto;
  padding: 12px;
  border-radius: 20px;
  color: #f5f8ff;
  font-family: Roboto, "Segoe UI", Arial, sans-serif;
  background: radial-gradient(ellipse at 92% 43%, #341657 0, transparent 39%),
    radial-gradient(ellipse at 40% 90%, color-mix(in srgb, var(--companion-accent) 9%, #102b38) 0, transparent 55%), #060e19;
}
.companion-dashboard { min-width: 0; display: grid; align-content: start; gap: 14px; container-type: inline-size }
.heads-section { display: grid; gap: 12px; min-width: 0 }
.workspace-panel.workspace-single { grid-template-columns: minmax(0, 1fr) }
.companion-rail {
  position: sticky;
  top: 72px;
  align-self: start;
  display: flex;
  flex-direction: column;
  padding: 12px 8px;
  border: 1px solid var(--companion-border);
  border-radius: 18px;
  background: radial-gradient(ellipse at 100% 100%, #393070, transparent 38%),
    radial-gradient(ellipse at 24% 95%, color-mix(in srgb, var(--companion-accent) 26%, #0b1828), transparent 49%), #0b1828;
}
.rail-brand { display: flex; align-items: center; gap: 7px; padding: 2px 6px 16px; border-bottom: 1px solid #759cbd35 }
.rail-brand img { flex: 0 0 44px; object-fit: contain; border-radius: 12px }
.rail-brand strong { font-size: 15px; line-height: 1.15 }
.rail-nav { display: grid; gap: 4px; padding: 12px 0 }
.rail-nav button {
  display: flex; align-items: center; gap: 10px; min-height: 42px; padding: 6px 8px; text-align: start;
  border: 1px solid transparent; border-radius: 10px; color: #e5eef8; font-size: 13px;
}
.rail-nav .v-icon { color: inherit; flex: 0 0 auto }
.rail-nav.rail-service { border-top: 1px solid #759cbd35; padding: 8px 0 }
.rail-service button { min-width: 0; overflow-wrap: anywhere; line-height: 1.28 }
.rail-service button .v-icon { color: var(--companion-accent) }
.rail-nav button:hover { background: #e1eeff15 }
.rail-nav .rail-selected {
  color: #f5f8ff;
  background: linear-gradient(105deg, color-mix(in srgb, var(--companion-accent) 27%, #102337), #102337);
  border-color: var(--companion-accent);
  box-shadow: inset 0 0 12px color-mix(in srgb, var(--companion-accent) 27%, transparent);
}
.rail-selected .v-icon { color: var(--companion-accent) }
.rail-nav button:focus-visible { outline: 2px solid var(--companion-accent); outline-offset: 2px }
.rail-status { padding: 10px 6px 4px; display: grid; gap: 4px; color: var(--companion-muted); font-size: 12px; border-top: 1px solid #759cbd35 }
.rail-status > div { display: flex; align-items: flex-start; gap: 8px; color: #f5f8ff; margin-bottom: 0 }
.connection-dot { width: 9px; height: 9px; flex: 0 0 9px; margin-top: 4px; border-radius: 50%; background: #8998a9 }
.connection-dot.is-ready { background: var(--companion-accent); box-shadow: 0 0 10px color-mix(in srgb, var(--companion-accent) 48%, transparent) }

.u1-maintenance-panel.v-card {
  position: relative; padding: 14px 16px 10px; border: 1px solid #41587080; border-radius: 17px;
  /* Product image from the manufacturer's Snapmaker U1 page. */
  background:
    radial-gradient(ellipse at 82% 100%, color-mix(in srgb, var(--companion-accent) 34%, transparent), #1d383d55 26%, transparent 57%), #071321;
}
.u1-maintenance-panel.section-header { background: linear-gradient(135deg, #142c42, #091522) }
.section-header .hero-heading { min-height: 0 }
.hero-heading { display: flex; justify-content: space-between; align-items: flex-start; min-height: 104px; gap: 14px; margin-bottom: 10px }
.companion-brand { display: flex; align-items: center; gap: 12px; min-width: 0 }
.companion-brand h1 { margin: 0 0 5px; font-size: clamp(24px, 3.2vw, 43px); letter-spacing: -.035em; line-height: 1.09 }
.companion-brand p { margin: 0; color: #d3deec; font-size: 14px; text-wrap: pretty }
.companion-logo { flex: 0 0 auto; object-fit: contain; width: 50px; height: 50px; border-radius: 13px }
.companion-main-menu { display: flex; align-items: center; gap: 7px; flex: 0 0 auto }
.companion-main-menu >>> .v-btn:not(.v-btn--text) { border-radius: 9px; border: 1px solid #67819b; background-color: #102438e6 !important; color: #f5f8ff !important }
.companion-main-menu >>> .v-btn .v-icon, .main-gpt-button { color: #e6effc }
.u1-maintenance-panel >>> .u1-maintenance { margin-bottom: 0 !important }
.u1-maintenance-panel >>> .maintenance-calibration-due {
  background: linear-gradient(105deg, color-mix(in srgb, var(--companion-accent) 23%, #142238), #142238) !important;
  border: 1px solid var(--companion-accent) !important;
  color: #f5f8ff; border-radius: 10px;
  box-shadow: inset 0 0 12px color-mix(in srgb, var(--companion-accent) 21%, transparent);
}
.u1-maintenance-panel >>> .maintenance-bed-notice > .v-btn {
  color: var(--companion-accent-text); background: var(--companion-accent); border-color: transparent;
  white-space: normal; height: auto; min-height: 36px; text-transform: none; line-height: 1.2;
}
.u1-maintenance-panel >>> .v-alert { overflow-wrap: anywhere }

.overview-grid, .workspace-panel, .toolhead-grid { display: grid; gap: 12px; min-width: 0 }
.overview-grid { grid-template-columns: minmax(0, 1.55fr) minmax(0, 1fr) }
.workspace-panel { grid-template-columns: minmax(0, 1fr) minmax(0, 1.14fr) }
.toolhead-grid { grid-template-columns: repeat(4, minmax(0, 1fr)) }
.runtime-card.v-card, .workspace-section.v-card, .head-card.v-card {
  min-width: 0; padding: 13px;
  border: 1px solid var(--companion-border); border-radius: 16px;
  background: linear-gradient(145deg, #172b40, #0c1928 44%, #0b1425);
  box-shadow: inset 0 1px 5px #7fbdff2b;
}
.runtime-card.v-card {
  background: radial-gradient(ellipse at 100% 100%, #54287955, transparent 62%), linear-gradient(140deg, #172940, #091422 65%);
}
.section-title, .heads-toolbar, .hero-actions { display: flex; align-items: center; gap: 8px; justify-content: space-between; flex-wrap: wrap }
.section-title h2, .workspace-section h2, .heads-toolbar h2 { display: flex; align-items: center; gap: 8px; margin: 0; font-size: 1.13rem; line-height: 1.22 }
.section-title h2 .v-icon, .workspace-section h2 .v-icon { color: var(--companion-accent) }
.heads-toolbar h2 .v-icon { color: #d9e8fb }
.heads-toolbar .v-btn { border: 1px solid var(--companion-border); border-radius: 20px; color: #f4f8ff; background: #101f30; text-transform: none; letter-spacing: 0; height: auto; min-height: 31px; white-space: normal }
.heads-toolbar >>> .v-btn__content { white-space: normal; line-height: 1.2 }
.heads-toolbar .head-full { display: inline-flex; align-items: center }
.heads-toolbar .head-short { display: none }
.runtime-body { display: grid; grid-template-columns: minmax(88px, .7fr) minmax(0, 1.3fr); gap: 12px; margin-top: 11px; align-items: center }
.runtime-ring { width: min(100%, 140px); aspect-ratio: 1; padding: 10px; border-radius: 50%; background: conic-gradient(color-mix(in srgb, var(--companion-accent) 68%, #142238), var(--companion-accent) var(--print-share), #485d78 var(--print-share), #485d78); display: grid; place-items: stretch }
.runtime-ring > div { min-width: 0; display: flex; flex-direction: column; justify-content: center; align-items: center; gap: 3px; border-radius: 50%; text-align: center; padding: 5px; background: #0c1826 }
.runtime-ring strong { font-size: clamp(12px, 1.35vw, 20px); font-variant-numeric: tabular-nums; white-space: nowrap }
.runtime-ring small { color: var(--companion-muted); font-size: 10px; line-height: 1.15; text-wrap: balance }
.runtime-lines > div { display: grid; grid-template-columns: minmax(0, 1fr) max-content; gap: 4px; align-items: baseline; padding-block: 8px; border-bottom: 1px solid #86aac036; font-size: 12px }
.runtime-lines > div:last-child { border-bottom: 0 }
.runtime-lines dt { color: var(--companion-muted) }
.runtime-lines dd { font-variant-numeric: tabular-nums; font-weight: 600 }
.runtime-key { display: inline-block; width: 8px; height: 8px; margin-inline-end: 4px; border-radius: 50%; background: var(--companion-accent) }

.workspace-section h2 { margin-bottom: 12px }
.library-actions { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px }
.library-controls { display: contents }
.library-actions >>> .v-btn, .usage-actions-grid >>> .v-btn {
  width: 100%; min-width: 0; white-space: normal; text-transform: none; letter-spacing: 0;
  color: #f4f8ff; border: 1px solid #476078; border-radius: 10px; background: linear-gradient(145deg, #1b2f43, #0d1a2b) !important;
}
.library-actions >>> .v-btn { height: auto !important; min-height: 74px; padding: 9px 5px; font-size: 12px }
.library-actions >>> .v-btn__content, .usage-actions-grid >>> .v-btn__content { white-space: normal; overflow-wrap: anywhere; line-height: 1.16; gap: 6px }
.library-actions >>> .v-btn__content { flex-direction: column; flex: 1 1 100%; }
.library-actions >>> .v-btn__content > .v-icon { margin: 0; color: #c8dff8; font-size: 22px }
.library-actions .catalog-tile {
  background: linear-gradient(145deg, color-mix(in srgb, var(--companion-accent) 25%, #102337), #102337) !important;
  border-color: var(--companion-accent); color: #f5f8ff;
  box-shadow: inset 0 0 12px color-mix(in srgb, var(--companion-accent) 28%, transparent);
}
.library-actions .catalog-tile .v-icon { color: var(--companion-accent) }
.library-actions >>> .stock-launcher > .v-btn { min-height: 38px; justify-self: stretch }
.library-actions >>> .stock-launcher > .v-btn .v-btn__content { flex-direction: row }
.usage-actions-grid { margin-bottom: 0; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px }
.usage-actions-grid >>> .usage-actions-stock > .v-btn { grid-column: span 2 }
.usage-actions-grid >>> .v-btn { height: auto !important; min-height: 48px; font-size: 12px }
.usage-actions-grid >>> .primary--text { color: var(--companion-accent) !important }

.head-card.v-card { display: flex; flex-direction: column; padding: 12px; border-top: 2px solid color-mix(in srgb, var(--spool-color), #51657f 45%) }
.head-card.head-active { box-shadow: inset 0 0 18px #76d9ff33, 0 0 0 1px #77deff; border-color: #77deff }
.head-card p { margin-bottom: 7px; color: #dce8f8; font-size: 12px; line-height: 1.35; overflow-wrap: anywhere }
.head-header { display: flex; align-items: center; gap: 9px; margin-bottom: 9px }
.head-header h3 { font-size: 16px; margin: 0 }
.head-header small { display: block; color: var(--companion-muted); font-size: 11px; line-height: 1.22 }
.swatch { width: 32px; height: 32px; flex: 0 0 32px; border: 1px solid #9eb4cd; border-radius: 50%; box-shadow: 0 0 10px color-mix(in srgb, var(--spool-color), transparent 62%) }
.head-spool-picker { margin: auto 0 12px; display:flex; flex-wrap:wrap; align-items:center; gap:6px }
.head-spool-trigger { flex:1 1 155px; display:flex; align-items:center; justify-content:space-between; gap:6px; min-width:0; min-height:44px; padding:7px 10px; text-align:start; line-height:1.3; font-size:14px; color:inherit; border:1px solid #67819b; border-radius:8px; background:#0b1c2c80 }
.head-spool-trigger > span { min-width:0; overflow-wrap:anywhere }
.head-spool-trigger .spool-caption { display:block; font-size:12px; color:#bcd3e6; margin-bottom:2px }
.head-spool-trigger:enabled:hover, .head-spool-trigger:focus-visible { border-color:currentColor; background:#233e56 }
.head-spool-trigger:disabled { opacity:.55 }
.head-spool-picker > .v-btn { letter-spacing:0; text-transform:none }
.head-unload.v-btn { margin-inline-start:auto; align-self:flex-start; flex:none }
.head-fields { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px }
.head-fields >>> .v-input { min-width: 0 }
.head-fields >>> .v-input input, .head-fields >>> .v-label { font-size: 12px }
.color-input, .color-controls { display: flex; align-items: center; gap: 6px; min-width: 0 }
.color-input { font-size: 11px; color: var(--companion-muted) }
.palette-toggle { min-width: 0 !important; padding: 0 6px !important; font-size: 10px; letter-spacing: 0; text-transform: none }
.color-picker-swatch { position: relative; width: 23px; height: 23px; flex: 0 0 23px; border: 1px solid #9eb4cd; border-radius: 50% }
.color-picker-swatch:focus-within { outline: 2px solid currentColor; outline-offset: 3px }
.color-picker-swatch input { position: absolute; inset: 0; width: 100%; height: 100%; opacity: 0; cursor: pointer }

.palette { width: min(320px, calc(100vw - 32px)); display: grid; grid-template-columns: repeat(6,minmax(0,1fr)); gap: 7px; padding: 12px; background: #102338; border: 1px solid #456581; border-radius: 12px; color: white; box-sizing: border-box }
.palette button { width: 100%; max-width: 40px; aspect-ratio: 1; justify-self: center; border: 1px solid #aebdcc; border-radius: 50% }
.palette button:focus-visible { outline: 2px solid white; outline-offset: 2px }
.palette button[aria-pressed="true"] { outline: 2px solid currentColor; outline-offset: 2px }
.head-actions { display: grid; grid-template-columns: repeat(3, 32px) minmax(0, 1fr); gap: 5px; margin-top: 9px }
.head-actions .v-btn { min-width: 0; width: 100%; height: auto; min-height: 34px; padding: 4px; border-radius: 7px; font-size: 11px; text-transform: none; letter-spacing: 0 }
.head-actions .v-btn >>> .v-btn__content { flex-shrink: 1; white-space: normal; text-align: center; line-height: 1.15; overflow-wrap: anywhere }
.head-actions .v-btn:last-child:not(.v-btn--disabled) { color: var(--companion-accent-text) !important; background: var(--companion-accent) !important; font-weight: 700 }
.head-popup-actions { display: grid; gap: 8px; margin-top: 14px }
.head-popup-actions .v-btn { width: 100%; min-height: 44px; white-space: normal; text-transform: none }
.maintenance-tools { display: flex; flex-wrap: wrap; gap: 5px }
.maintenance-tools > div { margin-bottom: 0 !important }
.camera-frame { position: relative; width: 100%; overflow: hidden }
.qr-video { display: block; width: 100%; max-height: 420px; object-fit: contain }

.theme-options {
  min-width: 0;
  padding: 8px;
  margin-bottom: 12px;
  border: 1px solid var(--u1-dialog-border);
  border-radius: 9px;
}
.theme-options legend { padding-inline: 5px; font-size: .9rem; font-weight: 600 }
.theme-options-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(64px, 1fr)); gap: 5px }
.theme-options-grid button {
  display: grid;
  place-items: center;
  align-content: center;
  gap: 6px;
  min-height: 56px;
  padding: 6px 3px;
  border: 1px solid #415870;
  border-radius: 8px;
  background: #14283d;
  color: #edf5ff;
  font-size: 11px;
  line-height: 1.15;
  overflow-wrap: anywhere;
}
.theme-options-grid button[aria-pressed="true"], .theme-options-grid button:focus-visible {
  outline: 2px solid var(--u1-user-accent, #bbf928);
  outline-offset: -2px;
}
.theme-swatch { display: block; width: 21px; height: 21px; border-radius: 50% }

@container (max-width: 1060px) {
  .toolhead-grid { grid-template-columns: repeat(2, minmax(0, 1fr)) }
  .usage-actions-grid { grid-template-columns: repeat(2, minmax(0, 1fr)) }
  .usage-actions-grid >>> .usage-actions-stock > .v-btn { grid-column: auto }
}
@container (max-width: 820px) {
  .overview-grid { grid-template-columns: minmax(0, 1fr) }
  .runtime-body { grid-template-columns: minmax(88px, 120px) minmax(0, 1fr) }
  .library-actions { grid-template-columns: repeat(2, minmax(0, 1fr)) }
}
@media (max-width: 1080px) {
  .filament-page { grid-template-columns: minmax(0, 1fr); gap: 10px }
  .companion-rail { position: static; min-height: 0; padding: 4px; border-radius: 12px }
  .rail-brand, .rail-status { display: none }
  .rail-nav.rail-service { overflow:visible; display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); padding:3px 0 }
  .rail-service button { justify-content:center; padding:5px 3px; text-align:center; min-height:40px }
  .rail-nav { display: flex; overflow: auto; padding: 2px; scrollbar-width: thin; scrollbar-color: #52718d #102030 }
  .rail-nav button { flex: 0 0 auto; font-size: 12px; gap: 5px; min-height: 35px }
}
@container (max-width: 580px) {
  .workspace-panel, .toolhead-grid { grid-template-columns: minmax(0, 1fr) }
  .hero-heading { flex-wrap: wrap; min-height: 0; }
  .u1-maintenance-panel.v-card { background-position: right 5px top 38px, center; background-size: auto 91px, auto }
  .companion-main-menu { margin-block: 3px }
  .heads-toolbar, .hero-actions { justify-content: flex-start }
}
@media (max-width: 600px) {
  .filament-page { padding: 7px; border-radius: 12px }
  .u1-maintenance-panel.v-card { padding: 11px }
  .companion-dashboard { gap: 10px }
  .companion-logo { width: 38px; height: 38px }
  .companion-brand p { font-size: 12px }
}
</style>

<style>
.usage-actions-grid { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:6px; margin-bottom:12px }
.usage-actions-grid > div { display:contents }
.usage-actions-grid .v-alert { grid-column:1 / -1 }
.usage-actions-grid .v-btn { width:100%; min-width:0; height:44px !important; margin:0 !important; padding:6px 8px !important; border-radius:4px; letter-spacing:.01em; text-transform:none; font-size:14px; font-weight:500 }
.usage-actions-grid .v-btn .v-btn__content { white-space:normal; flex-shrink:1; line-height:1.2; text-align:center }
@media(max-width:600px) { .usage-actions-grid .v-btn { font-size:12px } }
.u1-dialog input[type="file"]:not([hidden]) { display:block; max-width:100%; margin-top:8px; font-size:14px; color:inherit }
.u1-dialog input[type="file"]::file-selector-button { background:#36363c; color:#fff; border:1px solid #929298; border-radius:8px; padding:10px 14px; margin-right:10px; font:inherit; font-weight:600; cursor:pointer }
.u1-dialog input[type="file"]:focus-visible { outline:2px solid var(--v-primary-base); outline-offset:3px }
.u1-dialog input[type="file"]:disabled::file-selector-button { opacity:.5; cursor:default }
.library-actions .v-btn { padding-inline: 8px; letter-spacing: .01em; text-transform: none; touch-action: manipulation }
@media (max-width: 480px) {
  .head-actions .v-btn__content { flex-shrink: 1; white-space: normal; text-align: center; line-height: 1.2 }
}
.u1-spool-color-menu .v-list-item__title { white-space: normal; font-size: .875rem; line-height: 1.3 }
.u1-spool-color-menu .spool-swatch { flex-shrink: 0 }

@media (max-width: 600px) {
  .v-dialog.u1-dialog:not(.v-dialog--fullscreen) { margin: 5px; max-height: calc(100% - 10px); font-size: .875rem; touch-action: manipulation }
  .u1-dialog > .v-card.pa-4,
  .u1-dialog > .v-card.pa-5 { padding: 5px !important }
  .u1-dialog > .v-card > .v-card__title { padding: 8px 5px; font-size: 1.1rem; line-height: 1.35 }
  .u1-dialog > .v-card > .v-card__text { padding: 0 5px 8px; line-height: 1.4 }
  .u1-dialog > .v-card > .v-card__actions { padding: 6px 5px }
  .u1-dialog h2 { font-size: 1.15rem; line-height: 1.3; margin-bottom: 6px }
  .u1-dialog p { margin-bottom: 8px }
  .u1-dialog input,
  .u1-dialog textarea,
  .filament-page .v-input input,
  .filament-page .v-input textarea { font-size: 16px }
  .u1-dialog .v-select__selection,
  .u1-dialog .v-input .v-label { font-size: .875rem }
  .u1-dialog .v-expansion-panel-header { padding: 8px 10px; min-height: 40px; font-size: .875rem }
  .u1-dialog .v-expansion-panel-content__wrap { padding: 0 6px 8px }
  .u1-spool-color-menu .v-list-item { min-height: 40px; padding-inline: 8px }
  .u1-spool-color-menu .v-list-item__content { padding-block: 6px }
}
</style>


<style scoped>
.gpt-collapse >>> .u1-close-button { width:96px;min-width:96px;height:36px;font-size:12px }.companion-main-menu { flex-wrap:nowrap }

</style>

<style scoped>
.companion-gpt-panel { max-width:900px;margin:0 auto 12px;padding:8px }.gpt-collapse { margin-bottom:0;height:36px }.companion-gpt-panel >>> .ai-header { margin-top:-30px;margin-right:105px;min-height:30px }
</style>

<style scoped>.main-gpt-button { width:44px !important;height:44px !important;min-width:44px !important;min-height:44px !important;border-radius:6px }</style>

<style scoped>.connection-sections >>> .v-expansion-panel { border-bottom:1px solid #8885 }.connection-sections >>> .v-expansion-panel-header { min-height:44px;font-size:14px;padding:10px 6px }</style>

<style scoped>
.usage-actions-grid >>> .favorite-launcher { width:100%;min-width:0;height:44px;margin:0;padding:6px 8px;border-radius:4px;letter-spacing:.01em;text-transform:none;font-size:14px;font-weight:500 }.usage-actions-grid >>> .favorite-launcher .v-btn__content { white-space:normal;line-height:1.2 } @media(max-width:600px){.usage-actions-grid >>> .favorite-launcher{font-size:12px}}
</style>

<style scoped>
.companion-tools { display:grid; justify-items:center; align-content:start; grid-template-rows:44px auto; gap:6px 16px; flex:none }
.u1-maintenance-panel:not(.section-header) .companion-tools > * { grid-column:2 }
.u1-maintenance-panel:not(.section-header) .companion-tools::before { content:''; grid-row:1/3; grid-column:1; width:120px; height:120px; margin:-5px 0 -12px; background:url('../assets/print-companion-hero.webp') center / auto 100% no-repeat }
.b3-channel { font-size:12px; line-height:1.4; color:#bcd3e6 }
@container (max-width: 640px) {
  .hero-heading { flex-wrap:wrap }
  .u1-maintenance-panel.v-card { background-size:cover; background-position:center }
  .companion-tools { width:100%; justify-content:space-between; column-gap:4px }
  .u1-maintenance-panel:not(.section-header) .companion-tools > * { grid-column:1 }
  .u1-maintenance-panel:not(.section-header) .companion-tools::before { grid-column:2; width:76px; height:76px; margin:0 }
}
.rail-nav.rail-feedback { border-top: 1px solid #759cbd35; padding: 8px 0 }
.rail-feedback button { width:100%; overflow-wrap:anywhere; line-height:1.28 }
.rail-feedback .v-icon { color:var(--companion-accent) }
@media(max-width:1080px) {
  .heads-toolbar .hero-actions {
    display: grid; width: 100%; gap: 6px;
    grid-template-columns: minmax(0, 1fr) minmax(0, .85fr) minmax(0, 1.2fr);
  }
  .heads-toolbar .hero-actions .v-btn { min-width: 0; min-height: 44px; padding: 6px 2px; border-radius: 10px; font-size: clamp(11px, 3.2vw, 13px) }
  .heads-toolbar .hero-actions .v-btn >>> .v-btn__content { min-width: 0; flex-shrink: 1; overflow-wrap: anywhere }
  .heads-toolbar .head-full { display: none }
  .heads-toolbar .head-short { display: flex; align-items: center; justify-content: center; gap: 6px; min-width: 0 }
  .rail-nav.rail-feedback { display:grid;grid-template-columns:repeat(2,minmax(0,1fr));padding:3px 0 0 }
  .rail-feedback button { justify-content:center; padding:5px 3px; text-align:center; min-height:40px }
}
@media(min-width:1081px) { .companion-rail { max-height:calc(100vh - 84px);overflow-y:auto } }
</style>

<style scoped>
@media(max-width:600px){
  .filament-page { padding-bottom:calc(86px + env(safe-area-inset-bottom)); scroll-margin-top:68px }
  .phone-dock { position:fixed; z-index:5; bottom:calc(6px + env(safe-area-inset-bottom)); left:8px; right:8px; display:grid; grid-template-columns:repeat(5,minmax(0,1fr)); gap:2px; padding:5px; background:#0b1829f5; border:1px solid #405b72; border-radius:20px; box-shadow:0 5px 25px #0008 }
  .phone-dock button { display:flex; flex-direction:column; align-items:center; justify-content:center; gap:4px; padding:5px 0; min-height:51px; font-size:clamp(10px,2.7vw,12px); line-height:1.15; color:#dae6f0; border-radius:15px }
  .phone-dock button[aria-current] { color:var(--companion-accent); background:color-mix(in srgb,currentColor 12%,transparent) }
  .phone-dock .v-icon { color:inherit }
  .phone-dock span { max-width:100%; overflow-wrap:anywhere }
  .phone-supplies { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:8px }
  .phone-spool,.phone-chamber { display:flex; flex-direction:column; gap:5px; padding:10px; text-align:left; color:#fff; background:#122638; border:1px solid #415870; border-radius:12px; min-width:0 }
  .phone-supplies span,.phone-supplies small { font-size:11px; color:#bbcede; line-height:1.3 }
  .phone-supplies strong { font-size:15px; line-height:1.3; font-variant-numeric:tabular-nums }
  .phone-spool i { display:inline-block; width:13px; height:13px; vertical-align:middle; border-radius:50%; margin-right:6px; border:1px solid #ffffff70 }
  .phone-spool small { max-width:100%; overflow:hidden; text-overflow:ellipsis; white-space:nowrap }
  .phone-spool .v-progress-linear { margin-top:auto; flex:none }
  .heads-toolbar .head-short { flex-direction: column; gap: 4px }
  .filament-page .companion-rail{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:3px;padding:4px}
  .companion-rail .rail-nav{display:grid;padding:0;gap:2px;min-width:0;overflow:visible}
  .companion-rail .rail-nav:first-of-type{grid-column:1/-1;grid-template-columns:.94fr 1.17fr .86fr .97fr 1.06fr}
  .companion-rail .rail-nav.rail-service,.companion-rail .rail-nav.rail-feedback{grid-template-columns:repeat(2,minmax(0,1fr));padding-top:3px}
  .companion-rail .rail-nav button{flex-direction:column;align-items:center;justify-content:center;text-align:center;gap:4px;min-width:0;min-height:51px;line-height:1.13;padding:4px 0;font-size:clamp(10px,2.77vw,12px);letter-spacing:-.15px}
  .rail-nav button span{max-width:100%;overflow-wrap:anywhere;hyphens:auto}
  .runtime-card .section-title{flex-wrap:nowrap}
  .runtime-card .section-title h2{min-width:0;font-size:clamp(15px,4.4vw,18px)}
  .runtime-card .runtime-body{grid-template-columns:clamp(94px,26vw,114px) minmax(0,1fr);gap:12px}
  .runtime-card .runtime-ring{padding:7px}
  .runtime-card .runtime-lines{min-width:0;margin:0}
  .runtime-card .runtime-lines>div{grid-template-columns:minmax(0,1fr) max-content;gap:6px;align-items:center;line-height:1.25}
  .runtime-card .runtime-lines dt{min-width:0;overflow-wrap:normal}
  .runtime-card .runtime-lines dd{width:auto;max-width:none;min-width:max-content;white-space:nowrap;word-break:normal;overflow-wrap:normal;text-align:right;margin:0;font-size:13px;font-variant-numeric:tabular-nums}
}
@media(max-width:430px){
  .runtime-card .runtime-lines>div{grid-template-columns:minmax(0,1fr);gap:2px;padding:6px 0}
  .runtime-card .runtime-lines dd{text-align:left;font-size:14px}
}
</style>
