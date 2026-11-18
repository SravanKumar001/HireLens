import { useEffect, useMemo, useState } from 'react'
import { BrowserRouter, Link, NavLink, Route, Routes, useNavigate, useParams } from 'react-router-dom'
import {
  ArrowLeft, ArrowRight, BarChart3, BriefcaseBusiness, Check, ChevronDown,
  CircleHelp, Clock3, FileText, History as HistoryIcon, LayoutDashboard, Menu, Search,
  ShieldCheck, Sparkles, Trash2, Upload, X
} from 'lucide-react'
import './App.css'

const API = (import.meta.env.VITE_API_URL || '/api').replace(/\/$/, '')
async function api(path, options) {
  const response = await fetch(API + path, options)
  const data = await response.json()
  if (!response.ok) throw new Error(data.detail || 'Request failed')
  return data
}

function Shell({ children, title }) {
  const [mobileOpen, setMobileOpen] = useState(false)
  return (
    <div className="shell">
      <aside className={mobileOpen ? 'sidebar is-open' : 'sidebar'}>
        <Link className="brand" to="/" onClick={() => setMobileOpen(false)}>
          <span className="brand-icon"><BarChart3 /></span>
          <span>HireLens</span>
        </Link>
        <nav className="primary-nav">
          <NavLink to="/" end><LayoutDashboard />Overview</NavLink>
          <NavLink to="/analyze"><BriefcaseBusiness />New analysis</NavLink>
          <NavLink to="/history"><HistoryIcon />Analysis history</NavLink>
        </nav>
        <div className="sidebar-footer">
          <NavLink to="/settings"><CircleHelp />Settings & privacy</NavLink>
          <div className="local-state"><span />Local workspace</div>
        </div>
        <button className="mobile-close" onClick={() => setMobileOpen(false)}><X /></button>
      </aside>
      <main className="main">
        <header className="topbar">
          <button className="menu-button" onClick={() => setMobileOpen(true)}><Menu /></button>
          <div className="breadcrumb">{title || 'Workspace'}</div>
          <div className="topbar-actions">
            <button className="icon-button" aria-label="Search"><Search /></button>
            <div className="user-mark">HL</div>
          </div>
        </header>
        <div className="content">{children}</div>
      </main>
    </div>
  )
}

function Overview() {
  return (
    <Shell title="Overview">
      <section className="welcome">
        <div>
          <p className="kicker">CAREER WORKSPACE</p>
          <h1>Good work deserves<br />to be understood.</h1>
          <p className="lead">Compare your resume against a real role, trace every claim to evidence, and decide what to improve next.</p>
          <Link className="button primary" to="/analyze">Start a new analysis <ArrowRight /></Link>
        </div>
        <div className="sample-card" aria-label="Example analysis summary">
          <div className="sample-head"><span>Example match</span><span className="sample-status">Evidence review</span></div>
          <div className="sample-score"><strong>72</strong><span>coverage<br />score</span></div>
          <div className="sample-rows">
            <div><span className="dot green" /><p>Project delivery evidence</p><b>Strong</b></div>
            <div><span className="dot amber" /><p>Cloud operations experience</p><b>Partial</b></div>
            <div><span className="dot slate" /><p>Leadership scope</p><b>Review</b></div>
          </div>
        </div>
      </section>
      <section className="overview-grid">
        <article><span className="feature-number">01</span><h3>Upload what you have</h3><p>PDF, DOCX, or pasted text. Extraction is validated and scanned PDFs are flagged honestly.</p></article>
        <article><span className="feature-number">02</span><h3>Review real evidence</h3><p>Every supported claim can be traced back to a resume section or page.</p></article>
        <article><span className="feature-number">03</span><h3>Prepare precisely</h3><p>Get grounded improvement notes and interview prompts based on the specific role.</p></article>
      </section>
      <div className="privacy-note"><ShieldCheck /><div><strong>Private by default</strong><p>Gemini receives only selected excerpts when a key is configured. Local demo mode sends nothing externally.</p></div></div>
    </Shell>
  )
}

