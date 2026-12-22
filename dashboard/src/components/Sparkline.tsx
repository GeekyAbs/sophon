interface SparklineProps {
  values: number[]
  hotIndex?: number
  className?: string
}

/** Tiny bar sparkline: one bar per value, the hot one lit orange. */
export function Sparkline({ values, hotIndex, className = '' }: SparklineProps) {
  const max = Math.max(...values, 1)
  return (
    <span className={`flex h-[26px] items-end gap-[2px] ${className}`} aria-hidden>
      {values.map((v, i) => (
        <i
          key={i}
          className={`block min-w-[2px] flex-1 rounded-[1px] ${
            i === hotIndex ? 'bg-sun-400' : 'bg-[rgba(255,200,160,0.18)]'
          }`}
          style={{ height: `${Math.max(8, (v / max) * 100)}%` }}
        />
      ))}
    </span>
  )
}
