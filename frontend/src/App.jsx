import { Suspense, createContext, lazy, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import { BrowserRouter, Link, NavLink, Route, Routes, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import {
  ArrowLeft, ArrowRight, BarChart3, BriefcaseBusiness, Check, CircleHelp, Clock3,
  Copy, Download, FileText, FolderOpen, History as HistoryIcon, LayoutDashboard, LogOut,
  Menu, Moon, Pencil, Save, ShieldCheck, Sparkles, Sun, Trash2, Upload, X
} from 'lucide-react'
import './App.css'

const EvidenceCharts = lazy(() => import('./components/EvidenceCharts.jsx'))
const API = (import.meta.env.VITE_API_URL || '/api').replace(/\/$/, '')
const AuthContext = createContext(null)
async function api(path, options) {
  const response = await fetch(API + path, { credentials: 'include', ...options })
  const data = await response.json()
  if (!response.ok) throw new Error(data.detail || 'Request failed')
  return data
}

function AuthGate({ children }) {
  const [status, setStatus] = useState(null)
  const [error, setError] = useState('')
  const refresh = useCallback(async () => {
    const result = await api('/auth/status')
    setStatus(result)
    setError('')
    return result
  }, [])
  const logout = useCallback(async () => {
    await api('/auth/logout', { method: 'POST' })
    setStatus(current => ({ ...current, authenticated: false, user: null }))
  }, [])
  useEffect(() => {
    // The HTTP-only session must be checked once before private routes render.
    // oxlint-disable-next-line react/set-state-in-effect
    refresh().catch(err => setError(err.message))
  }, [refresh])
  const context = useMemo(() => ({
    user: status?.user,
    logout,
    refresh,
  }), [status?.user, logout, refresh])
  if (error && !status) {
    return <main className="auth-page"><section className="auth-card"><h1>Workspace unavailable</h1><p>{error}</p><button className="button primary" onClick={() => refresh().catch(err => setError(err.message))}>Try again</button></section></main>
  }
  if (!status) {
    return <main className="auth-page"><div className="loading-state"><span className="loader" />Checking workspace…</div></main>
  }
  if (!status.authenticated) {
    return <AuthPage setupComplete={status.setup_complete} onAuthenticated={refresh} />
  }
  return <AuthContext.Provider value={context}>{children}</AuthContext.Provider>
}

function AuthPage({ setupComplete, onAuthenticated }) {
  const [mode, setMode] = useState(setupComplete ? 'login' : 'register')
  const [displayName, setDisplayName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      await api(`/auth/${mode}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(mode === 'register'
          ? { display_name: displayName, email, password }
          : { email, password }),
      })
      await onAuthenticated()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <main className="auth-page">
      <section className="auth-card">
        <Link className="brand auth-brand" to="/"><span className="brand-icon"><BarChart3 /></span><span><strong>HireLens</strong><small>PRIVATE CAREER WORKSPACE</small></span></Link>
        <p className="kicker">{mode === 'register' ? 'CREATE YOUR ACCOUNT' : 'WELCOME BACK'}</p>
        <h1>{mode === 'register' ? 'Set up your workspace' : 'Sign in to HireLens'}</h1>
        <p className="auth-description">Your resumes, analysis history, and reports are private to your account.</p>
        {!setupComplete && <p className="legacy-claim-note"><ShieldCheck /> Your first account will receive existing local reports and uploads.</p>}
        <form className="account-form" onSubmit={submit}>
          {mode === 'register' && <label>Your name<input autoComplete="name" required maxLength={80} value={displayName} onChange={event => setDisplayName(event.target.value)} /></label>}
          <label>Email<input type="email" autoComplete="email" required maxLength={254} value={email} onChange={event => setEmail(event.target.value)} /></label>
          <label>Password<input type="password" autoComplete={mode === 'register' ? 'new-password' : 'current-password'} required minLength={mode === 'register' ? 12 : 1} maxLength={256} value={password} onChange={event => setPassword(event.target.value)} />{mode === 'register' && <small>Use at least 12 characters.</small>}</label>
          {error && <p className="inline-error" role="alert">{error}</p>}
          <button className="button primary" type="submit" disabled={busy}>{busy ? 'Please wait…' : mode === 'register' ? 'Create account' : 'Sign in'}<ArrowRight /></button>
        </form>
        <button className="auth-mode-toggle" type="button" onClick={() => { setError(''); setMode(mode === 'register' ? 'login' : 'register') }}>
          {mode === 'register' ? 'Already have an account? Sign in' : 'Need an account? Register'}
        </button>
      </section>
    </main>
  )
}

function Shell({ children, title }) {
  const auth = useContext(AuthContext)
  const [mobileOpen, setMobileOpen] = useState(false)
  const [authError, setAuthError] = useState('')
  const [theme, setTheme] = useState(() => (
    localStorage.getItem('hirelens-theme')
    || (window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light')
  ))
  useEffect(() => {
    document.documentElement.dataset.theme = theme
    localStorage.setItem('hirelens-theme', theme)
  }, [theme])
  return (
    <div className="shell">
      <aside className={mobileOpen ? 'sidebar is-open' : 'sidebar'}>
        <Link className="brand" to="/" onClick={() => setMobileOpen(false)}>
          <span className="brand-icon"><BarChart3 /></span>
          <span><strong>HireLens</strong><small>CAREER WORKSPACE</small></span>
        </Link>
        <nav className="primary-nav">
          <NavLink to="/" end onClick={() => setMobileOpen(false)}><LayoutDashboard />Overview</NavLink>
          <NavLink to="/analyze" onClick={() => setMobileOpen(false)}><BriefcaseBusiness />New analysis</NavLink>
          <NavLink to="/resumes" onClick={() => setMobileOpen(false)}><FolderOpen />Resume library</NavLink>
          <NavLink to="/history" onClick={() => setMobileOpen(false)}><HistoryIcon />Analysis history</NavLink>
        </nav>
        <div className="sidebar-footer">
          <NavLink to="/settings" onClick={() => setMobileOpen(false)}><ShieldCheck />Settings & privacy</NavLink>
          <div className="local-state"><span />Private workspace</div>
        </div>
        <button className="mobile-close" aria-label="Close navigation" onClick={() => setMobileOpen(false)}><X /></button>
      </aside>
      {mobileOpen && <button className="sidebar-backdrop" aria-label="Close navigation" onClick={() => setMobileOpen(false)} />}
      <main className="main">
        <header className="topbar">
          <button className="menu-button" aria-label="Open navigation" aria-expanded={mobileOpen} onClick={() => setMobileOpen(true)}><Menu /></button>
          <div className="breadcrumb"><span>Workspace</span><span aria-hidden="true">/</span><strong>{title || 'Overview'}</strong></div>
          <div className="topbar-actions">
            <button
              className="theme-toggle"
              aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} theme`}
              title={`Switch to ${theme === 'dark' ? 'light' : 'dark'} theme`}
              onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}
            >{theme === 'dark' ? <Sun /> : <Moon />}</button>
            <span className="topbar-divider" />
            <div className="user-mark" title={auth?.user?.email} aria-label={auth?.user?.display_name || 'Account'}>
              {(auth?.user?.display_name || 'HL').split(/\s+/).slice(0, 2).map(part => part[0]).join('').toUpperCase()}
            </div>
            <button className="sign-out-button" onClick={() => auth.logout().catch(err => setAuthError(err.message))}><LogOut /><span>Sign out</span></button>
          </div>
        </header>
        <div className="content">{authError && <p className="inline-error" role="alert">{authError}</p>}{children}</div>
      </main>
    </div>
  )
}

function Overview() {
  const [latest, setLatest] = useState(null)
  const [error, setError] = useState('')
  const [activityLoading, setActivityLoading] = useState(true)
  useEffect(() => {
    let active = true
    api('/analyses')
      .then(({ analyses }) => {
        if (active) {
          setLatest(analyses[0] || null)
          setActivityLoading(false)
        }
      })
      .catch(err => {
        if (active) {
          setError(err.message)
          setActivityLoading(false)
        }
      })
    return () => { active = false }
  }, [])
  return (
    <Shell title="Overview">
      <section className="welcome">
        <div>
          <p className="kicker">EVIDENCE-BASED CAREER TOOLS</p>
          <h1>Make your experience<br />clear to the right role.</h1>
          <p className="lead">Compare a resume with a specific job description, inspect the evidence behind every assessment, and decide what to strengthen.</p>
          <Link className="button primary" to="/analyze">Start a new analysis <ArrowRight /></Link>
        </div>
        <aside className="latest-card">
          <div className="latest-card-heading"><span className="latest-icon"><Clock3 /></span><span>RECENT ACTIVITY</span></div>
          {error ? <p className="latest-message">{error}</p> : activityLoading ? (
            <p className="latest-message" aria-live="polite">Loading recent activity…</p>
          ) : latest ? (
            <Link className="latest-analysis" to={`/results/${latest.id}`}>
              <span className="latest-score">{latest.evidence_coverage}<small>%</small></span>
              <span className="latest-copy"><strong>{latest.role_title || 'Target role'}</strong><small>Evidence coverage · View report</small></span>
              <ArrowRight />
            </Link>
          ) : (
            <div className="latest-empty"><strong>No analyses yet</strong><p>Your first report will appear here after analysis.</p></div>
          )}
        </aside>
      </section>
      <section className="overview-grid">
        <article><span className="feature-number">01</span><h3>Upload what you have</h3><p>PDF, DOCX, or pasted text. Extraction is validated and scanned PDFs are flagged honestly.</p></article>
        <article><span className="feature-number">02</span><h3>Review real evidence</h3><p>Every supported claim can be traced back to a resume section or page.</p></article>
        <article><span className="feature-number">03</span><h3>Improve with context</h3><p>Get concise, role-specific recommendations tied to the requirements and evidence.</p></article>
      </section>
      <div className="privacy-note"><ShieldCheck /><div><strong>Clear about your data</strong><p>Selected resume excerpts are sent to Gemini for analysis. Without a configured API key, analysis is unavailable; there is no demo fallback.</p></div></div>
    </Shell>
  )
}

function DocumentField({ kind, label, accept, text, setText, filename, setFilename, setMetadata, setDocumentId, setLoading }) {
  const [error, setError] = useState('')
  const inputRef = useRef(null)
  async function upload(event) {
    const file = event.target.files?.[0]
    if (!file) return
    setLoading(true)
    setError('')
    const form = new FormData()
    form.append('file', file)
    form.append('document_type', kind === '01' ? 'resume' : 'job_description')
    try {
      const data = await api('/documents/upload', { method: 'POST', body: form })
      setText(data.text)
      setFilename(data.filename)
      setMetadata?.(data.metadata)
      setDocumentId?.(data.document_id)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }
  return (
    <section className="document-field">
      <div className="field-heading">
        <div><span>{kind}</span><h2>{label}</h2></div>
        <div className="document-field-actions">
          {kind === '01' && <Link className="text-button" to="/resumes">Choose saved resume</Link>}
          {filename && <button className="text-button" onClick={() => { setText(''); setFilename(''); setMetadata?.({}); setDocumentId?.(''); if (inputRef.current) inputRef.current.value = '' }}>Remove</button>}
        </div>
      </div>
      <label className={filename ? 'file-zone has-file' : 'file-zone'}>
        <input ref={inputRef} type="file" accept={accept} onChange={upload} />
        {filename ? (
          <><span className="file-icon"><FileText /></span><div><strong>{filename}</strong><small>Ready for analysis</small></div><Check className="file-check" /></>
        ) : (
          <><span className="file-icon"><Upload /></span><div><strong>Choose a file</strong><small>{accept.replaceAll(',', ', ')} · 10 MB maximum</small></div></>
        )}
      </label>
      {kind === '02' && (
        <div className="paste-box">
          <label htmlFor="jd-text">Or paste the job description</label>
          <textarea id="jd-text" value={text} onChange={(event) => { setText(event.target.value); setFilename(event.target.value ? 'Pasted job description' : ''); setDocumentId?.('') }} placeholder="Paste the role responsibilities, qualifications, and requirements…" />
          <div className="character-count">{text.length.toLocaleString()} characters</div>
        </div>
      )}
      {text && kind === '01' && <details className="text-preview"><summary>Review extracted text</summary><p>{text.slice(0, 4000)}</p></details>}
      {error && <p className="inline-error">{error}</p>}
    </section>
  )
}

function Analyze() {
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const selectedResumeId = searchParams.get('resume')
  const [resumeText, setResumeText] = useState('')
  const [resumeName, setResumeName] = useState('')
  const [resumeMetadata, setResumeMetadata] = useState({})
  const [resumeDocumentId, setResumeDocumentId] = useState('')
  const [jdText, setJdText] = useState('')
  const [jdName, setJdName] = useState('')
  const [jdDocumentId, setJdDocumentId] = useState('')
  const [loading, setLoading] = useState(Boolean(selectedResumeId))
  const [error, setError] = useState('')

  useEffect(() => {
    if (!selectedResumeId) return
    let active = true
    api(`/resumes/${encodeURIComponent(selectedResumeId)}`)
      .then(document => {
        if (!active) return
        setResumeText(document.extracted_text)
        setResumeName(document.filename)
        setResumeMetadata(document.metadata || {})
        setResumeDocumentId(document.id)
        setError('')
      })
      .catch(err => { if (active) setError(err.message) })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [selectedResumeId])

  async function run() {
    if (!resumeText || !jdText) { setError('Add both a resume and a job description.'); return }
    setLoading(true); setError('')
    try {
      const result = await api('/analyses', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          resume_text: resumeText, resume_filename: resumeName, resume_metadata: resumeMetadata,
          resume_document_id: resumeDocumentId, jd_text: jdText, jd_filename: jdName, jd_document_id: jdDocumentId,
        }),
      })
      navigate(`/results/${result.analysis_id}`)
    } catch (err) { setError(err.message) } finally { setLoading(false) }
  }

  return (
    <Shell title="New analysis">
      <div className="page-header"><div><p className="kicker">NEW ANALYSIS</p><h1>Match documents</h1></div><button className="button secondary" onClick={() => navigate('/history')}><HistoryIcon />View history</button></div>
      <div className="analysis-layout">
        <div className="document-stack">
          <DocumentField kind="01" label="Resume" accept=".pdf,.docx" text={resumeText} setText={setResumeText} filename={resumeName} setFilename={setResumeName} setMetadata={setResumeMetadata} setDocumentId={setResumeDocumentId} setLoading={setLoading} />
          <DocumentField kind="02" label="Job description" accept=".pdf,.docx,.txt" text={jdText} setText={setJdText} filename={jdName} setFilename={setJdName} setDocumentId={setJdDocumentId} setLoading={setLoading} />
        </div>
        <aside className="run-panel">
          <p className="kicker">ANALYSIS METHOD</p>
          <h2>Evidence before conclusion</h2>
          <ul>
            <li><span>1</span><div><strong>Extract</strong><p>Preserve document structure and source references.</p></div></li>
            <li><span>2</span><div><strong>Retrieve</strong><p>Find resume passages relevant to each requirement.</p></div></li>
            <li><span>3</span><div><strong>Review</strong><p>Classify only what the evidence can support.</p></div></li>
          </ul>
          <div className="method-note"><ShieldCheck /><p><strong>Transparent mode</strong><br />“Not found” means no evidence was retrieved, not that you do not possess the skill.</p></div>
          {error && <p className="inline-error">{error}</p>}
          <button className="button primary run-button" onClick={run} disabled={loading}>{loading ? 'Analyzing documents…' : 'Run analysis'}<ArrowRight /></button>
        </aside>
      </div>
    </Shell>
  )
}

