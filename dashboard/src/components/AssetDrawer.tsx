import { useEffect } from 'react'
import { ASSET_SEEDS } from '../data/mock/assets'
import { useRiskAssessment } from '../data/mock'
import { useScenarioStore } from '../store/scenario'
import { FanChart } from './charts/FanChart'
import { CloseIcon, ArrowUpRightIcon } from './icons'
import { StatusPill } from './StatusPill'

/** Slide-over asset detail: score, breakdown, ensemble fan and the evidence trail. */
export function AssetDrawer() {
  const open = useScenarioStore((s) => s.drawerOpen)
  const selectedId = useScenarioStore((s) => s.selectedAssetId)
  const close = useScenarioStore((s) => s.closeDrawer)
  const assessment = useRiskAssessment()

  const risk = assessment.assets.find((a) => a.assetId === selectedId)
  const seed = ASSET_SEEDS.find((s) => s.id === selectedId)
  const cme = assessment.weather.cme

  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') close()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open, close])

  if (!open || !risk || !seed) return null

  const action = assessment.actions.find((a) => a.title.includes(seed.name)) ?? assessment.actions[0]
  const evidence = assessment.evidence.filter((e) => action.evidenceIds.includes(e.id))
  const breakdown = [
    { label: 'Drag', value: risk.breakdown.drag },
    { label: 'Radiation', value: risk.breakdown.radiation },
    { label: 'Charging', value: risk.breakdown.charging },
  ]

  return (
    <>
      <div
        className="fixed inset-0 z-40 animate-fade-in bg-black/55 backdrop-blur-[2px]"
        onClick={close}
        aria-hidden
      />
      <aside
        role="dialog"
        aria-modal="true"
        aria-label={`${seed.name} risk detail`}
        className="fixed inset-y-0 right-0 z-50 flex w-[min(480px,92vw)] animate-slide-in flex-col gap-4 overflow-y-auto border-l border-line-strong bg-bg-1 bg-[radial-gradient(500px_300px_at_100%_0%,rgba(242,106,27,0.1),transparent_70%)] p-[22px] shadow-[-30px_0_80px_rgba(0,0,0,0.5)]"
      >
        <header className="flex items-start justify-between gap-3">
          <div>
            <div className="font-mono text-[10px] uppercase tracking-[0.08em] text-text-2">
              {seed.id} · {seed.operator}
            </div>
            <h2 className="m-0 mt-1 font-display text-3xl font-normal">{seed.name}</h2>
            <div className="mt-1 font-mono text-[10px] uppercase tracking-[0.05em] text-text-2">
              {seed.orbitClass} · {seed.altitudeKm.toLocaleString()} km · {seed.inclinationDeg}° inc
            </div>
          </div>
          <button
            type="button"
            onClick={close}
            aria-label="Close asset detail"
            className="grid h-8 w-8 shrink-0 place-items-center rounded-full text-text-1 transition-colors hover:bg-white/5 hover:text-text-0"
          >
            <CloseIcon size={15} />
          </button>
        </header>

        <div className="flex items-end gap-4">
          <span className="font-display text-[72px] leading-[0.95] tabular">{risk.score}</span>
          <div className="flex flex-col gap-1.5 pb-1.5">
            <StatusPill state={risk.state} />
            <span className="font-mono text-[10px] text-text-2">risk score / 100</span>
          </div>
        </div>
        <p className="m-0 text-[13px] text-text-1">{risk.summary}</p>

        <div className="flex flex-col gap-2.5 rounded-sm border border-line bg-white/2 p-3.5">
          <span className="font-mono text-[10px] uppercase tracking-[0.09em] text-text-2">
            Risk breakdown
          </span>
          {breakdown.map((b) => (
            <div key={b.label} className="grid grid-cols-[90px_1fr_34px] items-center gap-2.5 text-xs text-text-1">
              <span>{b.label}</span>
              <span className="h-[5px] overflow-hidden rounded-[5px] bg-white/6">
                <i className="block h-full rounded-[5px] bg-[linear-gradient(90deg,var(--color-sun-500),var(--color-sun-300))]" style={{ width: `${b.value}%` }} />
              </span>
              <span className="text-right font-mono text-[10px] text-text-2 tabular">{b.value}</span>
            </div>
          ))}
        </div>

        <div>
          <div className="mb-2 font-mono text-[10px] uppercase tracking-[0.09em] text-text-2">
            Risk forecast · next 72h
          </div>
          <FanChart
            fan={risk.fan}
            nowTime={assessment.scenarioTime}
            arrivalStart={cme.arrivalStart}
            arrivalEnd={cme.arrivalEnd}
            height={160}
          />
        </div>

        <div>
          <div className="mb-2 font-mono text-[10px] uppercase tracking-[0.09em] text-text-2">
            Recommended action
          </div>
          <div className="flex flex-col gap-2 rounded-sm border border-line bg-white/1.5 p-3">
            <div className="flex items-center gap-2">
              <StatusPill state={action.severity} />
              <span className="text-[13px] font-medium">{action.title}</span>
            </div>
            <p className="m-0 text-xs leading-relaxed text-text-1">{action.detail}</p>
            <div className="flex items-center gap-2">
              <button type="button" className="rounded-chip border border-sun-500/35 px-2.5 py-1 text-[11.5px] text-sun-200 transition-colors hover:bg-sun-500/10">
                Approve
              </button>
              <button type="button" className="rounded-chip border border-line px-2.5 py-1 text-[11.5px] text-text-1 transition-colors hover:border-line-strong hover:text-text-0">
                Dismiss
              </button>
              <span className="ml-auto font-mono text-[9.5px] text-text-2">{action.eta}</span>
            </div>
          </div>
        </div>

        <div>
          <div className="mb-2 font-mono text-[10px] uppercase tracking-[0.09em] text-text-2">
            Evidence
          </div>
          {evidence.map((e) => (
            <div key={e.id} className="mt-2 rounded-sm border border-line bg-white/1.5 p-2.5 text-xs first:mt-0">
              <div className="flex items-start gap-1.5">
                <ArrowUpRightIcon size={11} className="mt-0.5 shrink-0 text-sun-300" />
                <span className="text-text-1">{e.claim}</span>
              </div>
              <div className="mt-1 font-mono text-[9.5px] uppercase tracking-[0.05em] text-text-2">
                {e.model} · {e.output}
              </div>
            </div>
          ))}
        </div>

        <div className="border-t border-line pt-3">
          <div className="mb-2 font-mono text-[10px] uppercase tracking-[0.09em] text-text-2">
            Pipeline trace
          </div>
          <div className="flex flex-wrap items-center gap-1.5 font-mono text-[9.5px] uppercase tracking-[0.05em] text-text-2">
            <span>Surya</span>
            <span>→</span>
            <span>WSA-ENLIL</span>
            <span>→</span>
            <span>pymsis</span>
            <span>→</span>
            <span>drag</span>
            <span>→</span>
            <b className="font-medium text-sun-300">risk</b>
          </div>
          <p className="mt-2 mb-0 font-mono text-[9.5px] text-text-2">
            generated {new Date(assessment.generatedAt).toISOString().slice(11, 16)} UTC · confidence{' '}
            {(cme.confidence * 100).toFixed(0)}%
          </p>
        </div>
      </aside>
    </>
  )
}
