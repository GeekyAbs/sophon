import type { RiskState } from '../data/mock/types'
import { AlertIcon, CheckIcon, ClockIcon, ZapIcon } from './icons'

const CONFIG: Record<RiskState, { label: string; cls: string; Icon: typeof CheckIcon }> = {
  nominal: {
    label: 'Nominal',
    cls: 'text-risk-nominal bg-risk-nominal/10 border-risk-nominal/25',
    Icon: CheckIcon,
  },
  watch: {
    label: 'Watch',
    cls: 'text-risk-watch bg-risk-watch/10 border-risk-watch/25',
    Icon: ClockIcon,
  },
  warning: {
    label: 'Warning',
    cls: 'text-risk-warning bg-risk-warning/10 border-risk-warning/30',
    Icon: AlertIcon,
  },
  critical: {
    label: 'Critical',
    cls: 'text-risk-critical bg-risk-critical/10 border-risk-critical/30',
    Icon: ZapIcon,
  },
}

export const riskColor: Record<RiskState, string> = {
  nominal: 'var(--color-risk-nominal)',
  watch: 'var(--color-risk-watch)',
  warning: 'var(--color-risk-warning)',
  critical: 'var(--color-risk-critical)',
}

interface StatusPillProps {
  state: RiskState
  label?: string
  className?: string
}

/** Risk state is never colour-only: icon + text always travel together. */
export function StatusPill({ state, label, className = '' }: StatusPillProps) {
  const { label: defaultLabel, cls, Icon } = CONFIG[state]
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-chip border px-[9px] py-[3px] text-[11px] font-medium whitespace-nowrap ${cls} ${className}`}
    >
      <Icon size={11} />
      {label ?? defaultLabel}
    </span>
  )
}