function EvidenceReferences({ evidence, label = 'View cited resume evidence' }) {
  if (!evidence?.length) return null
  return (
    <details className="source-details">
      <summary>{label} <span>{evidence.length}</span></summary>
      <div className="source-list">
        {evidence.map((item, index) => (
          <article className="source-quote" key={`${item.citation_id || 'source'}-${index}`}>
            <div className="source-meta"><FileText /><span>{item.filename || 'Resume excerpt'}{item.page ? ` · page ${item.page}` : ''}{item.section ? ` · ${item.section}` : ''}</span></div>
            <blockquote>{item.quote}</blockquote>
          </article>
        ))}
      </div>
    </details>
  )
}

function RequirementTable({
  requirements = [],
  statusFilter = 'all',
  categoryFilter = 'all',
  onStatusFilterChange,
  onCategoryFilterChange,
}) {
  const [selected, setSelected] = useState(null)
  const closeButtonRef = useRef(null)
  const counts = useMemo(() => ({
    all: requirements.length,
    supported: requirements.filter(r => r.status === 'supported').length,
    partial: requirements.filter(r => r.status === 'partial').length,
    not_found: requirements.filter(r => r.status === 'not_found').length,
    uncertain: requirements.filter(r => r.status === 'uncertain').length,
  }), [requirements])
  const categoryCounts = useMemo(() => ({
    all: requirements.length,
    required: requirements.filter(r => r.category === 'required').length,
    preferred: requirements.filter(r => r.category === 'preferred').length,
    unknown: requirements.filter(r => r.category === 'unknown').length,
  }), [requirements])
  const visible = requirements.filter(item => (
    (statusFilter === 'all' || item.status === statusFilter)
    && (categoryFilter === 'all' || item.category === categoryFilter)
  ))
  const selectedEvidence = selected?.evidence_sources?.length
    ? selected.evidence_sources
    : (selected?.evidence || []).map((quote, index) => ({
      citation_id: selected.citation_ids?.[index],
      quote,
    }))
  useEffect(() => {
    if (!selected) return undefined
    const previousFocus = document.activeElement
    closeButtonRef.current?.focus()
    function closeOnEscape(event) {
      if (event.key === 'Escape') setSelected(null)
    }
    window.addEventListener('keydown', closeOnEscape)
    return () => {
      window.removeEventListener('keydown', closeOnEscape)
      previousFocus?.focus?.()
    }
  }, [selected])
  return (
    <>
      <section className="requirements-section">
        <div className="section-heading"><div><p className="kicker">ROLE REQUIREMENTS</p><h2>Evidence by requirement</h2><p className="section-description">Open a requirement to inspect the exact resume passage used.</p></div></div>
        <div className="filter-group" aria-label="Filter by evidence status">
          <span>Status</span>
          <div className="filter-row">
          {[['all','All'],['supported','Supported'],['partial','Partial'],['not_found','No evidence'],['uncertain','Uncertain']].map(([key,label]) => (
            <button key={key} type="button" className={statusFilter === key ? 'filter active' : 'filter'} aria-pressed={statusFilter === key} onClick={() => onStatusFilterChange?.(key)}>{label}<span>{counts[key]}</span></button>
          ))}
          </div>
        </div>
        <div className="filter-group" aria-label="Filter by requirement type">
          <span>Requirement type</span>
          <div className="filter-row">
          {[['all','All types'],['required','Required'],['preferred','Preferred'],['unknown','Unclassified']].map(([key,label]) => (
            <button key={key} type="button" className={categoryFilter === key ? 'filter active' : 'filter'} aria-pressed={categoryFilter === key} onClick={() => onCategoryFilterChange?.(key)}>{label}<span>{categoryCounts[key]}</span></button>
          ))}
          </div>
        </div>
        {(statusFilter !== 'all' || categoryFilter !== 'all') && <button className="clear-filters" type="button" onClick={() => { onStatusFilterChange?.('all'); onCategoryFilterChange?.('all') }}>Clear filters</button>}
        <div className="requirement-table">
          {visible.map((item, index) => (
            <button className="requirement-line" key={item.requirement_id || `${item.requirement}-${index}`} aria-label={`Review evidence for ${item.requirement}`} onClick={() => setSelected(item)}>
              <span className={`status-icon ${item.status}`}>{item.status === 'supported' ? <Check /> : item.status === 'partial' ? '½' : item.status === 'uncertain' ? '?' : '—'}</span>
              <div className="requirement-copy"><strong>{item.requirement}</strong><p>{item.explanation}</p></div>
              <span className={`category ${item.category}`}>{item.category === 'unknown' ? 'Unclassified' : item.category}</span>
              <ArrowRight className="line-arrow" />
            </button>
          ))}
          {!visible.length && <div className="table-empty">No requirements in this view.</div>}
        </div>
      </section>
      {selected && (
        <div className="drawer-layer" onMouseDown={() => setSelected(null)}>
          <aside
            className="evidence-drawer"
            role="dialog"
            aria-modal="true"
            aria-labelledby="evidence-title"
            onMouseDown={event => event.stopPropagation()}
            onKeyDown={event => {
              if (event.key !== 'Tab') return
              const focusable = [...event.currentTarget.querySelectorAll('button:not([disabled]), summary, a[href]')]
              const first = focusable[0]
              const last = focusable[focusable.length - 1]
              if (event.shiftKey && document.activeElement === first) {
                event.preventDefault()
                last?.focus()
              } else if (!event.shiftKey && document.activeElement === last) {
                event.preventDefault()
                first?.focus()
              }
            }}
          >
            <div className="drawer-head"><div><p className="kicker">EVIDENCE REVIEW</p><h2 id="evidence-title">{selected.requirement}</h2></div><button ref={closeButtonRef} aria-label="Close evidence review" onClick={() => setSelected(null)}><X /></button></div>
            <span className={`status-pill ${selected.status}`}>{selected.status.replace('_', ' ')}</span>
            <p className="drawer-explanation">{selected.explanation}</p>
            {selectedEvidence.length ? (
              <EvidenceReferences evidence={selectedEvidence} label="Cited resume evidence" />
            ) : <div className="no-evidence"><CircleHelp /><strong>No relevant resume passage retrieved</strong><p>This is not a statement that the skill is absent from the candidate’s experience.</p></div>}
          </aside>
        </div>
      )}
    </>
  )
}

