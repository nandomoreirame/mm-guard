import {
  AUTO_KEYS,
  GOD_LOCKED,
  HIDE_CATEGORIES,
  type AutoKey,
  type FillName,
  type HideCategory,
  type ModeName,
  autoToken,
  fillToken,
  hideToken,
  isAutoOn,
  modeToken,
  scrapToken,
} from './commands'
import type { Language, TextKey } from './i18n'
import { translate } from './i18n'
import { EMPTY_MODES, type Status, ammoRows, nitroSegments, percent } from './status'
import { Bar, Switch, Tile } from './ui'

interface PageProps {
  status: Status | null
  language: Language
  busy: boolean
  run: (tokens: string[]) => void
  reload?: () => void
}

const SCRAP_STEPS = [500, 1000, 5000, 10000]
const t = (language: Language, key: string) => translate(language, key as TextKey)

export function ResourcesPage({ status, language, busy, run, reload }: PageProps) {
  const live = Boolean(status?.game.running)
  const values = status?.values ?? {}
  const disabled = busy || !live
  const percentTile = (key: 'health' | 'water' | 'car' | 'fuel') => {
    const value = percent(values[key])
    return (
      <Tile
        key={key}
        title={t(language, key)}
        disabled={disabled}
        onPress={() => run(fillToken(key as FillName))}
      >
        {value === null ? (
          <span className="text-sm text-dust">{t(language, 'noReading')}</span>
        ) : (
          <>
            <span className="mb-2 block text-3xl font-semibold">{value}%</span>
            <Bar percent={value} />
          </>
        )}
      </Tile>
    )
  }
  const boost = nitroSegments(values.nitro)
  const ammo = ammoRows(values.ammo)
  return (
    <div className="space-y-3">
      <div className="flex gap-2">
        <button
          type="button"
          disabled={disabled}
          onClick={() => run(fillToken('all'))}
          className="flex-1 rounded-md bg-amber py-4 text-lg font-semibold uppercase tracking-widest text-ground enabled:active:opacity-80 disabled:opacity-50"
        >
          {t(language, 'fillAll')}
        </button>
        <button
          type="button"
          disabled={busy}
          onClick={reload}
          aria-label={t(language, 'reload')}
          className="flex items-center gap-2 rounded-md border border-line px-4 text-sm font-medium uppercase tracking-widest text-amber enabled:active:border-amber disabled:opacity-50"
        >
          <svg
            viewBox="0 0 24 24"
            className="h-5 w-5"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            aria-hidden="true"
          >
            <path d="M20 12a8 8 0 1 1-2.6-5.9M20 4v5h-5" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
          {t(language, 'reload')}
        </button>
      </div>
      <div className="grid grid-cols-2 gap-3">
        {percentTile('health')}
        {percentTile('water')}
        <Tile
          title={t(language, 'ammo')}
          disabled={disabled}
          onPress={() => run(['rifle', 'shotgun', 'thunder'])}
        >
          {ammo.length === 0 ? (
            <span className="text-sm text-dust">{t(language, 'noReading')}</span>
          ) : (
            ammo.map((row) => (
              <span key={row.name} className="flex justify-between gap-2 text-xl">
                <span className="uppercase text-dust">{t(language, row.name)}</span>
                <span className="font-semibold">{row.count}</span>
              </span>
            ))
          )}
        </Tile>
        {percentTile('car')}
        {percentTile('fuel')}
        <Tile title={t(language, 'boost')} disabled={disabled} onPress={() => run(fillToken('nitro'))}>
          {boost === null ? (
            <span className="text-sm text-dust">{t(language, 'noReading')}</span>
          ) : (
            <>
              <span className="mb-2 block text-3xl font-semibold">
                {Math.round((boost.full / boost.total) * 100)}%
              </span>
              <span className="flex gap-1">
                {Array.from({ length: boost.total }, (_, i) => (
                  <span
                    key={i}
                    className={`h-1.5 flex-1 rounded-full ${i < boost.full ? 'bg-amber' : 'bg-field'}`}
                  />
                ))}
              </span>
            </>
          )}
        </Tile>
      </div>
      <ScrapBar status={status} language={language} busy={busy} run={run} />
    </div>
  )
}

export function ScrapBar({ status, language, busy, run }: PageProps) {
  const disabled = busy || !status?.game.running
  return (
    <div className="grid grid-cols-4 gap-2 pt-1">
      {SCRAP_STEPS.map((amount) => (
        <button
          key={amount}
          type="button"
          disabled={disabled}
          aria-label={`${t(language, 'scrap')} +${amount}`}
          onClick={() => run(scrapToken(amount))}
          className="rounded-md border border-amber py-3 text-sm font-medium text-amber enabled:active:bg-amber enabled:active:text-ground disabled:opacity-50"
        >
          +{amount >= 1000 ? `${amount / 1000}K` : amount}
        </button>
      ))}
    </div>
  )
}

const AUTO_LABELS: Record<AutoKey, [TextKey, TextKey]> = {
  heal: ['modeHeal', 'hintHeal'],
  ammo: ['modeAmmo', 'hintAmmo'],
  car: ['modeCar', 'hintCar'],
  fuel: ['modeFuel', 'hintFuel'],
  nitro: ['modeBoost', 'hintBoost'],
}
const MODE_LABELS: Partial<Record<ModeName, [TextKey, TextKey]>> = {
  god: ['modeGod', 'hintGod'],
  fury: ['modeFury', 'hintFury'],
  harpoon: ['modeHarpoon', 'hintHarpoon'],
  jump: ['modeJump', 'hintJump'],
}
const MODE_ORDER: ModeName[] = ['god', 'fury']
const AUTO_ORDER: AutoKey[] = ['heal', 'ammo', 'car', 'fuel', 'nitro']

export function ModesPage({ status, language, busy, run }: PageProps) {
  const modes = status?.modes ?? EMPTY_MODES
  const modeRow = (name: ModeName) => {
    const [label, hint] = MODE_LABELS[name]!
    return (
      <Switch
        key={name}
        label={t(language, label)}
        hint={t(language, hint)}
        on={modes[name]}
        disabled={busy}
        onChange={(on) => run(modeToken(name, on))}
      />
    )
  }
  return (
    <div>
      {MODE_ORDER.map(modeRow)}
      {AUTO_ORDER.map((key) => {
        const [label, hint] = AUTO_LABELS[key]
        const locked = modes.god && GOD_LOCKED.includes(key)
        return (
          <Switch
            key={key}
            label={t(language, label)}
            hint={t(language, hint)}
            on={!locked && isAutoOn(modes.auto, key)}
            disabled={busy || locked}
            onChange={(on) => run(autoToken(modes.auto, key, on))}
          />
        )
      })}
      {modeRow('harpoon')}
      {modeRow('jump')}
    </div>
  )
}

export function MapPage({ status, language, busy, run }: PageProps) {
  const hidden = status?.modes.hidden ?? []
  const everything = HIDE_CATEGORIES.every((name) => hidden.includes(name))
  return (
    <div>
      <p className="mb-2 text-xs leading-snug text-dust">{t(language, 'mapHint')}</p>
      <Switch
        label={t(language, 'hideAll')}
        on={everything}
        disabled={busy}
        onChange={(on) => run(hideToken(hidden, 'all', on))}
      />
      {HIDE_CATEGORIES.map((name: HideCategory) => (
        <Switch
          key={name}
          label={t(language, `hide_${name}`)}
          on={hidden.includes(name)}
          disabled={busy}
          onChange={(on) => run(hideToken(hidden, name, on))}
        />
      ))}
    </div>
  )
}

export { AUTO_KEYS }
