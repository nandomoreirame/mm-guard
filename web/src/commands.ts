// The tokens the page sends. The backend only accepts these shapes (server/mm_guard_web/commands.py).

export const FILL_NAMES = [
  'health',
  'water',
  'car',
  'fuel',
  'nitro',
  'rifle',
  'shotgun',
  'thunder',
  'all',
] as const
export type FillName = (typeof FILL_NAMES)[number]

export const MODE_NAMES = ['god', 'jump', 'fury', 'harpoon'] as const
export type ModeName = (typeof MODE_NAMES)[number]

// The automatic switches on the page, and the service names each one controls.
export const AUTO_KEYS = ['nitro', 'car', 'ammo', 'fuel', 'heal'] as const
export type AutoKey = (typeof AUTO_KEYS)[number]
const AUTO_NAMES: Record<AutoKey, readonly string[]> = {
  nitro: ['nitro'],
  car: ['car'],
  ammo: ['rifle', 'shotgun', 'thunder'],
  fuel: ['fuel'],
  heal: ['heal'],
}
// God mode keeps the car and Max at full health, so these two switches are off and locked while it is on.
export const GOD_LOCKED: readonly AutoKey[] = ['heal', 'car']

export const HIDE_CATEGORIES = [
  'scarecrow',
  'deathrun',
  'dig',
  'legend',
  'sniper',
  'treasure',
  'intel',
  'digencounter',
  'minefield',
  'campcleared',
  'encounter',
] as const
export type HideCategory = (typeof HIDE_CATEGORIES)[number]

export const fillToken = (name: FillName): string[] => [name]
export const scrapToken = (amount: number): string[] => [`scrap=${amount}`]
export const modeToken = (name: ModeName, on: boolean): string[] => [`${name}=${on ? 'on' : 'off'}`]

export function isAutoOn(auto: readonly string[], key: AutoKey): boolean {
  return AUTO_NAMES[key].some((name) => auto.includes(name))
}

export function autoToken(auto: readonly string[], key: AutoKey, on: boolean): string[] {
  const names = new Set(auto)
  for (const name of AUTO_NAMES[key]) {
    if (on) names.add(name)
    else names.delete(name)
  }
  return [names.size ? `auto=${[...names].sort().join(',')}` : 'auto=off']
}

export function hideToken(hidden: readonly string[], category: HideCategory | 'all', on: boolean): string[] {
  const next = new Set(hidden)
  const targets = category === 'all' ? HIDE_CATEGORIES : [category]
  for (const name of targets) {
    if (on) next.add(name)
    else next.delete(name)
  }
  const ordered = HIDE_CATEGORIES.filter((name) => next.has(name))
  return [ordered.length ? `hide=${ordered.join(',')}` : 'hide=off']
}
