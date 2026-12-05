import { useCallback, useEffect, useRef, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { fetchAIReport, getLatestCachedAIReport } from '../api/aiReport'
import {
  AI_REPORT_TIME_RANGES,
  MAX_AI_QUESTION_LENGTH,
} from '../types/aiReport'
import type {
  AIReportHours,
  AIReportResponse,
  AISummarySource,
} from '../types/aiReport'
import type { AreaOption, CityOption } from '../types/location'
import { CATEGORY_LABELS, CATEGORY_OPTIONS } from '../types/post'
import type { PostCategory } from '../types/post'

interface AIReportPanelProps {
  selectedCity: CityOption | null
  selectedArea: AreaOption | null
  isOnline: boolean
}

function formatDateTime(isoString: string): string {
  const date = new Date(isoString)
  if (Number.isNaN(date.getTime())) {
    return isoString
  }
  return new Intl.DateTimeFormat(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date)
}

function getSourceMeta(source: AISummarySource): {
  label: string
  isFallback: boolean
} {
  if (source === 'groq') {
    return { label: 'Groq AI', isFallback: false }
  }
  if (source === 'fallback_no_key') {
    return { label: 'Deterministic Fallback (No AI Key)', isFallback: true }
  }
  if (source === 'fallback_error') {
    return { label: 'Deterministic Fallback (AI Unavailable)', isFallback: true }
  }
  return { label: 'No Summary Needed', isFallback: false }
}

function renderInlineMarkdown(text: string): ReactNode[] {
  const nodes: ReactNode[] = []
  const pattern = /(\*\*[^*]+\*\*|\*[^*]+\*)/g
  let lastIndex = 0
  let match: RegExpExecArray | null

  while ((match = pattern.exec(text)) !== null) {
    if (match.index > lastIndex) {
      nodes.push(text.slice(lastIndex, match.index))
    }
    const token = match[0]
    if (token.startsWith('**') && token.endsWith('**')) {
      nodes.push(<strong key={match.index}>{token.slice(2, -2)}</strong>)
    } else if (token.startsWith('*') && token.endsWith('*')) {
      nodes.push(<em key={match.index}>{token.slice(1, -1)}</em>)
    }
    lastIndex = pattern.lastIndex
  }

  if (lastIndex < text.length) {
    nodes.push(text.slice(lastIndex))
  }
  return nodes
}

function renderFormattedSummary(summary: string): ReactNode {
  const lines = summary
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean)

  const bulletRe = /^(?:[-*•]|\d+[.)])\s+(.*)$/
  const blocks: Array<{ type: 'list'; items: string[] } | { type: 'p'; text: string }> = []

  for (const line of lines) {
    const bulletMatch = line.match(bulletRe)
    if (bulletMatch) {
      const prev = blocks[blocks.length - 1]
      if (prev && prev.type === 'list') {
        prev.items.push(bulletMatch[1])
      } else {
        blocks.push({ type: 'list', items: [bulletMatch[1]] })
      }
    } else {
      blocks.push({ type: 'p', text: line })
    }
  }

  return (
    <div className="ai-summary-content">
      {blocks.map((block, idx) =>
        block.type === 'list' ? (
          <ul key={idx} className="ai-summary-list">
            {block.items.map((item, itemIdx) => (
              <li key={itemIdx} className="ai-summary-item">
                {renderInlineMarkdown(item)}
              </li>
            ))}
          </ul>
        ) : (
          <p key={idx} className="ai-summary-paragraph">
            {renderInlineMarkdown(block.text)}
          </p>
        ),
      )}
    </div>
  )
}

