import { useCallback, useEffect, useState } from 'react'
import { createPost, fetchPosts } from '../api/posts'
import { CreatePostForm } from '../components/CreatePostForm'
import { FilterBar } from '../components/FilterBar'
import { Header } from '../components/Header'
import { PostFeed } from '../components/PostFeed'
import { useNetworkStatus } from '../hooks/useNetworkStatus'
import type { AreaOption, CityOption } from '../types/location'
import type {
  CreatePostPayload,
  Post,
  PostCategory,
  PostFilters,
} from '../types/post'

const EMPTY_FILTERS: PostFilters = {
  city_id: null,
  area_id: null,
  category: '',
}

export function HomePage() {
  const isOnline = useNetworkStatus()

  const [posts, setPosts] = useState<Post[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)

  const [filterCity, setFilterCity] = useState<CityOption | null>(null)
  const [filterArea, setFilterArea] = useState<AreaOption | null>(null)
  const [filterCategory, setFilterCategory] = useState<PostCategory | ''>('')
  const [appliedFilters, setAppliedFilters] =
    useState<PostFilters>(EMPTY_FILTERS)
  const [reloadToken, setReloadToken] = useState(0)

  const hasActiveFilters = Boolean(
    appliedFilters.city_id != null ||
      appliedFilters.area_id != null ||
      appliedFilters.category,
  )

  useEffect(() => {
    const controller = new AbortController()

    async function load() {
      setIsLoading(true)
      setErrorMessage(null)
      try {
        const data = await fetchPosts(appliedFilters, controller.signal)
        setPosts(data)
      } catch (error) {
        if (controller.signal.aborted) return
        const message =
          error instanceof Error
            ? error.message
            : 'Unable to reach the server.'
        setErrorMessage(message)
      } finally {
        if (!controller.signal.aborted) {
          setIsLoading(false)
        }
      }
    }

    void load()
    return () => controller.abort()
  }, [appliedFilters, reloadToken])

  const handleFilterCityChange = useCallback((city: CityOption | null) => {
    setFilterCity(city)
    setFilterArea(null)
  }, [])

  const handleApplyFilters = useCallback(() => {
    setAppliedFilters({
      city_id: filterCity ? filterCity.id : null,
      area_id: filterArea ? filterArea.id : null,
      category: filterCategory,
    })
  }, [filterCity, filterArea, filterCategory])

  const handleResetFilters = useCallback(() => {
    setFilterCity(null)
    setFilterArea(null)
    setFilterCategory('')
    setAppliedFilters(EMPTY_FILTERS)
  }, [])

  const handleRetry = useCallback(() => {
    setReloadToken((n) => n + 1)
  }, [])

  const handleCreatePost = useCallback(async (payload: CreatePostPayload) => {
    await createPost(payload)
    setReloadToken((n) => n + 1)
  }, [])

  return (
    <div id="top" className="app-shell">
      <Header isOnline={isOnline} />

      <main className="container main-layout">
        <aside className="sidebar-column">
          <CreatePostForm
            isOnline={isOnline}
            onCreatePost={handleCreatePost}
          />
        </aside>

        <section
          id="community-feed"
          className="feed-column"
          aria-labelledby="feed-heading"
        >
          <div className="feed-header">
            <div>
              <h1 id="feed-heading" className="feed-title">
                Community Feed
              </h1>
              <p className="feed-subtitle">
                Latest reports from residents, newest first.
              </p>
            </div>
            <button
              type="button"
              className="btn btn--ghost"
              onClick={handleRetry}
              disabled={isLoading}
            >
              Refresh
            </button>
          </div>

          <FilterBar
            selectedCity={filterCity}
            selectedArea={filterArea}
            category={filterCategory}
            hasActiveFilters={hasActiveFilters}
            onCityChange={handleFilterCityChange}
            onAreaChange={setFilterArea}
            onCategoryChange={setFilterCategory}
            onApply={handleApplyFilters}
            onReset={handleResetFilters}
          />

          <PostFeed
            posts={posts}
            isLoading={isLoading}
            errorMessage={errorMessage}
            hasActiveFilters={hasActiveFilters}
            onRetry={handleRetry}
            onResetFilters={handleResetFilters}
          />
        </section>
      </main>
    </div>
  )
}
