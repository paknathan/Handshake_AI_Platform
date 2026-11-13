/**
 * Keeps the frontend layers separate. Run with `npm test` (uses Node's built-in
 * test runner, so there is nothing extra to install).
 *
 *   pages / components  ->  store (Redux slices)  ->  services  ->  api/client  ->  the backend
 *                       \------------------------->  services
 *
 * Pages never call the API (or Axios) themselves; they dispatch a Redux thunk or call a service function.
 * Slices (src/store) reach the backend only through services and never depend on React or the UI.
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

test('pages, components and the store never import the HTTP client', () => {
  for (const f of [...inFolder('pages'), ...inFolder('components'), ...inFolder('store')]) {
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

test('every page that talks to the backend does so through a service module or the Redux store', () => {
  const usesService = /from\s+['"][^'"]*services\/\w+Service(\.js)?['"]/
  const usesStore = /from\s+['"][^'"]*store\/\w+(\.js)?['"]/
  const pagesWithApi = inFolder('pages').filter((f) => /Service\./.test(f.text))
  const pagesWithStore = inFolder('pages').filter((f) => /useDispatch|useSelector|use(Student|Company)Auth/.test(f.text))
  assert.ok(pagesWithApi.length + pagesWithStore.length >= 20, 'expected most pages to use a service or the store')
  for (const f of pagesWithApi) assert.ok(usesService.test(f.text), `${f.path} calls a service it did not import properly`)
  for (const f of pagesWithStore) assert.ok(usesStore.test(f.text), `${f.path} uses the store without importing from store/`)
})

test('Redux slices reach the backend only through services and know nothing of React or the pages', () => {
  const slices = inFolder('store').filter((f) => /Slice\.js$/.test(f.path))
  assert.ok(slices.length >= 6, 'expected the six slices (auth, jobs, applications, events, saved, assistant)')
  for (const f of slices) {
    assert.ok(!/from\s+['"]react(-redux)?['"]/.test(f.text), `${f.path} imports React`)
    assert.ok(!/from\s+['"](\.\.\/)+(pages|components)/.test(f.text), `${f.path} imports the UI`)
  }
})

test('login state comes from the Redux auth slice, not a React context', () => {
  for (const f of all) assert.ok(!/AuthContext/.test(f.text), `${f.path} still uses an auth context`)
})
