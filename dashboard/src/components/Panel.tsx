import type { ReactNode } from 'react'

interface PanelProps {
  title?: ReactNode
  kicker?: ReactNode
  tag?: ReactNode
  marks?: boolean
  padded?: boolean
  className?: string
  bodyClassName?: string
  delay?: number
  children: ReactNode
}

export function Panel({
  title,
  kicker,
  tag,
  marks = false,
  padded = true,
  className = '',
  bodyClassName = '',
  delay = 0,
  children,
}: PanelProps) {
  return (
    <section
      className={`relative min-w-0 animate-fade-up rounded-panel border border-line bg-bg-1 bg-[linear-gradient(180deg,rgba(255,255,255,0.03),rgba(255,255,255,0.01))] shadow-[inset_0_1px_0_rgba(255,255,255,0.04)] transition-colors duration-200 hover:border-line-strong ${padded ? 'p-4 px-[18px]' : ''} ${className}`}
      style={{ animationDelay: `${delay}ms` }}
    >
      {marks && <RegistrationMarks />}
      {(title || tag) && (
        <header className="mb-3 flex items-start justify-between gap-3">
          <div className="min-w-0">
            {title && <h2 className="m-0 text-sm font-semibold tracking-[0.01em]">{title}</h2>}
            {kicker && <p className="mt-[3px] mb-0 text-xs text-text-2">{kicker}</p>}
          </div>
          {tag && (
            <span className="shrink-0 font-mono text-[10px] uppercase tracking-[0.08em] text-text-2">
              {tag}
            </span>
          )}
        </header>
      )}
      <div className={`min-w-0 ${bodyClassName}`}>{children}</div>
    </section>
  )
}

/** Small "+" registration marks at a panel's corners, technical-drawing style. */
export function RegistrationMarks() {
  const mark =
    'pointer-events-none absolute h-[9px] w-[9px] text-[rgba(255,200,160,0.28)] before:absolute before:left-1/2 before:h-full before:w-px before:-translate-x-1/2 before:bg-current after:absolute after:top-1/2 after:h-px after:w-full after:-translate-y-1/2 after:bg-current'
  return (
    <>
      <i className={`${mark} -top-[5px] -left-[5px]`} />
      <i className={`${mark} -top-[5px] -right-[5px]`} />
      <i className={`${mark} -bottom-[5px] -left-[5px]`} />
      <i className={`${mark} -right-[5px] -bottom-[5px]`} />
    </>
  )
}
