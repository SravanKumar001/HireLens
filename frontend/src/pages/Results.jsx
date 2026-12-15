import { useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, Bookmark, Check, Copy, Download, BriefcaseBusiness, Pencil, Save, Sparkles, X } from 'lucide-react'
import { api, API } from '../workspace'
import Shell from '../components/Shell'
import { EvidenceReferences, RequirementTable } from '../components/Evidence'
import EvidenceCoverageDashboard from '../components/Dashboard'
import { STATUS_SERIES } from '../comparison'

export default function Results() {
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
  const local = data.analysis_mode === 'local'
  const current = data.scoring_version === 2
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
      evaluated: current ? data.required_requirement_count : data.mandatory_evaluated_requirements || 0,
    },
    {
      label: 'Preferred',
      category: 'preferred',
      value: data.preferred_coverage,
      evaluated: current ? data.preferred_requirement_count : data.preferred_evaluated_requirements || 0,
    },
  ].filter(item => item.value != null && item.evaluated > 0)
  const tabs = [
    { id: 'overview', label: 'Overview' },
    { id: 'requirements', label: 'Evidence' },
    { id: 'skills', label: 'Skills & gaps' },
    { id: 'improvements', label: 'Resume edits' },
    { id: 'interview', label: 'Interview practice' },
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
        <div className="report-heading"><Link className="back-link" to="/history"><ArrowLeft />All reports</Link><h1>{data.role_title}</h1><p className="report-date">{local ? 'Local comparison' : data.model ? `Gemini · ${data.model}` : 'Previous report'}{data.resume_filename ? ` · ${data.resume_filename}` : ''}</p></div>
        <div className="report-header-actions">
          <button className="button secondary" type="button" onClick={toggleSaved} disabled={reportActionBusy} aria-pressed={data.is_saved}>
            {data.is_saved ? <Check /> : <Bookmark />}{data.is_saved ? 'Bookmarked' : 'Bookmark'}
          </button>
          <button className="button secondary" type="button" onClick={exportPdf} disabled={reportActionBusy}><Download />Export PDF</button>
        </div>
      </div>
      {data.notice && <p className="report-notice" role="status">{data.notice}</p>}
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
            ['uncertain', 'Needs review', 'uncertain'],
          ].map(([key, title, status]) => (
            <section className="skill-column" key={key}>
              <div className="skill-column-heading"><span className={`status-icon ${status}`}>{status === 'supported' ? <Check /> : status === 'partial' ? '½' : status === 'uncertain' ? '?' : '—'}</span><h3>{title}</h3><span>{statusCounts[status]}</span></div>
              {statusCounts[status] ? <ul>{requirements.filter(item => item.status === status).map((item, index) => <li key={item.requirement_id || index}>{item.requirement}</li>)}</ul> : <p className="empty-copy">Nothing in this category.</p>}
            </section>
          ))}
        </div>
        {!local && <section className="report-panel skills-detail">
          <div className="section-heading"><div><p className="kicker">TRANSFERABLE EXPERIENCE</p><h2>Related strengths</h2></div></div>
          {data.transferable_skills?.length ? data.transferable_skills.map((item, index) => (
            <article className="transfer-card" key={`${item.skill}-${index}`}><div><strong>{item.skill}</strong><p>{item.rationale}</p></div><EvidenceReferences evidence={item.evidence} /></article>
          )) : <p className="empty-copy">No transferable skills were identified from the retrieved evidence.</p>}
        </section>}
      </section>
      <section id="panel-improvements" className="tab-panel" role="tabpanel" aria-labelledby="tab-improvements" tabIndex={0} hidden={activeTab !== 'improvements'}>
        <div className="tab-heading"><p className="kicker">NEXT STEPS</p><h2>Resume edits</h2><p>Check every suggestion against your experience before updating your resume.</p></div>
        <section className="bullet-improvements" aria-labelledby="bullet-improvements-title">
          <div className="bullet-section-heading">
            <div>
              <p className="kicker">RESUME BULLET WORKSHOP</p>
              <h3 id="bullet-improvements-title">Strengthen your experience bullets</h3>
              <p>{local ? 'Local editing checks phrasing and punctuation in lines with relevant evidence.' : 'Suggestions use your original bullets and the requirements with supporting evidence.'} Export the edits you accept as a text file.</p>
            </div>
            <div className="bullet-section-actions">
              {acceptedBulletCount > 0 && (
                <button className="button secondary" type="button" onClick={exportAcceptedBullets}>
                  <Download />Export accepted ({acceptedBulletCount})
                </button>
              )}
              <button className="button primary" type="button" onClick={generateBulletImprovements} disabled={bulletLoading}>
                <Sparkles />{bulletLoading ? 'Generating…' : bulletImprovements === null ? local ? 'Check wording' : 'Suggest edits' : 'Generate again'}
              </button>
            </div>
          </div>
          <p className="bullet-session-note">Export accepted edits before leaving this report.</p>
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
            <div className="bullet-empty"><Sparkles /><strong>No wording changes suggested</strong><p>Check the recommendations below for relevant gaps.</p></div>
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
        <div className="tab-heading"><p className="kicker">ROLE-SPECIFIC PRACTICE</p><h2>Interview preparation</h2><p>Practice with questions tied to the requirements in this report.</p></div>
        <section className="interview-workshop" aria-label="Interview question generation">
          <div className="interview-workshop-heading">
            <p>Questions for <strong>{data.role_title}</strong> use the analyzed requirements and cited resume passages. Missing-evidence topics are framed as hypothetical practice, not claimed experience.</p>
            <button className="button primary" type="button" onClick={generateInterviewQuestions} disabled={interviewLoading}>
              <Sparkles />{interviewLoading ? 'Generating questions…' : generatedQuestions === null ? 'Generate interview set' : 'Generate again'}
            </button>
          </div>
          <p className="interview-session-note">Questions stay available while this report is open.</p>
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
