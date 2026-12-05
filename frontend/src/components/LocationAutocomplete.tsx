import { useEffect, useId, useRef, useState } from 'react'
import type { KeyboardEvent } from 'react'

export interface AutocompleteItem {
  id: number
  name: string
  subtitle?: string
}

interface LocationAutocompleteProps<T extends AutocompleteItem> {
  id: string
  label: string
  placeholder: string
  disabled?: boolean
  required?: boolean
  minQueryLength?: number
  debounceMs?: number
  selectedItem: T | null
  onSelect: (item: T | null) => void
  fetchOptions: (query: string, signal: AbortSignal) => Promise<T[]>
  formatSubtitle?: (item: T) => string | undefined
  emptyMessage?: string
  helperText?: string
}

export function LocationAutocomplete<T extends AutocompleteItem>({
  id,
  label,
  placeholder,
  disabled = false,
  required = false,
  minQueryLength = 0,
  debounceMs = 250,
  selectedItem,
  onSelect,
  fetchOptions,
  formatSubtitle,
  emptyMessage = 'No matching locations found.',
  helperText,
}: LocationAutocompleteProps<T>) {
  const listboxId = useId()
  const containerRef = useRef<HTMLDivElement>(null)

  const [inputValue, setInputValue] = useState('')
  const [isOpen, setIsOpen] = useState(false)
  const [options, setOptions] = useState<T[]>([])
  const [isLoading, setIsLoading] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [hasSearched, setHasSearched] = useState(false)
  const [highlightedIndex, setHighlightedIndex] = useState(-1)

  const displayValue = selectedItem ? selectedItem.name : inputValue

  // Close dropdown on outside click
  useEffect(() => {
    function handlePointerDown(event: MouseEvent) {
      if (
        containerRef.current &&
        !containerRef.current.contains(event.target as Node)
      ) {
        setIsOpen(false)
      }
    }
    document.addEventListener('mousedown', handlePointerDown)
    return () => document.removeEventListener('mousedown', handlePointerDown)
  }, [])

  // Debounced search
  useEffect(() => {
    if (disabled || !isOpen) {
      return
    }

    const trimmed = displayValue.trim()
    if (trimmed.length < minQueryLength) {
      return
    }

    const controller = new AbortController()
    const timer = window.setTimeout(async () => {
      setIsLoading(true)
      setErrorMessage(null)
      try {
        const results = await fetchOptions(trimmed, controller.signal)
        if (!controller.signal.aborted) {
          setOptions(results)
          setHasSearched(true)
          setHighlightedIndex(results.length > 0 ? 0 : -1)
        }
      } catch (error) {
        if (controller.signal.aborted) return
        setOptions([])
        setHasSearched(true)
        setErrorMessage(
          error instanceof Error ? error.message : 'Search failed.',
        )
      } finally {
        if (!controller.signal.aborted) {
          setIsLoading(false)
        }
      }
    }, debounceMs)

    return () => {
      window.clearTimeout(timer)
      controller.abort()
    }
  }, [displayValue, isOpen, disabled, minQueryLength, debounceMs, fetchOptions])

  function handleSelect(item: T) {
    setInputValue('')
    onSelect(item)
    setIsOpen(false)
    setHighlightedIndex(-1)
  }

  function handleInputChange(nextValue: string) {
    setInputValue(nextValue)
    if (selectedItem) {
      onSelect(null)
    }
    if (nextValue.trim().length < minQueryLength) {
      setOptions([])
      setIsLoading(false)
      setErrorMessage(null)
      setHasSearched(false)
    }
    setIsOpen(true)
  }

  function handleClear() {
    setInputValue('')
    onSelect(null)
    setOptions([])
    setHasSearched(false)
    setErrorMessage(null)
    setIsOpen(false)
  }

  function handleKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (!isOpen) {
      if (event.key === 'ArrowDown') {
        setIsOpen(true)
      }
      return
    }

    if (event.key === 'ArrowDown') {
      event.preventDefault()
      if (options.length > 0) {
        setHighlightedIndex((prev) => (prev + 1) % options.length)
      }
    } else if (event.key === 'ArrowUp') {
      event.preventDefault()
      if (options.length > 0) {
        setHighlightedIndex((prev) =>
          prev <= 0 ? options.length - 1 : prev - 1,
        )
      }
    } else if (event.key === 'Enter') {
      if (highlightedIndex >= 0 && highlightedIndex < options.length) {
        event.preventDefault()
        handleSelect(options[highlightedIndex])
      }
    } else if (event.key === 'Escape') {
      setIsOpen(false)
    }
  }

  const trimmedLength = displayValue.trim().length
  const needsMoreChars = trimmedLength < minQueryLength
  const showDropdown =
    !disabled &&
    isOpen &&
    (isLoading ||
      Boolean(errorMessage) ||
      options.length > 0 ||
      hasSearched ||
      (minQueryLength > 0 && trimmedLength > 0 && needsMoreChars))

  return (
    <div className="form-field autocomplete" ref={containerRef}>
      <label htmlFor={id} className="field-label">
        {label}
        {!required && <span className="field-optional"> (optional)</span>}
      </label>

      <div className="autocomplete-input-wrap">
        <input
          id={id}
          type="text"
          role="combobox"
          aria-expanded={showDropdown}
          aria-controls={listboxId}
          aria-autocomplete="list"
          autoComplete="off"
          placeholder={placeholder}
          value={displayValue}
          disabled={disabled}
          required={required}
          onFocus={() => {
            if (!disabled) setIsOpen(true)
          }}
          onChange={(e) => handleInputChange(e.target.value)}
          onKeyDown={handleKeyDown}
          className="text-input autocomplete-input"
        />

        {!disabled && (displayValue.length > 0 || selectedItem) && (
          <button
            type="button"
            className="autocomplete-clear"
            onClick={handleClear}
            aria-label={`Clear ${label.toLowerCase()}`}
          >
            &times;
          </button>
        )}
      </div>

      {helperText && <span className="field-helper">{helperText}</span>}

      {showDropdown && (
        <div
          id={listboxId}
          role="listbox"
          className="autocomplete-dropdown"
          aria-label={`${label} suggestions`}
        >
          {minQueryLength > 0 && needsMoreChars ? (
            <div className="autocomplete-status">
              Type at least {minQueryLength} characters to search
            </div>
          ) : isLoading ? (
            <div className="autocomplete-status">Searching...</div>
          ) : errorMessage ? (
            <div className="autocomplete-status autocomplete-status--error">
              {errorMessage}
            </div>
          ) : options.length === 0 ? (
            <div className="autocomplete-status">{emptyMessage}</div>
          ) : (
            options.map((item, index) => {
              const subtitle = formatSubtitle ? formatSubtitle(item) : item.subtitle
              const isHighlighted = index === highlightedIndex
              const isSelected = selectedItem?.id === item.id
              return (
                <button
                  key={item.id}
                  type="button"
                  role="option"
                  aria-selected={isSelected}
                  className={`autocomplete-option ${
                    isHighlighted ? 'autocomplete-option--active' : ''
                  }`}
                  onMouseDown={(e) => {
                    e.preventDefault()
                    handleSelect(item)
                  }}
                  onMouseEnter={() => setHighlightedIndex(index)}
                >
                  <span className="autocomplete-option-name">{item.name}</span>
                  {subtitle && (
                    <span className="autocomplete-option-sub">{subtitle}</span>
                  )}
                </button>
              )
            })
          )}
        </div>
      )}
    </div>
  )
}
