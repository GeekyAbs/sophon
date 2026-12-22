import { Panel } from './Panel'
import { Sparkline } from './Sparkline'

interface StatCardProps {
  label: string
  value: string | number
  unit?: string
  delta?: string
  deltaDir?: 'up' | 'down' | 'flat'
  spark?: number[]
  hotIndex?: number
  delay?: number
}

export function StatCard({
  label,
  value,
  unit,
  delta,
  deltaDir = 'flat',
  spark,
  hotIndex,
  delay = 0,
}: StatCardProps) {
  const deltaCls =
    deltaDir === 'up' ? 'text-risk-warning' : deltaDir === 'down' ? 'text-risk-nominal' : 'text-text-2'
  return (
    <Panel padded={false} className="flex flex-col gap-2 px-4 py-3.5" delay={delay}>
      <span className="font-mono text-[10px] uppercase tracking-[0.09em] text-text-2">{label}</span>
      <div className="flex items-end justify-between gap-3">
        <span className="font-display text-[36px] leading-none tracking-[0.01em] tabular">
          {value}
          {unit && <small className="ml-1 font-sans text-xs tracking-normal text-text-2">{unit}</small>}
        </span>
        {spark && <Sparkline values={spark} hotIndex={hotIndex} className="w-[70px] shrink-0" />}
      </div>
      {delta && (
        <span className={`inline-flex items-center gap-1 font-mono text-[10px] tracking-[0.04em] ${deltaCls}`}>
          {delta}
        </span>
      )}
    </Panel>
  )
}
