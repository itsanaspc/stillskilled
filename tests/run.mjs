import { spawn, spawnSync } from 'node:child_process'
import { mkdirSync, mkdtempSync, rmSync, rmdirSync } from 'node:fs'
import { createServer } from 'node:net'
import { join, resolve } from 'node:path'
import { setTimeout as delay } from 'node:timers/promises'

const host = '127.0.0.1'
const backendPort = 8090
const frontendPort = 5190
const backendUrl = 'http://' + host + ':' + backendPort
const frontendUrl = 'http://' + host + ':' + frontendPort
const settings = '--settings=config.settings.test'
const python = process.env.SKILLEXPIRY_TEST_PYTHON || 'python'
const preview = process.env.SKILLEXPIRY_TEST_PREVIEW === '1'
const processes = []

function checkPort(port) {
  return new Promise((resolveCheck, rejectCheck) => {
    const probe = createServer()
    probe.once('error', () => rejectCheck(new Error('Browser tests require unused loopback port ' + port)))
    probe.listen({ port, host, exclusive: true }, () => probe.close(resolveCheck))
  })
}

function launch(command, args, options) {
  const child = spawn(command, args, { stdio: 'inherit', ...options })
  const processInfo = { child, exited: false, completion: null }
  processInfo.completion = new Promise((resolveExit) => {
    child.once('exit', (code) => { processInfo.exited = true; resolveExit(code ?? 1) })
    child.once('error', (error) => { processInfo.exited = true; console.error(error.message); resolveExit(1) })
  })
  processes.push(processInfo)
  return processInfo
}

async function waitForHttp(url, server) {
  const deadline = Date.now() + 45_000
  while (!server.exited && Date.now() < deadline) {
    try {
      if ((await fetch(url, { signal: AbortSignal.timeout(1000) })).ok) return
    } catch { /* Retry during startup. */ }
    await delay(150)
  }
  throw new Error('Test server did not start: ' + url)
}

function stopProcesses() {
  for (const { child, exited } of processes) {
    if (!exited) child.kill()
  }
}

await Promise.all([checkPort(backendPort), checkPort(frontendPort)])
const scratch = resolve('.qa')
mkdirSync(scratch, { recursive: true })
const databaseDir = mkdtempSync(join(scratch, 'browser-'))
const database = join(databaseDir, 'accounts.sqlite3')
const backendOptions = {
  cwd: resolve('backend'),
  env: { ...process.env, SKILLEXPIRY_TEST_DB: database },
  stdio: 'inherit',
}

process.on('SIGINT', stopProcesses)
process.on('SIGTERM', stopProcesses)

try {
  const migration = spawnSync(python, ['manage.py', 'migrate', settings, '--noinput'], backendOptions)
  if (migration.error) throw migration.error
  if (migration.status !== 0) throw new Error('Isolated test migrations failed')
  const seed = spawnSync(python, ['manage.py', 'seed_skill_catalogue', settings], backendOptions)
  if (seed.error) throw seed.error
  if (seed.status !== 0) throw new Error('Isolated test catalogue seed failed')
  const assessmentSeed = spawnSync(python, ['manage.py', 'seed_assessments', settings], backendOptions)
  if (assessmentSeed.error) throw assessmentSeed.error
  if (assessmentSeed.status !== 0) throw new Error('Isolated assessment seed failed')
  const expansion = spawnSync(python, ['manage.py', 'seed_expanded_assessments', settings], backendOptions)
  if (expansion.error) throw expansion.error
  if (expansion.status !== 0) throw new Error('Isolated expanded assessment seed failed')
  const adaptive = spawnSync(python, ['manage.py', 'seed_adaptive_assessments', settings], backendOptions)
  if (adaptive.error) throw adaptive.error
  if (adaptive.status !== 0) throw new Error('Isolated adaptive assessment seed failed')
  const learning = spawnSync(python, ['manage.py', 'seed_learning', settings], backendOptions)
  if (learning.error) throw learning.error
  if (learning.status !== 0) throw new Error('Isolated learning catalogue seed failed')

  const backend = launch(python, ['manage.py', 'runserver', host + ':' + backendPort, settings, '--noreload'], backendOptions)
  const frontend = launch(process.execPath, [
    resolve('node_modules/vite/bin/vite.js'), ...(preview ? ['preview'] : []),
    '--host', host, '--port', String(frontendPort), '--strictPort',
  ], { env: { ...process.env, SKILLEXPIRY_API_TARGET: backendUrl } })
  await Promise.all([waitForHttp(backendUrl + '/api/v1/liveness/', backend), waitForHttp(frontendUrl, frontend)])

  const tests = launch(process.execPath, [resolve('node_modules/@playwright/test/cli.js'), 'test', ...process.argv.slice(2)], {
    env: { ...process.env, SKILLEXPIRY_TEST_DB: database },
  })
  process.exitCode = await tests.completion
} finally {
  stopProcesses()
  await Promise.all(processes.map(({ completion }) => completion))
  try {
    for (const suffix of ['', '-journal', '-wal', '-shm']) rmSync(database + suffix, { force: true })
    rmdirSync(databaseDir)
  } catch (error) {
    console.error('Could not clean up the isolated browser test database:', error.message)
    process.exitCode = 1
  }
}
