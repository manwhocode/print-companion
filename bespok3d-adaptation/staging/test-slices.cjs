// Offline integration check with Snapmaker Orca's CLI. No printer connection.
const fs=require('node:fs')
const path=require('node:path')
const assert=require('node:assert/strict')
const {execFileSync}=require('node:child_process')
const work=path.resolve(__dirname,'../../outputs')
const out=process.env.PC_READY_DIR?path.join(process.env.PC_READY_DIR,'check'+(process.argv[3]||'default')):path.join(work,'u1-calibration-test','matrix')
const esbuild=require(path.join(work,'b3-u1-078/ui-build/node_modules/esbuild'))
const slicer=process.env.PC_TEST_ORCA || 'C:/Program Files/Snapmaker_Orca/snapmaker-orca.exe'
fs.mkdirSync(out,{recursive:true})
esbuild.buildSync({entryPoints:['calibrationModel','calibrationSlice'].map(n=>path.join(__dirname,n+'.ts')),
  outdir:out,platform:'node',bundle:true})
const {levels,project,limits}=require(path.join(out,'calibrationModel.js'))
const {calibrate}=require(path.join(out,'calibrationSlice.js'))
const base={kind:'flow',tools:[0],material:'PLA',start:5,end:20,step:0.5}
for (const bad of [{tools:[]},{tools:[4]},{tools:[0,1]},{end:50},{end:0},{step:0},{step:NaN},{step:2},{start:''},
  {kind:'temp',start:230,end:200,step:5,offsets:[20]},{material:'evil\nM104'}]) {
  assert.throws(()=>project({...base,...bad}))
}
function check(data,p) {
  let i=-1,t=-1,x=0,y=0
  const bands=levels(p), verified=new Set(), hot={}
  for(const line of data.split('\n')) {
    if(line.startsWith('; PC_BAND ')) i++
    if(/^T\d+$/.test(line)) t=Number(line.slice(1))
    if(i<0)continue
    if(p.kind==='temp'){
      if(/^M10[49] /.test(line)){
        const target=Number(line.match(/\bT(\d+)/)?.[1]??t)
        hot[target]=Number(line.match(/\bS(\d+)/)[1])
      }
      if(/^G1 .*?[XY].* E[\d.]/.test(line) && Number(line.match(/ E([\d.]+)/)[1])>0) {
        assert.equal(hot[t],bands[i].value+p.offsets[t],line+' head '+t+' band '+i)
        verified.add(i+'-'+t)
      }
    } else if(/^G1 /.test(line)) {
      const px=Number(line.match(/ X([.\d]+)/)?.[1]??x),py=Number(line.match(/ Y([.\d]+)/)?.[1]??y)
      const length=Math.hypot(px-x,py-y)
      if(length>80 && / E[1-9]/.test(line) && / Z/.test(line)) {
        const feed=Number(line.match(/ F(\d+)/)[1])
        const v=feed/60*Number(line.match(/ E([.\d]+)/)[1])*Math.PI*0.875**2/length
        // The first 0.2 mm of the vase is the extrusion ramp from the solid floor.
        if(Number(line.match(/ Z([.\d]+)/)[1])>1.2) {
          assert(Math.abs(v-bands[i].value)<0.05, 'flow '+v+' target '+bands[i].value)
          verified.add(i+'-'+t)
        }
      }
      x=px;y=py
    }
  }
  assert.equal(verified.size,bands.length*p.tools.length)
}
async function run(p) {
  const name=[p.kind,p.material,p.tools.join('')].join('-')
  const dir=fs.mkdtempSync(path.join(out,name+'-'))
  const file=path.join(dir,name+'.3mf')
  fs.writeFileSync(file,Buffer.from(await project(p).arrayBuffer()))
  const log=execFileSync(slicer,['--slice','1','--outputdir',dir,file],{cwd:dir,windowsHide:true,timeout:60000})
  fs.writeFileSync(path.join(dir,'slice.log'),log)
  const raw=fs.readFileSync(path.join(dir,'plate_1.gcode'),'utf8')
  const data=calibrate(raw,p)
  assert.throws(()=>calibrate(data,p))
  for (const invalid of [raw.replace('printer_model = Snapmaker U1','printer_model = B'),raw.replace(';Z:1.2',';Z:1.6'),raw.replace('; printing object PC-','; printing object OTHER-'),raw.split('PRINT_END')[0]]) assert.throws(()=>calibrate(invalid,p))
  check(data,p)
  console.log(name,levels(p).length,'bands verified')
}
async function main(){
  for (const [j,material] of Object.keys(limits).entries()){
    const [lo,hi]=limits[material]
    await run({...base,tools:[j],material})
    await run({kind:'temp',material,tools:[j],start:hi-5,end:lo+5,step:5,offsets:[0,5,-5,0]})
  }
}
module.exports={check}
if(require.main===module)main().catch(e=>{ console.error(e); process.exitCode=1 })
