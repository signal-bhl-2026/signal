import { useCallback, useEffect, useLayoutEffect, useState } from 'react'
import { fetchPosts } from '../api/posts'
import { AIReportPanel } from '../components/AIReportPanel'
import { CreatePostForm } from '../components/CreatePostForm'
import { FilterBar } from '../components/FilterBar'
import { Header } from '../components/Header'
import { PostFeed } from '../components/PostFeed'
import { useNetworkStatus } from '../hooks/useNetworkStatus'
import {
  cacheServerPosts,
  createLocalPost,
  getMergedPosts,
  getPendingCount,
  syncPendingPosts,
} from '../services/syncService'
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
  hours: null,
}

export function HomePage() {
  const isOnline = useNetworkStatus()

  // Avoid the browser restoring a stale feed position after a full reload.
  useLayoutEffect(() => {
    const previousRestoration = window.history.scrollRestoration
    window.history.scrollRestoration = 'manual'
    window.scrollTo({ top: 0, left: 0, behavior: 'instant' })

    return () => {
      window.history.scrollRestoration = previousRestoration
    }
  }, [])

  const [posts, setPosts] = useState<Post[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [offlineNotice, setOfflineNotice] = useState<string | null>(null)

  const [pendingCount, setPendingCount] = useState(0)
  const [isSyncing, setIsSyncing] = useState(false)
  const [syncMessage, setSyncMessage] = useState<string | null>(null)

  const [filterCity, setFilterCity] = useState<CityOption | null>(null)
  const [filterArea, setFilterArea] = useState<AreaOption | null>(null)
  const [filterCategory, setFilterCategory] = useState<PostCategory | ''>('')
  const [filterHours, setFilterHours] = useState<number | null>(null)
  const [appliedFilters, setAppliedFilters] =
    useState<PostFilters>(EMPTY_FILTERS)
  const [reloadToken, setReloadToken] = useState(0)

  const hasActiveFilters = Boolean(
    appliedFilters.city_id != null ||
      appliedFilters.area_id != null ||
      appliedFilters.category ||
      appliedFilters.hours != null,
  )

  const refreshPendingCount = useCallback(async () => {
    const count = await getPendingCount()
    setPendingCount(count)
  }, [])

  const runSyncNow = useCallback(async () => {
    setIsSyncing(true)
    setSyncMessage(null)
    try {
      const result = await syncPendingPosts()
      await refreshPendingCount()

      if (result.error) {
        setSyncMessage(result.error)
      } else if (result.syncedCount > 0) {
        setSyncMessage(`Synced ${result.syncedCount} report(s).`)
      }

      setReloadToken((n) => n + 1)
    } finally {
      setIsSyncing(false)
    }
  }, [refreshPendingCount])

  // Auto-sync on startup and whenever connectivity returns
  useEffect(() => {
    let cancelled = false

    async function startupSync() {
      const count = await getPendingCount()
      if (cancelled) return
      setPendingCount(count)

      if (isOnline && count > 0) {
        setIsSyncing(true)
        setSyncMessage(null)
        try {
          const result = await syncPendingPosts()
          if (cancelled) return
          const nextCount = await getPendingCount()
          if (cancelled) return
          setPendingCount(nextCount)
          if (result.error) {
            setSyncMessage(result.error)
          } else if (result.syncedCount > 0) {
            setSyncMessage(`Synced ${result.syncedCount} report(s).`)
          }
          setReloadToken((n) => n + 1)
        } finally {
          if (!cancelled) {
            setIsSyncing(false)
          }
        }
      }
    }

    void startupSync()
    return () => {
      cancelled = true
    }
  }, [isOnline])

  // Load merged feed (local IndexedDB + Django API when available)
  useEffect(() => {
    const controller = new AbortController()

    async function load() {
      setIsLoading(true)
      setErrorMessage(null)
      setOfflineNotice(null)

      const localMerged = await getMergedPosts(appliedFilters)
      if (!controller.signal.aborted && localMerged.length > 0) {
        setPosts(localMerged)
      }

      if (!isOnline) {
        if (!controller.signal.aborted) {
          setPosts(localMerged)
          setOfflineNotice('Offline mode: showing locally stored reports.')
          setIsLoading(false)
        }
        return
      }

      try {
        const serverPosts = await fetchPosts(appliedFilters, controller.signal)
        await cacheServerPosts(serverPosts)
        const merged = await getMergedPosts(appliedFilters, serverPosts)
        if (!controller.signal.aborted) {
          setPosts(merged)
        }
      } catch (error) {
        if (controller.signal.aborted) return
        const message =
          error instanceof Error
            ? error.message
            : 'Unable to reach the server.'
        if (localMerged.length > 0) {
          setPosts(localMerged)
          setOfflineNotice(
            `Backend unavailable (${message}). Showing locally stored reports.`,
          )
        } else {
          setErrorMessage(message)
        }
      } finally {
        if (!controller.signal.aborted) {
          setIsLoading(false)
        }
      }
    }

    void load()
    return () => controller.abort()
  }, [appliedFilters, reloadToken, isOnline])

  const handleFilterCityChange = useCallback((city: CityOption | null) => {
    setFilterCity(city)
    setFilterArea(null)
  }, [])

  const handleApplyFilters = useCallback(() => {
    setAppliedFilters({
      city_id: filterCity ? filterCity.id : null,
      area_id: filterArea ? filterArea.id : null,
      category: filterCategory,
      hours: filterHours,
    })
  }, [filterCity, filterArea, filterCategory, filterHours])

  const handleResetFilters = useCallback(() => {
    setFilterCity(null)
    setFilterArea(null)
    setFilterCategory('')
    setFilterHours(null)
    setAppliedFilters(EMPTY_FILTERS)
  }, [])

  const handleRetry = useCallback(() => {
    setReloadToken((n) => n + 1)
  }, [])

  const handleCreatePost = useCallback(
    async (payload: CreatePostPayload) => {
      // 1. Save locally first (generates UUID, marks pending)
      await createLocalPost(payload)

      // 2. Immediately update feed and pending counter
      const updated = await getMergedPosts(appliedFilters)
      setPosts(updated)
      await refreshPendingCount()

      // 3. Attempt synchronization if online (never discard on failure)
      if (isOnline) {
        await runSyncNow()
      }
    },
    [appliedFilters, isOnline, refreshPendingCount, runSyncNow],
  )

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
              <span className="eyebrow">Live community intelligence</span>
              <h1 id="feed-heading" className="feed-title">
                What’s happening nearby.
              </h1>
              <p className="feed-subtitle">
                A calm, reliable pulse on the issues your neighbours are seeing.
              </p>
            </div>
          </div>

          <div className="feed-toolbar" aria-label="Feed controls">
            <span className="feed-toolbar-label">Community reports</span>
            <div className="feed-actions">
              <button
                type="button"
                className="btn btn--secondary"
                onClick={() => void runSyncNow()}
                disabled={isSyncing || !isOnline}
              >
                {isSyncing
                  ? 'Syncing...'
                  : pendingCount > 0
                    ? `Sync Now (${pendingCount})`
                    : 'Sync Now'}
              </button>
              <button
                type="button"
                className="btn btn--ghost"
                onClick={handleRetry}
                disabled={isLoading}
              >
                Refresh
              </button>
            </div>
          </div>

          {syncMessage && (
            <div className="alert alert--warning" role="status">
              {syncMessage}
            </div>
          )}

          {offlineNotice && (
            <div className="alert alert--warning" role="status">
              {offlineNotice}
            </div>
          )}

          <FilterBar
            selectedCity={filterCity}
            selectedArea={filterArea}
            category={filterCategory}
            hours={filterHours}
            hasActiveFilters={hasActiveFilters}
            onCityChange={handleFilterCityChange}
            onAreaChange={setFilterArea}
            onCategoryChange={setFilterCategory}
            onHoursChange={setFilterHours}
            onApply={handleApplyFilters}
            onReset={handleResetFilters}
          />

          <AIReportPanel
            selectedCity={filterCity}
            selectedArea={filterArea}
            isOnline={isOnline}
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
