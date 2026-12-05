export type PostCategory =
  | 'heating'
  | 'electricity'
  | 'water'
  | 'transport'
  | 'weather'
  | 'safety'
  | 'other'

export interface CategoryOption {
  value: PostCategory
  label: string
}

export const CATEGORY_OPTIONS: CategoryOption[] = [
  { value: 'heating', label: 'Heating' },
  { value: 'electricity', label: 'Electricity' },
  { value: 'water', label: 'Water' },
  { value: 'transport', label: 'Transport' },
  { value: 'weather', label: 'Weather' },
  { value: 'safety', label: 'Safety' },
  { value: 'other', label: 'Other' },
]

export const CATEGORY_LABELS: Record<PostCategory, string> = {
  heating: 'Heating',
  electricity: 'Electricity',
  water: 'Water',
  transport: 'Transport',
  weather: 'Weather',
  safety: 'Safety',
  other: 'Other',
}

export type SyncStatus = 'pending' | 'synced'

export interface Post {
  id: string
  city_id: number
  city: string
  area_id: number | null
  area: string | null
  category: PostCategory
  description: string
  created_at: string
  sync_status: SyncStatus
}

export interface CreatePostPayload {
  city_id: number
  city: string
  area_id: number | null
  area: string | null
  category: PostCategory
  description: string
}

export interface PostFilters {
  city_id: number | null
  area_id: number | null
  category: PostCategory | ''
}

export const MAX_DESCRIPTION_LENGTH = 300
