import { Suspense, lazy, useState } from 'react'
import { ArrowRight, Check, CircleHelp, FileSearch } from 'lucide-react'
import { EvidenceReferences } from './Evidence'
import { STATUS_SERIES } from '../comparison'

const EvidenceCharts = lazy(() => import('./EvidenceCharts'))

export default function EvidenceCoverageDashboard({
  data,
  requirements,
  statusCounts,
  distribution,
  categoryCoverage,
  recommendations,
  onFilter,
  onOpenImprovements,
}) {
  const [showCharts, setShowCharts] = useState(false)
  const evaluatedCount = requirements.filter(item => (
    ['supported', 'partial', 'not_found'].includes(item.status)
  )).length
  const score = data.evidence_coverage
  const current = data.scoring_version === 2
  const hasScore = (current ? requirements.length : evaluatedCount) > 0 && typeof score === 'number' && Number.isFinite(score)
  const scoreValue = hasScore ? Math.max(0, Math.min(100, score)) : 0
  const strengths = data.strengths || []
  const criticalGaps = requirements.filter(item => (
    ['partial', 'not_found', 'uncertain'].includes(item.status)
  )).sort((a, b) => Number(b.category === 'required') - Number(a.category === 'required')).slice(0, 4)

  return (
    <div className="dashboard">
      <div className="dashboard-top">
        <article className="match-score-card">
          <div className="dashboard-card-label"><span>Evidence coverage</span><span>{current ? 'All criteria' : 'Earlier scoring'}</span></div>
          <div className="match-score-value">{hasScore ? <>{scoreValue.toFixed(scoreValue % 1 ? 1 : 0)}<small>%</small></> : '—'}</div>
          <div className="score-progress" role="progressbar" aria-label="Evidence coverage" aria-valuemin={0} aria-valuemax={100} aria-valuenow={hasScore ? scoreValue : undefined}>
            <span style={{ width: `${scoreValue}%` }} />
          </div>
          <p>{current ? `${statusCounts.supported} direct and ${statusCounts.partial} partial matches across ${requirements.length} ${requirements.length === 1 ? 'criterion' : 'criteria'}.` : `${evaluatedCount} criteria scored. Earlier reports exclude uncertain criteria.`}</p>
        </article>
        <section className="category-coverage-card" aria-label="Required and preferred coverage">
          <div className="dashboard-card-heading"><div><p className="kicker">CRITERIA COVERAGE</p><h2>Required & preferred</h2></div></div>
          {[
            { label: 'Required', value: data.mandatory_coverage, count: current ? data.required_requirement_count : data.mandatory_evaluated_requirements, category: 'required' },
            { label: 'Preferred', value: data.preferred_coverage, count: current ? data.preferred_requirement_count : data.preferred_evaluated_requirements, category: 'preferred' },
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
              <small>{item.count || 0} {item.count === 1 ? 'criterion' : 'criteria'}</small>
            </button>
          ))}
        </section>
      </div>

      <div className="dashboard-stats" aria-label="Requirement assessment counts">
        {STATUS_SERIES.map(item => (
          <button className={`dashboard-stat ${item.key}`} type="button" key={item.key} onClick={() => onFilter(item.key, 'all')}>
            <span className="stat-label"><span />{item.label}</span>
            <strong>{statusCounts[item.key]}</strong>
            <small>{item.key === 'not_found' ? 'No resume evidence' : item.key === 'uncertain' ? 'Needs review' : statusCounts[item.key] === 1 ? 'Criterion' : 'Criteria'}</small>
          </button>
        ))}
      </div>

      <details className="charts-fold" onToggle={event => setShowCharts(event.currentTarget.open)}>
        <summary>View evidence charts and scoring</summary>
        {current && <p>Each direct match earns one point and each partial match earns half a point. Divide the total by all detected criteria, including missing and uncertain ones. The percentage measures evidence in this resume.</p>}
        {showCharts && <Suspense fallback={<div className="charts-loading" aria-live="polite">Loading data visualizations…</div>}>
        <EvidenceCharts
          distribution={distribution}
          statusSeries={STATUS_SERIES}
          statusCounts={statusCounts}
          categoryCoverage={categoryCoverage}
          totalRequirements={requirements.length}
          onFilter={onFilter}
        />
        </Suspense>}
      </details>

      <section className="executive-card dashboard-summary">
        <div className="executive-icon"><FileSearch /></div>
        <div><p className="kicker">{data.analysis_mode === 'local' ? 'LOCAL REVIEW' : 'REPORT SUMMARY'}</p><p className="executive-summary">{data.executive_summary || 'No summary is available for this report.'}</p>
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
          <div className="dashboard-card-heading"><div><p className="kicker">REVIEW NEXT</p><h2>Review first</h2></div><span className="list-count">{criticalGaps.length}</span></div>
          {criticalGaps.length ? criticalGaps.map((item, index) => (
            <button className="dashboard-highlight gap-highlight" type="button" key={item.requirement_id || `${item.requirement}-${index}`} onClick={() => onFilter(item.status, 'all')}>
              <span className={`highlight-marker ${item.status}`}>{item.status === 'partial' ? '½' : '—'}</span>
              <span className="highlight-copy"><strong>{item.requirement}</strong><small>{item.status === 'not_found' ? 'No evidence retrieved' : item.status === 'uncertain' ? 'Uncertain' : 'Partial evidence'}</small></span>
              <ArrowRight />
            </button>
          )) : <p className="dashboard-empty-copy">All criteria have a direct match.</p>}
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

      <div className="score-disclaimer"><CircleHelp /><p><strong>How scoring works</strong> · Direct matches earn one point and partial matches earn half. {current ? 'The score divides these points by all requirements, including uncertain ones.' : 'This older score excludes uncertain requirements. Run a new comparison to include them.'} Coverage measures evidence in your resume. It cannot predict hiring decisions.</p></div>
    </div>
  )
}
