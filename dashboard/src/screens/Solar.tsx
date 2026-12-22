import { BarChart } from '../components/charts/BarChart'
import { BandChart } from '../components/charts/BandChart'
import { DotScreen } from '../components/DotScreen'
import { Panel } from '../components/Panel'
import { ScreenHeader } from '../components/ScreenHeader'
import { Chip } from '../components/controls'
import { useRiskAssessment } from '../data/mock'
import { fmtClock } from '../lib/format'

const REGIONS = [
  { id: 'AR 4211', size: 420, complexity: 'βγδ', prob: 42, x: 57, y: 41 },
  { id: 'AR 4208', size: 180, complexity: 'βγ', prob: 18, x: 45, y: 52 },
  { id: 'AR 4214', size: 95, complexity: 'β', prob: 7, x: 56, y: 67 },
]

export function Solar() {
  const assessment = useRiskAssessment()
  const fp = assessment.weather.flareProbability
  const peakIndex = fp.mClass.indexOf(Math.max(...fp.mClass))
  const wind = assessment.weather.solarWind

  return (
    <>
      <ScreenHeader
        eyebrow="Stage 1 · solar source"
        title="Solar (Surya)"
        sub="What the Sun is doing right now. Surya reads the EUV and magnetogram channels and forecasts flare probability - it is the solar stage only."
        right={<Chip>Surya 1.0 · last inference {fmtClock(assessment.scenarioTime - 600)}</Chip>}
      />

      <div className="grid grid-cols-[1.1fr_1fr] gap-3.5 max-[1280px]:grid-cols-1">
        <Panel
          title="Solar disk"
          kicker="Halftone EUV view · active regions ringed"
          tag="AIA 171 + 193 + HMI"
          marks
          padded={false}
          className="overflow-hidden p-4 px-[18px]"
          delay={0}
        >
          <div className="relative h-[320px] overflow-hidden rounded-sm bg-[radial-gradient(circle_at_50%_50%,rgba(242,106,27,0.12),transparent_65%)]">
            <DotScreen tone="sun" pitch={5.5} density={1.3} />
            {REGIONS.map((r) => (
              <div
                key={r.id}
                className="absolute -translate-x-1/2 -translate-y-1/2"
                style={{ left: `${r.x}%`, top: `${r.y}%` }}
              >
                <span
                  className="block rounded-full border border-sun-300/70"
                  style={{ width: 18 + r.prob, height: 18 + r.prob }}
                />
                <span className="absolute top-full left-1/2 mt-1 -translate-x-1/2 font-mono text-[9px] whitespace-nowrap text-sun-200">
                  {r.id}
                </span>
              </div>
            ))}
            <div className="absolute right-4 bottom-3 left-4 flex items-end justify-between gap-3 font-mono text-[9.5px] tracking-[0.03em] text-text-2">
              <span>13 channels · 8 AIA + 5 HMI · 4096 × 4096</span>
              <span>rotation 25.4 d</span>
            </div>
          </div>
        </Panel>

        <Panel
          title="Flare probability"
          kicker="Next 24h · M-class with X-class overlay"
          tag={`peak ${fp.mClass[peakIndex].toFixed(0)}%`}
          marks
          delay={60}
        >
          <BarChart
            times={fp.times}
            values={fp.mClass}
            peakIndex={peakIndex}
            nowTime={assessment.scenarioTime}
            height={186}
            yLabel="%"
          />
          <div className="mt-2 flex items-center gap-2">
            <span className="inline-flex items-center gap-1.5 rounded-chip border border-line-strong bg-bg-2 px-2.5 py-1 font-mono text-[10px] tracking-[0.04em] text-text-1 shadow-[0_8px_20px_rgba(0,0,0,0.4)]">
              T+{peakIndex}h · peak <b className="font-medium text-sun-200">{fp.mClass[peakIndex].toFixed(0)}</b>
            </span>
            <span className="font-mono text-[9.5px] uppercase tracking-[0.05em] text-text-2">
              X-class peak {Math.max(...fp.xClass).toFixed(0)}%
            </span>
          </div>
        </Panel>
      </div>

      <div className="mt-3.5 grid grid-cols-2 gap-3.5 max-[1280px]:grid-cols-1">
        <Panel title="Solar wind forecast" kicker="Speed at 1 AU · median with p10-p90 band" tag="km/s" delay={100}>
          <BandChart
            times={wind.times}
            median={wind.median}
            p10={wind.p10}
            p90={wind.p90}
            nowTime={assessment.scenarioTime}
            height={168}
            yLabel="km/s"
          />
        </Panel>

        <Panel title="Active regions" kicker="From the latest Surya inference" tag="3 regions" delay={140}>
          <table className="w-full border-collapse text-xs">
            <thead>
              <tr>
                {['Region', 'Size (μHem)', 'Mag. class', 'M-class prob.'].map((h) => (
                  <th
                    key={h}
                    className="border-b border-line px-2.5 py-2 text-left font-mono text-[9.5px] font-normal uppercase tracking-[0.08em] whitespace-nowrap text-text-2"
                  >
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {REGIONS.map((r) => (
                <tr key={r.id} className="transition-colors hover:bg-white/2">
                  <td className="border-b border-line px-2.5 py-2.5 font-medium text-text-0">{r.id}</td>
                  <td className="border-b border-line px-2.5 py-2.5 text-text-1 tabular">{r.size}</td>
                  <td className="border-b border-line px-2.5 py-2.5 text-text-1">{r.complexity}</td>
                  <td className="border-b border-line px-2.5 py-2.5">
                    <span className="flex items-center gap-2">
                      <span className="h-1 w-20 overflow-hidden rounded bg-white/6">
                        <i className="block h-full rounded bg-sun-400" style={{ width: `${r.prob * 2}%` }} />
                      </span>
                      <span className="font-mono text-[10px] text-text-2 tabular">{r.prob}%</span>
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <div className="mt-3 flex flex-wrap gap-1.5">
            <Chip>spatiotemporal foundation model</Chip>
            <Chip>12h cadence</Chip>
            <Chip>forecast horizon 24h</Chip>
          </div>
        </Panel>
      </div>
    </>
  )
}
