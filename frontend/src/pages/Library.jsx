import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ArrowRight, Bookmark, BriefcaseBusiness, Clock3, FileText, FolderOpen, RotateCcw, Trash2, Upload } from 'lucide-react'
import { api } from '../workspace'
import Shell from '../components/Shell'

export function ResumeLibrary() {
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

export function History() {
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
    if (item.mode === 'gemini' && !window.confirm('Reanalyze with Gemini? This sends selected resume text and requirements to Google.')) return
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
    <Shell title="Report history">
      <div className="page-header"><div><p className="kicker">WORKSPACE</p><h1>Report history</h1></div><Link className="button primary" to="/analyze">New analysis <ArrowRight /></Link></div>
      <div className="history-controls">
        <label className="list-search"><span>Search reports</span><input type="search" value={search} onChange={event => setSearch(event.target.value)} placeholder="Role or document filename…" /></label>
        <label className="saved-filter"><input type="checkbox" checked={savedOnly} onChange={event => setSavedOnly(event.target.checked)} />Bookmarked only</label>
      </div>
      {error && <p className="inline-error">{error}</p>}
      <section className="history-table">
        <div className="history-head"><span>Role</span><span>Coverage</span><span>Date</span><span>Actions</span></div>
        {loading ? <div className="loading-state"><span className="loader" />Loading reports</div> : items.map(item => (
          <div className="history-line" key={item.id}>
            <Link to={`/results/${item.id}`}><span className="history-icon"><BriefcaseBusiness /></span><div><strong>{item.role_title || 'Target role'}</strong><small>{item.resume_filename || 'Pasted resume'}{item.legacy ? ' · Previous scoring' : ''}</small></div></Link>
            <strong className="history-score">{item.evidence_coverage}%</strong>
            <time>{new Date(item.created_at).toLocaleDateString(undefined, { year:'numeric', month:'short', day:'numeric' })}</time>
            <div className="history-actions">
              <button type="button" title={item.is_saved ? 'Remove bookmark' : 'Bookmark report'} aria-label={item.is_saved ? 'Remove bookmark' : 'Bookmark report'} aria-pressed={item.is_saved} disabled={busyId === item.id} onClick={() => toggleSaved(item)}><Bookmark /></button>
              <button type="button" title="Reanalyze" aria-label="Reanalyze" disabled={busyId === item.id} onClick={() => reanalyze(item)}><RotateCcw /></button>
              <button className="danger" type="button" title="Delete report" aria-label="Delete report" disabled={busyId === item.id} onClick={() => remove(item.id)}><Trash2 /></button>
            </div>
          </div>
        ))}
        {!loading && !items.length && <div className="history-empty"><Clock3 /><h2>{search || savedOnly ? 'No reports match these filters' : 'No analysis reports yet'}</h2><p>{search || savedOnly ? 'Adjust the search or saved-only filter.' : 'Your completed reports will appear here.'}</p>{!search && !savedOnly && <Link className="button primary" to="/analyze">Create analysis</Link>}</div>}
      </section>
    </Shell>
  )
}
