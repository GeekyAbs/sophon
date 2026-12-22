import { useMemo } from 'react'
import { LineChart } from '../components/charts/LineChart'
import { Panel } from '../components/Panel'
import { ScreenHeader } from '../components/ScreenHeader'
import { StatCard } from '../components/StatCard'
import { Chip } from '../components/controls'
import { useRiskAssessment } from '../data/mock'
import { hToTime } from '../data/mock/scenario'
import { useScenarioStore } from '../store/scenario'

const X0 = 70
const X1 = 870
const Y0 = 20
const Y1 = 260
const ALT_MIN = 200
const ALT_MAX = 1400

const xDensity = (d: number) => X0 + ((Math.log10(d) + 15) / 6) * (X1 - X0)
const yAlt = (alt: number) => Y1 - ((alt - ALT_MIN) / (ALT_MAX - ALT_MIN)) * (Y1 - Y0)

const rhoQuiet = (alt: number) => 4.2e-12 * Math.exp(-(alt - 200) / 180)
const rhoStorm = (alt: number) => rhoQuiet(alt) * (1 + 2.2 * Math.exp(-Math.pow((alt - 300) / 220, 2)))

export function Atmosphere() {
  const assessment = useRiskAssessment()
  const hours = useScenarioStore((s) => s.hours)

  const profile = useMemo(() => {
    const quiet: string[] = []
    const storm: string[] = []
    for (let alt = ALT_MIN; alt <= ALT_MAX; alt += 20) {
      quiet.push(`${xDensity(rhoQuiet(alt))},${yAlt(alt)}`)
      storm.push(`${xDensity(rhoStorm(alt))},${yAlt(alt)}`)
    }
    return { quiet: quiet.join(' '), storm: storm.join(' ') }
  }, [])

  const decay = useMemo(() => {
    const times: number[] = []
    const quiet: number[] = []
    const storm: number[] = []
    let stormAlt = 300
    for (let t = -12; t <= 72; t += 2) {
      times.push(hToTime(t))
      quiet.push(300 - 0.012 * (t + 12))
      for (let k = 0; k < 2; k++) {
        const h = t - 1 + k
        stormAlt -= 0.012 + 0.11 * Math.exp(-Math.pow((h - 21) / 9, 2))
      }
      storm.push(stormAlt)
    }
    return { times, quiet, storm }
  }, [])

  const env = assessment.environmental

  return (
    <>
      <ScreenHeader
        eyebrow="Stage 3 · atmosphere"
        title="Atmosphere"
        sub="Why a satellite feels a solar storm: the air up there thickens, and drag does the rest. This is where the numbers come from."
        right={<Chip hot>density ×3.2 at 300 km</Chip>}
      />

      <div className="grid grid-cols-[1.15fr_1fr] gap-3.5 max-[1280px]:grid-cols-1">
        <Panel
          title="Density vs altitude"
          kicker="Quiet day vs storm main phase · POLARIS-4 altitude marked"
          tag="kg/m³ · log scale"
          marks
          delay={0}
        >
          <svg viewBox="0 0 900 290" className="block w-full" role="img" aria-label="Atmospheric density against altitude, quiet versus storm">
            {/* grid */}
            {[1e-15, 1e-12, 1e-9].map((d) => (
              <g key={d}>
                <line x1={xDensity(d)} y1={Y0} x2={xDensity(d)} y2={Y1} stroke="rgba(255,200,160,0.08)" />
                <text x={xDensity(d)} y={Y1 + 16} textAnchor="middle" fill="#7a6a5f" fontSize="9" fontFamily="JetBrains Mono, monospace">
                  {d === 1e-15 ? '1e-15' : d === 1e-12 ? '1e-12' : '1e-9'}
                </text>
              </g>
            ))}
            {[400, 800, 1200].map((alt) => (
              <g key={alt}>
                <line x1={X0} y1={yAlt(alt)} x2={X1} y2={yAlt(alt)} stroke="rgba(255,200,160,0.08)" />
                <text x={X0 - 8} y={yAlt(alt) + 3} textAnchor="end" fill="#7a6a5f" fontSize="9" fontFamily="JetBrains Mono, monospace">
                  {alt}
                </text>
              </g>
            ))}

            <polyline points={profile.quiet} fill="none" stroke="rgba(143,184,232,0.65)" strokeWidth="1.6" strokeDasharray="4 4" />
            <polyline points={profile.storm} fill="none" stroke="#f9a94b" strokeWidth="2" />

            {/* satellite altitude marker */}
            <line x1={X0} y1={yAlt(300)} x2={X1} y2={yAlt(300)} stroke="rgba(255,255,255,0.25)" strokeDasharray="2 4" />
            <text x={X1 - 4} y={yAlt(300) - 6} textAnchor="end" fill="#b9a89c" fontSize="9" fontFamily="JetBrains Mono, monospace">
              POLARIS-4 · 300 km
            </text>

            <text x={X0} y={12} fill="#7a6a5f" fontSize="9" fontFamily="JetBrains Mono, monospace">
              ALTITUDE (km)
            </text>
          </svg>
          <div className="mt-1 flex gap-4 text-[11.5px] text-text-2">
            <span className="inline-flex items-center gap-1.5">
              <i className="h-0.5 w-4 bg-ice-500/65" /> quiet day
            </span>
            <span className="inline-flex items-center gap-1.5">
              <i className="h-0.5 w-4 bg-sun-300" /> storm main phase
            </span>
            <span className="ml-auto font-mono text-[9.5px] uppercase tracking-[0.05em]">
              NRLMSISE-00 via pymsis
            </span>
          </div>
        </Panel>

        <div className="flex flex-col gap-3.5">
          <div className="grid grid-cols-2 gap-3.5 max-[640px]:grid-cols-1">
            <StatCard label="F10.7" value={env.f107} unit="sfu" delta="solar radio flux" delay={40} />
            <StatCard label="Kp index" value={env.kp.toFixed(1)} unit="/ 9" delta="storm level" deltaDir="up" delay={80} />
            <StatCard label="Solar wind" value={env.solarWindSpeedKms} unit="km/s" delta="at 1 AU" delay={120} />
            <StatCard label="EUV index" value={env.euvIndex} unit="mW/m²" delta="proxy for heating" delay={160} />
          </div>

          <Panel title="Drag calculation" kicker="Show the math · live values from the scenario" tag="equation" marks delay={100}>
            <div className="flex flex-col gap-2.5">
              <div className="font-display text-[26px] tracking-[0.01em]">
                a<sub className="text-sm">drag</sub> = −½ · <var className="italic text-sun-200">ρ</var> ·{' '}
                <var className="italic text-sun-200">v</var>
                <sup>2</sup> · (C<sub className="text-sm">d</sub> · A / m)
              </div>
              <div className="grid grid-cols-2 gap-x-5 gap-y-1.5 font-mono text-[11px] text-text-2">
                <span>ρ <b className="font-medium text-text-1">3.9e-11 kg/m³</b></span>
                <span>v <b className="font-medium text-text-1">7.66 km/s</b></span>
                <span>C<sub>d</sub> <b className="font-medium text-text-1">2.2</b></span>
                <span>A / m <b className="font-medium text-text-1">3.1 / 640 m²/kg</b></span>
              </div>
              <div className="flex items-baseline justify-between gap-3 border-t border-line pt-2.5">
                <span className="font-mono text-[10px] uppercase tracking-[0.08em] text-text-2">
                  Peak drag acceleration
                </span>
                <span className="font-display text-[30px] text-sun-300">4.8e-6 m/s²</span>
              </div>
            </div>
          </Panel>
        </div>
      </div>

      <div className="mt-3.5 grid grid-cols-1">
        <Panel title="Orbit decay" kicker="POLARIS-4 altitude over the event · quiet vs storm" tag="km" delay={140}>
          <LineChart
            times={decay.times}
            nowTime={assessment.scenarioTime}
            height={180}
            yLabel="km"
            series={[
              { label: 'Quiet day', color: 'rgba(143,184,232,0.7)', values: decay.quiet, dash: [4, 4] },
              { label: 'Storm scenario', color: '#f9a94b', values: decay.storm },
            ]}
          />
          <p className="mt-1 mb-0 font-mono text-[9.5px] tracking-[0.03em] text-text-2">
            Scrubber at T+{hours.toFixed(0)}h · cumulative altitude loss is what turns drag into an operational decision.
          </p>
        </Panel>
      </div>
    </>
  )
}
