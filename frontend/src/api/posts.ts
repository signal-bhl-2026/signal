import type { CreatePostPayload, Post, PostFilters } from '../types/post'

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

  return (await response.json()) as Post[]
}

export async function createPost(payload: CreatePostPayload): Promise<Post> {
  const url = `${getApiBaseUrl()}/api/posts/`

  const response = await fetch(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify({
      city_id: payload.city_id,
      area_id: payload.area_id,
      category: payload.category,
      description: payload.description.trim(),
    }),
  })

  if (!response.ok) {
    throw new Error(await parseErrorMessage(response))
  }

  return (await response.json()) as Post
}
