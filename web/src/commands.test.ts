import { describe, expect, it } from 'vitest'
import {
  AUTO_KEYS,
  GOD_LOCKED,
  HIDE_CATEGORIES,
  autoToken,
  fillToken,
  hideToken,
  isAutoOn,
  modeToken,
  scrapToken,
} from './commands'

describe('tokens', () => {
  it('builds fill, scrap and mode tokens', () => {
    expect(fillToken('water')).toEqual(['water'])
    expect(fillToken('all')).toEqual(['all'])
    expect(scrapToken(5000)).toEqual(['scrap=5000'])
    expect(modeToken('god', true)).toEqual(['god=on'])
    expect(modeToken('harpoon', false)).toEqual(['harpoon=off'])
  })
})

describe('automatic switches', () => {
  it('maps the ammo switch to the three weapons', () => {
    expect(autoToken([], 'ammo', true)).toEqual(['auto=rifle,shotgun,thunder'])
    expect(isAutoOn(['rifle', 'shotgun', 'thunder'], 'ammo')).toBe(true)
    expect(isAutoOn(['rifle'], 'ammo')).toBe(true)
    expect(isAutoOn(['nitro'], 'ammo')).toBe(false)
  })

  it('adds and removes one switch without touching the others', () => {
    expect(autoToken(['car'], 'nitro', true)).toEqual(['auto=car,nitro'])
    expect(autoToken(['car', 'nitro'], 'car', false)).toEqual(['auto=nitro'])
    expect(autoToken(['car', 'rifle', 'shotgun'], 'ammo', false)).toEqual(['auto=car'])
  })

  it('turns everything off with auto=off when nothing is left', () => {
    expect(autoToken(['nitro'], 'nitro', false)).toEqual(['auto=off'])
  })

  it('knows the keys and which ones god mode locks', () => {
    expect(AUTO_KEYS).toEqual(['nitro', 'car', 'ammo', 'fuel', 'heal'])
    expect(GOD_LOCKED).toEqual(['heal', 'car'])
  })
})

describe('map markers', () => {
  it('has the eleven categories the service knows', () => {
    expect(HIDE_CATEGORIES).toHaveLength(11)
  })

  it('hides one category and shows it again', () => {
    expect(hideToken([], 'sniper', true)).toEqual(['hide=sniper'])
    expect(hideToken(['sniper', 'dig'], 'dig', false)).toEqual(['hide=sniper'])
    expect(hideToken(['dig'], 'dig', false)).toEqual(['hide=off'])
  })

  it('hides or shows everything at once', () => {
    expect(hideToken([], 'all', true)).toEqual([`hide=${[...HIDE_CATEGORIES].join(',')}`])
    expect(hideToken([...HIDE_CATEGORIES], 'all', false)).toEqual(['hide=off'])
  })
})
