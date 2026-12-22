// Prepare a static Hugging Face Space. The staging command only writes local files.
import {execFileSync} from 'node:child_process'
import {writeFileSync} from 'node:fs'
import {fileURLToPath} from 'node:url'
import {build} from 'vite'

const owner = process.argv[2]
if (process.argv.length !== 3 || !/^[A-Za-z0-9][A-Za-z0-9_-]{0,95}$/.test(owner || '')) {
  console.error('Usage: npm run build:hf -- YOUR_HF_USERNAME')
  process.exit(1)
}
const cwd = fileURLToPath(new URL('./',import.meta.url))
const api = owner + '/route-atlas-api'
execFileSync(process.execPath,['node_modules/typescript/bin/tsc','--noEmit'],{cwd,stdio:'inherit'})
process.env.VITE_SPACE_ID = api
await build({root:cwd,mode:'production',build:{outDir:'dist'}})
writeFileSync(cwd+'dist/README.md',`---
title: Route Atlas
emoji: 🌍
colorFrom: blue
colorTo: green
sdk: static
app_file: index.html
---

# Route Atlas

Predict a historical nonstop listing by choosing two airports on the globe.
Use Discover to rank destinations for one origin. Reveal the records to check
the predictions. Explain measures how much individual graph edges affect each score.
The models recover historical links and cannot confirm current service.
[SEAL and WalkPool API](https://huggingface.co/spaces/${api}) · [NASA Earth imagery](earth/ATTRIBUTION.md)

The historical snapshot comes from OpenFlights via Kaggle. Airport facts also use OurAirports.
Optional satellite imagery uses EOxCloudless by EOX IT Services GmbH, modified Copernicus
Sentinel data 2024 under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).
`)
console.log('\nPrepared web/dist for '+owner+'/route-atlas. API target: '+api+'. Nothing was uploaded.')
