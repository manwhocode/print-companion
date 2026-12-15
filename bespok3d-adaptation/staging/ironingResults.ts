import Vue from 'vue'
import axios from 'axios'
import { readU1Item, u1DataRequest } from '@/utils/u1DataClient'

export interface Identity {
  id:string; manufacturer?:string; material:string; hex:string; secondaryHex?:string; fullSpectrum?:boolean
}
export interface Ironing extends Identity { layer?:number; speed:number; flow:number; grid:number[]; time:number }
interface Results { revision:string; items:Ironing[] }
export const results=Vue.observable({data:{revision:'',items:[]} as Results, error:false})
let generation=0
export async function refreshIroning () {
  const request=++generation
  try {
    const data=(await readU1Item<Results>('u1_ironing_v1')).data.result.value
    if(request===generation) {
      results.data=data?.items ? data : {revision:'',items:[]}
      results.error=false
    }
  } catch(e) {
    if(request!==generation)return
    if (axios.isAxiosError(e) && e.response?.status===404) {
      results.data={revision:'',items:[]}
      results.error=false
    } else results.error=true
  }
}
function profile (r:Identity) {
  return JSON.stringify([(r.manufacturer||'').trim().toLowerCase(),r.material,r.hex.toUpperCase(),
    (r.secondaryHex||'').toUpperCase(),!!r.fullSpectrum])
}
export function lookup (r?:Identity, color=false,layer=20) {
  if(!r)return
  const key=profile(r)
  const rows=results.data.items.filter(x=>profile(x)===key && (x.layer??20)===layer)
  const own=color?undefined:rows.find(x=>r.id===x.id)
  return own || (r.manufacturer?.trim()?rows[0]:undefined)
}
export function ironingText (r:Identity,color=false) {
  return [16,20,24,28].map(h=>{
    const item=lookup(r,color,h)
    return item ? (h/100).toFixed(2)+' mm · '+item.speed+' mm/s · '+item.flow+'% · ↔ 0.15 mm' : ''
  }).filter(Boolean).join(' | ')
}
export async function saveIroning (id:string,revision:string,speed:number,flow:number,grid:number[],layer=20) {
  const data=await u1DataRequest<Results>('ironing_save',{id,revision,speed,flow,grid,layer,previous:results.data.revision})
  if(!data?.items || data.items[0]?.id!==id)throw Error('save')
  ++generation
  results.error=false
  results.data=data
}
