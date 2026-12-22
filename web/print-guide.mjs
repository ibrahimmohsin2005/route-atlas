// Print the portable edition using the same Chrome installation as the browser tests.
import {chromium} from 'playwright'
import {fileURLToPath} from 'node:url'

const source = new URL('../course/Route_Atlas_Learners_Guide.html', import.meta.url)
const browser = await chromium.launch({channel:'chrome', headless:true})
try {
  const page = await browser.newPage({viewport:{width:794,height:1123}})
  await page.emulateMedia({media:'print'})
  await page.goto(source.href)
  const sizes = await page.evaluate(async () => {
    await document.fonts.ready
    await Promise.all([...document.images].map(el => el.decode()))
    return [...document.querySelectorAll('section')].map(sheet => {
      const content = sheet.querySelector('article,nav') || sheet.lastElementChild
      const boundary = sheet.querySelector('footer') || sheet
      const available = boundary.getBoundingClientRect().top +
        (boundary === sheet ? sheet.offsetHeight - 45 : -15)
      const fits = () => content.getBoundingClientRect().bottom <= available && sheet.scrollWidth <= sheet.clientWidth
      if (content.matches('article')) {
        for (let size = 18; size >= 13; size -= .25) {
          content.style.fontSize = size+'px'
          if (fits()) break
        }
      }
      if (!fits()) throw Error('Page overflow on '+sheet.id)
      return sheet.id+' '+getComputedStyle(content).fontSize
    })
  })
  console.log(sizes.join(', '))
  await page.pdf({path:fileURLToPath(source).replace(/\.html$/,'.pdf'),
    printBackground:true, preferCSSPageSize:true, outline:true, tagged:true})
} finally {
  await browser.close()
}
