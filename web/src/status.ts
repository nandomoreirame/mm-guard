export interface Reading {
  value: number
  max: number
}

export interface AmmoReading extends Reading {
  loaded?: number
  cap?: number
}

export interface Modes {
  god: boolean
  jump: boolean
  fury: boolean
  harpoon: boolean
  hidden: string[]
  auto: string[]
}

export interface Status {
  service: string
  game: { running: boolean; pid: number | null; build: string | null; supported: boolean | null }
  modes: Modes
  values: {
    health?: Reading
    water?: Reading
    car?: Reading
    fuel?: Reading
    nitro?: Reading
    scrap?: Reading
    ammo?: Record<string, AmmoReading>
  }
  last_result?: string
}

export const EMPTY_MODES: Modes = {
  god: false,
  jump: false,
  fury: false,
  harpoon: false,
  hidden: [],
  auto: [],
}

export function percent(reading: Reading | undefined): number | null {
  if (!reading || !(reading.max > 0)) return null
  return Math.min(100, Math.max(0, Math.round((reading.value / reading.max) * 100)))
}

const AMMO_ORDER = ['shotgun', 'rifle', 'thunder'] as const

export function ammoRows(ammo: Record<string, Reading> | undefined): { name: string; count: number }[] {
  if (!ammo) return []
  return AMMO_ORDER.filter((name) => ammo[name]).map((name) => ({
    name,
    count: Math.round(ammo[name].value),
  }))
}

export function nitroSegments(reading: Reading | undefined): { total: number; full: number } | null {
  if (!reading || !(reading.max >= 1)) return null
  return {
    total: Math.round(reading.max),
    full: Math.min(Math.round(reading.max), Math.floor(reading.value + 1e-6)),
  }
}
