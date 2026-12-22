import { useState } from 'react'
import type { ScreenDef, ScreenKey } from '../../lib/screens'
import { useScenarioStore } from '../../store/scenario'
import { Segmented } from '../controls'
import { BellIcon, ChevronDownIcon, SearchIcon } from '../icons'

type Range = '24h' | '72h' | '7d'

interface TopBarProps {
  screen: ScreenDef
  onNavigate: (key: ScreenKey) => void
}

export function TopBar({ screen, onNavigate }: TopBarProps) {
  const [range, setRange] = useState<Range>('72h')
  const playing = useScenarioStore((s) => s.playing)

  return (
    <header className="flex min-h-[58px] items-center gap-4 border-b border-line px-[22px] py-3">
      <div className="flex items-center gap-2 whitespace-nowrap text-[13px] text-text-2">
        <span>Sophon</span>
        <span className="opacity-50">/</span>
        <strong className="font-medium text-text-0">{screen.short}</strong>
      </div>

      <div className="flex-1" />

      <button type="button" className="hidden items-center gap-2 rounded-chip border border-line bg-bg-1 px-3 py-1.5 text-xs text-text-1 transition-colors hover:border-line-strong hover:text-text-0 md:inline-flex">
        <span className="h-1.5 w-1.5 rounded-full bg-sun-400" />
        CME 2026-12-22-A
        <ChevronDownIcon size={12} />
      </button>

      <Segmented<Range>
        ariaLabel="Time range"
        options={[
          { value: '24h', label: '24h' },
          { value: '72h', label: '72h' },
          { value: '7d', label: '7d' },
        ]}
        value={range}
        onChange={setRange}
        className="hidden lg:inline-flex"
      />

      <span className="inline-flex items-center gap-1.5 rounded-chip border border-line px-2.5 py-1.5 text-[11.5px] whitespace-nowrap text-text-1">
        <span
          className={`h-[7px] w-[7px] rounded-full ${
            playing ? 'bg-sun-300 shadow-[0_0_10px_var(--color-sun-glow)]' : 'bg-risk-nominal shadow-[0_0_10px_rgba(92,214,184,0.6)]'
          }`}
        />
        {playing ? 'Replay' : 'Live'}
      </span>

      <span className="hidden items-center gap-1.5 rounded-chip border border-dashed border-line-strong px-2.5 py-1.5 text-[11px] whitespace-nowrap text-text-1 xl:inline-flex">
        <span className="h-1.5 w-1.5 rounded-full bg-sun-300" />
        Decision-support prototype · Sample data
      </span>

      <button type="button" className="grid h-8 w-8 place-items-center rounded-full text-text-1 transition-colors hover:bg-white/3 hover:text-text-0" aria-label="Search">
        <SearchIcon size={15} />
      </button>
      <button type="button" className="grid h-8 w-8 place-items-center rounded-full text-text-1 transition-colors hover:bg-white/3 hover:text-text-0" aria-label="Notifications">
        <BellIcon size={15} />
      </button>

      <button
        type="button"
        onClick={() => onNavigate('reports')}
        className="rounded-chip bg-[linear-gradient(180deg,var(--color-sun-400),var(--color-sun-600))] px-3.5 py-2 text-[12.5px] font-semibold text-[#1a0b04] shadow-[0_6px_20px_rgba(242,106,27,0.22)] transition-transform hover:-translate-y-px"
      >
        Generate report
      </button>
    </header>
  )
}
