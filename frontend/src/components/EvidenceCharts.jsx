import {
  Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer,
  Tooltip, XAxis, YAxis
} from 'recharts'

export default function EvidenceCharts({
  distribution,
  statusSeries,
  statusCounts,
  categoryCoverage,
  totalRequirements,
  onFilter,
}) {
  return (
    <div className="dashboard-charts">
      <section className="chart-card">
        <div className="dashboard-card-heading">
          <div><p className="kicker">ASSESSMENT BREAKDOWN</p><h2>Evidence distribution</h2></div>
          <span className="chart-hint">Use the legend to filter</span>
        </div>
        {distribution.length ? (
          <div className="distribution-layout">
            <div className="donut-chart">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart accessibilityLayer>
                  <Pie
                    data={distribution}
                    dataKey="count"
                    nameKey="label"
                    innerRadius={62}
                    outerRadius={88}
                    paddingAngle={2}
                    stroke="var(--surface)"
                    isAnimationActive={false}
                  >
                    {distribution.map(item => (
                      <Cell
                        key={item.key}
                        fill={item.color}
                      />
                    ))}
                  </Pie>
                  <Tooltip
                    formatter={(value, _name, item) => [`${value} criteria`, item.payload.label]}
                    contentStyle={{ background: 'var(--surface)', borderColor: 'var(--line)', borderRadius: 9, color: 'var(--ink)' }}
                  />
                </PieChart>
              </ResponsiveContainer>
              <div className="donut-center" aria-hidden="true"><strong>{totalRequirements}</strong><span>total criteria</span></div>
            </div>
            <div className="chart-legend">
              {statusSeries.map(item => (
                <button type="button" key={item.key} onClick={() => onFilter(item.key, 'all')}>
                  <span className="legend-dot" style={{ background: item.color }} />
                  <span>{item.label}</span><strong>{statusCounts[item.key]}</strong>
                </button>
              ))}
            </div>
          </div>
        ) : <div className="chart-empty">No extracted criteria are available to chart.</div>}
      </section>

      <section className="chart-card">
        <div className="dashboard-card-heading">
          <div><p className="kicker">ROLE PRIORITY</p><h2>Required vs preferred</h2></div>
          <span className="chart-hint">Select a bar to filter</span>
        </div>
        {categoryCoverage.length ? (
          <>
            <div className="coverage-bar-chart">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={categoryCoverage} layout="vertical" margin={{ top: 8, right: 12, bottom: 0, left: 0 }}>
                  <CartesianGrid stroke="var(--line)" strokeDasharray="3 3" horizontal={false} />
                  <XAxis type="number" domain={[0, 100]} ticks={[0, 25, 50, 75, 100]} tickFormatter={value => `${value}%`} stroke="var(--faint)" tick={{ fontSize: 9 }} />
                  <YAxis type="category" dataKey="label" width={62} stroke="var(--faint)" tick={{ fontSize: 10 }} />
                  <Tooltip
                    formatter={(value, _name, item) => [`${value}%`, `${item.payload.evaluated} evaluated criteria`]}
                    contentStyle={{ background: 'var(--surface)', borderColor: 'var(--line)', borderRadius: 9, color: 'var(--ink)' }}
                  />
                  <Bar
                    dataKey="value"
                    name="Coverage"
                    radius={[0, 6, 6, 0]}
                    maxBarSize={26}
                    isAnimationActive={false}
                    onClick={item => {
                      const category = item?.category || item?.payload?.category
                      if (category) onFilter('all', category)
                    }}
                    cursor="pointer"
                  >
                    {categoryCoverage.map(item => <Cell key={item.category} fill="#5973c2" />)}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
            <p className="chart-footnote">Coverage reflects supported = 1, partial = 0.5, and no evidence found = 0. Uncertain criteria are excluded.</p>
          </>
        ) : <div className="chart-empty">No classified required or preferred criteria were evaluated.</div>}
      </section>
    </div>
  )
}