const STATUS_SERIES = [
  { key: 'supported', label: 'Supported', color: '#397f63' },
  { key: 'partial', label: 'Partial', color: '#b38239' },
  { key: 'not_found', label: 'No evidence', color: '#b35f65' },
  { key: 'uncertain', label: 'Uncertain', color: '#7d8ba0' },
]

function EvidenceCoverageDashboard({
  data,
  requirements,
  statusCounts,
  distribution,
  categoryCoverage,
  recommendations,
  onFilter,
  onOpenImprovements,
}) {
  const evaluatedCount = requirements.filter(item => (
    ['supported', 'partial', 'not_found'].includes(item.status)
  )).length
  const score = data.evidence_coverage
  const hasScore = evaluatedCount > 0 && typeof score === 'number' && Number.isFinite(score)
  const scoreValue = hasScore ? Math.max(0, Math.min(100, score)) : 0
  const strengths = data.strengths || []
  const criticalGaps = requirements.filter(item => (
    ['partial', 'not_found'].includes(item.status)
  )).slice(0, 4)

  return (
    <div className="dashboard">
      <div className="dashboard-top">
        <article className="match-score-card">
          <div className="dashboard-card-label"><span>RESUME–ROLE MATCH</span><span>Evidence coverage</span></div>
          <div className="match-score-value">{hasScore ? <>{scoreValue.toFixed(scoreValue % 1 ? 1 : 0)}<small>%</small></> : '—'}</div>
          <div className="score-progress" role="progressbar" aria-label="Evidence coverage" aria-valuemin={0} aria-valuemax={100} aria-valuenow={hasScore ? scoreValue : undefined}>
            <span style={{ width: `${scoreValue}%` }} />
          </div>
          <p>{hasScore ? `Weighted evidence from ${evaluatedCount} evaluated criteria.` : 'No criteria could be scored from this analysis.'}</p>
        </article>
        <section className="category-coverage-card" aria-label="Required and preferred coverage">
          <div className="dashboard-card-heading"><div><p className="kicker">CRITERIA COVERAGE</p><h2>Required & preferred</h2></div></div>
          {[
            { label: 'Required', value: data.mandatory_coverage, count: data.mandatory_evaluated_requirements, category: 'required' },
            { label: 'Preferred', value: data.preferred_coverage, count: data.preferred_evaluated_requirements, category: 'preferred' },
          ].map(item => (
            <button
              className="category-coverage-row"
              type="button"
              key={item.category}
              onClick={() => onFilter('all', item.category)}
              aria-label={`Filter ${item.label.toLowerCase()} criteria`}
            >
              <span>{item.label}</span>
              <span className="category-coverage-meter"><span style={{ width: `${item.value ?? 0}%` }} /></span>
              <strong>{item.value == null ? '—' : `${item.value}%`}</strong>
              <small>{item.count || 0} evaluated</small>
            </button>
          ))}
        </section>
      </div>

      <div className="dashboard-stats" aria-label="Requirement assessment counts">
        {STATUS_SERIES.map(item => (
          <button className={`dashboard-stat ${item.key}`} type="button" key={item.key} onClick={() => onFilter(item.key, 'all')}>
            <span className="stat-label"><span />{item.label}</span>
            <strong>{statusCounts[item.key]}</strong>
            <small>{item.key === 'not_found' ? 'No resume evidence' : item.key === 'uncertain' ? 'Excluded from score' : 'Criteria'}</small>
          </button>
        ))}
      </div>

      <Suspense fallback={<div className="charts-loading" aria-live="polite">Loading data visualizations…</div>}>
        <EvidenceCharts
          distribution={distribution}
          statusSeries={STATUS_SERIES}
          statusCounts={statusCounts}
          categoryCoverage={categoryCoverage}
          totalRequirements={requirements.length}
          onFilter={onFilter}
        />
      </Suspense>

      <section className="executive-card dashboard-summary">
        <div className="executive-icon"><Sparkles /></div>
        <div><p className="kicker">AI EXECUTIVE SUMMARY</p><p className="executive-summary">{data.executive_summary || 'No summary is available for this report.'}</p>
          <EvidenceReferences evidence={data.executive_summary_evidence} label="Review summary sources" />
        </div>
      </section>

      <div className="dashboard-highlights">
        <section className="dashboard-list-card">
          <div className="dashboard-card-heading"><div><p className="kicker">EVIDENCE-BACKED</p><h2>Top strengths</h2></div><span className="list-count">{strengths.length}</span></div>
          {strengths.length ? strengths.slice(0, 4).map((item, index) => (
            <article className="dashboard-highlight" key={`${item.claim}-${index}`}>
              <span className="highlight-marker supported"><Check /></span>
              <div><strong>{item.claim}</strong><EvidenceReferences evidence={item.evidence} label="View source" /></div>
            </article>
          )) : <p className="dashboard-empty-copy">No strengths were supported by retrieved resume evidence.</p>}
        </section>
        <section className="dashboard-list-card">
          <div className="dashboard-card-heading"><div><p className="kicker">REVIEW NEXT</p><h2>Critical gaps</h2></div><span className="list-count">{criticalGaps.length}</span></div>
          {criticalGaps.length ? criticalGaps.map((item, index) => (
            <button className="dashboard-highlight gap-highlight" type="button" key={item.requirement_id || `${item.requirement}-${index}`} onClick={() => onFilter(item.status, 'all')}>
              <span className={`highlight-marker ${item.status}`}>{item.status === 'partial' ? '½' : '—'}</span>
              <span className="highlight-copy"><strong>{item.requirement}</strong><small>{item.status === 'not_found' ? 'No evidence retrieved' : 'Partial evidence'}</small></span>
              <ArrowRight />
            </button>
          )) : <p className="dashboard-empty-copy">No partial or missing evidence was reported.</p>}
        </section>
      </div>

      <section className="dashboard-list-card priority-card">
        <div className="dashboard-card-heading">
          <div><p className="kicker">SUGGESTED NEXT STEPS</p><h2>Priority recommendations</h2></div>
          {recommendations.length > 3 && <button className="text-button" type="button" onClick={onOpenImprovements}>View all {recommendations.length}<ArrowRight /></button>}
        </div>
        {recommendations.length ? recommendations.slice(0, 3).map((item, index) => (
          <button className="priority-row" type="button" key={`${item.title}-${index}`} onClick={onOpenImprovements}>
            <span className={`priority ${item.priority}`}>{item.priority}</span>
            <strong>{item.title}</strong>
            <ArrowRight />
          </button>
        )) : <p className="dashboard-empty-copy">No recommendations were generated for this analysis.</p>}
      </section>

      <div className="score-disclaimer"><CircleHelp /><p><strong>Scoring method:</strong> overall evidence coverage is the average weighted score across evaluated requirements: supported = 1, partial = 0.5, no evidence found = 0. Uncertain criteria are excluded. This is an experimental evidence metric—not a hiring probability or an official ATS score.</p></div>
    </div>
  )
}

