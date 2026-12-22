import { useMemo } from 'react'
import { BandChart } from '../components/charts/BandChart'
import { Panel } from '../components/Panel'
import { ScreenHeader } from '../components/ScreenHeader'
import { StatCard } from '../components/StatCard'
import { Chip } from '../components/controls'
import { useRiskAssessment } from '../data/mock'
import { clamp, hToTime } from '../data/mock/scenario'
import { useScenarioStore } from '../store/scenario'

const AU = 300 // px per AU
const SUN_X = 110
const SUN_Y = 180

export function Heliosphere() {
  const assessment = useRiskAssessment()
  const hours = useScenarioStore((s) => s.hours)
  const cme = assessment.weather.cme

  const progress = (hours + 6) / 24
  const frontR = 24 + progress * (AU - 24)
  const wedge = useMemo(() => {
    const a = (16 * Math.PI) / 180
    const x1 = SUN_X + frontR * Math.cos(-a)
    const y1 = SUN_Y + frontR * Math.sin(-a)
    const x2 = SUN_X + frontR * Math.cos(a)
    const y2 = SUN_Y + frontR * Math.sin(a)
    return { d: `M ${SUN_X} ${SUN_Y} L ${x1} ${y1} A ${frontR} ${frontR} 0 0 1 ${x2} ${y2} Z` }
  }, [frontR])

  const edgeDots = useMemo(() => {
    const out: Array<{ x: number; y: number; o: number }> = []
    for (let deg = -16; deg <= 16; deg += 2.5) {
      const a = (deg * Math.PI) / 180
      const jitter = Math.sin(deg * 3.1) * 4
      out.push({
        x: SUN_X + (frontR + jitter) * Math.cos(a),
        y: SUN_Y + (frontR + jitter) * Math.sin(a),
        o: 0.35 + 0.5 * Math.cos(a),
      })
    }
    return out
  }, [frontR])

  const distance = useMemo(() => {
    const times: number[] = []
    const median: number[] = []
    const p10: number[] = []
    const p90: number[] = []
    for (let t = -12; t <= 72; t += 2) {
      const d = clamp((t + 6) / 24, 0.05, 2.2)
      const spread = 0.04 + Math.max(0, t) * 0.004
      times.push(hToTime(t))
      median.push(Math.round(d * 100) / 100)
      p10.push(Math.max(0, Math.round((d - spread) * 100) / 100))
      p90.push(Math.round((d + spread) * 100) / 100)
    }
    return { times, median, p10, p90 }
  }, [])

  const transit = Math.max(0, 18 - hours)

  return (
    <>
      <ScreenHeader
        eyebrow="Stage 2 · propagation"
        title="Heliosphere"
        sub="Where the CME is between the Sun and Earth, and when the front gets here. The propagation product is consumed, not simulated by Sophon."
        right={<Chip hot>Earth-directed · halo CME</Chip>}
      />

      <Panel
        title="CME front · top-down view"
        kicker="Concentric rings are heliocentric distance; the wedge is the CME front"
        tag={`${(frontR / AU).toFixed(2)} AU from Sun`}
        marks
        padded={false}
        className="overflow-hidden p-4 px-[18px]"
        delay={0}
      >
        <svg viewBox="0 0 900 360" className="block w-full" role="img" aria-label="Top-down heliosphere view with the CME front expanding from the Sun">
          <defs>
            <radialGradient id="cme-wedge" cx="0" cy="0.5" r="1">
              <stop offset="0%" stopColor="#f26a1b" stopOpacity="0.05" />
              <stop offset="70%" stopColor="#f26a1b" stopOpacity="0.12" />
              <stop offset="100%" stopColor="#ff8a3d" stopOpacity="0.28" />
            </radialGradient>
          </defs>

          {/* distance rings */}
          {[0.5, 1, 1.5, 2].map((au) => {
            const r = au * AU
            const labelY = 30
            const labelX = SUN_X + Math.sqrt(Math.max(0, r * r - (SUN_Y - labelY) ** 2))
            return (
              <g key={au}>
                <circle
                  cx={SUN_X}
                  cy={SUN_Y}
                  r={r}
                  fill="none"
                  stroke="rgba(255,200,160,0.10)"
                  strokeWidth="1"
                  strokeDasharray="2 5"
                />
                <text
                  x={labelX + 4}
                  y={labelY - 5}
                  fill="#7a6a5f"
                  fontSize="9"
                  fontFamily="JetBrains Mono, monospace"
                >
                  {au} AU
                </text>
              </g>
            )
          })}

          {/* solar wind streamlines */}
          {[-24, -12, 0, 12, 24].map((deg) => {
            const a = (deg * Math.PI) / 180
            return (
              <line
                key={deg}
                x1={SUN_X + 34 * Math.cos(a)}
                y1={SUN_Y + 34 * Math.sin(a)}
                x2={SUN_X + 360 * Math.cos(a)}
                y2={SUN_Y + 360 * Math.sin(a)}
                stroke="rgba(255,200,160,0.07)"
                strokeDasharray="1 7"
                strokeWidth="1"
              />
            )
          })}

          {/* CME wedge + leading edge */}
          <path d={wedge.d} fill="url(#cme-wedge)" stroke="none" />
          {edgeDots.map((d, i) => (
            <circle key={i} cx={d.x} cy={d.y} r={1.6} fill="#ff8a3d" opacity={d.o} />
          ))}

          {/* Sun */}
          <circle cx={SUN_X} cy={SUN_Y} r={18} fill="#f26a1b" opacity="0.18" />
          <circle cx={SUN_X} cy={SUN_Y} r={10} fill="#f9a94b" />
          <circle cx={SUN_X} cy={SUN_Y} r={5} fill="#fff1dc" />
          <text x={SUN_X} y={SUN_Y + 34} textAnchor="middle" fill="#b9a89c" fontSize="10" fontFamily="JetBrains Mono, monospace">
            SUN
          </text>

          {/* Earth */}
          <g>
            <circle cx={SUN_X + AU} cy={SUN_Y} r={16} fill="rgba(143,184,232,0.12)" />
            <circle cx={SUN_X + AU} cy={SUN_Y} r={6} fill="#8fb8e8" />
            <circle cx={SUN_X + AU} cy={SUN_Y} r={6} fill="none" stroke="#b7d3f2" strokeWidth="1" />
            <text x={SUN_X + AU} y={SUN_Y + 28} textAnchor="middle" fill="#b7d3f2" fontSize="10" fontFamily="JetBrains Mono, monospace">
              EARTH
            </text>
          </g>

          <text x={18} y={344} fill="#7a6a5f" fontSize="9" fontFamily="JetBrains Mono, monospace">
            WSA-ENLIL forecast output · consumed, not simulated by Sophon
          </text>
        </svg>
      </Panel>

      <div className="mt-3.5 grid grid-cols-4 gap-3.5 max-[1100px]:grid-cols-2">
        <StatCard label="Estimated CME speed" value="780" unit="km/s" delta="+ 60 vs background wind" deltaDir="up" delay={60} />
        <StatCard label="Arrival window" value="T+18h" unit="to T+26h" delta="confidence 72%" deltaDir="flat" delay={100} />
        <StatCard label="Transit remaining" value={transit.toFixed(0)} unit="h" delta={hours >= 18 ? 'front at Earth' : 'to first contact'} deltaDir="down" delay={140} />
        <StatCard label="Ensemble spread" value="± 4.2" unit="h" delta="8 ensemble members" deltaDir="flat" delay={180} />
      </div>

      <div className="mt-3.5 grid grid-cols-2 gap-3.5 max-[1280px]:grid-cols-1">
        <Panel title="Arrival ensemble" kicker="CME front distance vs time · converges on 1 AU" tag="AU" delay={120}>
          <BandChart
            times={distance.times}
            median={distance.median}
            p10={distance.p10}
            p90={distance.p90}
            nowTime={assessment.scenarioTime}
            height={180}
            color="#ff8a3d"
            bandFill="rgba(255, 138, 61, 0.13)"
            yLabel="AU"
          />
          <div className="mt-2 flex gap-1.5">
            <Chip>1 AU crossing ~T+18h</Chip>
            <Chip>p10-p90 shown</Chip>
          </div>
        </Panel>

        <Panel title="Propagation inputs" kicker="What the arrival estimate is built from" tag="model card" delay={160}>
          <div className="flex flex-col gap-2.5">
            {[
              ['Background solar wind', 'WSA (Wang-Sheeley-Arge)', '450 km/s at 1 AU'],
              ['CME propagation', 'WSA-ENLIL cone model', '780 km/s, cone 42°'],
              ['Cross-check', 'DBEM', 'agrees within +2.5h'],
              ['Geomagnetic driver', 'Kp forecast', 'peak 7.0 at T+23h'],
            ].map(([k, v, out]) => (
              <div key={k} className="flex items-baseline justify-between gap-3 border-b border-dashed border-line pb-2 text-xs last:border-b-0 last:pb-0">
                <span className="text-text-2">{k}</span>
                <span className="text-right">
                  <span className="text-text-0">{v}</span>
                  <span className="ml-2 font-mono text-[9.5px] text-text-2">{out}</span>
                </span>
              </div>
            ))}
          </div>
          <p className="mt-3 mb-0 font-mono text-[9.5px] leading-relaxed tracking-[0.03em] text-text-2">
            Arrival window {new Date(cme.arrivalStart * 1000).toISOString().slice(11, 16)}-
            {new Date(cme.arrivalEnd * 1000).toISOString().slice(11, 16)} UTC · the wedge in the
            view above follows the scrubber, not a live simulation.
          </p>
        </Panel>
      </div>
    </>
  )
}
