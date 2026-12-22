import { Panel } from '../components/Panel'
import { ScreenHeader } from '../components/ScreenHeader'
import { StatusPill, riskColor } from '../components/StatusPill'
import { ASSET_SEEDS } from '../data/mock/assets'
import { useRiskAssessment } from '../data/mock'
import { useScenarioStore } from '../store/scenario'

export function Assets() {
  const assessment = useRiskAssessment()
  const selectedId = useScenarioStore((s) => s.selectedAssetId)
  const selectAsset = useScenarioStore((s) => s.selectAsset)

  const atRisk = assessment.assets.filter((a) => a.score >= 65).length
  const avgAlt = Math.round(ASSET_SEEDS.reduce((s, a) => s + a.altitudeKm, 0) / ASSET_SEEDS.length)

  return (
    <>
      <ScreenHeader
        eyebrow="Fleet"
        title="Assets"
        sub="The sample fleet this demo reasons about. Click a row for the full risk dossier."
        right={
          <span className="flex gap-4 font-mono text-[10px] uppercase tracking-[0.05em] text-text-2">
            <span>
              <b className="font-display text-2xl font-normal normal-case tracking-normal text-text-0">{ASSET_SEEDS.length}</b>{' '}
              tracked
            </span>
            <span>
              <b className="font-display text-2xl font-normal normal-case tracking-normal text-risk-warning">{atRisk}</b>{' '}
              at risk
            </span>
          </span>
        }
      />

      <div className="grid grid-cols-[1fr_320px] gap-3.5 max-[1280px]:grid-cols-1">
        <Panel title="Fleet register" kicker="Sample satellites with varied orbits" tag="mock fleet" delay={0}>
          <table className="w-full border-collapse text-xs">
            <thead>
              <tr>
                {['Asset', 'Operator', 'Orbit', 'Alt (km)', 'Inc', 'Risk', 'State', 'Onset'].map((h) => (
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
              {assessment.assets.map((a) => {
                const seed = ASSET_SEEDS.find((s) => s.id === a.assetId)!
                return (
                  <tr
                    key={a.assetId}
                    onClick={() => selectAsset(a.assetId)}
                    className={`cursor-pointer transition-colors hover:bg-white/2 ${
                      a.assetId === selectedId ? 'bg-sun-500/6' : ''
                    }`}
                  >
                    <td className="border-b border-line px-2.5 py-2.5">
                      <span className="font-medium text-text-0">{seed.name}</span>
                      <span className="ml-2 font-mono text-[9px] text-text-2">{seed.id}</span>
                    </td>
                    <td className="border-b border-line px-2.5 py-2.5 text-text-1">{seed.operator}</td>
                    <td className="border-b border-line px-2.5 py-2.5 font-mono text-[10px] text-text-1">{seed.orbitClass}</td>
                    <td className="border-b border-line px-2.5 py-2.5 text-text-1 tabular">{seed.altitudeKm.toLocaleString()}</td>
                    <td className="border-b border-line px-2.5 py-2.5 text-text-1 tabular">{seed.inclinationDeg}°</td>
                    <td className="border-b border-line px-2.5 py-2.5 font-display text-lg text-text-0 tabular">{a.score}</td>
                    <td className="border-b border-line px-2.5 py-2.5">
                      <StatusPill state={a.state} />
                    </td>
                    <td className="border-b border-line px-2.5 py-2.5 font-mono text-[10px] text-text-2 tabular">
                      {a.timeToOnsetH <= 0 ? 'now' : `T+${a.timeToOnsetH.toFixed(0)}h`}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </Panel>

        <div className="flex flex-col gap-3.5">
          <Panel title="Fleet status" kicker="One tile per asset" tag="8 / 8 up" delay={60}>
            <div className="grid grid-cols-4 gap-2">
              {assessment.assets.map((a) => {
                const seed = ASSET_SEEDS.find((s) => s.id === a.assetId)!
                return (
                  <button
                    key={a.assetId}
                    type="button"
                    onClick={() => selectAsset(a.assetId)}
                    title={`${seed.name} · ${a.score} ${a.state}`}
                    className="group flex aspect-square flex-col items-center justify-center gap-1 rounded-sm border border-line bg-white/1.5 transition-colors hover:border-line-strong"
                  >
                    <span
                      className="h-2.5 w-2.5 rounded-full transition-transform group-hover:scale-110"
                      style={{ background: riskColor[a.state], boxShadow: `0 0 10px ${riskColor[a.state]}55` }}
                    />
                    <span className="font-mono text-[8px] text-text-2">{seed.name.split('-')[0]}</span>
                  </button>
                )
              })}
            </div>
          </Panel>

          <Panel title="Fleet summary" kicker="Across the sample register" tag="derived" delay={100}>
            <div className="flex flex-col gap-2.5 text-xs">
              {[
                ['Average altitude', `${avgAlt.toLocaleString()} km`],
                ['Orbit classes', 'LEO · MEO · GEO'],
                ['Highest risk', `${assessment.assets[0].score} (${ASSET_SEEDS.find((s) => s.id === assessment.assets[0].assetId)?.name})`],
                ['Lowest risk', `${assessment.assets[assessment.assets.length - 1].score}`],
              ].map(([k, v]) => (
                <div key={k} className="flex items-baseline justify-between gap-3 border-b border-dashed border-line pb-2 last:border-b-0 last:pb-0">
                  <span className="text-text-2">{k}</span>
                  <span className="text-right text-text-0">{v}</span>
                </div>
              ))}
            </div>
          </Panel>
        </div>
      </div>
    </>
  )
}