function Results() {
  const { id } = useParams()
  return <AnalysisResult key={id} id={id} />
}

function AnalysisResult({ id }) {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [activeTab, setActiveTab] = useState('overview')
  const [requirementStatusFilter, setRequirementStatusFilter] = useState('all')
  const [requirementCategoryFilter, setRequirementCategoryFilter] = useState('all')
  const [bulletImprovements, setBulletImprovements] = useState(null)
  const [bulletEdits, setBulletEdits] = useState({})
  const [bulletStatuses, setBulletStatuses] = useState({})
  const [editingBullet, setEditingBullet] = useState(null)
  const [editDraft, setEditDraft] = useState('')
  const [bulletLoading, setBulletLoading] = useState(false)
  const [bulletError, setBulletError] = useState('')
  const [bulletNotice, setBulletNotice] = useState('')
  const [generatedQuestions, setGeneratedQuestions] = useState(null)
  const [interviewLoading, setInterviewLoading] = useState(false)
  const [interviewError, setInterviewError] = useState('')
  const [interviewNotice, setInterviewNotice] = useState('')
  const [reportActionError, setReportActionError] = useState('')
  const [reportActionBusy, setReportActionBusy] = useState(false)
  const tabRefs = useRef([])
  useEffect(() => {
    let active = true
    api(`/analyses/${id}`)
      .then(result => { if (active) setData(result) })
      .catch(err => { if (active) setError(err.message) })
    return () => { active = false }
  }, [id])
  async function toggleSaved() {
    setReportActionBusy(true)
    setReportActionError('')
    try {
      const result = await api(`/analyses/${id}/saved`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ is_saved: !data.is_saved }),
      })
      setData(current => ({ ...current, is_saved: result.is_saved }))
    } catch (err) {
      setReportActionError(err.message)
    } finally {
      setReportActionBusy(false)
    }
  }
  async function exportPdf() {
    setReportActionBusy(true)
    setReportActionError('')
    try {
      const response = await fetch(`${API}/analyses/${id}/pdf`, { credentials: 'include' })
      if (!response.ok) {
        const result = await response.json()
        throw new Error(result.detail || 'Could not export this report')
      }
      const url = URL.createObjectURL(await response.blob())
      const link = document.createElement('a')
      link.href = url
      link.download = `HireLens-${id}.pdf`
      document.body.appendChild(link)
      link.click()
      link.remove()
      window.setTimeout(() => URL.revokeObjectURL(url), 1000)
    } catch (err) {
      setReportActionError(err.message)
    } finally {
      setReportActionBusy(false)
    }
  }
  if (error) return <Shell title="Analysis"><div className="error-state">{error}</div></Shell>
  if (!data) return <Shell title="Analysis"><div className="loading-state"><span className="loader" />Loading analysis</div></Shell>
  const requirements = data.requirements || []
  const statusCounts = Object.fromEntries(STATUS_SERIES.map(item => [
    item.key,
    requirements.filter(requirement => requirement.status === item.key).length,
  ]))
  const distribution = STATUS_SERIES
    .map(item => ({ ...item, count: statusCounts[item.key] }))
    .filter(item => item.count > 0)
  const categoryCoverage = [
    {
      label: 'Required',
      category: 'required',
      value: data.mandatory_coverage,
      evaluated: data.mandatory_evaluated_requirements || 0,
    },
    {
      label: 'Preferred',
      category: 'preferred',
      value: data.preferred_coverage,
      evaluated: data.preferred_evaluated_requirements || 0,
    },
  ].filter(item => item.value != null && item.evaluated > 0)
  const gaps = data.skill_gaps && !Array.isArray(data.skill_gaps) ? data.skill_gaps : {}
  const tabs = [
    { id: 'overview', label: 'Overview' },
    { id: 'requirements', label: 'Requirement match' },
    { id: 'skills', label: 'Skills & gaps' },
    { id: 'improvements', label: 'AI improvements' },
    { id: 'interview', label: 'Interview preparation' },
  ]
  function moveTab(event, index) {
    if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return
    event.preventDefault()
    const next = event.key === 'Home' ? 0
      : event.key === 'End' ? tabs.length - 1
        : (index + (event.key === 'ArrowRight' ? 1 : -1) + tabs.length) % tabs.length
    setActiveTab(tabs[next].id)
    tabRefs.current[next]?.focus()
  }
  const recommendations = (data.recommendations || (data.improvements || []).map(item => ({
    title: item.area,
    suggestion: item.suggestion,
    related_requirements: [],
    priority: 'medium',
    facts_to_verify: item.investigate ? [item.investigate] : [],
  }))).slice().sort((first, second) => (
    { high: 0, medium: 1, low: 2 }[first.priority] - { high: 0, medium: 1, low: 2 }[second.priority]
  ))
  const interviewQuestions = generatedQuestions ?? data.interview_questions ?? []
  function filterRequirements(status = 'all', category = 'all') {
    setRequirementStatusFilter(status)
    setRequirementCategoryFilter(category)
    setActiveTab('requirements')
  }
  async function generateBulletImprovements() {
    setBulletLoading(true)
    setBulletError('')
    setBulletNotice('')
    try {
      const result = await api(`/analyses/${id}/improvements`, { method: 'POST' })
      const improvements = result.improvements || []
      setBulletImprovements(improvements)
      setBulletEdits(Object.fromEntries(
        improvements.map(item => [item.id, item.suggested_bullet])
      ))
      setBulletStatuses({})
      setEditingBullet(null)
    } catch (err) {
      setBulletError(err.message)
    } finally {
      setBulletLoading(false)
    }
  }
  function setBulletStatus(improvementId, status) {
    setBulletStatuses(previous => ({ ...previous, [improvementId]: status }))
  }
  function beginBulletEdit(item) {
    setEditDraft(bulletEdits[item.id] || item.suggested_bullet)
    setEditingBullet(item.id)
    setBulletNotice('')
  }
  function saveBulletEdit(improvementId) {
    if (!editDraft.trim()) {
      setBulletError('An improved bullet cannot be empty.')
      return
    }
    setBulletEdits(previous => ({ ...previous, [improvementId]: editDraft.trim() }))
    setBulletStatus(improvementId, 'pending')
    setEditingBullet(null)
    setBulletError('')
    setBulletNotice('Edit saved. Accept it to include it in the export.')
  }
  async function copyBullet(improvementId) {
    try {
      await navigator.clipboard.writeText(bulletEdits[improvementId])
      setBulletError('')
      setBulletNotice('Improved bullet copied.')
    } catch {
      setBulletError('Clipboard access is unavailable. Select the bullet text and copy it manually.')
      setBulletNotice('')
    }
  }
  function exportAcceptedBullets() {
    const accepted = bulletImprovements.filter(item => bulletStatuses[item.id] === 'accepted')
    if (!accepted.length) return
    const content = accepted.map(item => bulletEdits[item.id]).join('\r\n')
    const file = new Blob([content], { type: 'text/plain;charset=utf-8' })
    const url = URL.createObjectURL(file)
    const link = document.createElement('a')
    link.href = url
    link.download = `hirelens-improved-bullets-${id.slice(0, 8)}.txt`
    document.body.appendChild(link)
    link.click()
    link.remove()
    window.setTimeout(() => URL.revokeObjectURL(url), 1000)
    setBulletNotice(`Download started for ${accepted.length} accepted bullet${accepted.length === 1 ? '' : 's'}.`)
  }
  const acceptedBulletCount = bulletImprovements
    ? bulletImprovements.filter(item => bulletStatuses[item.id] === 'accepted').length
    : 0
  async function generateInterviewQuestions() {
    setInterviewLoading(true)
    setInterviewError('')
    setInterviewNotice('')
    try {
      const result = await api(`/analyses/${id}/interview-questions`, { method: 'POST' })
      setGeneratedQuestions(result.interview_questions || [])
      setInterviewNotice(`${(result.interview_questions || []).length} role-specific questions generated.`)
    } catch (err) {
      setInterviewError(err.message)
    } finally {
      setInterviewLoading(false)
    }
  }
  return (
    <Shell title="Analysis report">
      <div className="report-header">
        <div className="report-heading"><Link className="back-link" to="/history"><ArrowLeft />Analysis history</Link><p className="kicker">RESUME ANALYSIS</p><h1>{data.role_title}</h1><p className="report-date">{data.model ? `Gemini analysis · ${data.model}` : 'Evidence coverage review'}</p></div>
        <div className="report-header-actions">
          <button className="button secondary" type="button" onClick={toggleSaved} disabled={reportActionBusy} aria-pressed={data.is_saved}>
            {data.is_saved ? <Check /> : <Save />}{data.is_saved ? 'Saved' : 'Save report'}
          </button>
          <button className="button secondary" type="button" onClick={exportPdf} disabled={reportActionBusy}><Download />Export PDF</button>
        </div>
      </div>
      {reportActionError && <p className="inline-error" role="alert">{reportActionError}</p>}
      <div className="report-tabs" role="tablist" aria-label="Analysis report sections">
        {tabs.map((tab, index) => (
          <button
            key={tab.id}
            id={`tab-${tab.id}`}
            ref={element => { tabRefs.current[index] = element }}
            type="button"
            role="tab"
            aria-selected={activeTab === tab.id}
            aria-controls={`panel-${tab.id}`}
            tabIndex={activeTab === tab.id ? 0 : -1}
            onClick={() => setActiveTab(tab.id)}
            onKeyDown={event => moveTab(event, index)}
          >{tab.label}</button>
        ))}
      </div>
      <section id="panel-overview" className="tab-panel" role="tabpanel" aria-labelledby="tab-overview" tabIndex={0} hidden={activeTab !== 'overview'}>
        {activeTab === 'overview' && (
          <EvidenceCoverageDashboard
            data={data}
            requirements={requirements}
            statusCounts={statusCounts}
            distribution={distribution}
            categoryCoverage={categoryCoverage}
            recommendations={recommendations}
            onFilter={filterRequirements}
            onOpenImprovements={() => setActiveTab('improvements')}
          />
        )}
      </section>
      <section id="panel-requirements" className="tab-panel" role="tabpanel" aria-labelledby="tab-requirements" tabIndex={0} hidden={activeTab !== 'requirements'}>
        <RequirementTable
          requirements={requirements}
          statusFilter={requirementStatusFilter}
          categoryFilter={requirementCategoryFilter}
          onStatusFilterChange={setRequirementStatusFilter}
          onCategoryFilterChange={setRequirementCategoryFilter}
        />
      </section>
      <section id="panel-skills" className="tab-panel" role="tabpanel" aria-labelledby="tab-skills" tabIndex={0} hidden={activeTab !== 'skills'}>
        <div className="tab-heading"><p className="kicker">EVIDENCE MAP</p><h2>Skills & gaps</h2><p>“No evidence” means no relevant passage was found in the resume excerpts. It does not mean you lack the skill.</p></div>
        <div className="skill-columns">
          {[
            ['supported', 'Supported evidence', 'supported'],
            ['partial', 'Partial evidence', 'partial'],
            ['missing', 'No evidence found', 'not_found'],
          ].map(([key, title, status]) => (
            <section className="skill-column" key={key}>
              <div className="skill-column-heading"><span className={`status-icon ${status}`}>{status === 'supported' ? <Check /> : status === 'partial' ? '½' : '—'}</span><h3>{title}</h3><span>{(gaps[key] || []).length}</span></div>
              {(gaps[key] || []).length ? <ul>{gaps[key].map((value, index) => <li key={`${value}-${index}`}>{value}</li>)}</ul> : <p className="empty-copy">Nothing in this category.</p>}
            </section>
          ))}
        </div>
        <section className="report-panel skills-detail">
          <div className="section-heading"><div><p className="kicker">TRANSFERABLE EXPERIENCE</p><h2>Related strengths</h2></div></div>
          {data.transferable_skills?.length ? data.transferable_skills.map((item, index) => (
            <article className="transfer-card" key={`${item.skill}-${index}`}><div><strong>{item.skill}</strong><p>{item.rationale}</p></div><EvidenceReferences evidence={item.evidence} /></article>
          )) : <p className="empty-copy">No transferable skills were identified from the retrieved evidence.</p>}
        </section>
      </section>
      <section id="panel-improvements" className="tab-panel" role="tabpanel" aria-labelledby="tab-improvements" tabIndex={0} hidden={activeTab !== 'improvements'}>
        <div className="tab-heading"><p className="kicker">NEXT STEPS</p><h2>AI improvements</h2><p>Review evidence-grounded suggestions and verify every detail against your actual experience before editing your resume.</p></div>
        <section className="bullet-improvements" aria-labelledby="bullet-improvements-title">
          <div className="bullet-section-heading">
            <div>
              <p className="kicker">RESUME BULLET WORKSHOP</p>
              <h3 id="bullet-improvements-title">Strengthen your experience bullets</h3>
              <p>Suggestions use only bullets found in this resume and requirements with supporting evidence. Review the wording and facts; accepted edits are available to export as a text file.</p>
            </div>
            <div className="bullet-section-actions">
              {acceptedBulletCount > 0 && (
                <button className="button secondary" type="button" onClick={exportAcceptedBullets}>
                  <Download />Export accepted ({acceptedBulletCount})
                </button>
              )}
              <button className="button primary" type="button" onClick={generateBulletImprovements} disabled={bulletLoading}>
                <Sparkles />{bulletLoading ? 'Generating…' : bulletImprovements === null ? 'Generate AI suggestions' : 'Generate again'}
              </button>
            </div>
          </div>
          <p className="bullet-session-note">Accept/reject choices and edits are kept for this page session; they are not saved to the analysis.</p>
          {bulletError && <p className="bullet-feedback error" role="alert">{bulletError}</p>}
          {bulletNotice && <p className="bullet-feedback" role="status">{bulletNotice}</p>}
          {bulletLoading && <div className="bullet-loading" role="status"><span className="loader" />Reviewing resume bullets against supported requirements…</div>}
          {bulletImprovements?.length > 0 && (
            <div className="bullet-improvement-list">
              {bulletImprovements.map((item, index) => {
                const status = bulletStatuses[item.id] || 'pending'
                const isEditing = editingBullet === item.id
                return (
                  <article className={`bullet-improvement-card ${status}`} key={item.id}>
                    <div className="bullet-card-heading">
                      <span className={`priority ${item.priority}`}>{item.priority} priority</span>
                      <span className={`bullet-review-status ${status}`}>{status === 'pending' ? 'Not reviewed' : status}</span>
                    </div>
                    <div className="bullet-comparison">
                      <div className="bullet-version original">
                        <span>Original bullet</span>
                        <blockquote>{item.original_bullet}</blockquote>
                      </div>
                      <div className="bullet-version improved">
                        <span>Suggested bullet</span>
                        {isEditing ? (
                          <textarea
                            value={editDraft}
                            onChange={event => setEditDraft(event.target.value)}
                            aria-label={`Edit suggested bullet ${index + 1}`}
                            rows={3}
                          />
                        ) : (
                          <blockquote>{bulletEdits[item.id]}</blockquote>
                        )}
                      </div>
                    </div>
                    <p className="bullet-explanation">{item.explanation}</p>
                    <div className="related-requirements">
                      <strong>Related requirement</strong>
                      <span>{item.related_requirement}</span>
                    </div>
                    {item.facts_to_verify?.length > 0 && (
                      <div className="verify-list">
                        <strong>Facts to verify</strong>
                        <ul>{item.facts_to_verify.map((fact, factIndex) => <li key={`${fact}-${factIndex}`}>{fact}</li>)}</ul>
                      </div>
                    )}
                    <div className="bullet-actions">
                      {isEditing ? (
                        <>
                          <button className="button primary" type="button" onClick={() => saveBulletEdit(item.id)} disabled={!editDraft.trim()}><Save />Save edit</button>
                          <button className="button secondary" type="button" onClick={() => setEditingBullet(null)}>Cancel</button>
                        </>
                      ) : (
                        <>
                          <button className="button secondary" type="button" onClick={() => setBulletStatus(item.id, 'accepted')} aria-pressed={status === 'accepted'}><Check />{status === 'accepted' ? 'Accepted' : 'Accept'}</button>
                          <button className="button secondary" type="button" onClick={() => setBulletStatus(item.id, 'rejected')} aria-pressed={status === 'rejected'}><X />{status === 'rejected' ? 'Rejected' : 'Reject'}</button>
                          <button className="button secondary" type="button" onClick={() => beginBulletEdit(item)}><Pencil />Edit</button>
                          <button className="button secondary" type="button" onClick={() => copyBullet(item.id)}><Copy />Copy</button>
                        </>
                      )}
                    </div>
                  </article>
                )
              })}
            </div>
          )}
          {bulletImprovements?.length === 0 && !bulletLoading && (
            <div className="bullet-empty"><Sparkles /><strong>No safely improvable bullets found</strong><p>No supported or partial requirement had a resume bullet that could be improved without adding unsupported facts.</p></div>
          )}
        </section>
        <div className="recommendation-list">
          {recommendations.length ? recommendations.map((item, index) => (
            <article className="recommendation-card" key={`${item.title}-${index}`}>
              <div className="recommendation-heading"><span className={`priority ${item.priority}`}>{item.priority} priority</span><span className="recommendation-index">{String(index + 1).padStart(2, '0')}</span></div>
              <h3>{item.title}</h3><p>{item.suggestion}</p>
              {item.related_requirements?.length > 0 && <div className="related-requirements"><strong>Related requirement{item.related_requirements.length > 1 ? 's' : ''}</strong>{item.related_requirements.map(requirement => <span key={requirement}>{requirement}</span>)}</div>}
              {item.facts_to_verify?.length > 0 && <div className="verify-list"><strong>Facts to verify</strong><ul>{item.facts_to_verify.map((fact, factIndex) => <li key={`${fact}-${factIndex}`}>{fact}</li>)}</ul></div>}
            </article>
          )) : <div className="empty-panel"><Sparkles /><h3>No recommendations available</h3><p>This report did not produce evidence-grounded resume improvements.</p></div>}
        </div>
      </section>
      <section id="panel-interview" className="tab-panel" role="tabpanel" aria-labelledby="tab-interview" tabIndex={0} hidden={activeTab !== 'interview'}>
        <div className="tab-heading"><p className="kicker">ROLE-SPECIFIC PRACTICE</p><h2>Interview preparation</h2><p>Generate technical and behavioral questions tied to this role’s requirements and the resume evidence in this report.</p></div>
        <section className="interview-workshop" aria-label="Interview question generation">
          <div className="interview-workshop-heading">
            <p>Questions for <strong>{data.role_title}</strong> use the analyzed requirements and cited resume passages. Missing-evidence topics are framed as hypothetical practice, not claimed experience.</p>
            <button className="button primary" type="button" onClick={generateInterviewQuestions} disabled={interviewLoading}>
              <Sparkles />{interviewLoading ? 'Generating questions…' : generatedQuestions === null ? 'Generate interview set' : 'Generate again'}
            </button>
          </div>
          <p className="interview-session-note">Generated questions are available for this report page session and are not saved to the analysis.</p>
          {interviewError && <p className="inline-error" role="alert">{interviewError}</p>}
          {interviewNotice && <p className="interview-feedback" role="status">{interviewNotice}</p>}
          {interviewLoading && <div className="interview-loading" role="status"><span className="loader" />Preparing questions from this role and resume…</div>}
          {interviewQuestions.length ? (
            <div className="interview-list">
              {interviewQuestions.map((item, index) => (
                typeof item === 'string' || !Array.isArray(item.suggested_answer_structure) ? (
                  <article className="interview-card legacy" key={`${item.question || item}-${index}`}>
                    <span>{String(index + 1).padStart(2, '0')}</span><div><strong>{typeof item === 'string' ? item : item.question}</strong>{typeof item === 'object' && item.hint && <p>{item.hint}</p>}</div>
                  </article>
                ) : (
                  <article className="interview-card structured" key={`${item.related_requirement_id || 'question'}-${index}`}>
                    <div className="interview-question-heading">
                      <div><span className={`interview-category ${item.category}`}>{item.category}</span><span className="interview-difficulty">{item.difficulty} difficulty</span></div>
                      <span className="interview-number">{String(index + 1).padStart(2, '0')}</span>
                    </div>
                    <h3>{item.question}</h3>
                    <div className="interview-related"><strong>Related requirement</strong><span>{item.related_requirement}</span></div>
                    <p className="interview-why"><strong>Why it matters</strong>{item.why_it_matters}</p>
                    <div className="interview-answer-structure">
                      <strong>Suggested answer structure</strong>
                      <ol>{item.suggested_answer_structure.map((step, stepIndex) => <li key={`${step}-${stepIndex}`}>{step}</li>)}</ol>
                    </div>
                    {item.key_technical_concepts?.length > 0 && (
                      <div className="interview-concepts"><strong>Key technical concepts</strong><div>{item.key_technical_concepts.map(concept => <span key={concept}>{concept}</span>)}</div></div>
                    )}
                    {item.evidence?.length > 0 && <EvidenceReferences evidence={item.evidence} label="Resume evidence informing this question" />}
                  </article>
                )
              ))}
            </div>
          ) : (
            <div className="empty-panel"><BriefcaseBusiness /><h3>{generatedQuestions === null ? 'Build a focused practice set' : 'No questions generated'}</h3><p>{generatedQuestions === null ? 'The set will be based on this report’s extracted requirements, evidence, and gaps.' : 'This analysis did not contain enough role-specific requirements to create questions.'}</p></div>
          )}
        </section>
      </section>
    </Shell>
  )
}

