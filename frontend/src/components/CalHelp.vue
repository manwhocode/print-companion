<template>
  <div class="pc-help" @click.stop>
    <button type="button" class="pc-info" :aria-label="title" :aria-controls="id" :aria-expanded="visible"
      @pointerenter="enter" @pointerleave="leave" @focus="focus" @blur="blur" @click.stop="toggle">
      <svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
        <circle cx="12" cy="12" r="9"/><path d="M12 11v6" stroke-linecap="round"/><circle cx="12" cy="7.5" r="1.2" fill="currentColor" stroke="none"/>
      </svg>
    </button>
    <div v-if="visible" ref="tip" :id="id" class="pc-tip" role="note" :aria-label="title" tabindex="0"
      @pointerenter="cancel" @pointerleave="leave" @focus="cancel" @blur="blur">
      <strong>{{ title }}</strong>
      <p v-for="(line,n) in lines" :key="n">{{ line }}</p>
    </div>
  </div>
</template>
<script lang="ts">
import Vue from 'vue'
import { Component, Prop } from 'vue-property-decorator'
import { helpCopy } from '@/utils/calHelp'
@Component
export default class CalHelp extends Vue {
  @Prop({required:true}) readonly index!:number
  @Prop({required:true}) readonly title!:string
  get id () {return 'pc-tip-'+this.index}
  get lines () {
    const l=helpCopy(this.$i18n.locale)
    const parts=l.tips[this.index].split('|')
    if(this.index>=3)parts.splice(1,0,this.index===3 ? l.flowHint : l.file)
    return parts
  }
  visible=false
  pinned=false
  timer=0
  cancel () {window.clearTimeout(this.timer)}
  enter (e:PointerEvent) {if(e.pointerType==='mouse')this.open()}
  focus (e:FocusEvent) {if((e.target as HTMLElement).matches(':focus-visible'))this.open()}
  blur () {this.cancel();this.timer=window.setTimeout(()=>{if(!this.$el.contains(document.activeElement))this.close()},180)}
  leave () {this.cancel();if(!this.pinned)this.timer=window.setTimeout(this.close,200)}
  toggle () {if(this.pinned)this.close();else {this.pinned=true;this.open()}}
  outside (e:Event) {if(!this.$el.contains(e.target as Node))this.close()}
  key (e:KeyboardEvent) {
    if(e.key==='Escape'){
      e.preventDefault();e.stopImmediatePropagation()
      if(this.$refs.tip===document.activeElement)this.$el.querySelector('button')?.focus()
      this.close()
    }
  }
  open () {
    this.cancel()
    if(this.visible)return
    document.dispatchEvent(new Event('pc-dismiss-help'))
    this.visible=true
    document.addEventListener('pc-dismiss-help',this.close)
    document.addEventListener('pointerdown',this.outside,true)
    window.addEventListener('keydown',this.key,true)
    window.addEventListener('resize',this.place)
    window.addEventListener('scroll',this.scroll,true)
    this.$nextTick(()=>{
      const tip=this.$refs.tip as HTMLElement
      if(!tip || !this.visible)return
      if(typeof tip.showPopover==='function'){
        tip.setAttribute('popover','manual')
        tip.showPopover()
      }
      this.place()
    })
  }
  scroll (e:Event) {
    if(e.target===this.$refs.tip)return
    const r=this.$el.getBoundingClientRect()
    if(r.top<0 || r.bottom>innerHeight || !this.$el.contains(document.activeElement))this.close()
    else this.place()
  }
  place () {
    const tip=this.$refs.tip as HTMLElement
    if(!tip)return
    const box=this.$el.getBoundingClientRect()
    const above=box.top-12,below=innerHeight-box.bottom-12
    tip.style.maxHeight=Math.max(80,Math.max(above,below)-4)+'px'
    tip.style.left=Math.max(10,Math.min(box.left,innerWidth-tip.offsetWidth-10))+'px'
    tip.style.top=(below>=tip.offsetHeight+4 || below>=above ? box.bottom+3:box.top-tip.offsetHeight-3)+'px'
  }
  close () {
    this.cancel()
    this.visible=this.pinned=false
    document.removeEventListener('pc-dismiss-help',this.close)
    document.removeEventListener('pointerdown',this.outside,true)
    window.removeEventListener('keydown',this.key,true)
    window.removeEventListener('resize',this.place)
    window.removeEventListener('scroll',this.scroll,true)
  }
  beforeDestroy () {this.close()}
}
</script>
<style>
.u1-maintenance-hub .machine-calibrations > .v-expansion-panel > button.v-expansion-panel-header { padding-inline-start:51px!important }
.machine-calibrations .pc-help {position:absolute;inset-inline-start:3px;top:2px;z-index:2;width:44px;height:44px}
.machine-calibrations .pc-info {display:grid;place-items:center;width:44px;height:44px;color:var(--u1-dialog-accent,#bafd27);border-radius:50%}
.machine-calibrations .pc-info:hover,.machine-calibrations .pc-info[aria-expanded=true]{background:#ffffff12}
.pc-info:focus-visible {outline:2px solid currentColor}
.pc-help .pc-tip {position:fixed;inset:auto;z-index:9999;margin:0;padding:16px;width:min(410px,calc(100vw - 22px));box-sizing:border-box;overflow:auto;overscroll-behavior:contain;overflow-wrap:anywhere;white-space:normal;text-align:start;font-size:14px;line-height:1.48;border-radius:14px;background:#102338;color:#f0f7ff;border:1px solid #52738e;box-shadow:0 12px 35px #02091190}
.pc-help .pc-tip strong {color:var(--u1-dialog-accent,#bafd27);font-size:16px}
.pc-help .pc-tip p {margin:9px 0 0}
</style>
