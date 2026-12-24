// Display only. Never renew a checkpoint, dispatch work or change a native goal.
import { DatabaseSync } from 'node:sqlite'
import { readFileSync, statSync } from 'node:fs'
import { join, isAbsolute } from 'node:path'
import { pathToFileURL } from 'node:url'
import { setTimeout as delay } from 'node:timers/promises'

const [home, thread, directory, workspace, runtime] = process.argv.slice(2)
if (process.versions.node.split('.')[0] !== '26' || ![home, directory, runtime].every(isAbsolute)
    || statSync(directory).mode & 0o077 || !/^[0-9a-f-]{36}$/.test(thread) || !workspace) {
  throw Error('Invalid panel configuration')
}
const load = name => import(pathToFileURL(join(runtime, 'opencode', name)))
const { restoreHistory } = await load('history.ts')
const { panelSnapshot } = await load('panel.ts')
const goals = new DatabaseSync(join(home, 'goals_1.sqlite'), { readOnly: true })
const journal = new DatabaseSync(join(directory, 'history.sqlite'), { readOnly: true })
const goal = goals.prepare('SELECT goal_id,objective,status FROM thread_goals WHERE thread_id=?')
const head = journal.prepare('SELECT revision FROM heads WHERE workspace=? AND session=?')
const events = journal.prepare('SELECT revision,operation,payload FROM events WHERE workspace=? AND session=? ORDER BY revision')
const scope = { workspace, sessionID: thread }
let previous
function frame() {
  const binding = JSON.parse(readFileSync(join(home, 'goal-graph', thread + '.json'), 'utf8'))
  const target = goal.get(thread)
  if (!target || target.goal_id !== binding.native || thread !== binding.thread ||
      target.objective !== binding.objective || binding.group !== 'codex-goal-' + target.goal_id ||
      !Number.isSafeInteger(binding.revision) || binding.revision < 1 ||
      !['paused','active'].includes(target.status)) throw Error('Binding changed')
  const revision = head.get(workspace, thread)?.revision
  if (!Number.isSafeInteger(revision) || revision < binding.revision ||
      (previous && (previous.native !== binding.native || revision < previous.revision))) throw Error('Stale plan')
  if (previous?.revision === revision && previous.status === target.status &&
      previous.objective === target.objective) return previous
  const rows = events.all(workspace, thread).map(row => {
    const event = JSON.parse(row.payload)
    if (event.operationID !== row.operation || event.revision !== row.revision) throw Error('Invalid event')
    return event
  })
  const history = restoreHistory(scope, rows, revision)
  const root = history.tasks.find(t => t.taskId === binding.group)
  if (!root || root.parentTaskId !== null || root.role !== 'goal' || root.title !== target.objective)
    throw Error('Unbound branch')
  const panel = panelSnapshot(history)
  const byId = new Map([...panel.tasks, ...panel.goals].map(row => [row.taskId, row]))
  const children = new Map()
  for (const task of history.tasks) {
    if (!children.has(task.parentTaskId)) children.set(task.parentTaskId, [])
    children.get(task.parentTaskId).push(task.taskId)
  }
  const plan = []
  const stack = [root.taskId]
  while (stack.length) {
    const id = stack.pop()
    if (id !== root.taskId && id.startsWith('codex-goal-')) continue
    stack.push(...(children.get(id) ?? []).reverse())
    const row = byId.get(id)
    if (!row || row.state === 'Cancelled') continue
    if (!/^[a-zA-Z0-9_.-]{1,64}$/.test(id) || !row.title || plan.length >= 256) throw Error('Invalid row')
    const status = row.state === 'Completed' ? 'completed'
      : target.status === 'active' && row.state === 'In progress' ? 'in_progress' : 'pending'
    const t = status === 'in_progress' && row.timing
    const progress = t ? { id, current: t.current, remaining: t.remaining, started_at_ms: t.startedMs,
      percent_complete: t.percent, estimated: t.estimated, remaining_seconds: t.remainingSeconds,
      deadline_at_ms: t.remainingSeconds === undefined ? undefined : t.observedMs + t.remainingSeconds * 1000 } : undefined
    plan.push({ step: (id === root.taskId ? row.displayId : id) + '. ' + row.title, status, progress })
  }
  if (head.get(workspace, thread)?.revision !== revision || JSON.stringify(goal.get(thread)) !== JSON.stringify(target))
    throw Error('Changed during replay')
  return { thread, native: binding.native, objective: target.objective, status: target.status, revision, update: { plan } }
}
for (;;) {
  const next = frame()
  const line = next === previous ? '' : JSON.stringify(next)
  if (Buffer.byteLength(line) > 262144) throw Error('Plan too large')
  process.stdout.write(line + '\n')
  previous = next
  await delay(1000)
}
