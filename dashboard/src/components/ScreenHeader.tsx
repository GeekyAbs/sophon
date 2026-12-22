import type { ReactNode } from 'react'

interface ScreenHeaderProps {
  eyebrow?: string
  title: string
  sub?: string
  right?: ReactNode
}

export function ScreenHeader({ eyebrow, title, sub, right }: ScreenHeaderProps) {
  return (
    <div className="mb-[18px] flex items-end justify-between gap-5">
      <div>
        {eyebrow && (
          <div className="mb-1.5 font-mono text-[10px] uppercase tracking-[0.1em] text-sun-300/80">
            {eyebrow}
          </div>
        )}
        <h1 className="m-0 font-display text-[38px] leading-[1.05] font-normal tracking-[0.01em]">
          {title}
        </h1>
        {sub && <p className="mt-1.5 mb-0 max-w-[70ch] text-[13px] text-text-1">{sub}</p>}
      </div>
      {right && <div className="flex shrink-0 items-center gap-2">{right}</div>}
    </div>
  )
}
