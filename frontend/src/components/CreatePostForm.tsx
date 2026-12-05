import { useCallback, useState } from 'react'
import type { FormEvent } from 'react'
import { searchAreas, searchCities } from '../api/locations'
import type { AreaOption, CityOption } from '../types/location'
import {
  CATEGORY_OPTIONS,
  MAX_DESCRIPTION_LENGTH,
} from '../types/post'
import type { CreatePostPayload, PostCategory } from '../types/post'
import { LocationAutocomplete } from './LocationAutocomplete'

interface CreatePostFormProps {
  isOnline: boolean
  onCreatePost: (payload: CreatePostPayload) => Promise<void>
}

export function CreatePostForm({ isOnline, onCreatePost }: CreatePostFormProps) {
  const [selectedCity, setSelectedCity] = useState<CityOption | null>(null)
  const [selectedArea, setSelectedArea] = useState<AreaOption | null>(null)
  const [category, setCategory] = useState<PostCategory>('heating')
  const [description, setDescription] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [successMessage, setSuccessMessage] = useState<string | null>(null)

  const remainingChars = MAX_DESCRIPTION_LENGTH - description.length

  const handleCitySelect = useCallback((city: CityOption | null) => {
    setSelectedCity(city)
    setSelectedArea(null)
  }, [])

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

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setErrorMessage(null)
    setSuccessMessage(null)

    const trimmedDescription = description.trim()

    if (!selectedCity) {
      setErrorMessage('Please select a city from the suggestions.')
      return
    }

    if (!trimmedDescription) {
      setErrorMessage('Please enter a description.')
      return
    }

    if (trimmedDescription.length > MAX_DESCRIPTION_LENGTH) {
      setErrorMessage(
        `Description must be at most ${MAX_DESCRIPTION_LENGTH} characters.`,
      )
      return
    }

    setIsSubmitting(true)
    try {
      await onCreatePost({
        city_id: selectedCity.id,
        city: selectedCity.name,
        area_id: selectedArea ? selectedArea.id : null,
        area: selectedArea ? selectedArea.name : null,
        category,
        description: trimmedDescription,
      })
      setSelectedCity(null)
      setSelectedArea(null)
      setCategory('heating')
      setDescription('')
      setSuccessMessage(
        isOnline
          ? 'Report saved and queued for sync.'
          : 'Report saved locally. It will sync when you are back online.',
      )
    } catch (error) {
      const message =
        error instanceof Error
          ? error.message
          : 'Could not publish report. Please try again.'
      setErrorMessage(message)
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <section
      id="create-post"
      className="panel"
      aria-labelledby="create-post-heading"
    >
      <div className="panel-header">
        <h2 id="create-post-heading" className="panel-title">
          Report a Problem
        </h2>
        <p className="panel-subtitle">
          Share a short update about an issue in your city or neighbourhood.
        </p>
      </div>

      <form className="post-form" onSubmit={handleSubmit} noValidate>
        <div className="form-row">
          <LocationAutocomplete<CityOption>
            id="post-city"
            label="City"
            placeholder="Search city..."
            required
            disabled={isSubmitting}
            minQueryLength={2}
            selectedItem={selectedCity}
            onSelect={handleCitySelect}
            fetchOptions={fetchCityOptions}
            formatSubtitle={(city) => city.voivodeship || undefined}
            emptyMessage="No matching cities found."
          />

          <LocationAutocomplete<AreaOption>
            key={selectedCity ? `city-${selectedCity.id}` : 'no-city'}
            id="post-area"
            label="Area"
            placeholder={
              selectedCity
                ? 'Search neighbourhood (optional)'
                : 'Select a city first'
            }
            disabled={isSubmitting || !selectedCity}
            minQueryLength={0}
            selectedItem={selectedArea}
            onSelect={setSelectedArea}
            fetchOptions={fetchAreaOptions}
            emptyMessage="No matching neighbourhoods found for this city. You can leave this empty."
          />
        </div>

        <div className="form-field">
          <label htmlFor="post-category" className="field-label">
            Category
          </label>
          <select
            id="post-category"
            name="category"
            value={category}
            onChange={(e) => setCategory(e.target.value as PostCategory)}
            disabled={isSubmitting}
            className="select-input"
          >
            {CATEGORY_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </div>

        <div className="form-field">
          <div className="label-row">
            <label htmlFor="post-description" className="field-label">
              Description
            </label>
            <span
              className={`char-counter ${remainingChars <= 30 ? 'char-counter--warn' : ''}`}
              aria-live="polite"
            >
              {description.length}/{MAX_DESCRIPTION_LENGTH}
            </span>
          </div>
          <textarea
            id="post-description"
            name="description"
            rows={4}
            maxLength={MAX_DESCRIPTION_LENGTH}
            required
            placeholder="Describe what is happening (max 300 characters)..."
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            disabled={isSubmitting}
            className="textarea-input"
          />
        </div>

        {errorMessage && (
          <div className="alert alert--error" role="alert">
            {errorMessage}
          </div>
        )}

        {successMessage && (
          <div className="alert alert--success" role="status">
            {successMessage}
          </div>
        )}

        {!isOnline && (
          <div className="alert alert--warning" role="status">
            You are offline. Reports will be saved locally and synced
            automatically once connectivity returns.
          </div>
        )}

        <div className="form-actions">
          <button
            type="submit"
            className="btn btn--primary"
            disabled={isSubmitting}
          >
            {isSubmitting ? 'Publishing...' : 'Publish'}
          </button>
        </div>
      </form>
    </section>
  )
}
