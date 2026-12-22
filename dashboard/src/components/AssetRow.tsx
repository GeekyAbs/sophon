import type { AssetSeed } from '../data/mock/assets'
import type { AssetRisk } from '../data/mock/types'
import { StatusPill } from './StatusPill'

interface AssetRowProps {
  risk: AssetRisk
  seed: AssetSeed
  selected?: boolean
  onClick?: () => void
}

export function AssetRow({ risk, seed, selected = false, onClick }: AssetRowProps) {
  return (
    <button
      type="button"
      onClick={onClick}
      data-state={risk.state}
      className={`grid w-full grid-cols-[1fr_auto_auto_auto] items-center gap-3 rounded-sm border px-2.5 py-[9px] text-left transition-colors ${
        selected
          ? 'border-sun-500/22 bg-[linear-gradient(90deg,rgba(242,106,27,0.12),rgba(242,106,27,0.03))]'
          : 'border-transparent hover:bg-white/3'
      }`}
    >
      <span className="flex min-w-0 flex-col gap-px">
        <span className="truncate text-[13px] font-medium">{seed.name}</span>
        <span className="truncate font-mono text-[9.5px] uppercase tracking-[0.05em] text-text-2">
          {seed.orbitClass} · {seed.altitudeKm.toLocaleString()} km · {seed.inclinationDeg}°
        </span>
      </span>
      <span className="min-w-[38px] text-right font-display text-[22px] leading-none tabular">
        {risk.score}
      </span>
      <StatusPill state={risk.state} />
      <span className="flex flex-col items-end gap-1">
        <span className="h-[3px] w-16 overflow-hidden rounded-[3px] bg-white/6">
          <i
            className="block h-full rounded-[3px]"
            style={{
              width: `${risk.score}%`,
              background:
                risk.state === 'critical'
                  ? 'var(--color-risk-critical)'
                  : risk.state === 'warning'
                    ? 'var(--color-risk-warning)'
                    : risk.state === 'watch'
                      ? 'var(--color-risk-watch)'
                      : 'var(--color-risk-nominal)',
            }}
          />
        </span>
        <span className="font-mono text-[9.5px] whitespace-nowrap text-text-2">
          {risk.timeToOnsetH <= 0 ? 'onset now' : `onset T+${risk.timeToOnsetH.toFixed(0)}h`}
        </span>
      </span>
    </button>
  )
}
