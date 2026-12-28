<template>
  <details class="orca-guide">
    <summary>{{ t.guide }}</summary>
    <p v-for="line in t.steps[index].split('|')" :key="line">{{ line }}</p>
    <small v-if="index>1">{{ t.copy }}</small>
  </details>
</template>
<script lang="ts">
import Vue from 'vue'
import { Component, Prop } from 'vue-property-decorator'
import labels from '@/utils/flowText.json'
@Component
export default class OrcaGuide extends Vue {
  @Prop({required:true}) readonly index!:number
  get t () {return labels[this.$i18n.locale.split('-')[0] as keyof typeof labels]||labels.en}
}
</script>
<style scoped>
.orca-guide{background:#112539;border:1px solid #3b536b;border-radius:10px;margin:12px 0;padding:0 12px;color:#e4effa}
summary{cursor:pointer;color:var(--u1-user-accent,#bbf928);padding:11px 0;font-weight:650}
p{margin:0 0 10px}small{display:block;color:#b9cde0;margin-bottom:12px}
</style>
