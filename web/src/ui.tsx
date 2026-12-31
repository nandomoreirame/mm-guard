import type { ReactNode } from 'react'

export function Switch(props: {
  label: string
  hint?: string
  on: boolean
  disabled?: boolean
  onChange: (on: boolean) => void
}) {
  const { label, hint, on, disabled, onChange } = props
  return (
    <div className={`flex items-center gap-3 border-b border-line px-1 py-3 ${disabled ? 'opacity-50' : ''}`}>
      <div className="min-w-0 flex-1">
        <div className="text-base font-medium uppercase tracking-wider">{label}</div>
        {hint && <div className="mt-0.5 text-xs leading-snug text-dust">{hint}</div>}
      </div>
      <button
        type="button"
        role="switch"
        aria-checked={on}
        aria-label={label}
        disabled={disabled}
        onClick={() => onChange(!on)}
        className={`relative h-8 w-14 shrink-0 rounded-full border transition-colors ${
          on ? 'border-amber bg-amber' : 'border-line bg-field'
        }`}
      >
        <span
          className={`absolute top-1 h-6 w-6 rounded-full bg-ground transition-all ${
            on ? 'left-7' : 'left-1 bg-dust'
          }`}
        />
      </button>
    </div>
  )
}

export function Bar({ percent }: { percent: number | null }) {
  return (
    <div className="h-1.5 w-full rounded-full bg-field">
      <div className="h-full rounded-full bg-amber" style={{ width: `${percent ?? 0}%` }} />
    </div>
  )
}

export function Tile(props: { title: string; disabled?: boolean; onPress: () => void; children: ReactNode }) {
  return (
    <button
      type="button"
      disabled={props.disabled}
      onClick={props.onPress}
      className="flex min-h-36 flex-col justify-between rounded-md border border-line bg-surface p-3 text-left enabled:active:border-amber disabled:opacity-60"
    >
      <span className="text-sm uppercase tracking-widest text-dust">{props.title}</span>
      <span className="block">{props.children}</span>
    </button>
  )
}
