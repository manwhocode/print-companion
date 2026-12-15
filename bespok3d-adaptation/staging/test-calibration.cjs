const assert = require('node:assert/strict')
const path = require('node:path')
const fs = require('node:fs')
const {execFileSync} = require('node:child_process')

module.exports = async function checkLab(page,list) {
  const out=path.resolve(__dirname,'../../outputs/u1-calibration-test')
  const slicer=process.env.PC_TEST_ORCA
  fs.mkdirSync(out,{recursive:true})
  const get=async (button,file)=>{
    const event=page.waitForEvent('download',{timeout:15000})
    await button()
    const download=await event
    await download.saveAs(file)
    return download.suggestedFilename()
  }
  for(const [index,name] of [[5,'flow'],[6,'temp']]) {
    const panel=list.locator('.lab-'+index), lab=panel.locator('.pc-lab')
    const header=panel.locator('button.v-expansion-panel-header')
    await header.click()
    await lab.waitFor({state:'visible'})
    assert.equal(await lab.locator('.send-model').count(),1)
    if(index===5){
      const log=lab.locator('.flow-history')
      const summary=log.locator(':scope > summary')
      assert.equal(await log.getAttribute('open'),null)
      await summary.click()
      const rows=log.locator('article')
      await rows.first().waitFor({timeout:6000})
      assert.equal(await rows.count(),4)
      const [active,done,unknown,legacy]=await rows.allInnerTexts()
      assert(active.includes('Printing') && active.includes('Other · Current spool'))
      assert(done.includes('High Flow · 20–40') && done.includes('Step 1') && done.includes('Test · Original spool') && done.includes('#F8F81C') && done.includes('18.541') && !done.includes('Current spool'))
      assert(unknown.includes('Standard · 5–20') && unknown.includes('Step 0.5') && unknown.includes('No recorded spool') && unknown.includes('Cancelled'))
      assert(legacy.includes('Legacy test') && legacy.includes('Removed spool') && legacy.includes('Check the spool assignment'))
      for(const width of [1440,320]){
        await page.setViewportSize({width,height:1100})
        await page.waitForTimeout(300)
        assert(await log.evaluate(el=>el.scrollWidth<=el.clientWidth+1))
        await log.screenshot({path:path.join(out,'history-'+width+'.png')})
      }
      const result=rows.nth(1).locator('.flow-result')
      await result.locator('summary').click()
      await result.locator('.marks button').nth(2).click()
      assert((await result.innerText()).includes('23.4 mm³/s'))
      await result.locator('.result-save').click()
      await result.getByText(/Limit saved/).waitFor()
      await result.locator('summary').click()
      await log.locator('.refresh').click()
      await log.locator('.refresh:enabled').waitFor()
      assert.equal(await rows.count(),4)
      await summary.click()
      await rows.first().waitFor({state:'detached'})
    } else assert.equal(await lab.locator('.flow-history').count(),0)
    const buttons=lab.locator('.lab-tools button')
    assert.equal(await buttons.count(),4)
    if(index===6) {
      for (const t of [1,2,3]) await buttons.nth(t).click()
      await lab.locator('.three input').nth(0).fill('230')
      await lab.locator('.three input').nth(1).fill('210')
      assert.equal(await lab.locator('.tower-options button').count(),5)
    } else await buttons.nth(2).click()
    assert.equal(await lab.locator('.lab-tools [aria-pressed=true]').count(),1)
    const step=lab.locator('.three input').last()
    if(index===6)await step.fill('0')
    assert.equal(await lab.locator('.lab-project').count(),0)
    if(index===6)await step.fill('5')
    await lab.locator('.lab-table summary').click()
    assert.equal(await lab.locator('tbody tr').count(),index===5?31:5)
    for (const width of [1440,390,320]) {
      await page.setViewportSize({width,height:1480})
      await page.waitForTimeout(300)
      await lab.screenshot({path:path.join(out,name+'-'+width+'.png')})
      const overflow=await lab.evaluate(node=>{
        const right=node.getBoundingClientRect().right
        if(node.scrollWidth<=node.clientWidth+1)return []
        return [node.clientWidth,node.scrollWidth,...[...node.querySelectorAll('*')].filter(n=>n.getBoundingClientRect().right>right+1).slice(0,6).map(n=>[n.tagName,n.className,n.getBoundingClientRect().right-right])]
      })
      assert.deepEqual(overflow,[])
    }
    await page.setViewportSize({width:1440,height:1000})
    if(index===5) {
      assert.equal(await lab.locator('.manual-model').count(),0)
      assert.equal(await lab.locator('input[type=file]').count(),0)
      assert.equal(await lab.locator('.native-flow button').count(),5)
      assert(await lab.locator('.native-flow [aria-pressed=true]').evaluateAll(nodes=>nodes.length===2 && nodes.every(n=>getComputedStyle(n).color!==getComputedStyle(n).backgroundColor)))
      assert(await lab.locator('.lab-lead img').evaluate(img=>img.naturalWidth===300))
      const presetsStd=lab.locator('.native-flow .three button')
      assert.deepEqual((await presetsStd.allInnerTexts()).map(s=>s.split(' ')[0]),['5–20','10–25','15–35'])
      for(const [j,range] of (await presetsStd.all()).entries()) {
        await range.click()
        for(const [i,b] of (await lab.locator('.native-flow .two button').all()).entries()){
          await b.click()
          const height=(j===2?20:15)*(i?1:2)
          const rows=lab.locator('tbody tr')
          assert.equal(await rows.count(),height+1)
          assert.equal(await rows.last().locator('td').last().innerText(),['20','25','35'][j])
          assert.equal(await lab.locator('tbody tr.hf-warn').count(),j===2?(i?3:6):0)
          if(j===2){
            const ack=lab.locator('.native-flow input')
            assert(!await ack.isChecked())
            assert(await lab.locator('.send-model').isDisabled())
            await ack.check()
            await lab.locator('.send-model:enabled').waitFor({timeout:4000})
          }
          assert.equal(await lab.locator('.send-model').count(),1)
        }
      }
      await lab.locator('.nozzle-choice button').last().click()
      const high=lab.locator('.high-flow')
      const presets=high.locator('button')
      assert.equal(await presets.count(),7)
      assert.deepEqual((await presets.allInnerTexts()).map(s=>s.split(' ')[0]),['10–30','20–40','30–50','40–60','10–40','20–50','30–60'])
      for (const [i,b] of (await presets.all()).entries()) {
        await b.click()
        assert.equal(await lab.locator('tbody tr').count(),i<4?21:31)
        assert.equal(await high.locator('input:checked').count(),0)
        const warning=i===3 || i===6
        assert.equal(await high.locator('input').count(),warning?2:1)
        assert.equal(await lab.locator('tbody tr.hf-warn').count(),warning?5:0)
        assert(await lab.locator('.send-model').isDisabled())
        await high.locator('input').first().check()
        if(warning){
          await page.waitForTimeout(500)
          assert(await lab.locator('.send-model').isDisabled())
          await high.locator('input').last().check()
        }
        await lab.locator('.send-model:enabled').waitFor({timeout:4000})
      }
      await lab.locator('.lab-table summary').click()
      for(const width of [320,390,1440]){
        await page.setViewportSize({width,height:1300})
        await page.waitForTimeout(220)
        assert(await lab.evaluate(node=>node.scrollWidth<=node.clientWidth+1))
        await lab.screenshot({path:path.join(out,'hf-'+width+'.png')})
      }
      await lab.locator('.send-model').click()
      await lab.locator('.review-model').waitFor({timeout:5000})
      await buttons.first().click()
      assert.equal(await high.locator('input:checked').count(),0)
      await lab.locator('.nozzle-choice button').first().click()
      await header.click()
      continue
    }
    const file=path.join(out,'ui-'+name+'.3mf')
    await lab.locator('.manual-model summary').click()
    assert((await get(()=>lab.locator('.lab-project').click(),file)).endsWith('-slice.3mf'))
    const picker=lab.locator('input[type=file]')
    await picker.setInputFiles({name:'invalid.gcode',mimeType:'text/plain',buffer:Buffer.from('G28\n')})
    await lab.locator('[role=alert]').waitFor()
    if(slicer) {
      const dir=path.join(out,'ui-'+name)
      fs.mkdirSync(dir,{recursive:true})
      const gcode=path.join(dir,'plate_1.gcode')
      if(fs.existsSync(gcode)) fs.unlinkSync(gcode)
      const log=execFileSync(slicer,['--slice','1','--outputdir',dir,file],{cwd:dir,windowsHide:true,timeout:60000})
      fs.writeFileSync(path.join(dir,'slice.log'),log)
      const final=path.join(out,'ui-'+name+'-test.gcode')
      assert((await get(()=>picker.setInputFiles(gcode),final)).endsWith('-test.gcode'))
      const data=fs.readFileSync(final,'utf8')
      assert(data.startsWith('; PC_CALIBRATED '+name))
      assert.equal(data.match(/^; PC_BAND/gm).length,index===5?31:5)
      if(index===6) assert(data.includes('T3 230C'))
      await picker.setInputFiles(final)
      await lab.locator('[role=alert]').waitFor()
    }
    await header.click()
  }

  for (const [index,kind] of [[7,'quality'],[8,'ironing'],[9,'xyz']]) {
    const panel=list.locator('.lab-'+index), lab=panel.locator('.pc-check')
    const header=panel.locator('button.v-expansion-panel-header')
    await header.click()
    await lab.waitFor({state:'visible'})
    const button=lab.locator('.download-test')
    assert.equal(await lab.locator('.send-model').count(),1)
    if(kind!=='ironing'){
      const selector=lab.locator('.demo-nozzle select')
      await selector.selectOption({label:'High Flow'})
      await lab.getByText(/40 mm³/).waitFor()
      assert(await lab.locator('.send-model').isDisabled())
      await lab.locator('.demo-nozzle input').check()
      await lab.locator('.send-model:enabled').waitFor({timeout:4000})
      await lab.screenshot({path:path.join(out,'boost-'+kind+'.png')})
      await selector.selectOption({label:'Standard'})
      await lab.locator('.send-model:enabled').waitFor()
    }
    if(kind==='quality'){
      await lab.locator('.send-model').click()
      await lab.getByText('PC-quality-PLA-H1-test.gcode',{exact:true}).waitFor()
    }
    if(kind==='ironing') {
      const tiles=lab.locator('td button')
      assert.equal(await tiles.count(),25)
      await lab.locator('.preset button').last().click()
      assert.equal(await tiles.count(),40)
      await lab.locator('.params input').nth(2).fill('3')
      assert(await button.isDisabled())
      await lab.locator('.params input').nth(2).fill('5')
      await lab.locator('.preset button').first().click()
      await tiles.nth(1).click()
      assert.match(await lab.locator('.result').innerText(),/15 mm\/s · 30%/)
      const target=lab.locator('.spool-target select')
      await target.selectOption('test-yellow')
      await tiles.nth(1).click()
      await lab.locator('.save-ironing').click()
      await lab.locator('.previous').waitFor()
      await target.selectOption('test-new')
      assert.match(await lab.locator('.previous').innerText(),/Same manufacturer/)
      await target.selectOption('test-brand')
      assert.equal(await lab.locator('.previous').count(),0)
      assert.equal(await lab.locator('td [aria-pressed=true]').count(),0)
      await target.selectOption('test-color')
      assert.equal(await lab.locator('.previous').count(),0)
      await target.selectOption('test-yellow')
      assert.equal(await tiles.nth(1).getAttribute('aria-pressed'),'true')
    } else {
      await lab.locator('img').evaluate(i=>i.decode())
      assert(await lab.locator('img').evaluate(i=>i.naturalWidth===900))
    }
    if(kind==='xyz') {
      await lab.locator('.edge').fill('0')
      assert(await button.isDisabled())
      await lab.locator('.edge').fill('20')
      const inputs=lab.locator('.axes input')
      for(const [i,v] of ['20,03','19.94','20'].entries()) await inputs.nth(i).fill(v)
      assert.deepEqual(await lab.locator('output').allInnerTexts(),['+0.030','-0.060','0.000'])
    }
    for (const width of [1440,390,320]) {
      await page.setViewportSize({width,height:1520})
      await page.waitForTimeout(300)
      await lab.screenshot({path:path.join(out,'check-'+kind+'-'+width+'.png')})
      assert(await lab.evaluate(node=>node.scrollWidth<=node.clientWidth+1))
    }
    await page.setViewportSize({width:1440,height:1000})
    const dest=path.join(out,'browser-'+kind+'.3mf')
    await lab.locator('.manual-model summary').click()
    assert((await get(()=>button.click(),dest)).startsWith('U1-'+kind))
    const sample=path.join(out,kind+'.3mf')
    if(fs.existsSync(sample)) assert(fs.readFileSync(dest).equals(fs.readFileSync(sample)))
    await header.click()
  }
}
