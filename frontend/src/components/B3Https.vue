<template>
  <div class="pc-https">
    <div v-if="!secure" class="pc-warning" role="note">
      <div class="pc-heading"><v-icon size="20" color="#ffca70">{{ warning }}</v-icon>
        <strong>{{ $u1t('Соединение не защищено') }}</strong>
      </div>
      <p>{{ $u1t('Вы открыли Print Companion по HTTP. Данные могут перехватить. Для настройки откройте HTTPS.') }}</p>
      <div class="pc-actions">
        <v-btn class="pc-open-https" color="primary" depressed :href="httpsUrl">
          <v-icon left small>{{ lock }}</v-icon>{{ $u1t('Открыть HTTPS') }}
        </v-btn>
        <v-btn outlined class="pc-help" aria-haspopup="dialog" @click="help = true">{{ $u1t('Как установить сертификат?') }}</v-btn>
      </div>
      <a class="pc-address" dir="ltr" :href="httpsUrl">{{ origin }}</a>
    </div>
    <v-btn v-else outlined class="pc-help" aria-haspopup="dialog" @click="help = true">
      <v-icon left small>{{ lock }}</v-icon>{{ $u1t('Установить сертификат') }}
    </v-btn>
    <v-dialog v-model="help" content-class="u1-dialog u1-unified-dialog pc-ca-dialog" max-width="570" scrollable>
      <v-card>
        <u1-dialog-close @close="help = false" />
        <v-card-title>{{ $u1t('Как установить сертификат?') }}</v-card-title>
        <v-card-text>
          <p>{{ $u1t('Если HTTPS открывается без предупреждений, ничего устанавливать не нужно.') }}</p>
          <p>{{ $u1t('Запросите сертификат у владельца принтера и сверьте его отпечаток перед установкой.') }}</p>
          <p class="pc-ca-name" dir="ltr">Print Companion U1 {{ host }} Local TLS</p>
          <details v-for="(platform,i) in platforms" :key="i" :open="i === preferred">
            <summary>{{ platform }}</summary>
            <p>{{ $u1t(steps[i]).replace('U1 Local Camera CA', 'Print Companion U1 ' + host + ' Local TLS') }}</p>
          </details>
          <v-btn v-if="!secure" class="pc-open-https mt-4" color="primary" depressed :href="httpsUrl">
            <v-icon left small>{{ lock }}</v-icon>{{ $u1t('Открыть HTTPS') }}
          </v-btn>
        </v-card-text>
      </v-card>
    </v-dialog>
  </div>
</template>
<script lang="ts">
import Vue from 'vue'
import { Component, Prop } from 'vue-property-decorator'
import { mdiLockOutline, mdiShieldAlertOutline } from '@mdi/js'
@Component
export default class B3Https extends Vue {
  @Prop({ required:true }) readonly section!: string
  secure = location.protocol === 'https:' && window.isSecureContext
  help = false
  warning = mdiShieldAlertOutline
  lock = mdiLockOutline
  host = location.hostname
  platforms = ['Windows · Firefox · macOS', 'iPhone · iPad', 'Android']
  preferred = /Android/i.test(navigator.userAgent) ? 2 : /iPhone|iPad/i.test(navigator.userAgent) ? 1 : 0
  steps = ['pcCertDesktop', 'pcCertApple', 'pcCertAndroid']
  get httpsUrl () {
    const url = new URL(location.href)
    url.protocol = 'https:'
    const route = new URL(url.hash.slice(1) || '/u1-filaments', url.origin)
    if (this.section === 'chat') route.searchParams.set('gpt', '1')
    else route.searchParams.set('pcSetup', this.section)
    url.hash = route.pathname + route.search
    return url.href
  }
  get origin () { return new URL(this.httpsUrl).origin }

}
</script>
<style scoped>
.pc-https { margin:8px 0 14px; min-width:0 }
.pc-warning { padding:14px; background:#342b1e80; border:1px solid #ffca7060; border-radius:12px }
.pc-heading,.pc-actions { display:flex; gap:9px; align-items:center }
.pc-heading { color:#ffda96; font-size:16px; line-height:1.3 }
.pc-warning p { margin:8px 0 14px; line-height:1.45; color:#e7edf5 }
.pc-actions { flex-wrap:wrap }
.pc-address { display:inline-block; margin-top:10px; font-size:13px; overflow-wrap:anywhere; color:#a3d8ff !important }
.pc-ca-path { color:#eef6ff }
.pc-ca-name { overflow-wrap:anywhere; font-size:13px; margin:10px 0 }
.pc-ca-dialog details { border-top:1px solid #415870 }
.pc-ca-dialog summary { cursor:pointer; padding:13px 0; color:#f0f7ff; font-weight:600 }
.pc-ca-dialog p { line-height:1.5; overflow-wrap:anywhere }
.pc-help.v-btn,.pc-download.v-btn,.pc-open-https.v-btn { max-width:100%; min-height:40px; height:auto; padding:9px 13px; text-transform:none; letter-spacing:0 }
.pc-help >>> .v-btn__content,.pc-download >>> .v-btn__content,.pc-open-https >>> .v-btn__content { min-width:0; white-space:normal; overflow-wrap:anywhere; line-height:1.3 }
@media(max-width:600px) { .pc-actions .v-btn { width:100% } .pc-warning { padding:10px } }
</style>
