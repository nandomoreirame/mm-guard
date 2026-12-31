import { describe, expect, it } from 'vitest'
import { ammoRows, nitroSegments, percent } from './status'

describe('percent', () => {
  it('rounds and clamps', () => {
    expect(percent({ value: 800, max: 1000 })).toBe(80)
    expect(percent({ value: 1500, max: 1000 })).toBe(100)
    expect(percent({ value: -3, max: 1000 })).toBe(0)
    expect(percent({ value: 30.8, max: 44 })).toBe(70)
  })

  it('has no number without a reading or a maximum', () => {
    expect(percent(undefined)).toBeNull()
    expect(percent({ value: 5, max: 0 })).toBeNull()
  })
})

describe('ammo', () => {
  it('lists the weapons the service reads, in a fixed order, with their counts', () => {
    const rows = ammoRows({ rifle: { value: 98, max: 99 }, shotgun: { value: 85, max: 99 } })
    expect(rows).toEqual([
      { name: 'shotgun', count: 85 },
      { name: 'rifle', count: 98 },
    ])
  })

  it('is empty without a reading', () => {
    expect(ammoRows(undefined)).toEqual([])
  })
})

describe('boost segments', () => {
  it('counts whole charges against the capacity', () => {
    expect(nitroSegments({ value: 3, max: 3 })).toEqual({ total: 3, full: 3 })
    expect(nitroSegments({ value: 1.7, max: 3 })).toEqual({ total: 3, full: 1 })
    expect(nitroSegments({ value: 0, max: 5 })).toEqual({ total: 5, full: 0 })
  })

  it('has no segments without a reading', () => {
    expect(nitroSegments(undefined)).toBeNull()
  })
})
