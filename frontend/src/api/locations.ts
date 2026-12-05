import type { AreaOption, CityOption } from '../types/location'
import { getApiBaseUrl } from './posts'

export async function searchCities(
  query: string,
  signal?: AbortSignal,
): Promise<CityOption[]> {
  const trimmed = query.trim()
  if (trimmed.length < 2) {
    return []
  }

  const params = new URLSearchParams({ search: trimmed })
  const url = `${getApiBaseUrl()}/api/locations/cities/?${params.toString()}`

  const response = await fetch(url, {
    method: 'GET',
    headers: { Accept: 'application/json' },
    signal,
  })

  if (!response.ok) {
    throw new Error(`Could not load cities (${response.status})`)
  }

  return (await response.json()) as CityOption[]
}

export async function searchAreas(
  cityId: number,
  query: string,
  signal?: AbortSignal,
): Promise<AreaOption[]> {
  const params = new URLSearchParams({ city_id: String(cityId) })
  const trimmed = query.trim()
  if (trimmed) {
    params.set('search', trimmed)
  }

  const url = `${getApiBaseUrl()}/api/locations/areas/?${params.toString()}`

  const response = await fetch(url, {
    method: 'GET',
    headers: { Accept: 'application/json' },
    signal,
  })

  if (!response.ok) {
    throw new Error(`Could not load areas (${response.status})`)
  }

  return (await response.json()) as AreaOption[]
}
