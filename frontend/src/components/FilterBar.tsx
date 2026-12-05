import { useCallback } from 'react'
import type { FormEvent } from 'react'
import { searchAreas, searchCities } from '../api/locations'
import type { AreaOption, CityOption } from '../types/location'
import { CATEGORY_OPTIONS, FEED_TIME_RANGE_OPTIONS } from '../types/post'
import type { PostCategory } from '../types/post'
import { LocationAutocomplete } from './LocationAutocomplete'

interface FilterBarProps {
  selectedCity: CityOption | null
  selectedArea: AreaOption | null
  category: PostCategory | ''
  hours: number | null
  hasActiveFilters: boolean
  onCityChange: (city: CityOption | null) => void
  onAreaChange: (area: AreaOption | null) => void
  onCategoryChange: (category: PostCategory | '') => void
  onHoursChange: (hours: number | null) => void
  onApply: () => void
  onReset: () => void
}

export function FilterBar({
  selectedCity,
  selectedArea,
  category,
  hours,
  hasActiveFilters,
  onCityChange,
  onAreaChange,
  onCategoryChange,
  onHoursChange,
  onApply,
  onReset,
}: FilterBarProps) {
  const fetchCityOptions = useCallback(
    (query: string, signal: AbortSignal) => searchCities(query, signal),
    [],
  )

  const fetchAreaOptions = useCallback(
    (query: string, signal: AbortSignal) => {
      if (!selectedCity) {
        return Promise.resolve([])
      }
      return searchAreas(selectedCity.id, query, signal)
    },
    [selectedCity],
  )

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    onApply()
  }

  return (
    <form
      className="filter-bar"
      onSubmit={handleSubmit}
      aria-label="Filter community reports"
    >
      <div className="filter-fields">
        <LocationAutocomplete<CityOption>
          id="filter-city"
          label="City"
          placeholder="Any city"
          minQueryLength={2}
          selectedItem={selectedCity}
          onSelect={onCityChange}
          fetchOptions={fetchCityOptions}
          formatSubtitle={(city) => city.voivodeship || undefined}
          emptyMessage="No matching cities found."
        />

        <LocationAutocomplete<AreaOption>
          key={selectedCity ? `filter-city-${selectedCity.id}` : 'filter-no-city'}
          id="filter-area"
          label="Area"
          placeholder={selectedCity ? 'Any area' : 'Select a city first'}
          disabled={!selectedCity}
          minQueryLength={0}
          selectedItem={selectedArea}
          onSelect={onAreaChange}
          fetchOptions={fetchAreaOptions}
          emptyMessage="No matching neighbourhoods found for this city."
        />

        <div className="form-field">
          <label htmlFor="filter-category" className="field-label">
            Category
          </label>
          <select
            id="filter-category"
            value={category}
            onChange={(e) =>
              onCategoryChange(e.target.value as PostCategory | '')
            }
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

        <div className="form-field">
          <label htmlFor="filter-hours" className="field-label">
            Time Range
          </label>
          <select
            id="filter-hours"
            value={hours ?? ''}
            onChange={(e) =>
              onHoursChange(e.target.value ? Number(e.target.value) : null)
            }
            className="select-input"
          >
            {FEED_TIME_RANGE_OPTIONS.map((option) => (
              <option key={String(option.value)} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="filter-actions">
        <button type="submit" className="btn btn--secondary">
          Apply Filters
        </button>
        {hasActiveFilters && (
          <button
            type="button"
            className="btn btn--ghost"
            onClick={onReset}
          >
            Clear
          </button>
        )}
      </div>
    </form>
  )
}
