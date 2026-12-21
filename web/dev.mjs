// Local development uses the same Gradio API as the packaged app, with Vite hot reload.
import {spawn} from 'node:child_process'
import {existsSync} from 'node:fs'
import {fileURLToPath} from 'node:url'

const root = fileURLToPath(new URL('../',import.meta.url))
const web = fileURLToPath(new URL('./',import.meta.url))
const python = process.env.ROUTE_ATLAS_PYTHON || root + (process.platform === 'win32' ? '.venv/Scripts/python.exe' : '.venv/bin/python')
const offline = process.argv.includes('--offline')
if (!existsSync(python) || !existsSync(web+'node_modules/vite')) {
  console.error('Install the Python environment and web dependencies first. See README.md under First setup.')
  process.exit(1)
}
if (process.argv.slice(2).some(flag => flag !== '--offline')) {
  console.error('Usage: npm run dev [-- --offline]')
  process.exit(1)
}
const {createServer} = await import('vite')
const host = '127.0.0.1'
const apiPort = 7860
const target = 'http://' + host + ':' + apiPort
const ui = await createServer({
  root:web, mode:'localdemo',
  server:{host, port:8000, strictPort:true, proxy:{'/space':{target,ws:true}}},
  define:{'import.meta.env.VITE_OFFLINE': JSON.stringify(offline ? '1' : '0')},
})
const backend = spawn(python,['-m','tools.serve','--backend-only','--port',String(apiPort)],{
  cwd:root, stdio:['ignore','inherit','inherit'],
  env:{...process.env, GRADIO_ANALYTICS_ENABLED:'False', HF_HUB_OFFLINE:'1', HF_HUB_DISABLE_TELEMETRY:'1'},
})
let stopping = false
async function stop(code) {
  if (stopping) return
  stopping = true
  process.exitCode = code
  if (backend.exitCode === null && !backend.killed) backend.kill('SIGTERM')
  await ui.close()
}
for (const signal of ['SIGINT','SIGTERM','SIGHUP']) process.once(signal,()=>void stop(0))
backend.once('error',error => { console.error(error.message); void stop(1) })
backend.once('exit', code => {
  if (!stopping) {
    console.error('The local prediction server stopped. Check the Python environment and port '+apiPort+'.')
    void stop(code || 1)
  }
})
try {
  const deadline = Date.now() + 90000
  while (!stopping) {
    if (Date.now() > deadline) throw new Error('Timed out waiting for the local Gradio service.')
    const res = await fetch(target+'/space/config',{signal:AbortSignal.timeout(1500)}).catch(()=>null)
    if (res?.ok && (await res.json()).title === 'Route Atlas') break
    await new Promise(resolve=>setTimeout(resolve,250))
  }
  if (!stopping) {
    await ui.listen()
    console.log('\nRoute Atlas • local inference' + (offline ? ' • offline maps' : ''))
    ui.printUrls()
    console.log('Press Control-C to stop both servers.\n')
  }
} catch (error) {
  console.error(error.message)
  await stop(1)
}
