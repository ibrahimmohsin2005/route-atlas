// Block the public internet while keeping local requests available, like a laptop without Wi-Fi.
import assert from 'node:assert/strict'
import {chromium} from 'playwright'
import {mkdirSync} from 'node:fs'
import {join} from 'node:path'
import {tmpdir} from 'node:os'

const url = process.env.APP_URL || 'http://127.0.0.1:8000/'
const directory = process.env.SCREEN_DIR || tmpdir()
mkdirSync(directory,{recursive:true})
const browser = await chromium.launch({channel:'chrome',args:['--enable-unsafe-swiftshader']})
try {
  const page = await browser.newPage({viewport:{width:1280,height:800},reducedMotion:'reduce',serviceWorkers:'block'})
  const external = [], errors = []
  page.setDefaultTimeout(18000)
  page.on('pageerror',error => errors.push(error.message))
  page.on('console',msg => {if (msg.type()==='error') console.log(msg.text().slice(0,220))})
  await page.route('**/*', route => {
    const dest = new URL(route.request().url())
    if (['127.0.0.1','localhost'].includes(dest.hostname)) return route.continue()
    external.push(dest.origin)
    return route.abort()
  })
  if (!process.env.FORCED_OFFLINE) {
    await page.addInitScript(() => Object.defineProperty(navigator,'onLine',{get:()=>false}))
  }
  const button = name=>page.getByRole('button',{name,exact:true})
  await page.goto(url)
  await button('Reveal record').waitFor()
  await page.locator('.atlas-marker--endpoint .atlas-marker-dot').first().click()
  await page.locator('.airport-regional canvas').waitFor()
  await page.waitForFunction(()=>document.querySelector('.airport-regional canvas').getContext('2d').getImageData(300,300,1,1).data[3]===255)
  await page.screenshot({path:join(directory,'route-offline.png')})
  await button('Predict from ORD').click()
  await button('Second airport').click()
  const search=page.getByRole('combobox')
  await search.fill('JFK')
  await search.press('Enter')
  await button('Reveal record').click()
  await page.locator('.record-result').waitFor()
  assert.equal(await page.locator('.model-score').count(),2)
  await button('Measure distance').click()
  await button('First airport').click()
  for(const code of ['JFK','LHR']) {
    await search.fill(code)
    await search.press('Enter')
  }
  assert.equal(await page.locator('.reading output').innerText(),'5,540 km')
  await button('Predict this route').click()
  await button('Reveal record').click()
  await page.locator('.record-result.is-listed').waitFor()
  await button('Benchmarks').click()
  await page.locator('.metrics-wrap .metrics-table').waitFor()
  assert.deepEqual(external,[])
  assert.deepEqual(errors,[])
  console.log('Offline globe, airport view, measurement, both models, reveal and benchmarks passed with zero external HTTP requests.')
} finally {
  await browser.close()
}
