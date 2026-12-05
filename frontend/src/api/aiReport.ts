import { signalDb } from '../db/signalDb'
import type { AIReportParams, AIReportResponse } from '../types/aiReport'
import { getApiBaseUrl } from './posts'

const LATEST_AI_REPORT_KEY = 'latest'

async function parseErrorMessage(response: Response): Promise<string> {
  try {
    const data = (await response.json()) as Record<string, unknown>
    if (typeof data.detail === 'string') {
      return data.detail
    }
    const fieldErrors = Object.entries(data)
      .map(([field, value]) => {
        if (Array.isArray(value)) {
          return `${field}: ${value.join(', ')}`
        }
        if (typeof value === 'string') {
          return `${field}: ${value}`
        }
        return null
      })
      .filter(Boolean)
    if (fieldErrors.length > 0) {
      return fieldErrors.join(' | ')
    }
  } catch {
    // Fallback to HTTP status text
  }
  return `Request failed (${response.status} ${response.statusText || 'Error'})`
}

export async function fetchAIReport(
  params: AIReportParams,
  signal?: AbortSignal,
): Promise<AIReportResponse> {
  const query = new URLSearchParams({
    city_id: String(params.city_id),
  })

  if (params.area_id != null) {
    query.set('area_id', String(params.area_id))
  }
  if (params.category) {
    query.set('category', params.category)
  }
  if (params.hours != null) {
    query.set('hours', String(params.hours))
  }
  const trimmedQuestion = params.question?.trim()
  if (trimmedQuestion) {
    query.set('question', trimmedQuestion)
  }

  const url = `${getApiBaseUrl()}/api/ai-report/?${query.toString()}`

  const response = await fetch(url, {
    method: 'GET',
    headers: { Accept: 'application/json' },
    signal,
  })

  if (!response.ok) {
    throw new Error(await parseErrorMessage(response))
  }

  const raw = (await response.json()) as Omit<AIReportResponse, 'generated_at'>
  const report: AIReportResponse = {
    ...raw,
    generated_at: new Date().toISOString(),
  }

  await saveLatestAIReport(report)
  return report
}

export async function saveLatestAIReport(
  report: AIReportResponse,
): Promise<void> {
  await signalDb.aiReports.put({
    key: LATEST_AI_REPORT_KEY,
    report,
  })
}

export async function getLatestCachedAIReport(): Promise<AIReportResponse | null> {
  const record = await signalDb.aiReports.get(LATEST_AI_REPORT_KEY)
  return record ? record.report : null
}
