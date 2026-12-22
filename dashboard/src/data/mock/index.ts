import { useMemo } from 'react'
import { useScenarioStore } from '../../store/scenario'
import { ASSET_SEEDS } from './assets'
import {
  ARRIVAL_END_H,
  ARRIVAL_PEAK_H,
  ARRIVAL_START_H,
  assetFan,
  breakdownAt,
  densityAt,
  flareProbabilitySeries,
  hToTime,
  imfBzAt,
  kpAt,
  kpSeries,
  riskAt,
  riskState,
  solarWindSeries,
  solarWindSpeedAt,
} from './scenario'
import type {
  AlertItem,
  AssetRisk,
  EvidenceItem,
  RecommendedAction,
  RiskAssessment,
  RiskState,
} from './types'

const SUMMARY: Record<RiskState, string> = {
  nominal: 'Stable. Exposure stays inside the design envelope.',
  watch: 'Elevated drag and charging expected around CME arrival.',
  warning: 'Attitude and orbit-control margin reduced near T+21h.',
  critical: 'High drag. Orbit decay and charging exceed the envelope.',
}

const EVIDENCE: EvidenceItem[] = [
  {
    id: 'EV-01',
    claim: 'M-class flare probability peaks at 42% around T+10h in active region AR 4211.',
    source: 'Surya flare forecast',
    model: 'Surya 1.0 (IBM/NASA)',
    output: 'flare_prob_m24 = 0.42 (peak), flare_prob_x24 = 0.11',
    timestamp: '2026-12-22T07:41:00Z',
  },
  {
    id: 'EV-02',
    claim: 'Earth-directed CME launched at 780 km/s; Earth impact expected T+18h to T+26h.',
    source: 'CME propagation product',
    model: 'WSA-ENLIL (consumed, not simulated)',
    output: 'arrival_window = [T+18h, T+26h], confidence = 0.72',
    timestamp: '2026-12-22T07:52:00Z',
  },
  {
    id: 'EV-03',
    claim: 'DBEM cross-check agrees on the arrival window within 2.5h.',
    source: 'Propagation cross-check',
    model: 'DBEM',
    output: 'delta_arrival = +2.5h vs WSA-ENLIL',
    timestamp: '2026-12-22T07:53:00Z',
  },
  {
    id: 'EV-04',
    claim: 'Thermospheric density at 300 km rises ~3.2x during the storm main phase.',
    source: 'Atmosphere model',
    model: 'NRLMSISE-00 via pymsis',
    output: 'rho_storm = 3.2 x rho_quiet at 300 km, 21h',
    timestamp: '2026-12-22T07:55:00Z',
  },
  {
    id: 'EV-05',
    claim: 'Drag acceleration for POLARIS-4 reaches 4.8e-6 m/s^2 at peak density.',
    source: 'Drag calculation',
    model: 'a = -0.5 * rho * v^2 * (Cd * A / m)',
    output: 'a_drag = 4.8e-6 m/s^2 (peak)',
    timestamp: '2026-12-22T07:56:00Z',
  },
  {
    id: 'EV-06',
    claim: 'Kp is forecast to reach 7 around T+23h, driving the charging risk in MEO/GEO.',
    source: 'Geomagnetic forecast',
    model: 'Derived from propagation + empirical index',
    output: 'kp_peak = 7.0 at T+23h',
    timestamp: '2026-12-22T07:58:00Z',
  },
]

const ACTIONS: RecommendedAction[] = [
  {
    id: 'ACT-01',
    title: 'Raise perigee of POLARIS-4 before T+18h',
    detail:
      'Peak drag is forecast at T+21h. A small perigee raise cuts the density exposure at the lowest pass and keeps the orbit-decay margin positive.',
    eta: 'before T+18h',
    severity: 'critical',
    evidenceIds: ['EV-02', 'EV-04', 'EV-05'],
  },
  {
    id: 'ACT-02',
    title: 'Defer AURORA-1 orbit raise until the arrival window closes',
    detail:
      'A manoeuvre inside the disturbed window burns more propellant than the same manoeuvre after T+26h. Hold until density subsides.',
    eta: 'after T+26h',
    severity: 'warning',
    evidenceIds: ['EV-02', 'EV-04'],
  },
  {
    id: 'ACT-03',
    title: 'Increase HELIOS-7 telemetry cadence on sunlit passes',
    detail:
      'Charging risk is elevated in the polar passes during the main phase. Higher cadence gives the ops team warning before a discharge event.',
    eta: 'T+16h onward',
    severity: 'watch',
    evidenceIds: ['EV-06'],
  },
]

const ALERTS: AlertItem[] = [
  { id: 'AL-1', atH: -6, state: 'watch', text: 'Surya flags AR 4211: M-class probability climbing.' },
  { id: 'AL-2', atH: -2, state: 'warning', text: 'Earth-directed CME launched, 780 km/s.' },
  { id: 'AL-3', atH: ARRIVAL_START_H, state: 'critical', text: 'CME front reaches Earth. Density rising.' },
  { id: 'AL-4', atH: ARRIVAL_PEAK_H, state: 'critical', text: 'POLARIS-4 crosses the drag envelope.' },
  { id: 'AL-5', atH: ARRIVAL_END_H, state: 'watch', text: 'Arrival window closes; density subsiding.' },
]

export function buildAssessment(hours: number): RiskAssessment {
  const assets: AssetRisk[] = ASSET_SEEDS.map((seed) => {
    const score = riskAt(seed, hours)
    return {
      assetId: seed.id,
      score,
      state: riskState(score),
      timeToOnsetH: Math.max(0, ARRIVAL_START_H - hours),
      breakdown: breakdownAt(seed, hours),
      fan: assetFan(seed, hours),
      summary: SUMMARY[riskState(score)],
    }
  }).sort((a, b) => b.score - a.score)

  return {
    generatedAt: new Date(hToTime(hours) * 1000).toISOString(),
    scenarioTime: hToTime(hours),
    environmental: {
      asOf: new Date(hToTime(hours) * 1000).toISOString(),
      solarWindSpeedKms: solarWindSpeedAt(hours),
      protonDensityCm3: densityAt(hours),
      imfBzNt: imfBzAt(hours),
      kp: kpAt(hours),
      f107: 148,
      euvIndex: 3.2,
    },
    weather: {
      flareProbability: flareProbabilitySeries(),
      solarWind: solarWindSeries(),
      kpForecast: kpSeries(),
      cme: {
        id: 'CME-2026-1222-A',
        launchedAt: hToTime(-2),
        speedKms: 780,
        arrivalStart: hToTime(ARRIVAL_START_H),
        arrivalEnd: hToTime(ARRIVAL_END_H),
        confidence: 0.72,
      },
    },
    assets,
    actions: ACTIONS,
    evidence: EVIDENCE,
    alerts: ALERTS,
  }
}

/** The single seam between the UI and the data source. Swap the mock here. */
export function useRiskAssessment(): RiskAssessment {
  const hours = useScenarioStore((s) => s.hours)
  return useMemo(() => buildAssessment(hours), [hours])
}

export * from './types'
export { ASSET_SEEDS } from './assets'
export { NOW, MIN_H, MAX_H, ARRIVAL_START_H, ARRIVAL_END_H, ARRIVAL_PEAK_H, hToTime } from './scenario'
