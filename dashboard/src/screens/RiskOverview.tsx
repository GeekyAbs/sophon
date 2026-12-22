import { useState } from 'react'
import { AssetRow } from '../components/AssetRow'
import { DotMap } from '../components/DotMap'
import { FanChart } from '../components/charts/FanChart'
import { Panel } from '../components/Panel'
import { ScreenHeader } from '../components/ScreenHeader'
import { StatCard } from '../components/StatCard'
import { StatusPill, riskColor } from '../components/StatusPill'
import { Chip } from '../components/controls'
import { ASSET_SEEDS } from '../data/mock/assets'
import { useRiskAssessment } from '../data/mock'
import { riskAt } from '../data/mock/scenario'
import { fmtClock, fmtTPlus } from '../lib/format'
import { useScenarioStore } from '../store/scenario'

export function RiskOverview() {
  const assessment = useRiskAssessment()
  const hours = useScenarioStore((s) => s.hours)
  const selectedId = useScenarioStore((s) => s.selectedAssetId)
  const selectAsset = useScenarioStore((s) => s.selectAsset)
  const [dismissed, setDismissed] = useState<string[]>([])
  const [approved, setApproved] = useState<string[]>([])

  const assets = assessment.assets
  const top = assets[0]
  const atRisk = assets.filter((a) => a.score >= 65).length
  const prevAtRisk = ASSET_SEEDS.filter((s) => riskAt(s, hours - 6) >= 65).length
  const delta = atRisk - prevAtRisk
  const selected = assets.find((a) => a.assetId === selectedId) ?? top
  const selectedSeed = ASSET_SEEDS.find((s) => s.id === selected.assetId)!
  const cme = assessment.weather.cme
  const actions = assessment.actions.filter((a) => !dismissed.includes(a.id))

  const arrivalValue = hours < 18 ? `${Math.round(18 - hours)}h` : hours <= 26 ? 'Now' : 'Past'
  const spark = top.fan.p90.filter((_, i) => i % 6 === 0).slice(0, 12)

  return (
    <>
      <ScreenHeader
        eyebrow="Mission control"
        title="Risk Overview"
        sub="Are our satellites safe now, and will they be? One Earth-directed CME, played through the whole pipeline."
        right={<Chip hot>CME 2026-12-22-A · 780 km/s</Chip>}
      />

      <div className="grid grid-cols-4 gap-3.5 max-[1100px]:grid-cols-2">
        <StatCard
          label="Assets at risk"
          value={atRisk}
          unit={`of ${assets.length}`}
          delta={`${delta >= 0 ? '+' : ''}${delta} vs T-6h`}
          deltaDir={delta > 0 ? 'up' : delta < 0 ? 'down' : 'flat'}
          spark={[2, 3, 2, 4, 3, 5, 4, 6, 5, 7, 6, 8]}
          hotIndex={11}
          delay={0}
        />
        <StatCard
          label="Highest risk score"
          value={top.score}
          unit="/ 100"
          delta={`${top.state} · ${selectedSeed.name}`}
          deltaDir="up"
          spark={spark}
          hotIndex={spark.length - 1}
          delay={40}
        />
        <StatCard
          label="Next CME arrival"
          value={arrivalValue}
          delta="window T+18h - T+26h"
          deltaDir="flat"
          delay={80}
        />
        <StatCard
          label="Forecast confidence"
          value="72"
          unit="%"
          delta="± 4.2h arrival spread"
          deltaDir="down"
          spark={[5, 6, 5, 7, 6, 8, 7, 9, 8, 9, 8, 9]}
          delay={120}
        />
      </div>

      <div className="mt-3.5 grid grid-cols-[1.35fr_1fr] gap-3.5 max-[1280px]:grid-cols-1">
        <Panel
          title="Asset exposure"
          kicker="Ground-track view · dots are land, rings are satellites"
          tag="dot map"
          marks
          padded={false}
          className="overflow-hidden p-4 px-[18px] pb-3"
          delay={80}
        >
          <div className="relative w-full">
            <DotMap
              assets={assets}
              selectedId={selected.assetId}
              onSelect={(id) => selectAsset(id)}
              className="block w-full"
            />
          </div>
          <div className="mt-2 flex flex-wrap items-center gap-3.5 text-[11.5px] text-text-2">
            {(['nominal', 'watch', 'warning', 'critical'] as const).map((s) => (
              <span key={s} className="inline-flex items-center gap-1.5 capitalize">
                <i className="inline-block h-2 w-2 rounded-full" style={{ background: riskColor[s] }} />
                {s}
              </span>
            ))}
            <span className="ml-auto font-mono text-[9.5px] uppercase tracking-[0.05em]">
              click a node to inspect
            </span>
          </div>
        </Panel>

        <Panel
          title={
            <span className="flex items-center gap-2">
              {selectedSeed.name}
              <StatusPill state={selected.state} />
            </span>
          }
          kicker="Risk forecast · ensemble spread"
          tag={`score ${selected.score}`}
          marks
          delay={140}
        >
          <FanChart
            fan={selected.fan}
            nowTime={assessment.scenarioTime}
            arrivalStart={cme.arrivalStart}
            arrivalEnd={cme.arrivalEnd}
            height={196}
          />
          <div className="mt-1 flex items-center justify-between font-mono text-[9.5px] uppercase tracking-[0.05em] text-text-2">
            <span>observed</span>
            <span className="text-sun-300">median forecast</span>
            <span>arrival window</span>
          </div>
          <div className="mt-3 flex flex-wrap gap-1.5">
            <Chip>Kp {assessment.environmental.kp.toFixed(1)}</Chip>
            <Chip>Bz {assessment.environmental.imfBzNt} nT</Chip>
            <Chip>ρ {assessment.environmental.protonDensityCm3} p/cm³</Chip>
            <Chip hot>{assessment.environmental.solarWindSpeedKms} km/s</Chip>
          </div>
        </Panel>
      </div>

      <div className="mt-3.5 grid grid-cols-3 gap-3.5 max-[1280px]:grid-cols-1">
        <Panel title="Asset ranking" kicker="Sorted by predicted risk" tag={`${assets.length} assets`} delay={180}>
          <div className="flex flex-col">
            {assets.slice(0, 6).map((a) => {
              const seed = ASSET_SEEDS.find((s) => s.id === a.assetId)!
              return (
                <AssetRow
                  key={a.assetId}
                  risk={a}
                  seed={seed}
                  selected={a.assetId === selected.assetId}
                  onClick={() => selectAsset(a.assetId)}
                />
              )
            })}
          </div>
          <button type="button" className="mt-2 text-[11.5px] text-sun-300 hover:underline">
            View all assets →
          </button>
        </Panel>

        <Panel title="Recommended actions" kicker="Evidence-linked, human-approved" tag={`${actions.length} open`} delay={220}>
          <div className="flex flex-col gap-2.5">
            {actions.map((a) => (
              <div key={a.id} className="flex flex-col gap-2 rounded-sm border border-line bg-white/1.5 p-3">
                <div className="flex items-center gap-2">
                  <StatusPill state={a.severity} />
                  <span className="text-[13px] font-medium leading-snug">{a.title}</span>
                </div>
                <p className="m-0 text-xs leading-relaxed text-text-1">{a.detail}</p>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setApproved((v) => [...v, a.id])}
                    className={`rounded-chip border px-2.5 py-1 text-[11.5px] transition-colors ${
                      approved.includes(a.id)
                        ? 'border-risk-nominal/40 text-risk-nominal'
                        : 'border-sun-500/35 text-sun-200 hover:bg-sun-500/10'
                    }`}
                  >
                    {approved.includes(a.id) ? 'Approved' : 'Approve'}
                  </button>
                  <button
                    type="button"
                    onClick={() => setDismissed((v) => [...v, a.id])}
                    className="rounded-chip border border-line px-2.5 py-1 text-[11.5px] text-text-1 transition-colors hover:border-line-strong hover:text-text-0"
                  >
                    Dismiss
                  </button>
                  <span className="ml-auto font-mono text-[9.5px] text-text-2">{a.eta}</span>
                </div>
              </div>
            ))}
            {actions.length === 0 && <div className="py-6 text-center text-xs text-text-2">All actions handled.</div>}
          </div>
        </Panel>

        <Panel title="Alert feed" kicker="State changes during this event" tag="timeline" delay={260}>
          <div className="flex flex-col">
            {assessment.alerts.map((a) => {
              const past = a.atH <= hours
              return (
                <div
                  key={a.id}
                  className={`grid grid-cols-[auto_1fr_auto] items-baseline gap-2.5 border-b border-dashed border-line py-[7px] text-xs last:border-b-0 ${
                    past ? '' : 'opacity-40'
                  }`}
                >
                  <span
                    className="h-1.5 w-1.5 self-center rounded-full"
                    style={{ background: riskColor[a.state] }}
                  />
                  <span className="text-text-1">{a.text}</span>
                  <span className="font-mono text-[9.5px] whitespace-nowrap text-text-2">
                    {fmtTPlus(a.atH)} · {fmtClock(assessment.scenarioTime + a.atH * 3600)}
                  </span>
                </div>
              )
            })}
          </div>
        </Panel>
      </div>
    </>
  )
}
