import type { Post, PostFilters } from '../types/post'

const DEFAULT_API_BASE_URL = 'http://localhost:8000'

export function getApiBaseUrl(): string {
  const raw = import.meta.env.VITE_API_BASE_URL?.trim() || DEFAULT_API_BASE_URL
  return raw.replace(/\/+$/, '')
}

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
    // Fallback to HTTP status text when response is not JSON
  }
  return `Request failed (${response.status} ${response.statusText || 'Error'})`
}

export async function fetchPosts(
  filters: Partial<PostFilters> = {},
  signal?: AbortSignal,
): Promise<Post[]> {
  const params = new URLSearchParams()

  if (filters.city_id != null) params.set('city_id', String(filters.city_id))
  if (filters.area_id != null) params.set('area_id', String(filters.area_id))
  const category = filters.category?.trim()
  if (category) params.set('category', category)
  if (filters.hours != null) params.set('hours', String(filters.hours))

  const query = params.toString()
  const url = `${getApiBaseUrl()}/api/posts/${query ? `?${query}` : ''}`

  const response = await fetch(url, {
    method: 'GET',
    headers: { Accept: 'application/json' },
    signal,
  })

  if (!response.ok) {
    throw new Error(await parseErrorMessage(response))
  }

  const rawPosts = (await response.json()) as Array<Omit<Post, 'sync_status'>>
  return rawPosts.map((post) => ({
    ...post,
    sync_status: 'synced',
  }))
}

export interface SyncPostItemPayload {
  id: string
  city_id: number
  area_id: number | null
  category: Post['category']
  description: string
  created_at: string
}

export interface SyncPostsResponse {
  syncedIds: string[]
  failed: Array<{ id: string; error: string }>
}

function extractIds(value: unknown): string[] {
  if (!Array.isArray(value)) return []
  return value
    .map((entry) => {
      if (typeof entry === 'string') return entry
      if (
        entry &&
        typeof entry === 'object' &&
        'id' in entry &&
        typeof (entry as { id: unknown }).id === 'string'
      ) {
        return (entry as { id: string }).id
      }
      return null
    })
    .filter((id): id is string => id !== null)
}

async function syncPostsIndividually(
  posts: SyncPostItemPayload[],
): Promise<SyncPostsResponse> {
  const url = `${getApiBaseUrl()}/api/posts/`
  const syncedIds: string[] = []
  const failed: Array<{ id: string; error: string }> = []

  for (const post of posts) {
    try {
      const response = await fetch(url, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Accept: 'application/json',
        },
        body: JSON.stringify({
          id: post.id,
          city_id: post.city_id,
          area_id: post.area_id,
          category: post.category,
          description: post.description,
        }),
      })

      if (response.ok) {
        syncedIds.push(post.id)
        continue
      }

      const errorText = await parseErrorMessage(response)
      // If the server says this UUID already exists, treat it as already synced
      if (
        response.status === 400 &&
        /already exists/i.test(errorText)
      ) {
        syncedIds.push(post.id)
      } else {
        failed.push({ id: post.id, error: errorText })
      }
    } catch (error) {
      failed.push({
        id: post.id,
        error:
          error instanceof Error ? error.message : 'Network error during sync.',
      })
    }
  }

  return { syncedIds, failed }
}

export async function syncPostsBatch(
  posts: SyncPostItemPayload[],
): Promise<SyncPostsResponse> {
  const url = `${getApiBaseUrl()}/api/posts/sync/`

  const response = await fetch(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify({ posts }),
  })

  // Fallback to POST /api/posts/ if the backend has not added /api/posts/sync/ yet
  if (response.status === 404) {
    return syncPostsIndividually(posts)
  }

  if (!response.ok) {
    throw new Error(await parseErrorMessage(response))
  }

  const data = (await response.json()) as Record<string, unknown>

  const syncedSet = new Set<string>([
    ...extractIds(data.synced),
    ...extractIds(data.synced_ids),
    ...extractIds(data.created),
    ...extractIds(data.duplicates),
  ])

  const failed: Array<{ id: string; error: string }> = []
  if (Array.isArray(data.failed)) {
    for (const item of data.failed) {
      if (
        item &&
        typeof item === 'object' &&
        'id' in item &&
        typeof (item as { id: unknown }).id === 'string'
      ) {
        const entry = item as { id: string; error?: unknown }
        failed.push({
          id: entry.id,
          error:
            typeof entry.error === 'string'
              ? entry.error
              : 'Failed to sync report.',
        })
      }
    }
  }

  return {
    syncedIds: Array.from(syncedSet),
    failed,
  }
}
