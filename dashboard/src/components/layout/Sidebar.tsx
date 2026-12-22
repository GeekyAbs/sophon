import { SCREENS, type ScreenKey } from '../../lib/screens'
import { ShieldIcon } from '../icons'

interface SidebarProps {
  screen: ScreenKey
  onNavigate: (key: ScreenKey) => void
}

export function Sidebar({ screen, onNavigate }: SidebarProps) {
  return (
    <aside className="flex flex-col gap-1 overflow-y-auto border-r border-line bg-[linear-gradient(180deg,rgba(255,255,255,0.015),transparent_40%)] px-3 py-[18px]">
      <div className="flex items-center gap-2.5 px-2.5 pt-1 pb-5">
        <span className="grid h-[30px] w-[30px] shrink-0 place-items-center rounded-full bg-[radial-gradient(circle_at_35%_30%,var(--color-sun-200),var(--color-sun-500)_55%,var(--color-sun-600))] shadow-[0_0_22px_var(--color-sun-glow)]">
          <span className="h-[9px] w-[9px] rounded-full bg-bg-0/55" />
        </span>
        <span className="font-display text-[22px] tracking-[0.01em] max-[1280px]:hidden">Sophon</span>
      </div>

      <span className="px-3 pt-2.5 pb-1.5 font-mono text-[10px] uppercase tracking-[0.09em] text-text-2 max-[1280px]:hidden">
        Mission control
      </span>

      {SCREENS.map(({ key, label, Icon, badge }) => {
        const active = screen === key
        return (
          <button
            key={key}
            type="button"
            onClick={() => onNavigate(key)}
            aria-current={active ? 'page' : undefined}
            className={`relative flex w-full items-center gap-2.5 rounded-sm px-2.5 py-[9px] text-left text-[13px] transition-colors duration-150 max-[1280px]:justify-center ${
              active
                ? 'bg-[linear-gradient(90deg,rgba(242,106,27,0.16),rgba(242,106,27,0.04))] text-sun-200 shadow-[inset_0_0_0_1px_rgba(242,106,27,0.18)]'
                : 'text-text-1 hover:bg-white/3 hover:text-text-0'
            }`}
          >
            <Icon size={16} className={active ? 'opacity-100' : 'opacity-75'} />
            <span className="max-[1280px]:hidden">{label}</span>
            {badge ? (
              <span
                className={`ml-auto min-w-5 rounded-chip px-1.5 py-px text-center text-[11px] tabular max-[1280px]:absolute max-[1280px]:-top-1 max-[1280px]:right-2 ${
                  active ? 'bg-sun-500/22 text-sun-200' : 'bg-white/6 text-text-1'
                }`}
              >
                {badge}
              </span>
            ) : null}
          </button>
        )
      })}

      <div className="mt-auto flex flex-col gap-2 border-t border-line px-2.5 pt-3.5 pb-1">
        <span className="flex items-center gap-2 text-[11.5px] text-text-1">
          <ShieldIcon size={14} className="text-sun-300" />
          <span className="max-[1280px]:hidden">Asset safety console</span>
        </span>
        <span className="font-mono text-[9px] uppercase tracking-[0.06em] text-text-2 max-[1280px]:hidden">
          v0.1 · hackathon build
        </span>
      </div>
    </aside>
  )
}
