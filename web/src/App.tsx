import { useMemo, useState } from 'react'
import { type Language, type TextKey, pickLanguage, translate } from './i18n'
import { MapPage, ModesPage, ResourcesPage } from './pages'
import { useStatus } from './useStatus'

type Tab = 'resources' | 'modes' | 'map'
const TABS: [Tab, TextKey][] = [
  ['resources', 'tabResources'],
  ['modes', 'tabModes'],
  ['map', 'tabMap'],
]

export function App() {
  const language: Language = useMemo(() => pickLanguage(navigator.language), [])
  const t = (key: TextKey) => translate(language, key)
  const [tab, setTab] = useState<Tab>('resources')
  const { status, error, busy, notice, run, reload } = useStatus()

  let line: string
  let tone = 'bg-amber'
  if (error) {
    tone = 'bg-rust'
    line =
      error.status === 503
        ? t('statusDown')
        : error.status === 504 || error.reason === 'timeout'
          ? t('statusTimeout')
          : error.status === 403
            ? t('statusDenied')
            : error.status === 0
              ? t('statusNetwork')
              : t('statusError')
  } else if (!status) {
    tone = 'bg-dust'
    line = t('working')
  } else if (status.game.running) {
    line = t('statusActive')
  } else {
    tone = 'bg-dust'
    line = t('statusNoGame')
  }

  const scrapValue = status?.values.scrap?.value
  const scrap = scrapValue === undefined ? null : Math.round(scrapValue).toLocaleString(language)

  const page = {
    status,
    language,
    busy,
    run: (tokens: string[]) => void run(tokens),
    reload: () => void reload(),
  }
  return (
    <div className="mx-auto flex min-h-dvh max-w-md flex-col">
      <header className="sticky top-0 z-10 bg-ground px-4 pb-2 pt-[max(1rem,env(safe-area-inset-top))]">
        <div className="flex items-center justify-between gap-3">
          <div className="min-w-0">
            <h1 className="text-2xl font-semibold tracking-[0.2em]">{t('appName')}</h1>
            <div
              role="status"
              className="mt-1 flex items-center gap-2 text-xs uppercase tracking-wider text-dust"
            >
              <span className={`inline-block h-2 w-2 shrink-0 rounded-full ${tone}`} />
              <span>{line}</span>
              {busy && <span className="ml-2 text-amber">{t('working')}</span>}
            </div>
          </div>
          {scrap !== null && (
            <div className="flex shrink-0 flex-col items-end" aria-label={t('scrap')}>
              <span className="text-xs uppercase tracking-widest text-dust">{t('scrap')}</span>
              <span className="text-4xl font-semibold leading-none text-amber">{scrap}</span>
            </div>
          )}
        </div>
        {notice && !error && <div className="mt-1 truncate text-xs text-dust">{notice}</div>}
      </header>
      <main className="flex-1 px-4 pb-28 pt-2">
        {tab === 'resources' && <ResourcesPage {...page} />}
        {tab === 'modes' && <ModesPage {...page} />}
        {tab === 'map' && <MapPage {...page} />}
      </main>
      <nav className="fixed inset-x-0 bottom-0 z-10 bg-ground pb-[env(safe-area-inset-bottom)]">
        <div className="mx-auto flex max-w-md border-t border-line">
          {TABS.map(([id, key]) => (
            <button
              key={id}
              type="button"
              onClick={() => setTab(id)}
              aria-current={tab === id ? 'page' : undefined}
              className={`flex-1 py-4 text-sm font-medium uppercase tracking-widest ${
                tab === id ? 'border-t-2 border-amber text-amber' : 'border-t-2 border-transparent text-bone'
              }`}
            >
              {t(key)}
            </button>
          ))}
        </div>
      </nav>
    </div>
  )
}