function ResumeLibrary() {
  const [items, setItems] = useState([])
  const [search, setSearch] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const query = new URLSearchParams()
      if (search.trim()) query.set('search', search.trim())
      setItems((await api(`/resumes?${query.toString()}`)).resumes)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [search])
  useEffect(() => {
    const timer = setTimeout(load, 180)
    return () => clearTimeout(timer)
  }, [load])
  async function remove(document) {
    if (!window.confirm(`Remove "${document.filename}" from your resume library? Existing reports will be retained.`)) return
    setError('')
    setNotice('')
    try {
      await api(`/resumes/${encodeURIComponent(document.id)}`, { method: 'DELETE' })
      setNotice('Resume removed from your library. Existing analysis reports are unchanged.')
      await load()
    } catch (err) {
      setError(err.message)
    }
  }
  return (
    <Shell title="Resume library">
      <div className="page-header"><div><p className="kicker">YOUR DOCUMENTS</p><h1>Resume library</h1></div><Link className="button primary" to="/analyze"><Upload />Add a resume</Link></div>
      <p className="library-intro">Keep resumes available for future analyses. Removing a resume does not remove its text from reports you already created.</p>
      <label className="list-search"><span>Search resumes</span><input type="search" value={search} onChange={event => setSearch(event.target.value)} placeholder="Search by filename…" /></label>
      {error && <p className="inline-error" role="alert">{error}</p>}
      {notice && <p className="form-notice" role="status">{notice}</p>}
      {loading ? <div className="loading-state"><span className="loader" />Loading resumes</div> : items.length ? (
        <section className="resume-library-list">
          {items.map(item => (
            <article className="resume-library-card" key={item.id}>
              <span className="library-file-icon"><FileText /></span>
              <div className="resume-library-copy"><strong>{item.filename}</strong><small>{item.extension.replace('.', '').toUpperCase()} · Added {new Date(item.created_at).toLocaleDateString()}</small></div>
              <div className="resume-library-actions">
                <Link className="button secondary" to={`/analyze?resume=${encodeURIComponent(item.id)}`}>Use for analysis<ArrowRight /></Link>
                <button className="icon-button danger" type="button" aria-label={`Remove ${item.filename}`} onClick={() => remove(item)}><Trash2 /></button>
              </div>
            </article>
          ))}
        </section>
      ) : (
        <div className="history-empty"><FolderOpen /><h2>{search ? 'No matching resumes' : 'Your library is empty'}</h2><p>{search ? 'Try another filename.' : 'Upload a resume during a new analysis to save it here for reuse.'}</p>{!search && <Link className="button primary" to="/analyze">Upload a resume</Link>}</div>
      )}
    </Shell>
  )
}

