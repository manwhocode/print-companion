const assert=require('node:assert/strict')
const path=require('node:path')
const fs=require('node:fs')
const {execFileSync}=require('node:child_process')
const work=path.resolve(__dirname,'../../outputs')
const out=path.join(work,'u1-calibration-test')
const esbuild=require(path.join(work,'b3-u1-078/ui-build/node_modules/esbuild'))
const slicer=process.env.PC_TEST_ORCA || 'C:/Program Files/Snapmaker_Orca/snapmaker-orca.exe'
fs.mkdirSync(out,{recursive:true})
esbuild.buildSync({entryPoints:[path.join(__dirname,'calibrationChecks.ts')],platform:'node',bundle:true,
  outfile:path.join(out,'checks'+(process.argv[3]||'')+'.cjs')})
const {checkProject,range}=require(path.join(out,'checks'+(process.argv[3]||'')+'.cjs'))
const def={kind:'ironing',tool:0,material:'PLA',edge:20,speed:10,speedEnd:30,speedStep:5,flow:10,flowEnd:30,flowStep:5}
for (const bad of [{flow:0},{flowEnd:85},{flowStep:0},{speedStep:3},{speedEnd:101},{speedStep:1},{kind:'xyz',edge:14},{kind:'xyz',edge:1000},{tool:-1},{tool:4},{material:'bad'}, {kind:'bad'}]) assert.throws(()=>checkProject({...def,...bad}))

function verifyGrid(text,s) {
  const height=(s.layer??20)/100
  assert.equal(Number(text.match(/^; layer_height = ([.\d]+)/m)[1]),height)
  const speeds=range(s.speed,s.speedEnd,s.speedStep,99)
  const flows=range(s.flow,s.flowEnd,s.flowStep,80)
  const firstX=150-speeds.length*9,firstY=150-flows.length*9
  const cells=new Set()
  const ratio=Number(text.match(/^; filament_flow_ratio = ([.\d]+)/m)[1])
  let modalFeed=0, inTile=false
  const tiles=[]
  for(const line of text.split(/\r?\n/)){
    const f=/^G[01] .*?\bF([.\d]+)/.exec(line)
    if(f) modalFeed=Number(f[1])/60
    if(line.startsWith(';TYPE:')){
      inTile=line===';TYPE:Ironing'
      if(inTile) tiles.push({moves:[],feed:0})
    }
    if(inTile && /^G1 X[.\d]+ Y[.\d]+ E[.\d]+/.test(line)) {
      const tile=tiles.at(-1)
      if(!tile.moves.length) tile.feed=modalFeed
      if(tile.moves.length<8) tile.moves.push(line)
    }
  }
  for(const {moves,feed} of tiles) {
    const points=moves.filter(l=>/^G1 X[.\d]+ Y[.\d]+ E[.\d]+/.test(l)).slice(0,8).map(l=>l.match(/[XYE]([.\d]+)/g).map(s=>Number(s.slice(1))))
    assert(points.length>=3)
    const [x,y]=points[0]
    const col=Math.round((x-firstX)/18),row=Math.round((y-firstY)/18)
    assert.equal(feed,speeds[col])
    const [a,b]=points[1], [c,d,e]=points[2]
    const len=Math.hypot(c-a,d-b)
    assert(len>13)
    const actual=e*Math.PI*0.875**2*100/(len*ratio*0.15*height)
    assert(Math.abs(actual-flows[row])<0.08,'row '+row+' flow '+actual+' expected '+flows[row])
    cells.add(col+'-'+row)
  }
  assert.equal(cells.size,speeds.length*flows.length)
  return cells.size
}
async function run(s,tag){
  const dir=fs.mkdtempSync(path.join(out,'slicer-'+tag+'-'))
  const file=path.join(out,tag+'.3mf')
  fs.writeFileSync(file,Buffer.from(await checkProject(s).arrayBuffer()))
  const log=execFileSync(slicer,['--slice','1','--outputdir',dir,file],{cwd:dir,windowsHide:true,timeout:60000})
  fs.writeFileSync(path.join(dir,'slice.log'),log)
  const text=fs.readFileSync(path.join(dir,'plate_1.gcode'),'utf8')
  assert.match(text,/^; enable_support = 0$/m)
  assert.match(text,/^PRINT_END$/m)
  assert.deepEqual([...new Set([...text.matchAll(/^T(\d+)$/gm)].map(m=>Number(m[1])))],[s.tool])
  if(s.kind==='ironing') console.log(tag,verifyGrid(text,s),'cells verified')
  else {
    if(s.kind==='quality'){
      assert.equal(text.split(';TYPE:Bridge').length-1,3)
      assert.match(text,/printing object PC-Gauge-4mm/)
    } else assert.equal(Number(text.match(/^; max_z_height: ([.\d]+)/m)[1]),s.edge)
    console.log(tag,'sliced',text.match(/^; total filament used \[g\] = (.+)$/m)[1],'g')
  }
}
async function main(){
  await run(def,'ironing')
  for(const [flow,flowEnd,flowStep] of [[35,55,5],[60,80,5],[10,80,10]])
    await run({...def,flow,flowEnd,flowStep},'ironing-'+flow+'-'+flowEnd)
  await run({...def,speed:15,speedEnd:45,speedStep:10,flow:15,flowEnd:25,tool:2},'ironing-custom')
  await run({...def,kind:'xyz'},'xyz')
  await run({...def,kind:'xyz',edge:32,tool:3},'xyz-32')
  await run({...def,kind:'quality'},'quality')
}
module.exports={verifyGrid}
if(require.main===module)main().catch(e=>{console.error(e);process.exitCode=1})