function DocumentField({ kind, label, note, accept, text, setText, filename, setFilename, setMetadata, setDocumentId, setLoading }) {
  const [error, setError] = useState('')
  async function upload(event) {
    const file = event.target.files?.[0]
    if (!file) return
    setLoading(true)
    setError('')
    const form = new FormData()
    form.append('file', file)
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
        {filename && <button className="text-button" onClick={() => { setText(kind === '02' ? '' : text); setFilename('') }}>Remove</button>}
      </div>
      <label className={filename ? 'file-zone has-file' : 'file-zone'}>
        <input type="file" accept={accept} onChange={upload} />
        {filename ? (
          <><span className="file-icon"><FileText /></span><div><strong>{filename}</strong><small>Ready for analysis</small></div><Check className="file-check" /></>
        ) : (
          <><span className="file-icon"><Upload /></span><div><strong>Choose a file</strong><small>{accept.replaceAll(',', ', ')} · 10 MB maximum</small></div></>
        )}
      </label>
      {kind === '02' && (
        <div className="paste-box">
          <label htmlFor="jd-text">Or paste the job description</label>
          <textarea id="jd-text" value={text} onChange={(event) => { setText(event.target.value); setFilename(event.target.value ? 'Pasted job description' : '') }} placeholder="Paste the role responsibilities, qualifications, and requirements…" />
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
  const [resumeText, setResumeText] = useState('')
  const [resumeName, setResumeName] = useState('')
  const [resumeMetadata, setResumeMetadata] = useState({})
  const [resumeDocumentId, setResumeDocumentId] = useState('')
  const [jdText, setJdText] = useState('')
  const [jdName, setJdName] = useState('')
  const [jdDocumentId, setJdDocumentId] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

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
          <DocumentField kind="01" label="Resume" note="Your latest resume" accept=".pdf,.docx" text={resumeText} setText={setResumeText} filename={resumeName} setFilename={setResumeName} setMetadata={setResumeMetadata} setDocumentId={setResumeDocumentId} setLoading={setLoading} />
          <DocumentField kind="02" label="Job description" note="The role you want" accept=".pdf,.docx,.txt" text={jdText} setText={setJdText} filename={jdName} setFilename={setJdName} setDocumentId={setJdDocumentId} setLoading={setLoading} />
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

function RequirementTable({ requirements }) {
  const [filter, setFilter] = useState('all')
  const [selected, setSelected] = useState(null)
  const counts = useMemo(() => ({
    all: requirements.length,
    supported: requirements.filter(r => r.status === 'supported').length,
    partial: requirements.filter(r => r.status === 'partial').length,
    not_found: requirements.filter(r => r.status === 'not_found').length,
  }), [requirements])
  const visible = filter === 'all' ? requirements : requirements.filter(r => r.status === filter)
  return (
    <>
      <section className="requirements-section">
        <div className="section-heading"><div><p className="kicker">ROLE REQUIREMENTS</p><h2>Requirement review</h2></div></div>
        <div className="filter-row">
          {[['all','All'],['supported','Supported'],['partial','Partial'],['not_found','No evidence']].map(([key,label]) => (
            <button key={key} className={filter === key ? 'filter active' : 'filter'} onClick={() => setFilter(key)}>{label}<span>{counts[key]}</span></button>
          ))}
        </div>
        <div className="requirement-table">
          {visible.map((item, index) => (
            <button className="requirement-line" key={`${item.requirement}-${index}`} onClick={() => setSelected(item)}>
              <span className={`status-icon ${item.status}`}>{item.status === 'supported' ? <Check /> : item.status === 'partial' ? '½' : '—'}</span>
              <div className="requirement-copy"><strong>{item.requirement}</strong><p>{item.explanation}</p></div>
              <span className={`category ${item.category}`}>{item.category}</span>
              <ArrowRight className="line-arrow" />
            </button>
          ))}
          {!visible.length && <div className="table-empty">No requirements in this view.</div>}
        </div>
      </section>
      {selected && (
        <div className="drawer-layer" onMouseDown={() => setSelected(null)}>
          <aside className="evidence-drawer" onMouseDown={event => event.stopPropagation()}>
            <div className="drawer-head"><div><p className="kicker">EVIDENCE REVIEW</p><h2>{selected.requirement}</h2></div><button onClick={() => setSelected(null)}><X /></button></div>
            <span className={`status-pill ${selected.status}`}>{selected.status.replace('_', ' ')}</span>
            <p className="drawer-explanation">{selected.explanation}</p>
            {selected.evidence.length ? selected.evidence.map((excerpt, index) => (
              <article className="evidence-card" key={index}>
                <div className="evidence-source"><FileText /><span>Cited resume evidence</span><code>{selected.citation_ids[index]?.slice(0, 12) || 'Citation unavailable'}</code></div>
                <blockquote>{excerpt}</blockquote>
              </article>
            )) : <div className="no-evidence"><Search /><strong>No relevant resume passage retrieved</strong><p>This is not a statement that the skill is absent from the candidate’s experience.</p></div>}
          </aside>
        </div>
      )}
    </>
  )
}

function Results() {
  const { id } = useParams()
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  useEffect(() => { api(`/analyses/${id}`).then(setData).catch(err => setError(err.message)) }, [id])
  if (error) return <Shell title="Analysis"><div className="error-state">{error}</div></Shell>
  if (!data) return <Shell title="Analysis"><div className="loading-state"><span className="loader" />Loading analysis</div></Shell>
  const gaps = data.skill_gaps && !Array.isArray(data.skill_gaps) ? data.skill_gaps : {}
  return (
    <Shell title="Analysis report">
      <div className="report-header">
        <div><Link className="back-link" to="/history"><ArrowLeft />Analysis history</Link><p className="kicker">{data.analysis_mode === 'gemini' ? 'GEMINI-GROUNDED REPORT' : 'LOCAL DETERMINISTIC REPORT'}</p><h1>{data.role_title}</h1><p className="report-date">Evidence coverage review</p></div>
        <div className="coverage-block"><strong>{data.evidence_coverage}%</strong><span>Evidence coverage</span></div>
      </div>
      <div className="summary-grid">
        <article><span className="summary-mark green" /><div><strong>{data.supported_requirements}</strong><p>Supported</p></div></article>
        <article><span className="summary-mark amber" /><div><strong>{data.partial_requirements}</strong><p>Partially supported</p></div></article>
        <article><span className="summary-mark red" /><div><strong>{data.missing_requirements}</strong><p>No evidence retrieved</p></div></article>
        <article><span className="summary-mark slate" /><div><strong>{data.uncertain_requirements}</strong><p>Could not evaluate</p></div></article>
      </div>
      <div className="score-disclaimer"><CircleHelp /><p><strong>About this score:</strong> supported evidence = 1, partial evidence = 0.5, and not-found evidence = 0. Uncertain items are excluded. This is an experimental coverage metric, not a hiring probability or ATS score.</p></div>
      <RequirementTable requirements={data.requirements} />
      <div className="report-columns">
        <section className="report-panel"><div className="section-heading"><div><p className="kicker">STRONGER PRESENTATION</p><h2>Review and improvement</h2></div></div>
          {data.improvements.map((item, index) => (
            <article className="improvement" key={index}><span>{String(index + 1).padStart(2, '0')}</span><div><strong>{item.area}</strong><p>{item.suggestion}</p><small>Verify: {item.investigate}</small></div></article>
          ))}
        </section>
        <section className="report-panel"><div className="section-heading"><div><p className="kicker">PRACTICE</p><h2>Interview preparation</h2></div></div>
          {data.interview_questions.slice(0, 8).map((item, index) => (
            <article className="interview-line" key={index}><span>{String(index + 1).padStart(2, '0')}</span><div><strong>{typeof item === 'string' ? item : item.question}</strong>{typeof item === 'object' && <p>{item.hint}</p>}</div></article>
          ))}
        </section>
      </div>
      <section className="gap-panel"><div><p className="kicker">SKILL GAP VIEW</p><h2>Evidence distribution</h2></div><div className="gap-columns">
        {['supported','partial','missing'].map(key => <div key={key}><h3>{key === 'missing' ? 'No evidence retrieved' : key}</h3>{(gaps[key] || []).slice(0, 6).map((value,index) => <p key={index}>{value}</p>)}</div>)}
      </div></section>
    </Shell>
  )
}

function History() {
  const [items, setItems] = useState([])
  const [error, setError] = useState('')
  async function load() { try { setItems((await api('/analyses')).analyses) } catch (err) { setError(err.message) } }
  useEffect(() => { load() }, [])
  async function remove(id) { if (!window.confirm('Delete this analysis and all of its evidence data?')) return; await api(`/analyses/${id}`, { method: 'DELETE' }); load() }
  return (
    <Shell title="Analysis history">
      <div className="page-header"><div><p className="kicker">WORKSPACE</p><h1>Analysis history</h1></div><Link className="button primary" to="/analyze">New analysis <ArrowRight /></Link></div>
      {error && <p className="inline-error">{error}</p>}
      <section className="history-table">
        <div className="history-head"><span>Role</span><span>Coverage</span><span>Date</span><span /></div>
        {items.map(item => (
          <div className="history-line" key={item.id}>
            <Link to={`/results/${item.id}`}><span className="history-icon"><BriefcaseBusiness /></span><div><strong>{item.role_title || 'Target role'}</strong><small>{item.id.slice(0, 8)}</small></div></Link>
            <strong className="history-score">{item.evidence_coverage}%</strong>
            <time>{new Date(item.created_at).toLocaleDateString(undefined, { year:'numeric', month:'short', day:'numeric' })}</time>
            <button onClick={() => remove(item.id)} aria-label="Delete analysis"><Trash2 /></button>
          </div>
        ))}
        {!items.length && <div className="history-empty"><Clock3 /><h2>No saved analyses</h2><p>Your completed reports will appear here.</p><Link className="button primary" to="/analyze">Create analysis</Link></div>}
      </section>
    </Shell>
  )
}

function Settings() {
  const [status, setStatus] = useState(null)
  useEffect(() => { api('/settings/status').then(setStatus).catch(() => setStatus({ gemini_configured:false, model:'Unavailable', embedding_model:'all-MiniLM-L6-v2' })) }, [])
  return (
    <Shell title="Settings & privacy">
      <div className="page-header"><div><p className="kicker">WORKSPACE SETTINGS</p><h1>Settings & privacy</h1></div></div>
      <div className="settings-grid">
        <section><p className="kicker">AI PROVIDER</p><h2>Gemini configuration</h2><div className={status?.gemini_configured ? 'config-value configured' : 'config-value'}><span />{status?.gemini_configured ? 'API key configured' : 'Deterministic demo mode'}</div><p>{status?.gemini_configured ? `Using ${status.model}.` : 'Set GEMINI_API_KEY in backend/.env to enable structured Gemini analysis.'}</p></section>
        <section><p className="kicker">DOCUMENTS</p><h2>Local privacy</h2><p>Uploads are stored locally. Gemini mode sends selected evidence excerpts to Google; demo mode sends nothing externally. Deleting an analysis removes its database record, vector collection, and uploaded files.</p></section>
        <section><p className="kicker">EMBEDDINGS</p><h2>{status?.embedding_model || 'all-MiniLM-L6-v2'}</h2><p>Semantic retrieval runs locally with sentence-transformers. Resume evidence is isolated per analysis.</p></section>
        <section><p className="kicker">SCORING</p><h2>Experimental coverage</h2><p>Supported = 1 point, partial = 0.5, not-found = 0, uncertain is excluded. This is not an ATS score or hiring probability.</p></section>
      </div>
    </Shell>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Overview />} />
        <Route path="/analyze" element={<Analyze />} />
        <Route path="/results/:id" element={<Results />} />
        <Route path="/history" element={<History />} />
        <Route path="/settings" element={<Settings />} />
      </Routes>
    </BrowserRouter>
  )
}