function History() {
  const [items, setItems] = useState([])
  const [search, setSearch] = useState('')
  const [savedOnly, setSavedOnly] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [busyId, setBusyId] = useState('')
  const navigate = useNavigate()
  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const query = new URLSearchParams()
      if (search.trim()) query.set('search', search.trim())
      if (savedOnly) query.set('saved_only', 'true')
      setItems((await api(`/analyses?${query.toString()}`)).analyses)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [search, savedOnly])
  useEffect(() => {
    const timer = setTimeout(load, 180)
    return () => clearTimeout(timer)
  }, [load])
  async function remove(id) {
    if (!window.confirm('Delete this report and its evidence index? Resumes in your library will remain.')) return
    try {
      await api(`/analyses/${id}`, { method: 'DELETE' })
      await load()
    } catch (err) {
      setError(err.message)
    }
  }
  async function toggleSaved(item) {
    setBusyId(item.id)
    setError('')
    try {
      await api(`/analyses/${item.id}/saved`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ is_saved: !item.is_saved }),
      })
      await load()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusyId('')
    }
  }
  async function reanalyze(item) {
    setBusyId(item.id)
    setError('')
    try {
      const result = await api(`/analyses/${item.id}/reanalyze`, { method: 'POST' })
      navigate(`/results/${result.analysis_id}`)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusyId('')
    }
  }
  return (
    <Shell title="Analysis history">
      <div className="page-header"><div><p className="kicker">WORKSPACE</p><h1>Analysis history</h1></div><Link className="button primary" to="/analyze">New analysis <ArrowRight /></Link></div>
      <div className="history-controls">
        <label className="list-search"><span>Search reports</span><input type="search" value={search} onChange={event => setSearch(event.target.value)} placeholder="Role or document filename…" /></label>
        <label className="saved-filter"><input type="checkbox" checked={savedOnly} onChange={event => setSavedOnly(event.target.checked)} />Saved reports only</label>
      </div>
      {error && <p className="inline-error">{error}</p>}
      <section className="history-table">
        <div className="history-head"><span>Role</span><span>Coverage</span><span>Date</span><span>Actions</span></div>
        {loading ? <div className="loading-state"><span className="loader" />Loading reports</div> : items.map(item => (
          <div className="history-line" key={item.id}>
            <Link to={`/results/${item.id}`}><span className="history-icon"><BriefcaseBusiness /></span><div><strong>{item.role_title || 'Target role'}</strong><small>{item.resume_filename || item.id.slice(0, 8)}</small></div></Link>
            <strong className="history-score">{item.evidence_coverage}%</strong>
            <time>{new Date(item.created_at).toLocaleDateString(undefined, { year:'numeric', month:'short', day:'numeric' })}</time>
            <div className="history-actions">
              <button type="button" title={item.is_saved ? 'Unsave report' : 'Save report'} aria-label={item.is_saved ? 'Unsave report' : 'Save report'} aria-pressed={item.is_saved} disabled={busyId === item.id} onClick={() => toggleSaved(item)}><Save /></button>
              <button type="button" title="Reanalyze" aria-label="Reanalyze" disabled={busyId === item.id} onClick={() => reanalyze(item)}><ArrowRight /></button>
              <button className="danger" type="button" title="Delete report" aria-label="Delete report" disabled={busyId === item.id} onClick={() => remove(item.id)}><Trash2 /></button>
            </div>
          </div>
        ))}
        {!loading && !items.length && <div className="history-empty"><Clock3 /><h2>{search || savedOnly ? 'No reports match these filters' : 'No analysis reports yet'}</h2><p>{search || savedOnly ? 'Adjust the search or saved-only filter.' : 'Your completed reports will appear here.'}</p>{!search && !savedOnly && <Link className="button primary" to="/analyze">Create analysis</Link>}</div>}
      </section>
    </Shell>
  )
}

