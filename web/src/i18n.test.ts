import { describe, expect, it } from 'vitest'
import { STRINGS, pickLanguage, translate } from './i18n'

describe('i18n', () => {
  it('has the same keys in both languages', () => {
    expect(Object.keys(STRINGS.pt).sort()).toEqual(Object.keys(STRINGS.en).sort())
  })

  it('has no empty text', () => {
    for (const lang of ['en', 'pt'] as const)
      for (const [key, text] of Object.entries(STRINGS[lang])) expect(text, `${lang}.${key}`).not.toBe('')
  })

  it('picks Portuguese for any pt locale and English otherwise', () => {
    expect(pickLanguage('pt-BR')).toBe('pt')
    expect(pickLanguage('pt')).toBe('pt')
    expect(pickLanguage('en-US')).toBe('en')
    expect(pickLanguage('de')).toBe('en')
    expect(pickLanguage(undefined)).toBe('en')
  })

  it('falls back to the key for an unknown text', () => {
    expect(translate('en', 'nope' as never)).toBe('nope')
  })
})
