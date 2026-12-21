// A captioned screen recording of the production client calling the local Gradio service.
// Run from the repository root after following README.md.
import {chromium} from 'playwright'
import {execFileSync} from 'node:child_process'
import {mkdirSync, readFileSync} from 'node:fs'
import {airportVector, routeView} from '../src/globe/geography.ts'
import assert from 'node:assert/strict'

const site = process.env.APP_URL || 'http://127.0.0.1:8000'
const browser = await chromium.launch({channel:'chrome',args:['--enable-unsafe-swiftshader']})
const size = {width:1600,height:900}
const context = await browser.newContext({viewport:size,recordVideo:{dir:'.cache/demo',size}})
const page = await context.newPage()
page.setDefaultTimeout(18000)
const errors=[]
page.on('pageerror', e=>errors.push(e.message))
page.on('console',m=>{if(/shader error/i.test(m.text()))errors.push(m.text())})
const pause = t=>page.waitForTimeout(t*1000)
const caption = async (chapter,title) => {
  console.log(chapter,title)
  await page.evaluate(([c,t])=>{
    document.querySelector('b').textContent=c
    document.querySelector('span').textContent=t
  },[chapter,title])
}
try {
  await page.goto(site)
  // Isolate the caption band from the actual app viewport.
  await page.setContent(`<style>
    body{margin:0;background:black;color:white;font-family:system-ui}
    iframe{width:100%;height:800px;border:0;display:block}
    footer{height:99px;background:#0a111b;display:flex;align-items:center;gap:33px;padding:0 48px;border-top:1px solid #253441}
    b{font-size:17px;letter-spacing:2px;color:#91f8d3;text-transform:uppercase;white-space:nowrap}
    span{font-weight:500;font-size:26px;letter-spacing:-.4px}
  </style><iframe title="Live app"></iframe><footer><b>Route Atlas</b><span>Can the shape of a network reveal a missing flight route?</span></footer>`)
  await page.locator('iframe').evaluate((el,url)=>el.src=url,site)
  const app=page.frameLocator('iframe')
  const button = name=>app.getByRole('button',{name,exact:typeof name==='string'}).first()
  const hit = async locator=>{
    await locator.hover()
    await pause(.45)
    await locator.click()
    await page.mouse.move(1420,610)
  }
  const globe=app.locator('.atlas-globe')
  await app.locator('.atlas-score-content').first().waitFor()
  await pause(5)
  await caption('01   /   The question','Chicago to London. Was a nonstop connection listed in this historical snapshot?')
  await page.mouse.move(820,428)
  await page.mouse.down()
  await page.mouse.move(955,487,{steps:39})
  await page.mouse.up()
  await pause(2.8)
  await hit(button('Recenter globe'))
  await pause(2)
  await caption('02   /   Predictions','Both scores come from the local Gradio API. A score of 0.50 or higher predicts a listing.')
  await app.locator('.atlas-score-content').first().hover()
  await pause(3.6)
  await app.locator('.atlas-score-content').last().hover()
  await pause(3.6)
  await caption('03   /   The graph','A shared airport has a recorded connection to both endpoints in the reference graph.')
  await hit(button('Shared airports'))
  await pause(6)
  await hit(button('Shared airports'))
  await caption('04   /   Explore','Select an airport to see its satellite view and runway information.')
  await hit(app.locator('.atlas-marker--endpoint .atlas-marker-dot').first())
  await app.locator('.airport-facts').waitFor()
  await app.locator('.satellite-message').waitFor({state:'hidden'})
  await pause(6)
  await caption('04   /   Explore','These details help us explore the airport. The models use network structure alone.')
  await hit(button('Zoom out from airport'))
  await app.locator('.satellite-message').waitFor({state:'hidden'})
  await pause(4)
  await hit(button('Back to globe'))
  await pause(2.2)
  const points = JSON.parse(readFileSync('artifacts/world/catalog.json','utf8')).airports
  const airport = code=>points.find(a=>a.code===code)
  const camera = routeView(airport('ORD'),airport('LHR'))
  async function pointAt(code) {
    const {x,y,width,height}=await globe.boundingBox()
    const p=airportVector(airport(code)).applyQuaternion(camera)
    const radius=.48*Math.min(width,height)
    const target=[x+width/2+radius*p.x,y+height/2-radius*p.y]
    await page.mouse.move(...target)
    await pause(1.7)
    assert.equal(await app.locator('.atlas-discovery-tooltip strong').innerText(),code)
    return target
  }
  await caption('04   /   Explore','Move over the globe to find nearby airports. Click a highlighted airport to inspect it.')
  await pointAt('JFK')
  await pause(2.3)
  await caption('04   /   Measure','Measure between any two airports, even if the pair is outside the test set.')
  await hit(button('Measure distance'))
  await page.mouse.click(...await pointAt('JFK'))
  await pause(.9)
  await page.mouse.click(...await pointAt('LHR'))
  await pause(2)
  await caption('04   /   Measure','The great-circle distance joins the airport coordinates along the surface of a sphere.')
  await pause(2.8)
  await hit(button('Nautical miles'))
  await pause(2.6)
  await hit(button('Exit measurement'))
  await pause(1.3)
  await caption('05   /   Predict','Choose Predict, then click any two airports. Both models run when you pick the second airport.')
  await hit(app.locator('.predict-toggle'))
  await page.mouse.click(...await pointAt('JFK'))
  await pause(1.3)
  await page.mouse.click(...await pointAt('LHR'))
  await button('Reveal record').waitFor()
  await pause(2)
  await caption('05   /   Predict','The JFK–Heathrow pair is outside the test set. This exploratory prediction does not affect the benchmark.')
  await pause(4.2)
  await caption('05   /   Reveal','A separate request checks the record. Either direction counts as a listing.')
  await hit(button('Reveal record'))
  await app.locator('.record-result.is-listed').waitFor()
  await pause(6)
  await caption('06   /   Choose a pair','Try a case where the models disagree. Search for Islamabad, then Bandar Seri Begawan.')
  await hit(app.locator('.route-trigger'))
  const search=app.getByRole('combobox')
  for(const code of ['ISB','BWN']){
    await search.pressSequentially(code,{delay:320})
    await pause(1.7)
    await search.press('Enter')
    await pause(.8)
  }
  await caption('06   /   Choose a pair','This pair was held out for testing. The guide line connects the two airports.')
  await pause(4)
  await hit(button('Compare models'))
  await app.locator('.atlas-score-content').first().waitFor()
  await caption('07   /   Disagreement','SEAL predicts a listing. WalkPool predicts no listing. Which would you trust?')
  assert.equal(new Set(await app.locator('.model-verdict').allTextContents()).size,2)
  await pause(7)
  await hit(button('Reveal record'))
  await app.getByText('No nonstop listing in this snapshot').waitFor()
  await caption('07   /   Disagreement','WalkPool gets this one right. The snapshot cannot tell us about current flights.')
  await pause(6)
  await hit(button('Method'))
  await caption('08   /   Method','SEAL labels nearby nodes by their positions relative to the airports, then classifies the graph.')
  await pause(7.2)
  await caption('08   /   Method','WalkPool compares learned walks with the proposed connection present and absent.')
  await pause(7.2)
  await page.keyboard.press('Escape')
  await pause(1.6)
  await hit(button('Benchmarks'))
  await caption('09   /   Evidence','On 7,610 balanced test pairs, WalkPool ranks listings higher more often. SEAL runs faster.')
  await pause(8)
  await hit(app.locator('summary'))
  await app.locator('.error-columns').scrollIntoViewIfNeeded()
  await caption('09   /   Evidence','At the same threshold, WalkPool misses 71 fewer listings and makes 42 fewer false calls.')
  await pause(7)
  await page.keyboard.press('Escape')
  await hit(app.locator('.shuffle-button'))
  await caption('10   /   Explore','Shuffle draws another test pair. The balanced sample makes these scores unsuitable as flight probabilities.')
  await pause(2.6)
  await hit(button('Compare models'))
  await button('Reveal record').waitFor()
  await pause(5.2)
  await caption('Route Atlas','Ibrahim Mohsin   ·   24108162                             Talha Zubair   ·   24108188')
  await pause(5.2)
  await caption('Credits','SEAL  ·  Zhang & Chen      /      WalkPool  ·  Pan, Shi & Dokmanić      /      Earth imagery  ·  NASA')
  await pause(5)
  await caption('Data','OpenFlights via Kaggle  ·  OurAirports  ·  EOX Sentinel-2 cloudless 2024  ·  CC BY-NC-SA 4.0')
  await pause(5)
  await globe.waitFor()
  assert.deepEqual(errors,[])
} finally {
  await context.close()
  await browser.close()
}
mkdirSync('course',{recursive:true})
execFileSync(process.env.FFMPEG || 'ffmpeg',['-hide_banner','-loglevel','error','-y','-ss','0.6','-i',await page.video().path(),'-vcodec','libx264','-preset','fast','-crf','17','-pix_fmt','yuv420p','-movflags','+faststart',process.env.DEMO_OUT || 'course/Route_Atlas_Demo.mp4'])
