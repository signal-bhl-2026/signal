import { signalDb } from '../db/signalDb'
import type { AreaOption, CityOption } from '../types/location'
import { getApiBaseUrl } from './posts'

function normalizeForSearch(value: string): string {
  return value
    .trim()
    .toLowerCase()
    .replace(/ł/g, 'l')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
}

async function searchCachedCities(query: string): Promise<CityOption[]> {
  const normalized = normalizeForSearch(query)
  if (normalized.length < 2) {
    return []
  }

  const allCities = await signalDb.cities.toArray()
  return allCities
    .filter((city) => normalizeForSearch(city.name).includes(normalized))
    .sort((a, b) => a.name.localeCompare(b.name))
    .slice(0, 20)
}

async function searchCachedAreas(
  cityId: number,
  query: string,
): Promise<AreaOption[]> {
  const normalized = normalizeForSearch(query)
  const cityAreas = await signalDb.areas.where('city_id').equals(cityId).toArray()

  return cityAreas
    .filter((area) =>
      normalized ? normalizeForSearch(area.name).includes(normalized) : true,
    )
    .sort((a, b) => a.name.localeCompare(b.name))
    .slice(0, 50)
}

export async function searchCities(
  query: string,
  signal?: AbortSignal,
): Promise<CityOption[]> {
  const trimmed = query.trim()
  if (trimmed.length < 2) {
    return []
  }

  if (typeof navigator !== 'undefined' && !navigator.onLine) {
    return searchCachedCities(trimmed)
  }

  const params = new URLSearchParams({ search: trimmed })
  const url = `${getApiBaseUrl()}/api/locations/cities/?${params.toString()}`

  try {
    const response = await fetch(url, {
      method: 'GET',
      headers: { Accept: 'application/json' },
      signal,
    })

    if (!response.ok) {
      throw new Error(`Could not load cities (${response.status})`)
    }

    const cities = (await response.json()) as CityOption[]
    if (cities.length > 0) {
      await signalDb.cities.bulkPut(cities)
    }
    return cities
  } catch (error) {
    if (signal?.aborted) {
      throw error
    }
    const cached = await searchCachedCities(trimmed)
    if (cached.length > 0) {
      return cached
    }
    throw error
  }
}

export async function searchAreas(
  cityId: number,
  query: string,
  signal?: AbortSignal,
): Promise<AreaOption[]> {
  const trimmed = query.trim()

  if (typeof navigator !== 'undefined' && !navigator.onLine) {
    return searchCachedAreas(cityId, trimmed)
  }

  const params = new URLSearchParams({ city_id: String(cityId) })
  if (trimmed) {
    params.set('search', trimmed)
  }

  const url = `${getApiBaseUrl()}/api/locations/areas/?${params.toString()}`

  try {
    const response = await fetch(url, {
      method: 'GET',
      headers: { Accept: 'application/json' },
      signal,
    })

    if (!response.ok) {
      throw new Error(`Could not load areas (${response.status})`)
    }

    const areas = (await response.json()) as AreaOption[]
    if (areas.length > 0) {
      await signalDb.areas.bulkPut(areas)
    }
    return areas
  } catch (error) {
    if (signal?.aborted) {
      throw error
    }
    const cached = await searchCachedAreas(cityId, trimmed)
    if (cached.length > 0) {
      return cached
    }
    throw error
  }
}