export function AIReportPanel({
  selectedCity,
  selectedArea,
  isOnline,
}: AIReportPanelProps) {
  const [hours, setHours] = useState<AIReportHours>(24)
  const [category, setCategory] = useState<PostCategory | ''>('')
  const [question, setQuestion] = useState('')

  const [report, setReport] = useState<AIReportResponse | null>(null)
  const [isCachedResult, setIsCachedResult] = useState(false)
  const [isLoading, setIsLoading] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)

  const abortRef = useRef<AbortController | null>(null)

  // Load last cached AI overview from IndexedDB on mount
  useEffect(() => {
    let cancelled = false
    async function loadCached() {
      const cached = await getLatestCachedAIReport()
      if (!cancelled && cached) {
        setReport(cached)
        setIsCachedResult(true)
      }
    }
    void loadCached()
    return () => {
      cancelled = true
      abortRef.current?.abort()
    }
  }, [])

  const generateReport = useCallback(async () => {
    if (!selectedCity) {
      setErrorMessage(
        'Select a city in the Community Feed filters first to generate an overview.',
      )
      return
    }

    if (!isOnline) {
      const cached = await getLatestCachedAIReport()
      if (cached) {
        setReport(cached)
        setIsCachedResult(true)
        setErrorMessage(null)
      } else {
        setErrorMessage(
          'You are offline and no cached situation overview is available yet.',
        )
      }
      return
    }

    abortRef.current?.abort()
    const controller = new AbortController()
    abortRef.current = controller

    setIsLoading(true)
    setErrorMessage(null)

    try {
      const nextReport = await fetchAIReport(
        {
          city_id: selectedCity.id,
          area_id: selectedArea ? selectedArea.id : null,
          category,
          hours,
          question,
        },
        controller.signal,
      )
      if (!controller.signal.aborted) {
        setReport(nextReport)
        setIsCachedResult(false)
      }
    } catch (error) {
      if (controller.signal.aborted) return
      setErrorMessage(
        error instanceof Error
          ? error.message
          : 'Could not generate situation overview.',
      )
    } finally {
      if (!controller.signal.aborted) {
        setIsLoading(false)
      }
    }
  }, [selectedCity, selectedArea, category, hours, question, isOnline])

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    void generateReport()
  }

  const locationLabel = selectedCity
    ? selectedArea
      ? `${selectedCity.name} · ${selectedArea.name}`
      : selectedCity.name
    : null

  const sourceMeta = report ? getSourceMeta(report.summary_source) : null

  return (
    <section
      id="ai-overview"
      className="panel ai-panel"
      aria-labelledby="ai-overview-heading"
    >
      <div className="ai-panel-header">
        <div>
          <h2 id="ai-overview-heading" className="panel-title">
            AI Situation Overview
          </h2>
          <p className="panel-subtitle">
            Summarizes recent community reports and groups similar incidents.
          </p>
        </div>

        {report && (
          <button
            type="button"
            className="btn btn--ghost"
            onClick={() => void generateReport()}
            disabled={isLoading || !isOnline || !selectedCity}
          >
            {isLoading ? 'Generating...' : 'Regenerate'}
          </button>
        )}
      </div>

      <div className="ai-location-note">
        {locationLabel ? (
          <span>
            Target location: <strong>{locationLabel}</strong>
          </span>
        ) : (
          <span>
            Select a <strong>City</strong> in the filters below to generate a
            situation overview.
          </span>
        )}
      </div>

      <form className="ai-controls" onSubmit={handleSubmit}>
        <div className="ai-controls-row">
          <div className="form-field">
            <label htmlFor="ai-hours" className="field-label">
              Time Range
            </label>
            <select
              id="ai-hours"
              value={hours}
              onChange={(e) => setHours(Number(e.target.value) as AIReportHours)}
              disabled={isLoading}
              className="select-input"
            >
              {AI_REPORT_TIME_RANGES.map((range) => (
                <option key={range.value} value={range.value}>
                  {range.label}
                </option>
              ))}
            </select>
          </div>

          <div className="form-field">
            <label htmlFor="ai-category" className="field-label">
              Category <span className="field-optional">(optional)</span>
            </label>
            <select
              id="ai-category"
              value={category}
              onChange={(e) =>
                setCategory(e.target.value as PostCategory | '')
              }
              disabled={isLoading}
              className="select-input"
            >
              <option value="">All categories</option>
              {CATEGORY_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="form-field">
          <label htmlFor="ai-question" className="field-label">
            Question <span className="field-optional">(optional)</span>
          </label>
          <input
            id="ai-question"
            type="text"
            maxLength={MAX_AI_QUESTION_LENGTH}
            placeholder="e.g. Are there any heating or water outages?"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            disabled={isLoading}
            className="text-input"
          />
        </div>

        <div className="ai-controls-actions">
          <button
            type="submit"
            className="btn btn--primary"
            disabled={isLoading || !selectedCity || !isOnline}
          >
            {isLoading ? 'Analyzing reports...' : 'Generate Overview'}
          </button>
        </div>
      </form>

      {!isOnline && report && (
        <div className="alert alert--warning" role="status">
          Offline — showing cached overview generated on{' '}
          <strong>{formatDateTime(report.generated_at)}</strong> for{' '}
          <strong>
            {report.area ? `${report.city} · ${report.area}` : report.city}
          </strong>
          . This may not reflect the current situation.
        </div>
      )}

      {!isOnline && !report && (
        <div className="alert alert--warning" role="status">
          You are offline and no cached AI overview is stored yet.
        </div>
      )}

      {errorMessage && (
        <div className="alert alert--error" role="alert">
          {errorMessage}
        </div>
      )}

      {isLoading && (
        <div className="state-box" role="status" aria-live="polite">
          <p className="state-title">Generating situation overview...</p>
          <p className="state-text">
            Grouping recent reports and preparing a summary.
          </p>
        </div>
      )}

      {!isLoading && report && (
        <div className="ai-results">
          {isOnline && isCachedResult && (
            <div className="alert alert--warning" role="status">
              Showing previously cached overview from{' '}
              <strong>{formatDateTime(report.generated_at)}</strong>. Click{' '}
              <strong>Regenerate</strong> to fetch a fresh overview.
            </div>
          )}

          {/* A. AI Summary */}
          <div className="ai-section">
            <div className="ai-section-header">
              <h3 className="ai-section-title">
                Summary — {report.area ? `${report.city} · ${report.area}` : report.city}
              </h3>
              {sourceMeta && (
                <span
                  className={`ai-source-badge ${
                    sourceMeta.isFallback
                      ? 'ai-source-badge--fallback'
                      : 'ai-source-badge--groq'
                  }`}
                >
                  {sourceMeta.label}
                </span>
              )}
            </div>

            {sourceMeta?.isFallback && (
              <div className="alert alert--warning" role="status">
                Generated using deterministic fallback instead of Groq AI.
              </div>
            )}

            <div className="ai-summary-box">
              {renderFormattedSummary(report.summary)}
            </div>

            <dl className="ai-meta-grid">
              <div className="ai-meta-item">
                <dt>Reports analyzed</dt>
                <dd>{report.total_reports}</dd>
              </div>
              <div className="ai-meta-item">
                <dt>Possible incidents</dt>
                <dd>{report.clusters_count}</dd>
              </div>
              <div className="ai-meta-item">
                <dt>Generated</dt>
                <dd>{formatDateTime(report.generated_at)}</dd>
              </div>
            </dl>
          </div>

          {report.total_reports === 0 ? (
            <div className="state-box">
              <p className="state-title">No reports in this time range</p>
              <p className="state-text">
                Try expanding the time range or clearing the category filter.
              </p>
            </div>
          ) : (
            <>
              {/* B. Possible Incidents */}
              {report.clusters.length > 0 && (
                <div className="ai-section">
                  <h3 className="ai-section-title">
                    Possible Incidents ({report.clusters.length})
                  </h3>
                  <div className="ai-list">
                    {report.clusters.map((cluster) => (
                      <article
                        key={cluster.cluster_id}
                        className="ai-incident-card"
                      >
                        <header className="post-card-header">
                          <div className="ai-incident-badges">
                            <span
                              className={`category-badge category-badge--${cluster.category}`}
                            >
                              {CATEGORY_LABELS[cluster.category] ??
                                cluster.category}
                            </span>
                            <span className="unverified-badge">UNVERIFIED</span>
                          </div>
                          <span className="ai-report-count">
                            {cluster.report_count} reports
                          </span>
                        </header>

                        <div className="ai-incident-meta">
                          <span>
                            Area: <strong>{cluster.district}</strong>
                          </span>
                          <span>
                            First: {formatDateTime(cluster.first_at)} &middot;
                            Latest: {formatDateTime(cluster.latest_at)}
                          </span>
                        </div>

                        <ul className="ai-samples">
                          {cluster.sample_descriptions.map((desc, idx) => (
                            <li key={idx}>{desc}</li>
                          ))}
                        </ul>
                      </article>
                    ))}
                  </div>
                </div>
              )}

              {/* C. Isolated Reports */}
              {report.isolated.length > 0 && (
                <div className="ai-section">
                  <h3 className="ai-section-title">
                    Isolated Reports ({report.isolated.length})
                  </h3>
                  <div className="ai-list">
                    {report.isolated.map((item) => (
                      <article key={item.id} className="ai-isolated-card">
                        <header className="post-card-header">
                          <span
                            className={`category-badge category-badge--${item.category}`}
                          >
                            {CATEGORY_LABELS[item.category] ?? item.category}
                          </span>
                          <time className="post-time" dateTime={item.created_at}>
                            {formatDateTime(item.created_at)}
                          </time>
                        </header>
                        <p className="post-description">{item.description}</p>
                        <div className="post-location">
                          {item.area ? `${item.city} · ${item.area}` : item.city}
                        </div>
                      </article>
                    ))}
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      )}
    </section>
  )
}
