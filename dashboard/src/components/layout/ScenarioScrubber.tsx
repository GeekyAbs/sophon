import { fmtClock, fmtTPlus } from '../../lib/format'
import { MAX_H, MIN_H, hToTime } from '../../data/mock/scenario'
import { useScenarioStore } from '../../store/scenario'
import { PauseIcon, PlayIcon } from '../icons'

const TICKS = [
  { h: -6, label: 'flare' },
  { h: -2, label: 'CME' },
  { h: 18, label: 'arrival' },
  { h: 26, label: 'window closes' },
]

const pct = (h: number) => ((h - MIN_H) / (MAX_H - MIN_H)) * 100

/** One clock for every screen: dragging this "plays" the whole CME event. */
export function ScenarioScrubber() {
  const hours = useScenarioStore((s) => s.hours)
  const playing = useScenarioStore((s) => s.playing)
  const speed = useScenarioStore((s) => s.speed)
  const setHours = useScenarioStore((s) => s.setHours)
  const togglePlaying = useScenarioStore((s) => s.togglePlaying)
  const setSpeed = useScenarioStore((s) => s.setSpeed)

  return (
    <div className="flex items-center gap-3.5 border-b border-line bg-bg-1/50 px-[22px] py-2.5">
      <button
        type="button"
        onClick={togglePlaying}
        aria-label={playing ? 'Pause scenario' : 'Play scenario'}
        className="grid h-[30px] w-[30px] shrink-0 place-items-center rounded-full border border-line-strong text-sun-200 transition-colors hover:bg-sun-500/12"
      >
        {playing ? <PauseIcon size={13} /> : <PlayIcon size={13} />}
      </button>

      <div className="relative flex h-[30px] flex-1 items-center">
        <input
          type="range"
          min={MIN_H}
          max={MAX_H}
          step={0.25}
          value={hours}
          onChange={(e) => setHours(Number(e.target.value))}
          aria-label="Scenario time"
          className="h-[3px] w-full cursor-pointer appearance-none rounded-[3px] bg-[linear-gradient(90deg,rgba(255,200,160,0.25),rgba(242,106,27,0.55))] outline-none [&::-moz-range-thumb]:h-3.5 [&::-moz-range-thumb]:w-3.5 [&::-moz-range-thumb]:cursor-grab [&::-moz-range-thumb]:rounded-full [&::-moz-range-thumb]:border-[3px] [&::-moz-range-thumb]:border-sun-600 [&::-moz-range-thumb]:bg-sun-200 [&::-webkit-slider-thumb]:h-3.5 [&::-webkit-slider-thumb]:w-3.5 [&::-webkit-slider-thumb]:cursor-grab [&::-webkit-slider-thumb]:appearance-none [&::-webkit-slider-thumb]:rounded-full [&::-webkit-slider-thumb]:border-[3px] [&::-webkit-slider-thumb]:border-sun-600 [&::-webkit-slider-thumb]:bg-sun-200 [&::-webkit-slider-thumb]:shadow-[0_0_14px_var(--color-sun-glow)]"
        />
        <div className="pointer-events-none absolute inset-x-0 -bottom-1.5 h-3">
          {TICKS.map((t) => (
            <span
              key={t.label}
              className="absolute -translate-x-1/2 font-mono text-[9px] whitespace-nowrap text-text-2 uppercase tracking-[0.04em]"
              style={{ left: `${pct(t.h)}%` }}
            >
              <span className="mx-auto mb-0.5 block h-1 w-px bg-line-strong" />
              {t.label}
            </span>
          ))}
        </div>
      </div>

      <span className="min-w-[120px] text-right font-mono text-[11px] tracking-[0.05em] whitespace-nowrap text-text-1">
        {fmtTPlus(hours)} · {fmtClock(hToTime(hours))} UTC
      </span>

      <div className="inline-flex overflow-hidden rounded-chip border border-line">
        {([1, 4, 16] as const).map((s) => (
          <button
            key={s}
            type="button"
            onClick={() => setSpeed(s)}
            className={`px-2 py-0.5 font-mono text-[10px] ${
              speed === s ? 'bg-sun-500/18 text-sun-200' : 'text-text-2 hover:text-text-1'
            }`}
          >
            {s}x
          </button>
        ))}
      </div>
    </div>
  )
}
