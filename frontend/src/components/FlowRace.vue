<template>
  <div class="race" :class="{winter,running:printing,finished:done}" role="group" :aria-label="winter?t.winter:t.race">
    <div class="score">
      <span>{{ winter?t.winter:t.race }} <b v-if="done">🏁 {{ t.finish }}</b><b v-else-if="paused">{{ t.pause }}</b></span>
      <span>{{ winter?t.winterLead:t.lead }} ≈ {{ delta }}</span>
    </div>
    <div class="road" dir="ltr">
      <div v-for="i in [0,1]" :key="i" class="lane" :class="{'eclipse-lane':i}">
        <div class="trail" :style="{width:pos(i)+'%'}"></div>
        <div class="car" :style="{left:pos(i)+'%'}">
          <svg v-if="winter" viewBox="0 0 180 65" role="img" :aria-label="i?t.santa:t.rival" stroke-linecap="round" stroke-linejoin="round">
            <g v-if="!i">
              <g class="rider" transform="translate(132 25)">
                <circle cy="17" r="13" fill="#abe9ff"/>
                <path d="M-9 10Q-18 17-28 9L-34 15Q-22 23-8 15" fill="#fc5957"/>
                <circle r="12" fill="#f3fcff" stroke="#a1dfff" stroke-width="1.5"/>
                <path d="M-11-4Q-13-19 2-17L10-6" fill="#187fca"/>
                <circle cx="-4" cy="-17" r="4" fill="white"/>
                <path d="M-12-5L10-7M-9 11Q-2 15 9 10" fill="none" stroke="#ff5352" stroke-width="5"/>
                <circle cx="1" cy="-1" r="1.8" fill="#152837"/>
                <circle cx="9" cy="-2" r="1.5" fill="#152837"/>
                <path d="M5 0L21 2 5 5Z" fill="#ff962d"/>
                <path d="M0 5Q2 8 6 7" fill="none" stroke="#17364c" stroke-width="1.5"/>
              </g>
              <path class="jet" fill="#6cebff" d="M92 42L18 47 53 49 34 54 94 52Z"/><path fill="white" d="M91 46L55 49 93 51Z"/>
              <path stroke="#87f3ff" stroke-width="3" fill="none" d="M91 60H166Q178 60 177 52M109 59L104 50M150 59L155 47"/>
              <path fill="#1880ac" stroke="#83f2ff" stroke-width="2" d="M87 36L113 42 160 42 175 33Q175 54 151 55H94Z"/>
              <path fill="#ffd154" d="M119 45H156L138 51H108Z"/>
            </g>
            <g v-else>
              <path d="M10 60H63Q75 60 75 54M23 58L20 50M54 58L57 50" fill="none" stroke="#ffdd6a" stroke-width="3"/>
              <path fill="#bc4f29" stroke="#ffb451" stroke-width="1.5" d="M6 39Q-2 29 16 19L11 12 26 14 21 20Q42 29 31 43Z"/>
              <path d="M13 21H22" stroke="#ffd657" stroke-width="3"/>
              <g class="rider">
                <path fill="#e62542" d="M26 48Q26 25 43 23Q53 23 55 48Z"/>
                <circle cx="43" cy="21" r="11" fill="#ffc093"/>
                <path fill="white" d="M32 17Q31 39 52 38L58 23Q50 27 47 22L39 26 37 17Z"/>
                <circle cx="48" cy="19" r="1.8" fill="#251329"/>
                <path fill="#ff3641" d="M51 15Q43 -6 22 15L33 13 32 19Z"/>
                <path d="M32 17L52 14" stroke="white" stroke-width="5"/><circle cx="22" cy="15" r="4" fill="white"/>
                <path d="M38 33L59 36" stroke="#ff3d47" stroke-width="8"/><circle cx="59" cy="36" r="4.3" fill="#fff"/>
              </g>
              <path d="M3 32Q28 44 67 36L58 53H18Z" fill="#e81e3e" stroke="#ffdb6c" stroke-width="2"/>
              <path d="M27 44H49L42 49H32Z" fill="#ffc440"/>
              <path d="M60 36Q88 52 108 31Q139 48 157 27" fill="none" stroke="#ffee9f" stroke-width="1.6"/>
              <g v-for="(dx,j) in [0,48]" :key="dx" :transform="'translate('+dx+' '+(j?-4:1)+')'">
                <g class="deer" :class="{front:j}">
                  <path d="M91 41L81 48 76 54M108 39L120 44 124 50" stroke="#ae5733" stroke-width="4" fill="none"/>
                  <path d="M94 41L87 52 78 52M104 42L110 52 117 54" stroke="#f1ae66" stroke-width="4" fill="none"/>
                  <path fill="#ffc777" d="M87 39L78 31 90 33Q104 28 107 33L111 21 119 27 111 42Q106 50 89 44Z"/>
                  <path fill="none" stroke="#ffdd9b" stroke-width="2.3" d="M115 21L109 12 99 10M110 13L108 6M116 20L118 11 124 7M118 12L116 6"/>
                  <path fill="#ea9955" d="M112 23L103 18Q105 28 111 27Q122 36 129 25L122 22Q117 15 112 23Z"/>
                  <circle cx="119" cy="23" r="1.6"/><circle cx="129" cy="25" r="2.6" fill="#ff4353"/>
                  <path d="M107 30L115 34" stroke="#dc2a39" stroke-width="3"/><circle cx="113" cy="35" r="2.2" fill="#fff597"/>
                </g>
              </g>
            </g>
          </svg>
          <svg v-else viewBox="0 0 164 54" role="img" :aria-label="i?'Eclipse':'Charger'">
            <ellipse cx="83" cy="47" rx="76" ry="5" fill="#05090e"/>
            <g v-if="!i">
              <path d="M5 26L39 21 56 10 92 10 117 21 157 25 160 38 151 42 13 42 4 35Z" fill="#090a0d" stroke="#adbdc9" stroke-width="1.6"/>
              <path d="M42 22L57 12H91L111 22Z" fill="#546878"/>
              <path d="M59 12H90L100 17H54Z" fill="#91acc1"/><path d="M66 11L63 23M98 22L91 12" stroke="#121820" stroke-width="3"/>
              <path d="M9 29L67 25 151 28 134 32 40 31Z" fill="#48505d"/>
              <path d="M108 22V15H128L132 21Z" fill="#adb9c7" stroke="#090b0f"/><path d="M116 15V11H131V15M120 18H129" stroke="#f0f3f6" stroke-width="2"/>
              <path d="M12 26V38M17 25V38" stroke="#98aabc" stroke-width="3"/>
              <path d="M3 30H10" stroke="#ff4637" stroke-width="4"/><path d="M152 29H159" stroke="#fff4b7" stroke-width="4"/>
              <path d="M51 40H113M146 39H161" stroke="#98a8b7" stroke-width="2"/>
            </g>
            <g v-else>
              <path d="M14 28L38 19Q62 -4 107 21L143 26 157 34 159 43H9L4 33Z" fill="#a4eb12" stroke="#d5ff64" stroke-width="1.5"/>
              <path d="M40 21Q63 1 101 21Z" fill="#172535"/><path d="M62 14Q76 9 96 20L65 18Z" fill="#5c8591"/>
              <path d="M3 16H34L29 20H4Z" fill="#aff320"/><path d="M14 19L19 28M23 18L25 25" stroke="#97d81a" stroke-width="4"/>
              <path d="M8 27L72 25 89 32 125 29 90 38 48 31Z" fill="#215874"/><path d="M40 26L85 28 79 31 105 27 87 34Z" fill="#f3fcdf"/>
              <path d="M45 42H115M144 43H162" stroke="#6bba1d" stroke-width="4"/><path d="M141 30L153 34H143Z" fill="#fff"/><path d="M7 29H15" stroke="#ed351c" stroke-width="4"/>
            </g>
            <g v-for="x in [32,130]" :key="x" :transform="'translate('+x+' 39)'">
              <circle r="13" fill="#090b10"/><circle r="8" fill="#344352" stroke="#c1d0d9" stroke-width="2"/>
              <path class="rim" d="M-7 0H7M0 -7V7M-5 -5L5 5M-5 5L5 -5" stroke="#d8e4ed" stroke-width="1.5"/>
              <circle r="2" fill="#09121f"/>
            </g>
          </svg>
        </div>
      </div>
      <svg v-if="winter" class="fir" viewBox="0 0 70 115" aria-hidden="true">
        <ellipse cx="35" cy="106" rx="33" ry="5" fill="#dbf9ff"/>
        <path stroke="#b55b32" stroke-width="8" d="M35 87V106"/>
        <path v-for="k in [2,1,0]" :key="k" :transform="'translate(35 '+(13+k*18)+') scale('+(0.62+k*.19)+')'" d="M0 0L-32 48Q0 58 32 48Z" fill="#0c7961" stroke="#52deb0" stroke-width="2"/>
        <path d="M17 42Q37 52 50 39M14 66Q35 76 57 62M8 87Q42 102 62 84" stroke="#fff1a4" stroke-width="2.5" fill="none"/>
        <g class="bulbs">
          <path fill="#ffe371" stroke="#fff6c1" d="M35 1L39 10 49 11 41 18 43 27 35 22 26 27 29 18 21 11 31 10Z"/>
          <g v-for="j in [0,1,2]" :key="j" :transform="'translate(35 '+(40+23*j)+')'">
            <circle :cx="-10-j*5" r="3.5" fill="#ff4954"/><circle cy="7" r="3.6" fill="#ffdb4b"/><circle :cx="10+j*5" r="3.5" fill="#9cf9ff"/>
          </g>
        </g>
      </svg>
      <div v-else class="flag"></div>
    </div>
    <div class="score legend"><span>{{ winter?t.rival:'Charger' }} · 100% <b>{{ base.toFixed(1) }}%</b></span><span>{{ winter?t.santa:'Eclipse' }} <b>{{ real.toFixed(1) }}%</b></span></div>
    <small>{{ winter?t.snowEstimate:t.estimate }}</small>
  </div>
