import type { FormEvent } from 'react'
import { CATEGORY_OPTIONS } from '../types/post'
import type { PostCategory, PostFilters } from '../types/post'

interface FilterBarProps {
  draftFilters: PostFilters
  hasActiveFilters: boolean
  onDraftChange: (next: PostFilters) => void
  onApply: () => void
  onReset: () => void
}

export function FilterBar({
  draftFilters,
  hasActiveFilters,
  onDraftChange,
  onApply,
  onReset,
}: FilterBarProps) {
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
        <div className="form-field">
          <label htmlFor="filter-city" className="field-label">
            City
          </label>
          <input
            id="filter-city"
            type="text"
            placeholder="Any city"
            value={draftFilters.city}
            onChange={(e) =>
              onDraftChange({ ...draftFilters, city: e.target.value })
            }
            className="text-input"
          />
        </div>

        <div className="form-field">
          <label htmlFor="filter-district" className="field-label">
            District
          </label>
          <input
            id="filter-district"
            type="text"
            placeholder="Any district"
            value={draftFilters.district}
            onChange={(e) =>
              onDraftChange({ ...draftFilters, district: e.target.value })
            }
            className="text-input"
          />
        </div>

        <div className="form-field">
          <label htmlFor="filter-category" className="field-label">
            Category
          </label>
          <select
            id="filter-category"
            value={draftFilters.category}
            onChange={(e) =>
              onDraftChange({
                ...draftFilters,
                category: e.target.value as PostCategory | '',
              })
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
