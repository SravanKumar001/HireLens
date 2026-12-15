import { after, test } from 'node:test'
import assert from 'node:assert/strict'
import { createElement as h } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { createServer } from 'vite'
import { buildPayload, emptyDocument, example } from '../src/comparison.js'

const vite = await createServer({
  server: { middlewareMode: true, hmr: false, watch: null },
  optimizeDeps: { noDiscovery: true },
  appType: 'custom',
})
after(() => vite.close())

const load = path => vite.ssrLoadModule('/src/' + path)
const { AuthContext } = await load('workspace.js')
const user = { display_name: 'Demo User', email: 'demo@example.com' }
const render = (component, props) => renderToStaticMarkup(
  h(MemoryRouter, null, h(AuthContext.Provider, { value: { user } }, h(component, props)))
)

test('rejects whitespace-only inputs and long descriptions', () => {
  assert.throws(() => buildPayload({ text: '  ' }, example.job, '', 'local'), /both/)
  assert.throws(() => buildPayload(example.resume, { text: 'x'.repeat(40001) }, '', 'local'), /Shorten/)
})

test('edited text no longer submits a stored document ID', () => {
  const stored = { text: 'python', id: 'doc-1', name: 'cv.pdf' }
  assert.equal(buildPayload(stored, example.job, '', 'local').resume_document_id, 'doc-1')
  const payload = buildPayload({ ...emptyDocument, text: 'SQL' }, example.job, ' Analyst ', 'local')
  assert.equal(payload.resume_document_id, '')
  assert.equal(payload.resume_text, 'SQL')
  assert.equal(payload.role_title, 'Analyst')
})

test('sign-in and registration have accessible credential fields', async () => {
  const { AuthPage } = await load('App.jsx')
  assert.match(render(AuthPage, { setupComplete: true }), /current-password/)
  assert.match(render(AuthPage, { setupComplete: false }), /new-password/)
})

test('workspace offers editable documents and defaults to local comparison', async () => {
  const { default: Compare } = await load('pages/Compare.jsx')
  const html = render(Compare)
  assert.match(html, /aria-label="Resume"/)
  assert.match(html, /aria-label="Job description"/)
  assert.match(html, /aria-pressed="true">Local/)
  assert.match(html, /Try an example/)
})

test('evidence review combines status and category filters', async () => {
  const { RequirementTable } = await load('components/Evidence.jsx')
  const html = render(RequirementTable, {
    requirements: [
      { requirement: 'Docker', status: 'partial', category: 'required' },
      { requirement: 'Git', status: 'partial', category: 'preferred' },
      { requirement: 'Python', status: 'supported', category: 'required' },
    ],
    statusFilter: 'partial', categoryFilter: 'required',
  })
  assert.match(html, /Review evidence for Docker/)
  assert.doesNotMatch(html, /Review evidence for (Git|Python)/)
})

test('a completely uncertain report shows zero confirmed coverage and a review prompt', async () => {
  const { default: Dashboard } = await load('components/Dashboard.jsx')
  const html = render(Dashboard, {
    data: { scoring_version: 2, evidence_coverage: 0, analysis_mode: 'local' },
    requirements: [{ requirement: 'Terraform', status: 'uncertain' }],
    statusCounts: { supported: 0, partial: 0, uncertain: 1, not_found: 0 },
    recommendations: [],
  })
  assert.match(html, /aria-valuenow="0"/)
  assert.match(html, /Terraform/)
  assert.match(html, /LOCAL REVIEW/)
  assert.doesNotMatch(html, /All criteria have a direct match/)
})