</template>
<script lang="ts">
import Vue from 'vue'
import { Component, Prop } from 'vue-property-decorator'
import labels from '@/utils/flowText.json'
@Component
export default class FlowRace extends Vue {
  @Prop() readonly state!:{state:string;duration:number;progress:number}|null
  @Prop({type:Boolean}) readonly winter!:boolean
  @Prop() readonly gain!:number
  get t () {return labels[this.$i18n.locale.split('-')[0] as keyof typeof labels]||labels.en}
  get printing () {return this.state?.state==='printing'}
  get paused () {return this.state?.state==='paused'}
  get done () {return ['complete','completed'].includes(this.state?.state||'')}
  get real () {return this.done?100:Math.max(0,Math.min(100,(this.state?.progress||0)*100))}
  get saved () {return this.printing||this.paused||this.done ? this.gain||0 : 0}
  get base () {
    const elapsed=this.state?.duration||0
    return elapsed>0 ? Math.min(100,this.real*elapsed/Math.max(1,elapsed+this.saved)) : this.real
  }
  get delta () {
    const seconds=Math.round(Math.abs(this.saved))
    return (this.saved<0?'−':seconds?'+':'')+Math.floor(seconds/60)+':'+String(seconds%60).padStart(2,'0')
  }
  pos (i:number) {return i?this.real:this.base}
}
</script>
<style scoped>
.race{min-width:0;margin:10px 0 12px;color:#c3d6e6;font-variant-numeric:tabular-nums}
.score{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:4px 12px;font-size:13px;font-weight:650;margin:5px 0}
.score span:last-child{color:#bcf936}.score b{color:#fff}.race small{display:block;color:#a6bfd1;font-size:12px}
.road{--w:clamp(72px,10vw,112px);position:relative;padding:0 12px 0 4px;overflow:hidden;border:1px solid #526373;border-radius:11px;background:linear-gradient(#293743,#182331 46%,#34414d 52%,#1b2731)}
.lane{position:relative;height:calc(var(--w)*.4);margin-right:var(--w);color:#bfced9}
.lane.eclipse-lane{color:#adff27}
.lane.eclipse-lane:before{content:'';position:absolute;left:0;top:0;width:calc(100% + var(--w));height:2px;background:repeating-linear-gradient(90deg,#9eacb9aa 0 14px,transparent 14px 26px)}
.trail{position:absolute;height:2px;bottom:15%;background:currentColor;box-shadow:0 0 8px currentColor;opacity:.7;transition:width 1.2s linear}
.car{width:var(--w);position:absolute;bottom:4%;line-height:0;transition:left 1.2s linear}
.car svg{width:100%;filter:drop-shadow(0 1px 3px #020508)}
.flag{position:absolute;right:0;top:0;bottom:0;width:12px;background:repeating-conic-gradient(#101720 0 25%,#eee 0 50%) 0 0/12px 12px}
.finished .eclipse-lane .car{filter:drop-shadow(0 0 4px #baff29)}
@media(prefers-reduced-motion:no-preference){.running .rim{animation:roll .75s linear infinite;transform-origin:center;transform-box:fill-box}}
@media(prefers-reduced-motion:reduce){.trail,.car{transition:none}}
@keyframes roll{to{transform:rotate(360deg)}}
.winter .road{--w:clamp(100px,15vw,158px);padding-right:clamp(43px,6vw,76px);border-color:#447992;background:radial-gradient(ellipse at 80% 130%,#0b727d,transparent 65%),linear-gradient(180deg,#071737,#1b4162 48%,#123557 51%,#245f74)}
.winter .road:before{content:'';position:absolute;inset:0;pointer-events:none;background:radial-gradient(circle,#fff 1px,transparent 1.5px) 0 0/47px 41px,radial-gradient(circle,#c1edff99 .9px,transparent 1.5px) 0 0/29px 23px}
.winter .lane{color:#73e8ff}
.winter .lane.eclipse-lane,.winter .score span:last-child{color:#ffdc76}
.winter .lane.eclipse-lane:before,.winter .road:after{content:'';position:absolute;left:-4px;right:0;width:calc(100% + var(--w) + 10px);height:3px;background:linear-gradient(#eefeffaa,#88dff662)}
.winter .road:after{bottom:0;width:105%}
.winter .fir{position:absolute;height:97%;width:clamp(43px,6vw,76px);bottom:1%;right:0}
.winter .bulbs{opacity:.68}
.winter.finished .bulbs{opacity:1;filter:drop-shadow(0 0 5px #ffe75a)}
.winter.finished .eclipse-lane .car{filter:drop-shadow(0 0 4px #ffcd52)}
@media(prefers-reduced-motion:no-preference){
 .winter.running .road:before{animation:flurries 12s linear infinite}
 .winter.running .deer,.winter.running .rider{animation:bound .6s ease-in-out infinite alternate}
 .winter.running .deer.front{animation-delay:-.4s}
 .winter.running .jet{animation:glow .35s ease-in-out infinite alternate}
 .winter.finished .bulbs{animation:glow .65s ease-in-out 6 alternate}
}
@keyframes flurries{to{background-position:-94px 123px,-87px 92px}}
@keyframes bound{to{transform:translateY(4px)}}
@keyframes glow{from{opacity:.52}to{opacity:1}}
</style>
