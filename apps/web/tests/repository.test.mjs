// What must never be committed: secrets, local databases and backups.
import { describe, expect, test } from 'bun:test'
import { spawnSync } from 'node:child_process'
import { readFileSync } from 'node:fs'
import path from 'node:path'

const repository = path.resolve(import.meta.dir, '../../..')

function trackedFiles() {
  const result = spawnSync('git', ['ls-files'], { cwd: repository, encoding: 'utf8' })
  return result.status === 0 ? result.stdout.split('\n').filter(Boolean) : null
}

const files = trackedFiles()
// A copy of the app without git history has nothing to check.
const whenUnderGit = files === null ? test.skip : test

describe('tracked files', () => {
  whenUnderGit('contain no environment file other than the examples', () => {
    const secrets = files.filter((file) => /(^|\/)\.env(\.[a-z]+)*$/.test(file) && !file.endsWith('.example'))

    expect(secrets).toEqual([])
  })

  whenUnderGit('contain no database folder, dump or encrypted backup', () => {
    const data = files.filter((file) => /(^|\/)pgdata\//.test(file) || /\.(dump|gpg|sqlite3?|db)$/.test(file))

    expect(data).toEqual([])
  })

  whenUnderGit('contain no private key or token file', () => {
    const keys = files.filter((file) => /\.(pem|key|p12|pfx)$/.test(file) || /(^|\/)(id_rsa|credentials\.json)$/.test(file))

    expect(keys).toEqual([])
  })

  whenUnderGit('contain no local session notes or build output', () => {
    const local = files.filter((file) => /(^|\/)(\.remember|node_modules|\.venv|\.next)\//.test(file))

    expect(local).toEqual([])
  })
})

// The old system was live and open when this app started: what was done about
// it has to stay on record.
test('the owner decision about the old system is recorded', () => {
  const overview = readFileSync(path.join(repository, 'plan/phase-00-safe-base/overview.md'), 'utf8')

  expect(overview).toMatch(/owner's decision on the old system: .+\(\d{4}-\d{2}-\d{2}\)/i)
})
