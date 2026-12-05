export interface CityOption {
  id: number
  name: string
  voivodeship: string
}

export interface AreaOption {
  id: number
  name: string
  city_id: number
  source?: string
  is_verified?: boolean
}
