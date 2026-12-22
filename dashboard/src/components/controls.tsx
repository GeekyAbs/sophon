import type { ReactNode } from 'react'

interface Option<T extends string> {
  value: T
  label: ReactNode
}

interface SegmentedProps<T extends string> {
  options: Option<T>[]
  value: T
  onChange: (value: T) => void
  className?: string
  ariaLabel?: string
}

export function Segmented<T extends string>({
  options,
  value,
  onChange,
  className = '',
  ariaLabel,
}: SegmentedProps<T>) {
  return (
    <div
      role="group"
      aria-label={ariaLabel}
      className={`inline-flex gap-0.5 rounded-chip border border-line p-0.5 ${className}`}
    >
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          onClick={() => onChange(o.value)}
          aria-pressed={value === o.value}
          className={`rounded-chip px-2.5 py-1 text-[11.5px] transition-colors duration-150 ${
            value === o.value ? 'bg-white/6 text-text-0' : 'text-text-2 hover:text-text-1'
          }`}
        >
          {o.label}
        </button>
      ))}
    </div>
  )
}

export function Chip({ children, hot = false, className = '' }: { children: ReactNode; hot?: boolean; className?: string }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-chip border px-2.5 py-1 text-[11.5px] whitespace-nowrap ${
        hot
          ? 'border-sun-500/35 bg-sun-500/8 text-sun-200'
          : 'border-line bg-white/2 text-text-1'
      } ${className}`}
    >
      {children}
    </span>
  )
}
