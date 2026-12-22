/**
 * Mock data contracts.
 *
 * These mirror the planned API surface (`POST /api/v1/risk/assess`) so the
 * real backend can replace the mock layer without touching a single
 * component. Everything here is sample data - nothing in this file is a
 * measurement.
 */

export type RiskState = 'nominal' | 'watch' | 'warning' | 'critical'

export interface Asset {
  id: string
  name: string
  operator: string
  orbitClass: 'LEO' | 'MEO' | 'GEO'
  altitudeKm: number
  inclinationDeg: number
  massKg: number
  crossSectionM2: number
  /** Ground-track-ish position for the map, degrees. */
  lat: number
  lon: number
}

/** A time series with an uncertainty band. Times are unix seconds. */
export interface SeriesBand {
  times: number[]
  median: number[]
  p10: number[]
  p90: number[]
}

export interface AssetRisk {
  assetId: string
  score: number
  state: RiskState
  /** Hours until the CME arrival window opens. */
  timeToOnsetH: number
  breakdown: {
    drag: number
    radiation: number
    charging: number
  }
  fan: SeriesBand & {
    pastTimes: number[]
    pastMedian: number[]
  }
  summary: string
}

export interface RecommendedAction {
  id: string
  title: string
  detail: string
  eta: string
  severity: RiskState
  evidenceIds: string[]
}

export interface EvidenceItem {
  id: string
  claim: string
  source: string
  model: string
  output: string
  timestamp: string
}

export interface AlertItem {
  id: string
  /** Offset from "now", in hours. */
  atH: number
  state: RiskState
  text: string
}

export interface EnvironmentalConditions {
  asOf: string
  solarWindSpeedKms: number
  protonDensityCm3: number
  imfBzNt: number
  kp: number
  f107: number
  euvIndex: number
}

export interface CmeEvent {
  id: string
  launchedAt: number
  speedKms: number
  arrivalStart: number
  arrivalEnd: number
  confidence: number
}

export interface PredictedSpaceWeather {
  /** Next 24h, hourly. */
  flareProbability: {
    times: number[]
    mClass: number[]
    xClass: number[]
  }
  solarWind: SeriesBand
  kpForecast: { times: number[]; kp: number[] }
  cme: CmeEvent
}

export interface RiskAssessment {
  generatedAt: string
  scenarioTime: number
  environmental: EnvironmentalConditions
  weather: PredictedSpaceWeather
  assets: AssetRisk[]
  actions: RecommendedAction[]
  evidence: EvidenceItem[]
  alerts: AlertItem[]
}
