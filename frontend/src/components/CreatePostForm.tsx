import { useState } from 'react'
import type { FormEvent } from 'react'
import {
  CATEGORY_OPTIONS,
  MAX_DESCRIPTION_LENGTH,
} from '../types/post'
import type { CreatePostPayload, PostCategory } from '../types/post'

interface CreatePostFormProps {
  isOnline: boolean
  onCreatePost: (payload: CreatePostPayload) => Promise<void>
}

export function CreatePostForm({ isOnline, onCreatePost }: CreatePostFormProps) {
  const [city, setCity] = useState('')
  const [district, setDistrict] = useState('')
  const [category, setCategory] = useState<PostCategory>('heating')
  const [description, setDescription] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [successMessage, setSuccessMessage] = useState<string | null>(null)

  const remainingChars = MAX_DESCRIPTION_LENGTH - description.length

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setErrorMessage(null)
    setSuccessMessage(null)

    const trimmedCity = city.trim()
    const trimmedDistrict = district.trim()
    const trimmedDescription = description.trim()

    if (!trimmedCity || !trimmedDistrict || !trimmedDescription) {
      setErrorMessage('Please fill in city, district, and description.')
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
        city: trimmedCity,
        district: trimmedDistrict,
        category,
        description: trimmedDescription,
      })
      setCity('')
      setDistrict('')
      setCategory('heating')
      setDescription('')
      setSuccessMessage('Report published.')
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
          Share a short update about an issue in your city or district.
        </p>
      </div>

      <form className="post-form" onSubmit={handleSubmit} noValidate>
        <div className="form-row">
          <div className="form-field">
            <label htmlFor="post-city" className="field-label">
              City
            </label>
            <input
              id="post-city"
              name="city"
              type="text"
              maxLength={100}
              required
              placeholder="e.g. Warsaw"
              value={city}
              onChange={(e) => setCity(e.target.value)}
              disabled={isSubmitting}
              className="text-input"
            />
          </div>

          <div className="form-field">
            <label htmlFor="post-district" className="field-label">
              District
            </label>
            <input
              id="post-district"
              name="district"
              type="text"
              maxLength={100}
              required
              placeholder="e.g. Mokotow"
              value={district}
              onChange={(e) => setDistrict(e.target.value)}
              disabled={isSubmitting}
              className="text-input"
            />
          </div>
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
            You appear to be offline. Publishing requires a connection to the
            server.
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
