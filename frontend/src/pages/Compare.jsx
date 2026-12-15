import { useEffect, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { ArrowRight, ChevronRight, CircleHelp, FileSearch, LockKeyhole, RotateCcw, ScrollText } from 'lucide-react'
import { api, post } from '../workspace'
import { buildPayload, emptyDocument, example } from '../comparison'
import Shell from '../components/Shell'
import DocumentInput from '../components/DocumentInput'

function CriteriaPreview({ text }) {
  const [preview, setPreview] = useState(null)
  useEffect(() => {
    if (!text.trim()) return
    const controller = new AbortController()
    const timer = setTimeout(() => {
      post('/requirements/preview', { jd_text: text }, controller.signal)
        .then(data => setPreview({ text, items: data.requirements }))
        .catch(err => { if (!controller.signal.aborted) setPreview({ text, error: err.message }) })
    }, 450)
    return () => { controller.abort(); clearTimeout(timer) }
  }, [text])
  if (!text.trim()) return null
  if (preview?.text !== text) return <p className="preview-note" role="status">Reading requirements…</p>
  if (preview.error) return <p className="inline-error" role="alert">{preview.error}</p>
  return (
    <details className="criteria-preview">
      <summary><FileSearch />Review {preview.items.length} detected {preview.items.length === 1 ? 'criterion' : 'criteria'}<ChevronRight /></summary>
      <p>Edit the job description above to correct anything missing. List individual skills on separate lines.</p>
      <ol>{preview.items.map(item => <li key={item.requirement_id}><span>{item.detail}</span><small>{item.category === 'unknown' ? 'Other' : item.category}</small></li>)}</ol>
    </details>
  )
}

export default function Compare() {
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const resumeId = params.get('resume')
  const [resume, setResume] = useState(emptyDocument)
  const [job, setJob] = useState(emptyDocument)
  const [title, setTitle] = useState('')
  const [mode, setMode] = useState('local')
  const [library, setLibrary] = useState([])
  const [reports, setReports] = useState([])
  const [configured, setConfigured] = useState(false)
  const [busy, setBusy] = useState(resumeId ? 'resume' : '')
  const [error, setError] = useState('')
  useEffect(() => {
    let active = true
    Promise.all([api('/resumes'), api('/analyses'), api('/settings/status')])
      .then(([docs, history, status]) => {
        if (!active) return
        setLibrary(docs.resumes)
        setReports(history.analyses.slice(0, 3))
        setConfigured(status.gemini_configured)
      })
      .catch(err => { if (active) setError(err.message) })
    return () => { active = false }
  }, [])
  useEffect(() => {
    if (!resumeId) return
    let active = true
    api('/resumes/' + encodeURIComponent(resumeId))
      .then(doc => {
        if (active) setResume({ text: doc.extracted_text, name: doc.filename, id: doc.id })
      })
      .catch(err => { if (active) setError(err.message) })
      .finally(() => { if (active) setBusy('') })
    return () => { active = false }
  }, [resumeId])

  function fill(sample) {
    if ((resume.text || job.text || title) && !window.confirm('Replace the current inputs? Saved documents and reports will stay in your account.')) return
    setError('')
    setTitle(sample?.title || '')
    setResume(sample?.resume || emptyDocument)
    setJob(sample?.job || emptyDocument)
    setMode('local')
  }

  async function run(event) {
    event.preventDefault()
    if (busy) return
    setError('')
    setBusy('analysis')
    try {
      const result = await post('/analyses', buildPayload(resume, job, title, mode))
      navigate('/results/' + result.analysis_id)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy('')
    }
  }

  return (
    <Shell title="Compare">
      <div className="compare-heading">
        <div><h1>Compare a resume</h1><p>Find the evidence for each job requirement and see where to add detail.</p></div>
        <div className="compare-tools">
          {(resume.text || job.text || title) && <button className="square" title="Clear inputs" aria-label="Clear inputs" disabled={!!busy} onClick={() => fill(null)}><RotateCcw /></button>}
          <button className="button secondary" disabled={!!busy} onClick={() => fill(example)}><ScrollText />Try an example</button>
        </div>
      </div>
      <form className="compare" onSubmit={run}>
        <label className="role-input">Role title<input value={title} disabled={!!busy} maxLength={120} onChange={e => setTitle(e.target.value)} placeholder="e.g. Software engineer intern" /><small>Optional</small></label>
        <div className="documents">
          <DocumentInput kind="resume" value={resume} onChange={setResume} library={library} disabled={!!busy} busy={busy} setBusy={setBusy} />
          <DocumentInput kind="job_description" value={job} onChange={setJob} disabled={!!busy} busy={busy} setBusy={setBusy} />
        </div>
        <CriteriaPreview text={job.text} />
        <div className="run-area">
          <div>
            <div className="mode-line">
              <div role="group" aria-label="Analysis mode" className="mode-switch">
                <button type="button" disabled={!!busy} aria-pressed={mode === 'local'} onClick={() => setMode('local')}>Local</button>
                <button type="button" disabled={!!busy || !configured} aria-pressed={mode === 'gemini'} onClick={() => setMode('gemini')}>Gemini</button>
              </div>
              {!configured && <Link className="setup-link" to="/settings"><CircleHelp />Enable Gemini</Link>}
            </div>
            <p><LockKeyhole />{mode === 'local' ? 'Matches words and skill aliases on this server.' : 'Sends requirements and selected resume passages to Google. Falls back to local matching on failure.'}</p>
          </div>
          <button className="button primary" disabled={!!busy}>{busy === 'analysis' ? 'Comparing…' : busy ? 'Reading file…' : 'Compare documents'}<ArrowRight /></button>
        </div>
        {error && <p className="inline-error" role="alert">{error}</p>}
      </form>
      <p className="storage-note">Your account stores uploaded files and the text used in each report. Edits here leave the original file unchanged.</p>
      {reports.length > 0 && <section className="recent">
        <div><h2>Recent reports</h2><Link to="/history">View all <ArrowRight /></Link></div>
        {reports.map(report => <Link key={report.id} to={'/results/' + report.id}>
          <strong>{report.role_title}</strong><span>{report.resume_filename || 'Resume'}</span>
          <time>{new Date(report.created_at).toLocaleDateString(undefined, { month: 'short', day: 'numeric' })}</time>
          <b>{report.evidence_coverage}%</b><ChevronRight />
        </Link>)}
      </section>}
    </Shell>
  )
}
