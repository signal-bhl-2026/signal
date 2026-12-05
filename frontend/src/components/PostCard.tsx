import { CATEGORY_LABELS } from '../types/post'
import type { Post } from '../types/post'

interface PostCardProps {
  post: Post
}

function formatDateTime(isoString: string): string {
  const date = new Date(isoString)
  if (Number.isNaN(date.getTime())) {
    return isoString
  }
  return new Intl.DateTimeFormat(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date)
}

export function PostCard({ post }: PostCardProps) {
  const categoryLabel = CATEGORY_LABELS[post.category] ?? post.category

  return (
    <article className="post-card">
      <header className="post-card-header">
        <span className={`category-badge category-badge--${post.category}`}>
          {categoryLabel}
        </span>
        <time className="post-time" dateTime={post.created_at}>
          {formatDateTime(post.created_at)}
        </time>
      </header>

      <p className="post-description">{post.description}</p>

      <footer className="post-meta">
        <span className="post-location">
          {post.area ? `${post.city} · ${post.area}` : post.city}
        </span>
        <span
          className={`sync-badge ${
            post.sync_status === 'pending'
              ? 'sync-badge--pending'
              : 'sync-badge--synced'
          }`}
        >
          {post.sync_status === 'pending' ? 'Pending' : 'Synced'}
        </span>
      </footer>
    </article>
  )
}
