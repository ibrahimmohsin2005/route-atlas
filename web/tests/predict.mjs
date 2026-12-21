import assert from 'node:assert/strict'
import {mkdirSync, readFileSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {chromium} from 'playwright'
import {airportVector, routeView} from '../src/globe/geography.ts'

const url = process.env.APP_URL || 'http://127.0.0.1:8000'
const output = process.env.SCREEN_DIR || tmpdir()
mkdirSync(output, {recursive: true})

const catalog = JSON.parse(readFileSync('artifacts/world/catalog.json', 'utf8'))
const airports = new Map(catalog.airports.map(airport => [airport.code, airport]))
const camera = routeView(airports.get('ORD'), airports.get('LHR'))
const browser = await chromium.launch({channel: 'chrome', args: ['--enable-unsafe-swiftshader']})
const issues = []

async function openAtlas(options) {
  const tab = await browser.newPage(options)
  tab.on('pageerror', error => issues.push(error.message))
  tab.on('console', message => {
    if (/shader error/i.test(message.text())) issues.push(message.text())
  })
  tab.setDefaultTimeout(12000)
  await tab.goto(url)
  await tab.locator('.atlas-score-content').first().waitFor()
  await tab.waitForTimeout(1250)
  return tab
}

async function position(tab, code) {
  const box = await tab.locator('.atlas-globe').boundingBox()
  assert.ok(box)
  const point = airportVector(airports.get(code)).applyQuaternion(camera)
  assert.ok(point.z > 0, `${code} should be visible in the initial view`)
  const radius = .48 * Math.min(box.width, box.height)
  return [box.x + box.width / 2 + radius * point.x, box.y + box.height / 2 - radius * point.y]
}

async function clickAirport(tab, code) {
  const xy = await position(tab, code)
  await tab.mouse.move(...xy)
  await tab.locator('.atlas-discovery[data-pickable] strong').filter({hasText: new RegExp(`^${code}$`)}).waitFor()
  await tab.mouse.click(...xy)
}

async function searchAirport(tab, code) {
  const input = tab.getByRole('combobox')
  await input.fill(code)
  await input.press('Enter')
}

const predict = tab => tab.locator('.predict-toggle').filter({hasText: /^Predict$/})
const reveal = tab => tab.getByRole('button', {name: 'Reveal record', exact: true})
const firstAirport = tab => tab.locator('.predict-wrap').getByRole('button', {name: /^First airport/})
const shot = (tab, name) => tab.screenshot({path: join(output, `route-${name}.png`)})

async function checkResult(tab, first, second, sample) {
  await tab.locator('.predict-wrap').waitFor({state: 'hidden'})
  await reveal(tab).waitFor()
  assert.deepEqual(await tab.locator('.route-trigger strong').allTextContents(), [first, second])
  assert.match(await tab.locator('.sample-kind').innerText(), sample)
  for (const model of ['seal', 'walkpool']) {
    const score = (await tab.locator(`.dock-models .model-${model} .model-score`).innerText()).trim()
    assert.match(score, /^(?:0|1)\.\d+$/, `${model} should display a decimal score`)
    assert.ok(Number(score) >= 0 && Number(score) <= 1)
  }
  assert.equal(await tab.locator('.record-result').count(), 0)
}

try {
  const desktop = await openAtlas({viewport: {width: 1440, height: 900}})
  await predict(desktop).click()
  await firstAirport(desktop).waitFor()
  await clickAirport(desktop, 'JFK')
  await desktop.getByRole('button', {name: /^First airport.*JFK/}).waitFor()
  await desktop.mouse.click(...await position(desktop, 'JFK'))
  await desktop.getByRole('button', {name: /^First airport.*JFK/}).waitFor()
  await desktop.mouse.move(...await position(desktop, 'LHR'))
  await desktop.locator('.atlas-discovery[data-pickable] strong').filter({hasText: /^LHR$/}).waitFor()
  await desktop.waitForTimeout(320)
  await shot(desktop, 'predict')
  await clickAirport(desktop, 'LHR')
  await checkResult(desktop, 'JFK', 'LHR', /Exploratory/i)
  await desktop.waitForTimeout(1250)
  await shot(desktop, 'predicted')
  await reveal(desktop).click()
  await desktop.locator('.record-result').getByText('Nonstop listing found', {exact: true}).waitFor()

  await predict(desktop).click()
  await firstAirport(desktop).click()
  await searchAirport(desktop, 'KHI')
  await searchAirport(desktop, 'DXB')
  await checkResult(desktop, 'KHI', 'DXB', /Exploratory/i)

  await desktop.waitForTimeout(1000)
  await shot(desktop, 'dubai')
  const overlap = await desktop.evaluate(() => {
    const labels = Array.from(document.querySelectorAll('.atlas-marker--endpoint .atlas-marker-label'))
    const scores = Array.from(document.querySelectorAll('.atlas-score-content'))
    return labels.some(label => scores.some(score => {
      const a = label.getBoundingClientRect(), b = score.getBoundingClientRect()
      return a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top
    }))
  })
  assert.equal(overlap,false,'airport and model labels must remain separate for KHI–DXB')
  await predict(desktop).click()
  await firstAirport(desktop).waitFor()
  await desktop.keyboard.press('Escape')
  await checkResult(desktop, 'KHI', 'DXB', /Exploratory/i)

  await predict(desktop).click()
  await firstAirport(desktop).click()
  await searchAirport(desktop, 'ORD')
  await searchAirport(desktop, 'LHR')
  await checkResult(desktop, 'ORD', 'LHR', /Held-out test/i)

  await desktop.waitForTimeout(900)
  await desktop.locator('.atlas-marker--endpoint .atlas-marker-dot').first().click()
  await desktop.getByRole('button',{name:'Predict from ORD'}).click()
  await desktop.getByRole('button',{name:/^Second airport/}).click()
  await searchAirport(desktop,'LHR')
  await checkResult(desktop,'ORD','LHR',/Held-out test/i)
  await desktop.getByRole('button',{name:'Measure distance'}).click()
  await desktop.getByRole('button',{name:'First airport'}).click()
  await searchAirport(desktop,'LHR')
  await searchAirport(desktop,'JFK')
  await desktop.getByRole('button',{name:'Predict this route'}).click()
  await checkResult(desktop,'LHR','JFK',/Exploratory/i)

  for (const width of [390, 320]) {
    const mobile = await openAtlas({
      viewport: {width, height: width === 390 ? 844 : 640},
      hasTouch: true,
      isMobile: true,
      reducedMotion: 'reduce',
    })
    await predict(mobile).tap()
    await mobile.touchscreen.tap(...await position(mobile, 'JFK'))
    await mobile.getByRole('button', {name: /^First airport.*JFK/}).waitFor()
    assert.ok(await mobile.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
    await mobile.touchscreen.tap(...await position(mobile, 'LHR'))
    await checkResult(mobile, 'JFK', 'LHR', /Exploratory/i)
    assert.ok(await mobile.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
    await shot(mobile, 'predicted-'+width)
    await mobile.close()
  }

  assert.deepEqual(issues, [])
  console.log('Passed Predict airport selection, automatic model scores, record reveal, keyboard search and cancel, and narrow touch layouts')
} finally {
  await browser.close()
}
