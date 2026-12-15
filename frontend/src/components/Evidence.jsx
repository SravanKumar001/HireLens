import { useEffect, useMemo, useRef, useState } from 'react'
import { ArrowRight, Check, CircleHelp, FileText, X } from 'lucide-react'

export function EvidenceReferences({ evidence, label = 'View cited resume evidence', expanded = false }) {
  if (!evidence?.length) return null
  return (
    <details className="source-details" open={expanded}>
      <summary>{label} <span>{evidence.length}</span></summary>
      <div className="source-list">
        {evidence.map((item, index) => (
          <article className="source-quote" key={`${item.citation_id || 'source'}-${index}`}>
            <div className="source-meta"><FileText /><span>{item.filename || 'Resume excerpt'}{item.page ? ` · page ${item.page}` : ''}{item.section && !item.page ? ` · ${item.section}` : ''}</span></div>
            <blockquote>{item.quote}</blockquote>
          </article>
        ))}
      </div>
    </details>
  )
}

export function RequirementTable({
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
            {selected.detail && selected.detail !== selected.requirement && <p>{selected.detail}</p>}
            <p className="drawer-explanation">{selected.explanation}</p>
            {selectedEvidence.length ? (
              <EvidenceReferences evidence={selectedEvidence} label="Cited resume evidence" expanded />
            ) : <div className="no-evidence"><CircleHelp /><strong>No relevant resume passage retrieved</strong><p>Add a specific example only if it reflects your experience.</p></div>}
          </aside>
        </div>
      )}
    </>
  )
}
