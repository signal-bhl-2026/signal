import type { Post } from '../types/post'
import { PostCard } from './PostCard'

interface PostFeedProps {
  posts: Post[]
  isLoading: boolean
  errorMessage: string | null
  hasActiveFilters: boolean
  onRetry: () => void
  onResetFilters: () => void
}

export function PostFeed({
  posts,
  isLoading,
  errorMessage,
  hasActiveFilters,
  onRetry,
  onResetFilters,
}: PostFeedProps) {
  if (isLoading) {
    return (
      <div className="state-box" role="status" aria-live="polite">
        <p className="state-title">Loading reports...</p>
        <p className="state-text">Fetching the latest community updates.</p>
      </div>
    )
  }

  if (errorMessage) {
    return (
      <div className="state-box state-box--error" role="alert">
        <p className="state-title">Could not load reports</p>
        <p className="state-text">{errorMessage}</p>
        <button type="button" className="btn btn--secondary" onClick={onRetry}>
          Try Again
        </button>
      </div>
    )
  }

  if (posts.length === 0) {
    return (
      <div className="state-box">
        <p className="state-title">
          {hasActiveFilters
            ? 'No reports match your filters'
            : 'No reports yet'}
        </p>
        <p className="state-text">
          {hasActiveFilters
            ? 'Try adjusting or clearing your city, area, or category filters.'
            : 'Be the first to report an issue in your city or neighbourhood.'}
        </p>
        {hasActiveFilters && (
          <button
            type="button"
            className="btn btn--secondary"
            onClick={onResetFilters}
          >
            Clear Filters
          </button>
        )}
      </div>
    )
  }

  return (
    <div className="post-list" aria-live="polite">
      {posts.map((post) => (
        <PostCard key={post.id} post={post} />
      ))}
    </div>
  )
}
