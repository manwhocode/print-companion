// Flow has its own native-flow.cjs pipeline. Other presets are sliced offline here.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict')
const {execFileSync}=require('node:child_process')
const work=path.resolve(__dirname,'../../outputs')
const out=process.env.PC_READY_DIR||path.join(work,'u1-calibration-test','ready')
fs.mkdirSync(out,{recursive:true})
const lib=process.env.PC_READY_DIR?path.join(out,'lib'+(process.argv[3]||'default')):out
const esbuild=require(path.join(work,'b3-u1-078/ui-build/node_modules/esbuild'))
esbuild.buildSync({entryPoints:['calibrationModel','calibrationSlice','calibrationChecks'].map(n=>path.join(__dirname,n+'.ts')),
  outdir:lib,platform:'node',bundle:true})
const {checkProject,range}=require(path.join(lib,'calibrationChecks.js'))
const {project,limits,levels}=require(path.join(lib,'calibrationModel.js'))
const {calibrate}=require(path.join(lib,'calibrationSlice.js'))
const {verifyGrid}=require('./test-checks.cjs')
const {check}=require('./test-slices.cjs')
async function run(kind,material,tool,values,highFlow=false,start=null,end=null,layer=20){
 const [lo,hi]=limits[material]
 const tools=String(tool).split("").map(Number)
 const plan={kind,tools,material,offsets:[0,0,0,0],...(kind==='flow'?{start:5,end:20,step:0.5}:{start:hi-5,end:lo+5,step:5})}
 if(start)Object.assign(plan,{start,end,highFlow})
 const [flow,flowEnd,flowStep]=values||[10,30,5]
 const s={kind,layer,highFlow,material,tool,edge:20,speed:10,speedEnd:30,speedStep:5,flow,flowEnd,flowStep}
 const name=[kind+(layer===20?'':'h'+layer+'p')+(start?String(start)+'to'+end:'')+(highFlow?'hf':'')+(values?(flowStep===10?'all':flow):''),material,tool].join('-')
 const lab=kind==='flow'||kind==='temp'
 const dir=path.join(out,name)
 fs.mkdirSync(dir,{recursive:true})
 const file=path.join(dir,name+'.3mf')
 const blob=Buffer.from(await (lab?project(plan):checkProject(s)).arrayBuffer())
 const gcode=path.join(dir,'plate_1.gcode')
 if(!fs.existsSync(gcode)||!fs.existsSync(file)||!blob.equals(fs.readFileSync(file))){
  fs.writeFileSync(file,blob)
  if(fs.existsSync(gcode))fs.unlinkSync(gcode)
  const log=execFileSync(process.env.PC_TEST_ORCA||'C:/Program Files/Snapmaker_Orca/snapmaker-orca.exe',['--slice','1','--outputdir',dir,file],{cwd:dir,windowsHide:true,timeout:90000})
  fs.writeFileSync(path.join(dir,'slice.log'),log)
 }
 const raw=fs.readFileSync(gcode,'utf8')
 const data=lab?calibrate(raw,plan):raw
 assert.match(data,/^; printer_model = Snapmaker U1$/m)
 assert.match(data,/^; nozzle_diameter = 0\.4,0\.4,0\.4,0\.4$/m)
 for(const t of tools)assert.equal(data.match(/^; filament_type = (.+)$/m)[1].split(';')[t],material)
 assert.deepEqual([...new Set([...data.matchAll(/^T(\d+)$/gm)].map(m=>Number(m[1])))].sort(),tools)
 assert.equal(data.split('\nPRINT_START\n').length,2)
 assert.equal(data.split('\nPRINT_END\n').length,2)
 if(highFlow && !lab){
  assert.match(data,/^; nozzle_volume_type = high_flow$/m)
  assert.match(data,/^; filament_volume_type = high_flow(,high_flow)*$/m)
  assert.match(data,/^; enable_overhang_speed = 1$/m)
  assert.match(data,/^; enable_arc_fitting = 0$/m)
  for(const [key,value] of Object.entries({filament_max_volumetric_speed:{PLA:40,PETG:30,ASA:22,ABS:22}[material],nozzle_temperature:{PLA:220,PETG:245,ASA:280,ABS:280}[material]})){
   assert.deepEqual([...new Set(data.split('; '+key+' = ')[1].split('\n')[0].trim().split(',').map(Number))],[value])
  }
 }
 if(start){
  assert.equal(Number(data.match(/^; max_z_height: ([.\d]+)$/m)[1]),10*levels(plan).length)
  assert.equal(data.includes('; nozzle_volume_type = high_flow'),highFlow)
  assert.match(data,/^; brim_type = outer_only$/m)
  assert.equal(data.match(/^; PC_BAND /gm).length,levels(plan).length)
 }
 if(lab)check(data,plan)
 else if(kind==='ironing')verifyGrid(data,s)
 else if(kind==='quality')assert.equal(data.split(';TYPE:Bridge').length-1,3)
 else assert.equal(Number(data.match(/^; max_z_height: ([.\d]+)/m)[1]),20)
 fs.writeFileSync(path.join(out,name+'.gcode'),data)
 console.log('verified',name,data.length)
}
async function towers(){
 const {towerRanges}=require(path.join(lib,'calibrationModel.js'))
 const batch=Number(process.argv[3]||0), count=Number(process.argv[4]||1)
 let j=0
 for(const tool of (process.argv[2]==='--quad'?['0123']:['0','1','2','3']))
 for(const material of Object.keys(limits))
 for(const highFlow of [false,true])
 for(const [i,{start,end}] of towerRanges(material).entries()){
  if(start<=end || towerRanges(material).findIndex(r=>r.start===start && r.end===end)!==i)continue
  if((j++ % count)===batch)await run('temp',material,tool,null,highFlow,start,end)
 }
}
async function main(){
 if(['--towers','--quad'].includes(process.argv[2]))return towers()
 if(process.argv[2]==='--iron'){
  let j=0
  for(const layer of [28,16,24])for(const material of ['PLA','PETG','ASA','ABS'])for(const tool of [0,1,2,3])
   for(const preset of [[10,30,5],[35,55,5],[60,80,5],[10,80,10]])
    if(j++%Number(process.argv[4])===Number(process.argv[3]))await run('ironing',material,tool,preset,false,null,null,layer)
  return
 }
 if(process.argv[2]==='--sample')return run('temp','PLA',process.argv[3],null,true,240,200)
 for(const material of Object.keys(limits))for(const tool of [0,1,2,3])for(const kind of ['xyz','quality']){
  await run(kind,material,tool,null,true)
 }
 if(process.argv.includes('--high-flow'))return
 await towers()
 for(const material of Object.keys(limits))for(const tool of [0,1,2,3]){
  for(const kind of ['quality','xyz'])await run(kind,material,tool)
  for(const preset of [[10,30,5],[35,55,5],[60,80,5],[10,80,10]])await run('ironing',material,tool,preset)
 }
}
main().catch(e=>{console.error(e.message.slice(0,320),e.stack.split('\n').filter(l=>l.includes(' at ')).slice(0,4));process.exitCode=1})
