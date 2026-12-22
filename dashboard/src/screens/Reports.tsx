import { Panel } from '../components/Panel'
import { ScreenHeader } from '../components/ScreenHeader'
import { StatusPill } from '../components/StatusPill'
import { useRiskAssessment } from '../data/mock'
import { fmtDateTime } from '../lib/format'

export function Reports() {
  const assessment = useRiskAssessment()
  const top = assessment.assets[0]
  const cme = assessment.weather.cme

  return (
    <>
      <ScreenHeader
        eyebrow="Evidence"
        title="Reports"
        sub="Every claim traces back to the model output or data source that produced it. The agent orchestrates - it does not invent predictions."
        right={
          <button type="button" className="rounded-chip border border-line px-3 py-1.5 text-[11.5px] text-text-1 transition-colors hover:border-line-strong hover:text-text-0">
            Export report
          </button>
        }
      />

      <div className="grid grid-cols-[1fr_360px] gap-3.5 max-[1280px]:grid-cols-1">
        <Panel title="Assessment summary" kicker="What Sophon concluded at this scrubber time" tag="agent report" marks delay={0}>
          <div className="flex flex-col gap-3">
            <div className="flex items-center gap-2.5">
              <StatusPill state={top.state} />
              <span className="font-mono text-[10px] uppercase tracking-[0.05em] text-text-2">
                highest risk · {top.score}/100
              </span>
            </div>
            <p className="m-0 max-w-[80ch] text-[13.5px] leading-relaxed text-text-1">
              A halo CME launched at <b className="font-medium text-text-0">{cme.speedKms} km/s</b> is
              expected to reach Earth between{' '}
              <b className="font-medium text-text-0">
                {fmtDateTime(cme.arrivalStart)} and {fmtDateTime(cme.arrivalEnd)}
              </b>{' '}
              (confidence {(cme.confidence * 100).toFixed(0)}%). At the current scrubber position the
              highest exposure is on <b className="font-medium text-text-0">POLARIS-4</b> at 300 km,
              where thermospheric density roughly triples and drag becomes the dominant risk. Two
              operational actions are open; each links to its evidence below.
            </p>
            <div className="flex flex-wrap gap-1.5">
              <span className="rounded-chip border border-line bg-white/2 px-2.5 py-1 font-mono text-[9.5px] uppercase tracking-[0.05em] text-text-2">
                generated {new Date(assessment.generatedAt).toISOString().slice(11, 16)} UTC
              </span>
              <span className="rounded-chip border border-line bg-white/2 px-2.5 py-1 font-mono text-[9.5px] uppercase tracking-[0.05em] text-text-2">
                {assessment.assets.length} assets assessed
              </span>
              <span className="rounded-chip border border-line bg-white/2 px-2.5 py-1 font-mono text-[9.5px] uppercase tracking-[0.05em] text-text-2">
                {assessment.evidence.length} evidence items
              </span>
            </div>
          </div>
        </Panel>

        <Panel title="Pipeline trace" kicker="Models invoked, in order" tag="auditable" delay={60}>
          <div className="flex flex-col gap-0">
            {[
              ['Surya 1.0', 'solar flare + CME source', 'IBM/NASA foundation model'],
              ['WSA-ENLIL', 'CME propagation', 'forecast product, consumed'],
              ['DBEM', 'arrival cross-check', 'empirical model'],
              ['pymsis', 'thermospheric density', 'NRLMSISE-00'],
              ['Drag', 'asset acceleration', 'ρ · v² · Cd · A / m'],
              ['Risk', 'asset-level score', 'Sophon orchestrator'],
            ].map(([name, what, how], i, arr) => (
              <div key={name} className="relative flex gap-3 pb-4 last:pb-0">
                {i < arr.length - 1 && <span className="absolute top-4 left-[5px] h-full w-px bg-line-strong" />}
                <span className={`mt-1 h-[11px] w-[11px] shrink-0 rounded-full border-2 ${i === arr.length - 1 ? 'border-sun-400 bg-sun-500/40' : 'border-line-strong bg-bg-1'}`} />
                <span className="flex flex-col">
                  <span className={`text-xs font-medium ${i === arr.length - 1 ? 'text-sun-200' : 'text-text-0'}`}>{name}</span>
                  <span className="text-[11px] text-text-1">{what}</span>
                  <span className="font-mono text-[9px] uppercase tracking-[0.05em] text-text-2">{how}</span>
                </span>
              </div>
            ))}
          </div>
        </Panel>
      </div>

      <div className="mt-3.5">
        <Panel title="Evidence" kicker="Each card is one claim and the output behind it" tag={`${assessment.evidence.length} items`} delay={120}>
          <div className="grid grid-cols-2 gap-2.5 max-[900px]:grid-cols-1">
            {assessment.evidence.map((e) => (
              <article key={e.id} className="rounded-sm border border-line bg-white/1.5 p-3 transition-colors hover:border-line-strong">
                <div className="flex items-center gap-2">
                  <span className="font-mono text-[9.5px] tracking-[0.06em] text-sun-300">{e.id}</span>
                  <span className="font-mono text-[9px] uppercase tracking-[0.05em] text-text-2">{e.source}</span>
                </div>
                <p className="mt-1.5 mb-2 text-xs leading-relaxed text-text-1">{e.claim}</p>
                <div className="flex flex-wrap items-center gap-x-2 gap-y-1 border-t border-dashed border-line pt-2 font-mono text-[9px] uppercase tracking-[0.05em] text-text-2">
                  <span>{e.model}</span>
                  <span className="opacity-40">/</span>
                  <span className="normal-case tracking-normal text-text-1">{e.output}</span>
                  <span className="ml-auto">{e.timestamp.slice(11, 16)} UTC</span>
                </div>
              </article>
            ))}
          </div>
        </Panel>
      </div>
    </>
  )
}
