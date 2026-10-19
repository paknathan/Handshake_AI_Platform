/**
 * Keeps the frontend layers separate. Run with `npm test` (uses Node's built-in
 * test runner, so there is nothing extra to install).
 *
 *   pages / components / context  ->  services  ->  api/client  ->  the backend
 *
 * Pages never call the API (or Axios) themselves; they call a service function.
 */
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readdirSync, readFileSync, statSync } from 'node:fs'
import { join, relative } from 'node:path'
import { fileURLToPath } from 'node:url'

const SRC = fileURLToPath(new URL('../src/', import.meta.url)) // not .pathname: that keeps %20 for folders with spaces

function files(dir) {
  return readdirSync(dir).flatMap((name) => {
    const full = join(dir, name)
    return statSync(full).isDirectory() ? files(full) : [full]
  }).filter((f) => /\.(js|jsx)$/.test(f))
}

const all = files(SRC).map((f) => ({ path: relative(SRC, f), text: readFileSync(f, 'utf8') }))
const inFolder = (folder) => all.filter((f) => f.path.startsWith(folder + '/'))

test('pages, components and contexts never import the HTTP client', () => {
  for (const f of [...inFolder('pages'), ...inFolder('components'), ...inFolder('context')]) {
    assert.ok(!/from\s+['"][^'"]*api\/client(\.js)?['"]/.test(f.text), `${f.path} imports api/client; call a service instead`)
  }
})

test('only api/client.js imports axios', () => {
  for (const f of all.filter((f) => f.path !== 'api/client.js')) {
    assert.ok(!/from\s+['"]axios['"]/.test(f.text), `${f.path} imports axios`)
  }
})

test('nobody outside api/ and services/ uses fetch() or reads Axios error internals', () => {
  for (const f of all.filter((f) => !f.path.startsWith('api/') && !f.path.startsWith('services/'))) {
    assert.ok(!/\bfetch\(/.test(f.text), `${f.path} calls fetch(); use a service`)
    assert.ok(!/err(or)?\.response\b/.test(f.text), `${f.path} reads err.response; use ApiError (err.status / err.message)`)
  }
})

test('services return data, not Axios responses, and do not depend on React', () => {
  for (const f of inFolder('services')) {
    assert.ok(!/from\s+['"]react/.test(f.text), `${f.path} imports React`)
    assert.ok(!/from\s+['"](\.\.\/)+(pages|components|context)/.test(f.text), `${f.path} imports an upper layer`)
  }
})

test('every page that talks to the backend does so through a service module', () => {
  const usesService = /from\s+['"][^'"]*services\/\w+Service(\.js)?['"]/
  const pagesWithApi = inFolder('pages').filter((f) => /Service\./.test(f.text))
  assert.ok(pagesWithApi.length >= 15, 'expected most pages to use a service')
  for (const f of pagesWithApi) assert.ok(usesService.test(f.text), `${f.path} calls a service it did not import properly`)
})