function Settings() {
  const auth = useContext(AuthContext)
  const [status, setStatus] = useState(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [displayName, setDisplayName] = useState(auth.user.display_name)
  const [email, setEmail] = useState(auth.user.email)
  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [deletePassword, setDeletePassword] = useState('')
  const [busy, setBusy] = useState(false)
  useEffect(() => {
    api('/settings/status').then(setStatus).catch(err => setError(err.message))
  }, [])
  async function saveProfile(event) {
    event.preventDefault()
    setBusy(true); setError(''); setNotice('')
    try {
      await api('/auth/profile', {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ display_name: displayName, email }),
      })
      await auth.refresh()
      setNotice('Profile updated.')
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }
  async function savePassword(event) {
    event.preventDefault()
    setBusy(true); setError(''); setNotice('')
    try {
      await api('/auth/password', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
      })
      setCurrentPassword(''); setNewPassword('')
      setNotice('Password changed.')
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }
  async function deleteAccount(event) {
    event.preventDefault()
    if (!window.confirm(`Permanently delete the account ${auth.user.email}, its reports, and saved documents? This cannot be undone.`)) return
    setBusy(true); setError(''); setNotice('')
    try {
      await api('/auth/account', {
        method: 'DELETE',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ password: deletePassword }),
      })
      await auth.refresh()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <Shell title="Settings & privacy">
      <div className="page-header"><div><p className="kicker">WORKSPACE SETTINGS</p><h1>Settings & privacy</h1></div></div>
      {error && <p className="inline-error" role="alert">{error}</p>}
      {notice && <p className="form-notice" role="status">{notice}</p>}
      <div className="account-settings">
        <section className="account-settings-panel">
          <div className="account-section-heading"><div><p className="kicker">ACCOUNT PROFILE</p><h2>Personal details</h2></div></div>
          <form className="account-form settings-form" onSubmit={saveProfile}>
            <label>Name<input required maxLength={80} value={displayName} onChange={event => setDisplayName(event.target.value)} /></label>
            <label>Email<input type="email" required maxLength={254} value={email} onChange={event => setEmail(event.target.value)} /></label>
            <button className="button primary" type="submit" disabled={busy}>Save profile</button>
          </form>
        </section>
        <section className="account-settings-panel">
          <div className="account-section-heading"><div><p className="kicker">SECURITY</p><h2>Change password</h2></div></div>
          <form className="account-form settings-form" onSubmit={savePassword}>
            <label>Current password<input type="password" autoComplete="current-password" required value={currentPassword} onChange={event => setCurrentPassword(event.target.value)} /></label>
            <label>New password<input type="password" autoComplete="new-password" minLength={12} maxLength={256} required value={newPassword} onChange={event => setNewPassword(event.target.value)} /><small>Use at least 12 characters.</small></label>
            <button className="button secondary" type="submit" disabled={busy}>Update password</button>
          </form>
        </section>
        <section className="account-settings-panel danger-zone">
          <div className="account-section-heading"><div><p className="kicker">DATA CONTROL</p><h2>Delete account and data</h2></div></div>
          <p>Removes your reports, evidence indexes, saved documents, and account. This action is permanent.</p>
          <form className="account-form settings-form" onSubmit={deleteAccount}>
            <label>Confirm with your password<input type="password" autoComplete="current-password" required value={deletePassword} onChange={event => setDeletePassword(event.target.value)} /></label>
            <button className="button danger-button" type="submit" disabled={busy}>Delete account and data</button>
          </form>
        </section>
      </div>
      <div className="settings-grid">
        <section><p className="kicker">AI PROVIDER</p><h2>Gemini configuration</h2>{status ? <><div className={status.gemini_configured ? 'config-value configured' : 'config-value'}><span />{status.gemini_configured ? 'API key configured' : 'AI analysis unavailable'}</div><p>{status.gemini_configured ? `Using ${status.model}.` : 'Set GEMINI_API_KEY in backend/.env to enable structured Gemini analysis. Requests do not fall back to demo results.'}</p></> : !error && <p className="empty-copy" aria-live="polite">Checking provider configuration…</p>}</section>
        <section><p className="kicker">DOCUMENTS</p><h2>Private, account-scoped data</h2><p>Uploads and reports are private to your account. Gemini analysis sends selected resume excerpts to Google with provider-side storage disabled. Removing a report does not remove resumes from your library; deleting the account removes its saved records and files.</p></section>
        <section><p className="kicker">EMBEDDINGS</p><h2>{status?.embedding_model || 'all-MiniLM-L6-v2'}</h2><p>Semantic retrieval runs locally with sentence-transformers. Resume evidence is isolated per analysis.</p></section>
        <section><p className="kicker">SCORING</p><h2>Experimental coverage</h2><p>Supported = 1 point, partial = 0.5, not-found = 0, uncertain is excluded. This is not an ATS score or hiring probability.</p></section>
      </div>
    </Shell>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthGate>
        <Routes>
          <Route path="/" element={<Overview />} />
          <Route path="/analyze" element={<Analyze />} />
          <Route path="/resumes" element={<ResumeLibrary />} />
          <Route path="/results/:id" element={<Results />} />
          <Route path="/history" element={<History />} />
          <Route path="/settings" element={<Settings />} />
        </Routes>
      </AuthGate>
    </BrowserRouter>
  )
}
