import { spawn } from 'node:child_process'
import { once } from 'node:events'
import { randomUUID } from 'node:crypto'
import { join } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { mkdtempSync, writeFileSync, rmSync, realpathSync } from 'node:fs'
import { tmpdir } from 'node:os'
import assert from 'node:assert/strict'
const runtime = process.argv[2]
const {openStore} = await import(pathToFileURL(join(runtime,'opencode/store.ts')))
const dir = realpathSync(mkdtempSync(join(tmpdir(),'auto.')))
const a=randomUUID(), b=randomUUID()
const old={plan:[{step:'7. Check archive',status:'pending'}]}
const live={plan:[{step:'7.20. Verify checksum',status:'in_progress',progress:{id:'7.20',remaining_seconds:14}}]}
async function run(id, messages, fail=false) {
  const proc=spawn(process.execPath,[fileURLToPath(new URL('./cat_auto.mjs',import.meta.url)),dir,id,dir,'demo',runtime],{env:{}})
  let out='',err=''
  proc.stdout.on('data',chunk=>out+=chunk)
  proc.stderr.on('data',chunk=>err+=chunk)
  proc.stdin.write(messages.map(m=>JSON.stringify(m)+'\n').join(''))
  const done=once(proc,'close')
  proc.stdout.once('data',()=>proc.stdin.end())
  const [code]=await done
  assert.equal(code===0,!fail,err)
  return out.split('\n').filter(Boolean).map(line=>JSON.parse(line).update)
}
try {
  const path=join(dir,'tasks.json')
  writeFileSync(path,JSON.stringify([{id:'7',subject:'Check archive',status:'pending'},
    {id:'7.20',subject:'Verify checksum',blockedBy:['7'],priority:3,status:'pending'}]),{mode:0o600})
  writeFileSync(join(dir,a+'.source'),JSON.stringify({thread:a,workspace:'demo',home:dir,path}),{mode:0o600})
  assert.deepEqual(await run(a,[[a,null,old],[a,'turn',live],[a,'turn',live]]),[old,live])
  assert.deepEqual(await run(a,[[a,null,old]]),[live])
  assert.deepEqual(await run(b,[[b,null,null],[b,'new',old]]),[old])
  await run(a,[[b,'bad',old]],true)
  const store=openStore(join(dir,a))
  const history=store.read({sessionID:a,workspace:'demo'})
  assert.equal(history.revision,2)
  const task=JSON.parse(history.events[1].change.snapshot).ledger[1]
  assert.deepEqual(task.blockedBy,['7'])
  assert.equal(task.priority,3)
  store.close()
  assert.deepEqual(await run(a,[[a,'clear',{plan:[]}]]),[live,{plan:[]}])
  assert.deepEqual(await run(a,[[a,null,old]]),[{plan:[]}])
  const c=randomUUID()
  writeFileSync(join(dir,c+'.source'),JSON.stringify({thread:c,workspace:'demo',home:dir,path}),{mode:0o600})
  const [restored]=await run(c,[[c,null,null]])
  assert.deepEqual(restored.plan.map(t=>t.step),['7. Check archive','7.20. Verify checksum'])
  const d=randomUUID()
  writeFileSync(join(dir,d+'.source'),JSON.stringify({thread:a,workspace:'demo',home:dir,path}),{mode:0o600})
  await run(d,[[d,null,old]],true)
  assert.deepEqual(await run(b,[[b,null,null]]),[old])
  console.log('PASS existing, new, stale replay, duplicate, metadata, isolation, clear, missing server plan, wrong mapping')
} finally {rmSync(dir,{recursive:true,force:true})}
