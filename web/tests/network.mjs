import {chromium} from 'playwright'
import assert from 'node:assert/strict'
import {airportVector,routeView} from '../src/globe/geography.ts'
import {mkdirSync,readFileSync} from 'node:fs'
import {join} from 'node:path'
import {tmpdir} from 'node:os'

const out = process.env.SCREEN_DIR || tmpdir()
mkdirSync(out,{recursive:true})
const browser = await chromium.launch({channel:'chrome',args:['--enable-unsafe-swiftshader']})
const errors = []
const airports = new Map(JSON.parse(readFileSync('artifacts/world/catalog.json','utf8')).airports.map(a=>[a.code,a]))
const camera = routeView(airports.get('ORD'),airports.get('LHR'))
try {
  for (const [width,height] of [[1440,900],[390,844],[320,640]]) {
    const mobile = width < 500
    const page = await browser.newPage({viewport:{width,height},isMobile:mobile,hasTouch:mobile,reducedMotion:mobile?'reduce':'no-preference'})
    page.setDefaultTimeout(15000)
    page.on('pageerror', error => errors.push(error.message))
    const shot = async name => {
      await page.waitForTimeout(mobile ? 280 : 1300)
      await page.screenshot({path:join(out,'network-'+name+'-'+width+'.png')})
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
    }
    const click = name => page.getByRole('button',{name,exact:true}).click()
    await page.route('**/*',route => {
      const {hostname} = new URL(route.request().url())
      if (['localhost','127.0.0.1'].includes(hostname)) return route.continue()
      errors.push('External request to '+hostname)
      return route.abort()
    })
    await page.goto(process.env.APP_URL || 'http://127.0.0.1:8000')
    await page.locator('.atlas-score-content').first().waitFor()
    await shot('home')
    if (!mobile) {
      await click('Benchmarks')
      await page.locator('.study summary').first().click()
      await page.locator('.study').getByText('Mean reciprocal rank').waitFor()
      await page.locator('.study').getByText('Mean reciprocal rank').scrollIntoViewIfNeeded()
      await shot('benchmarks')
      await page.keyboard.press('Escape')
    }
    await click('Discover routes')
    const search = page.getByRole('combobox')
    await page.waitForTimeout(mobile ? 350 : 950)
    const box = await page.locator('.atlas-globe').boundingBox()
    const point = airportVector(airports.get('JFK')).applyQuaternion(camera)
    const radius = .48*Math.min(box.width,box.height)
    const xy = [box.x+box.width/2+radius*point.x,box.y+box.height/2-radius*point.y]
    if (mobile) await page.touchscreen.tap(...xy)
    else await page.mouse.click(...xy)
    await page.locator('.network-origin strong').filter({hasText:'JFK'}).waitFor()
    await click('Change discovery origin')
    await search.fill('KHI')
    await search.press('Enter')
    await page.locator('.rank-row').first().waitFor()
    assert.equal(await page.locator('.rank-row').count(),10)
    assert.equal(await page.locator('.rank-row[data-listed]').count(),0)
    assert.equal(await page.locator('.atlas-network-edge').count(),10)
    assert.match(await page.locator('.network-caption').innerText(),/3,256/)
    await shot('ranking')
    await click('Reveal records')
    await page.locator('.recovery').waitFor()
    console.log(width,await page.locator('.recovery').innerText())
    assert.equal(await page.locator('.rank-row[data-listed=true]').count(),5)
    assert.equal(await page.locator('.atlas-network-edge[data-tone=listed]').count(),5)
    await shot('reveal')
    const slider = page.getByRole('slider')
    await slider.press('End')
    assert.equal(await page.locator('.rank-row').count(),20)
    await click('SEAL')
    await slider.press('Home')
    assert.equal(await page.locator('.rank-row').count(),5)
    await click('WalkPool')
    await page.locator('.rank-row').first().click()
    await click('Explain prediction')
    await page.locator('.impact-row').first().waitFor()
    await click('SEAL')
    await page.locator('.impact-row').nth(1).click()
    await shot('explain')
    assert.equal(await page.locator('.atlas-network-edge[data-active]').count(),1)
    await click('Close explain prediction')
    await page.locator('.atlas-score-content').first().waitFor()
    if (!mobile) {
      await click('Discover routes')
      await search.fill('DXB')
      await search.press('Enter')
      await click('Change discovery origin')
      await search.fill('KHI')
      await search.press('Enter')
      await page.locator('.rank-row').first().waitFor()
      assert.equal(await page.locator('.rank-row[data-listed]').count(),0)
      await page.keyboard.press('Escape')
      await page.locator('.route-trigger').waitFor()
    }
    await page.close()
  }
  assert.deepEqual(errors,[])
  console.log('Route discovery, ranked reveal, model switching, comparison and edge removal passed')
} finally { await browser.close() }
