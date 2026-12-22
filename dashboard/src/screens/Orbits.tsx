import { useMemo, useState } from 'react'
import { DotMap } from '../components/DotMap'
import { LineChart } from '../components/charts/LineChart'
import { Panel } from '../components/Panel'
import { ScreenHeader } from '../components/ScreenHeader'
import { StatusPill } from '../components/StatusPill'
import { Segmented } from '../components/controls'
import { ASSET_SEEDS } from '../data/mock/assets'
import { useRiskAssessment } from '../data/mock'
import { hToTime } from '../data/mock/scenario'
import { useScenarioStore } from '../store/scenario'

type View = 'track' | 'profile'

export function Orbits() {
  const assessment = useRiskAssessment()
  const selectedId = useScenarioStore((s) => s.selectedAssetId)
  const selectAsset = useScenarioStore((s) => s.selectAsset)
  const [view, setView] = useState<View>('track')

  const selected = assessment.assets.find((a) => a.assetId === selectedId) ?? assessment.assets[0]
  const seed = ASSET_SEEDS.find((s) => s.id === selected.assetId)!

  const speed = Math.sqrt(398600.4418 / (6378.137 + seed.altitudeKm))
  const period = (2 * Math.PI * Math.sqrt(Math.pow(6378.137 + seed.altitudeKm, 3) / 398600.4418)) / 60

  const profile = useMemo(() => {
    const times: number[] = []
    const altitude: number[] = []
    let alt = seed.altitudeKm
    for (let t = -12; t <= 72; t += 2) {
      times.push(hToTime(t))
      for (let k = 0; k < 2; k++) {
        alt -= 0.002 + (selected.breakdown.drag / 100) * 0.03 * Math.exp(-Math.pow((t - 21) / 9, 2))
      }
      altitude.push(alt)
    }
    return { times, altitude }
  }, [seed.altitudeKm, selected.breakdown.drag])

  return (
    <>
      <ScreenHeader
        eyebrow="Stage 4 · assets"
        title="Orbits"
        sub="Where each satellite is and what its orbit looks like. Click an asset to switch the view."
        right={<Segmented<View> ariaLabel="Orbit view" options={[{ value: 'track', label: 'Ground track' }, { value: 'profile', label: 'Orbit profile' }]} value={view} onChange={setView} />}
      />

      <div className="grid grid-cols-[1.4fr_1fr] gap-3.5 max-[1280px]:grid-cols-1">
        <Panel
          title={view === 'track' ? 'Ground track' : `${seed.name} · altitude profile`}
          kicker={view === 'track' ? 'Dot-matrix map · nodes are assets' : 'Altitude over the event window'}
          tag={view === 'track' ? 'equirectangular' : 'km'}
          marks
          padded={false}
          className="overflow-hidden p-4 px-[18px]"
          delay={0}
        >
          {view === 'track' ? (
            <DotMap assets={assessment.assets} selectedId={selected.assetId} onSelect={selectAsset} />
          ) : (
            <div className="pt-2">
              <LineChart
                times={profile.times}
                nowTime={assessment.scenarioTime}
                height={300}
                yLabel="km"
                series={[{ label: 'Altitude', color: '#f9a94b', values: profile.altitude }]}
              />
            </div>
          )}
        </Panel>

        <div className="flex flex-col gap-3.5">
          <Panel title={seed.name} kicker={`${seed.operator} · ${seed.id}`} tag={seed.orbitClass} delay={60}>
            <div className="mb-3 flex items-center gap-2">
              <span className="font-display text-[44px] leading-none">{selected.score}</span>
              <div className="flex flex-col gap-1">
                <StatusPill state={selected.state} />
                <span className="font-mono text-[9.5px] text-text-2">risk / 100</span>
              </div>
            </div>
            <div className="grid grid-cols-2 gap-x-4 gap-y-2.5 font-mono text-[10px] uppercase tracking-[0.05em] text-text-2">
              {[
                ['Altitude', `${seed.altitudeKm.toLocaleString()} km`],
                ['Inclination', `${seed.inclinationDeg}°`],
                ['Orbital speed', `${speed.toFixed(2)} km/s`],
                ['Period', `${period.toFixed(0)} min`],
                ['Cross-section', `${seed.crossSectionM2} m²`],
                ['Mass', `${seed.massKg.toLocaleString()} kg`],
              ].map(([k, v]) => (
                <span key={k} className="flex flex-col gap-0.5">
                  {k}
                  <b className="font-sans text-[13px] font-medium normal-case tracking-normal text-text-0">{v}</b>
                </span>
              ))}
            </div>
            <div className="mt-3 border-t border-line pt-2.5 font-mono text-[9.5px] tracking-[0.04em] text-text-2">
              next pass over CME-exposed sector · T+{Math.max(0, selected.timeToOnsetH).toFixed(0)}h
            </div>
          </Panel>

          <Panel title="Fleet" kicker="Select an asset" tag={`${assessment.assets.length} sample`} delay={100}>
            <div className="flex flex-wrap gap-1.5">
              {assessment.assets.map((a) => {
                const s = ASSET_SEEDS.find((x) => x.id === a.assetId)!
                return (
                  <button
                    key={a.assetId}
                    type="button"
                    onClick={() => selectAsset(a.assetId)}
                    className={`rounded-chip border px-2.5 py-1 text-[11.5px] transition-colors ${
                      a.assetId === selected.assetId
                        ? 'border-sun-500/40 bg-sun-500/10 text-sun-200'
                        : 'border-line text-text-1 hover:border-line-strong hover:text-text-0'
                    }`}
                  >
                    {s.name}
                  </button>
                )
              })}
            </div>
          </Panel>
        </div>
      </div>
    </>
  )
}
