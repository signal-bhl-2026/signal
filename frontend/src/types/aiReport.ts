import type { PostCategory } from './post'

export type AIReportHours = 6 | 12 | 24 | 168

export type AISummarySource =
  | 'groq'
  | 'none'
  | 'fallback_no_key'
  | 'fallback_error'

export interface AIReportParams {
  city_id: number
  area_id?: number | null
  category?: PostCategory | ''
  hours?: AIReportHours
  question?: string
}

export interface AIReportCluster {
  cluster_id: number
  report_count: number
  district: string
  category: PostCategory
  first_at: string
  latest_at: string
  sample_descriptions: string[]
  post_ids: string[]
}

export interface AIReportIsolatedPost {
  id: string
  city_id: number
  city: string
  area_id: number | null
  area: string | null
  category: PostCategory
  description: string
  created_at: string
}

export interface AIReportResponse {
  city_id: number
  city: string
  area_id: number | null
  area: string | null
  district: string | null
  category: PostCategory | null
  hours: number
  question: string | null
  total_reports: number
  clusters_count: number
  isolated_count: number
  summary_source: AISummarySource
  summary: string
  clusters: AIReportCluster[]
  isolated: AIReportIsolatedPost[]
  generated_at: string
}

export interface CachedAIReport {
  key: string
  report: AIReportResponse
}

export const AI_REPORT_TIME_RANGES: Array<{ value: AIReportHours; label: string }> = [
  { value: 6, label: 'Last 6 hours' },
  { value: 12, label: 'Last 12 hours' },
  { value: 24, label: 'Last 24 hours' },
  { value: 168, label: 'Last 7 days' },
]

export const MAX_AI_QUESTION_LENGTH = 500
