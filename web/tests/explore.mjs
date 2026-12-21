import {chromium} from 'playwright'
import {mkdirSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import assert from 'node:assert/strict'
import {airportVector,routeView} from '../src/globe/geography.ts'
import {distanceKm,formatDistance} from '../src/distance.ts'

const url = process.env.APP_URL || 'http://127.0.0.1:8000'
const output=process.env.SCREEN_DIR || tmpdir()
mkdirSync(output,{recursive:true})
const browser = await chromium.launch({channel:'chrome',args:['--enable-unsafe-swiftshader']})
const page=await browser.newPage({viewport:{width:1440,height:900}})
const issues=[]
page.on('pageerror',e=>issues.push(e.message))
page.on('console',m=>{if(/shader error/i.test(m.text()))issues.push(m.text())})
page.setDefaultTimeout(12000)
const shot=async (name, tab=page)=>tab.screenshot({path:join(output,'route-'+name+'.png')})
const button=(name,tab=page)=>tab.getByRole('button',{name,exact:true})
const pause=ms=>page.waitForTimeout(ms)
const ready=async tab=>{
  await tab.goto(url)
  await tab.locator('.atlas-score-content').first().waitFor()
  await tab.waitForTimeout(1250)
}
const byCode=(await import('node:fs')).readFileSync('artifacts/world/catalog.json','utf8')
const airports=new Map(JSON.parse(byCode).airports.map(a=>[a.code,a]))
const camera=routeView(airports.get('ORD'),airports.get('LHR'))
async function position(code,tab=page){
  const box=await tab.locator('.atlas-globe').boundingBox()
  const point=airportVector(airports.get(code)).applyQuaternion(camera)
  assert.ok(point.z>0)
  const radius=.48*Math.min(box.width,box.height)
  return [box.x+box.width/2+radius*point.x,box.y+box.height/2-radius*point.y]
}
async function choose(code){
  const input=page.getByRole('combobox')
  await input.fill(code)
  await input.press('Enter')
}
async function hover(code) {
  const xy=await position(code)
  await page.mouse.move(...xy)
  await page.locator('.atlas-discovery[data-pickable] strong').waitFor()
  await pause(250)
  assert.equal(await page.locator('.atlas-discovery-tooltip strong').textContent(),code)
  return xy
}
try{
  await ready(page)
  await shot('desktop')
  const jfk=await hover('JFK')
  await shot('hover')
  await page.mouse.click(...jfk)
  await page.getByText('Measure from JFK').waitFor()
  await pause(1300)
  await shot('discovered')
  await button('Measure from JFK').click()
  await pause(900)
  assert.match(await page.locator('.measure-pair').innerText(),/JFK/)
  await button('Exit measurement').click()
  await pause(900)
  await button('Measure distance').click()
  await pause(310)
  await shot('start')
  await page.mouse.click(...await hover('JFK'))
  await pause(400)
  await page.mouse.click(...await hover('LHR'))
  const reading=page.locator('.reading output')
  await page.locator('.atlas-measurement-badge span').waitFor()
  await pause(1050)
  await shot('distance')
  const km=distanceKm(airports.get('JFK'),airports.get('LHR'))
  assert.equal(await reading.innerText(),formatDistance(km,'km'))
  for(const [name,u] of [['Miles','mi'],['Nautical miles','nmi'],['Kilometres','km']]){
    await button(name).click()
    assert.equal(await reading.innerText(),formatDistance(km,u))
    assert.equal(await page.locator('.atlas-measurement-badge span').innerText(),formatDistance(km,u))
  }
  await button('Clear measurement').click()
  await button('First airport').click()
  await choose('KHI')
  await choose('DXB')
  await pause(1000)
  await shot('distance-short')
  assert.equal(await reading.innerText(),formatDistance(distanceKm(airports.get('KHI'),airports.get('DXB')),'km'))
  await page.keyboard.press('Escape')
  await button('Reveal record').waitFor()
  await pause(850)
  assert.match(await page.locator('.route-trigger').innerText(),/ORD/)
  await page.mouse.move(...jfk)
  await page.mouse.down()
  await page.mouse.move(jfk[0]-115,jfk[1]+55,{steps:16})
  await page.mouse.up()
  await pause(300)
  assert.equal(await page.locator('.airport-view').count(),0)
  await button('Recenter globe').click()
  await pause(600)
  await page.mouse.move(10,200)
  await pause(250)
  assert.equal(await page.locator('.atlas-discovery[data-pickable]').count(),0)
  await page.locator('.route-trigger').click()
  await shot('picker')
  await page.keyboard.press('Escape')
  await button('Reveal record').click()
  await page.locator('.record-result').waitFor()
  await shot('record')
  for(const width of [390,320]) {
    const tab=await browser.newPage({viewport:{width,height:width===390?844:640},hasTouch:true,isMobile:true,reducedMotion:'reduce'})
    tab.on('pageerror',e=>issues.push(e.message))
    await ready(tab)
    await shot('mobile-'+width,tab)
    await button('Measure distance',tab).tap()
    await tab.touchscreen.tap(...await position('JFK',tab))
    await tab.waitForTimeout(240)
    await tab.touchscreen.tap(...await position('LHR',tab))
    await tab.waitForTimeout(600)
    await shot('measure-'+width,tab)
    assert.equal(await tab.locator('.reading output').innerText(),formatDistance(km,'km'))
    assert.ok(await tab.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
    await tab.close()
  }
  assert.deepEqual(issues,[])
  console.log('Passed hover, inspection, direct selection, distance and units, search, exit, rotation, touch and narrow layout')
} catch(err) {
  await shot('error')
  console.error(await page.locator('body').innerText(),issues)
  throw err
} finally {await browser.close()}
