import Dexie, { type Table } from 'dexie'
import type { CachedAIReport } from '../types/aiReport'
import type { AreaOption, CityOption } from '../types/location'
import type { Post } from '../types/post'

export class SignalDatabase extends Dexie {
  posts!: Table<Post, string>
  cities!: Table<CityOption, number>
  areas!: Table<AreaOption, number>
  aiReports!: Table<CachedAIReport, string>

  constructor() {
    super('signal_db')
    this.version(1).stores({
      posts: 'id, city_id, area_id, category, created_at, sync_status',
      cities: 'id, name',
      areas: 'id, city_id, name',
    })
    this.version(2).stores({
      posts: 'id, city_id, area_id, category, created_at, sync_status',
      cities: 'id, name',
      areas: 'id, city_id, name',
      aiReports: 'key',
    })
  }
}

export const signalDb = new SignalDatabase()
