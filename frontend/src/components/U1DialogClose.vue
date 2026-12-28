<template>
<v-btn class="u1-close-button" outlined color="primary" :aria-label="$u1t('Закрыть')" @click="$emit('close')">{{ $u1t("Закрыть") }}</v-btn>
</template>
<script lang="ts">
import Vue from 'vue'
export default Vue.extend({ name: 'U1DialogClose' })
</script>
<style>
.v-dialog.u1-unified-dialog {
  --u1-dialog-accent: var(--u1-user-accent, #bbf928);
  --u1-dialog-ink: #edf5ff;
  --u1-dialog-muted: #bdd0e6;
  --u1-dialog-border: #415870;
  border: 1px solid var(--u1-dialog-border);
  border-radius: 17px;
  color-scheme: dark;
  box-shadow: 0 18px 70px #02070be6, 0 0 24px #347aab30;
}
.v-dialog.u1-unified-dialog > .v-card {
  position: relative;
  background: radial-gradient(ellipse at 0% 0%, #233d56 0, transparent 47%),
    radial-gradient(ellipse at 100% 100%, #38245b70, transparent 54%), #0b1726;
  color: var(--u1-dialog-ink);
}
.v-dialog.u1-unified-dialog .v-card__text,
.v-dialog.u1-unified-dialog .v-label,
.v-dialog.u1-unified-dialog .v-input .v-messages {
  color: var(--u1-dialog-muted);
}
.u1-unified-dialog .v-card__title,
.u1-unified-dialog .v-card__text strong,
.u1-unified-dialog .v-input input,
.u1-unified-dialog .v-input textarea,
.u1-unified-dialog .v-select__selection {
  color: var(--u1-dialog-ink);
}
.u1-unified-dialog > .v-card > .v-card__title {
  background: #102237aa;
  border-bottom: 1px solid #759cbd40;
}
.v-dialog.u1-unified-dialog .v-expansion-panel,
.v-dialog.u1-unified-dialog .v-data-table,
.v-dialog.u1-unified-dialog .v-list {
  background: #0c1a2a;
  border-color: var(--u1-dialog-border);
  color: var(--u1-dialog-ink);
}
.v-dialog.u1-unified-dialog .v-card.v-sheet--outlined {
  border-radius: 11px;
  border-color: var(--u1-dialog-border);
  background: #14283d;
  color: var(--u1-dialog-ink);
}
.u1-unified-dialog .v-input--outlined fieldset {
  border-color: var(--u1-dialog-border);
}
.u1-unified-dialog .v-text-field--outlined.v-input--is-focused fieldset {
  border-color: var(--u1-dialog-accent);
}
.u1-unified-dialog .v-btn:not(.v-btn--round) {
  border-radius: 8px;
  text-transform: none;
  letter-spacing: 0;
}
.v-dialog.u1-unified-dialog .v-btn--has-bg:not(.primary):not(.error):not(.success):not(.warning):not(.info):not(.v-btn--disabled) {
  border: 1px solid var(--u1-dialog-border);
  background-color: #1a3046;
  color: var(--u1-dialog-ink);
}
.u1-unified-dialog .v-btn.primary:not(.v-btn--disabled):not(.v-btn--outlined):not(.v-btn--text):not(.v-btn--icon) {
  background-color: var(--u1-dialog-accent) !important;
  border-color: var(--u1-dialog-accent) !important;
  color: #101522 !important;
}
.u1-unified-dialog .v-btn.primary--text:not(.v-btn--disabled),
.u1-unified-dialog .v-input .primary--text {
  color: var(--u1-dialog-accent) !important;
}
.u1-unified-dialog .v-btn--outlined:not(.primary--text):not(.error--text):not(.v-btn--disabled) {
  border-color: #6985a2;
  color: var(--u1-dialog-ink);
}
.u1-unified-dialog .v-btn:focus-visible {
  outline: 2px solid var(--u1-dialog-accent);
  outline-offset: 2px;
}
.u1-unified-dialog .u1-close-button.v-btn { position:absolute; top:12px; inset-inline-end:12px; z-index:8; width:96px !important; min-width:96px !important; max-width:96px !important; height:36px !important; min-height:36px !important; padding:0 10px !important; margin:0 !important; border-radius:8px; font-size:12px !important; pointer-events:auto }
.u1-unified-dialog .u1-close-button .v-btn__content { white-space:nowrap !important; opacity:1 }
.u1-unified-dialog > .v-card > .v-card__title { min-height:60px; padding-inline-end:124px !important; line-height:1.3; word-break:normal; overflow-wrap:anywhere; white-space:normal }
.u1-unified-dialog > .v-card > h2 { min-height:40px; padding-inline-end:112px; line-height:1.3 }
.u1-unified-dialog > .v-card > .v-card__actions { flex-wrap:wrap; gap:6px }
@media (max-width:600px) {
  .u1-unified-dialog .u1-close-button.v-btn { top:8px; height:44px !important; min-height:44px !important }
}
</style>
