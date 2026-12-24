// Display snapshots are observations, never proof that work was accepted.
import { readFileSync, existsSync, lstatSync, realpathSync } from 'node:fs'
import { join, isAbsolute } from 'node:path'
import { pathToFileURL } from 'node:url'
import { createInterface } from 'node:readline'
import { isDeepStrictEqual } from 'node:util'
import { DatabaseSync } from 'node:sqlite'

const [home, thread, directory, workspace, runtime] = process.argv.slice(2)
if (process.versions.node.split('.')[0] !== '26' || ![home,directory,runtime].every(isAbsolute)
    || !/^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/.test(thread) || !workspace)
  throw Error('Invalid session')
const load = name => import(pathToFileURL(join(runtime, 'opencode', name)))
const { privatePath } = await load('private-path.ts')
const { openStore } = await load('store.ts')
privatePath(directory, true)
const scope = { workspace, sessionID: thread }
const source = join(directory, thread + '.source')
const base = join(directory, thread)
const store = openStore(base)
const db = new DatabaseSync(join(base, 'history.sqlite'), { readOnly: true })
const head = db.prepare('SELECT revision FROM heads WHERE workspace=? AND session=?')
const revision = () => head.get(workspace, thread)?.revision ?? 0
let seen = -1
let last

function readLedger() {
  // A cwd can contain many unrelated sessions. Only an explicit local mapping is trusted.
  if (!existsSync(source)) return []
  privatePath(source, false)
  const mapping = JSON.parse(readFileSync(source, 'utf8'))
  if (mapping.thread !== thread || mapping.workspace !== workspace ||
      realpathSync(home) !== mapping.home || !isAbsolute(mapping.path)) throw Error('Wrong ledger binding')
  const stat = lstatSync(mapping.path)
  if (!stat.isFile() || stat.uid !== process.getuid() || (stat.mode & 0o022) || stat.size > 8388608)
    throw Error('Unsafe ledger')
  const tasks = JSON.parse(readFileSync(mapping.path, 'utf8'))
  const ids = new Set(tasks.map(t => t.id))
  if (ids.size !== tasks.length) throw Error('Duplicate task')
  return tasks.map(({id,subject,status,blockedBy=[],priority=0,parentTaskId=null,goalId}) => {
    if (typeof id !== 'string' || !id || typeof subject !== 'string' ||
        !Array.isArray(blockedBy) || blockedBy.some(dep => !ids.has(dep)) ||
        !Number.isSafeInteger(priority) || (parentTaskId !== null && !ids.has(parentTaskId)))
      throw Error('Invalid ledger')
    return {id,subject,status,blockedBy,priority,parentTaskId,goalId}
  })
}

function valid(plan) {
  if (!Array.isArray(plan?.plan) || plan.plan.some(row => typeof row.step !== 'string' ||
      !['pending','completed','in_progress'].includes(row.status))) throw Error('Invalid plan')
  return plan
}

function latest(history) {
  for (let i=history.events.length; i>0;) {
    const {change} = history.events[--i]
    if (change.type === 'revert') { i = change.revision; continue }
    if (change.type === 'clear') return {plan:[]}
    if (change.type === 'planSnapshot') {
      const {ledger, ...update} = JSON.parse(change.snapshot)
      return valid(update)
    }
  }
}

function refresh() {
  if (revision() === seen) return
  const history = store.read(scope)
  if (history.revision < seen) throw Error('Stale journal')
  seen = history.revision
  last = latest(history)
  if (!last) return
  const frame = JSON.stringify({thread, native:thread, revision:seen, update:last})
  if (Buffer.byteLength(frame)>262144) throw Error('Oversized update')
  process.stdout.write(frame+'\n')
}

function record(turn, update) {
  refresh()
  if (turn === null && last) return
  if (turn !== null && (typeof turn !== 'string' || !turn)) throw Error('Invalid turn')
  const ledger = readLedger()
  if (turn === null && update === null && ledger.length) {
    update = {plan:ledger.filter(t=>t.status!=='completed').map(t=>({
      step:t.id+'. '+t.subject, status:t.status==='in_progress'?'in_progress':'pending'
    }))}
  }
  if (update === null && turn === null) return
  valid(update)
  if (isDeepStrictEqual(last,update) && !ledger.length) return
  const snapshot = JSON.stringify({...update,ledger})
  const history = store.read(scope)
  if (history.revision !== seen) throw Error('Concurrent journal change')
  if (history.events.at(-1)?.change.snapshot === snapshot) return
  store.append({...scope, expectedRevision:seen, operationID:'panel-'+seen,
    change:{type:'planSnapshot', turnId:turn ?? 'initial-import', snapshot}})
  refresh()
}

refresh()
const timer = setInterval(() => {
  if (seen === revision()) process.stdout.write('\n')
  else refresh()
}, 1000)
try {
  for await (const line of createInterface({input:process.stdin})) {
    const [key,turn,update] = JSON.parse(line)
    if (key !== thread) throw Error('Wrong thread')
    record(turn,update)
  }
} finally {
  clearInterval(timer)
  db.close()
  store.close()
}
