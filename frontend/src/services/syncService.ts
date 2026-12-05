import { syncPostsBatch } from '../api/posts'
import { signalDb } from '../db/signalDb'
import type { CreatePostPayload, Post, PostFilters } from '../types/post'

export interface SyncSummary {
  attempted: number
  syncedCount: number
  failedCount: number
  error: string | null
}

let inFlightSync: Promise<SyncSummary> | null = null

function generateUuid(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID()
  }
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (char) => {
    const rand = Math.floor(Math.random() * 16)
    const value = char === 'x' ? rand : (rand & 0x3) | 0x8
    return value.toString(16)
  })
}

export async function createLocalPost(
  payload: CreatePostPayload,
): Promise<Post> {
  const newPost: Post = {
    id: generateUuid(),
    city_id: payload.city_id,
    city: payload.city,
    area_id: payload.area_id,
    area: payload.area,
    category: payload.category,
    description: payload.description.trim(),
    created_at: new Date().toISOString(),
    sync_status: 'pending',
  }

  await signalDb.posts.put(newPost)
  return newPost
}

export async function getPendingCount(): Promise<number> {
  return signalDb.posts.where('sync_status').equals('pending').count()
}

export async function cacheServerPosts(serverPosts: Post[]): Promise<void> {
  if (serverPosts.length === 0) return

  await signalDb.transaction('rw', signalDb.posts, async () => {
    const normalized = serverPosts.map((post) => ({
      ...post,
      sync_status: 'synced' as const,
    }))
    await signalDb.posts.bulkPut(normalized)
  })
}

function matchesFilters(post: Post, filters: Partial<PostFilters>): boolean {
  if (filters.city_id != null && post.city_id !== filters.city_id) {
    return false
  }
  if (filters.area_id != null && post.area_id !== filters.area_id) {
    return false
  }
  if (filters.category && post.category !== filters.category) {
    return false
  }
  return true
}

export async function getMergedPosts(
  filters: Partial<PostFilters>,
  serverPosts?: Post[],
): Promise<Post[]> {
  const localPosts = await signalDb.posts.toArray()
  const mergedById = new Map<string, Post>()

  // Start with local posts
  for (const post of localPosts) {
    mergedById.set(post.id, post)
  }

  // Server posts take precedence as synced truth when UUIDs match
  if (serverPosts) {
    for (const post of serverPosts) {
      mergedById.set(post.id, { ...post, sync_status: 'synced' })
    }
  }

  return Array.from(mergedById.values())
    .filter((post) => matchesFilters(post, filters))
    .sort(
      (a, b) =>
        new Date(b.created_at).getTime() - new Date(a.created_at).getTime(),
    )
}

async function runSync(): Promise<SyncSummary> {
  if (typeof navigator !== 'undefined' && !navigator.onLine) {
    const pendingCount = await getPendingCount()
    return {
      attempted: pendingCount,
      syncedCount: 0,
      failedCount: pendingCount,
      error: 'You are currently offline. Pending reports are saved locally.',
    }
  }

  const pendingPosts = await signalDb.posts
    .where('sync_status')
    .equals('pending')
    .toArray()

  if (pendingPosts.length === 0) {
    return {
      attempted: 0,
      syncedCount: 0,
      failedCount: 0,
      error: null,
    }
  }

  try {
    const result = await syncPostsBatch(
      pendingPosts.map((post) => ({
        id: post.id,
        city_id: post.city_id,
        area_id: post.area_id,
        category: post.category,
        description: post.description,
        created_at: post.created_at,
      })),
    )

    if (result.syncedIds.length > 0) {
      await signalDb.transaction('rw', signalDb.posts, async () => {
        for (const id of result.syncedIds) {
          await signalDb.posts.update(id, { sync_status: 'synced' })
        }
      })
    }

    const syncedSet = new Set(result.syncedIds)
    const remainingFailed = pendingPosts.filter((p) => !syncedSet.has(p.id))

    const failedError =
      remainingFailed.length > 0
        ? result.failed[0]?.error ||
          `${remainingFailed.length} report(s) could not be synced and will be retried.`
        : null

    return {
      attempted: pendingPosts.length,
      syncedCount: result.syncedIds.length,
      failedCount: remainingFailed.length,
      error: failedError,
    }
  } catch (error) {
    return {
      attempted: pendingPosts.length,
      syncedCount: 0,
      failedCount: pendingPosts.length,
      error:
        error instanceof Error
          ? error.message
          : 'Synchronization failed. Pending reports remain safely stored locally.',
    }
  }
}

export function syncPendingPosts(): Promise<SyncSummary> {
  if (!inFlightSync) {
    inFlightSync = runSync().finally(() => {
      inFlightSync = null
    })
  }
  return inFlightSync
}
