// Exercise the FastAPI transport on the development server with intentional failures.
import {chromium} from 'playwright'
import assert from 'node:assert/strict'

const browser = await chromium.launch({channel:'chrome',args:['--enable-unsafe-swiftshader']})
const page = await browser.newPage({viewport:{width:1366,height:768},reducedMotion:'reduce'})
const errors=[]
page.on('pageerror', e=>errors.push(e.message))
page.setDefaultTimeout(9000)
const button=name=>page.getByRole('button',{name,exact:true}).first()
const retry=async name=>{await button(name).click()}
const url=process.env.APP_URL || 'http://127.0.0.1:5173'
try {
  await page.route('**/api/pairs',r=>r.abort(),{times:1})
  await page.goto(url)
  await page.getByText('Prediction service unavailable').waitFor()
  await page.route('**/api/compare',async r=>{
    const res=await r.fetch()
    await r.fulfill({response:res,json:{...await res.json(),run_id:'mismatch'}})
  },{times:1})
  await retry('Retry')
  await page.getByText(/inconsistent response/).waitFor()
  await retry('Retry comparison')
  await button('Reveal record').waitFor()
  const ready=page.locator('.atlas-score-content')
  await ready.first().waitFor()
  const scores=await ready.allTextContents()
  assert.equal(scores.length,2)
  await page.route('**/api/reveal',r=>r.abort(),{times:1})
  await retry('Reveal record')
  await button('Retry reveal').waitFor()
  assert.deepEqual(await ready.allTextContents(),scores)
  await retry('Retry reveal')
  await page.locator('.record-result').waitFor()
  await page.route('https://tiles.maps.eox.at/**',r=>r.abort())
  await page.locator('.atlas-marker--endpoint .atlas-marker-dot').first().click()
  await page.getByText(/Satellite imagery unavailable/).waitFor()
  assert.ok((await page.locator('.airport-facts').innerText()).includes('Chicago'))
  await page.keyboard.press('Escape')
  await retry('Shuffle pair')
  let release
  const hold=new Promise(resolve=>{release=resolve})
  await page.route('**/api/compare',async r=>{
    const response = await r.fetch()
    await hold
    await r.fulfill({response})
  },{times:1})
  const pending=page.waitForRequest('**/api/compare')
  await retry('Compare models')
  await pending
  await retry('Shuffle pair')
  release()
  await page.waitForTimeout(450)
  assert.equal(await ready.count(),0)
  await retry('Compare models')
  await button('Reveal record').waitFor()
  await page.locator('canvas').evaluate(canvas=>canvas.getContext('webgl2').getExtension('WEBGL_lose_context').loseContext())
  await page.locator('.atlas-static').waitFor()
  await retry('Reveal record')
  await page.locator('.record-result').waitFor()
  assert.deepEqual(errors,[])
  console.log('Passed catalog retry, incompatible run, reveal retry, failed imagery, stale comparison, reduced motion and WebGL fallback')
} finally {await browser.close()}
