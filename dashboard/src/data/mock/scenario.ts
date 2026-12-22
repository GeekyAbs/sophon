import type { RiskState, SeriesBand } from './types'
import { ASSET_SEEDS, type AssetSeed } from './assets'

/** Shared scenario clock. Fixed so the demo is reproducible. */
export const NOW = Date.UTC(2026, 11, 22, 8, 0, 0) / 1000
export const HOUR = 3600

/** Scrubber range, in hours relative to NOW. */
export const MIN_H = -6
export const MAX_H = 48
export const DEFAULT_H = 18

/** Where the CME is expected to land. */
export const ARRIVAL_START_H = 18
export const ARRIVAL_END_H = 26
export const ARRIVAL_PEAK_H = 21

export const hToTime = (h: number): number => NOW + h * HOUR

export const clamp = (v: number, lo: number, hi: number): number =>
  Math.min(hi, Math.max(lo, v))

export function riskState(score: number): RiskState {
  if (score >= 85) return 'critical'
  if (score >= 65) return 'warning'
  if (score >= 40) return 'watch'
  return 'nominal'
}

/** Bell curve of CME exposure, 0..1, peaked at the arrival time. */
export function exposureAt(h: number): number {
  return Math.exp(-Math.pow((h - ARRIVAL_PEAK_H) / 11, 2))
}

export function riskAt(seed: AssetSeed, h: number): number {
  const exposure = exposureAt(h)
  const altFactor = clamp(1 - (seed.altitudeKm - 300) / 38000, 0.12, 1)
  const incFactor = 0.55 + 0.45 * Math.abs(Math.sin((seed.inclinationDeg * Math.PI) / 180))
  const score = seed.baseRisk + 68 * exposure * seed.sensitivity * (0.6 + 0.4 * altFactor) * incFactor
  return Math.round(clamp(score, 0, 100))
}

export function breakdownAt(seed: AssetSeed, h: number) {
  const exposure = exposureAt(h)
  const incFactor = 0.55 + 0.45 * Math.abs(Math.sin((seed.inclinationDeg * Math.PI) / 180))
  const orbitFactor = seed.orbitClass === 'GEO' ? 1.3 : seed.orbitClass === 'MEO' ? 1.05 : 0.7
  return {
    drag: Math.round(clamp((1 - seed.altitudeKm / 40000) * 120 * (0.4 + 0.6 * exposure), 0, 100)),
    radiation: Math.round(clamp((35 + 45 * exposure) * (0.6 + 0.4 * incFactor), 0, 100)),
    charging: Math.round(clamp(orbitFactor * (30 + 55 * exposure), 0, 100)),
  }
}

/** Solar-wind speed forecast: a rise at the CME front, then a slow decay. */
export function solarWindSeries(): SeriesBand {
  const times: number[] = []
  const median: number[] = []
  const p10: number[] = []
  const p90: number[] = []
  for (let h = MIN_H; h <= MAX_H + 24; h += 1) {
    const m =
      400 +
      340 * Math.exp(-Math.pow((h - ARRIVAL_PEAK_H) / 12, 2)) +
      40 * Math.sin(h / 5)
    const spreadBase = 30 + Math.max(0, h) * 0.9
    times.push(hToTime(h))
    median.push(Math.round(m))
    p10.push(Math.round(m - spreadBase))
    p90.push(Math.round(m + spreadBase * 1.1))
  }
  return { times, median, p10, p90 }
}

export function kpSeries(): { times: number[]; kp: number[] } {
  const times: number[] = []
  const kp: number[] = []
  for (let h = MIN_H; h <= MAX_H + 24; h += 1) {
    times.push(hToTime(h))
    kp.push(Math.round(clamp(2 + 5.5 * Math.exp(-Math.pow((h - (ARRIVAL_PEAK_H + 2)) / 10, 2)), 0, 9) * 10) / 10)
  }
  return { times, kp }
}

export function flareProbabilitySeries(): {
  times: number[]
  mClass: number[]
  xClass: number[]
} {
  const times: number[] = []
  const mClass: number[] = []
  const xClass: number[] = []
  for (let h = 0; h <= 24; h += 1) {
    const bump = Math.exp(-Math.pow((h - 10) / 6, 2))
    times.push(hToTime(h))
    mClass.push(Math.round((8 + 30 * bump + 2.5 * Math.sin(h / 2)) * 10) / 10)
    xClass.push(Math.round((2 + 9 * bump + 0.8 * Math.cos(h / 3)) * 10) / 10)
  }
  return { times, mClass, xClass }
}

export function solarWindSpeedAt(h: number): number {
  return Math.round(400 + 340 * Math.exp(-Math.pow((h - ARRIVAL_PEAK_H) / 12, 2)) + 40 * Math.sin(h / 5))
}

export function kpAt(h: number): number {
  return Math.round(clamp(2 + 5.5 * Math.exp(-Math.pow((h - (ARRIVAL_PEAK_H + 2)) / 10, 2)), 0, 9) * 10) / 10
}

export function densityAt(h: number): number {
  return Math.round((4 + 16 * Math.exp(-Math.pow((h - ARRIVAL_PEAK_H) / 8, 2))) * 10) / 10
}

export function imfBzAt(h: number): number {
  return Math.round((-2 - 12 * Math.exp(-Math.pow((h - ARRIVAL_PEAK_H) / 6, 2))) * 10) / 10
}

/** Fan data for one asset: observed past + ensemble forecast. */
export function assetFan(seed: AssetSeed, h: number) {
  const fanTimes: number[] = []
  const fanMedian: number[] = []
  const fanP10: number[] = []
  const fanP90: number[] = []
  const pastTimes: number[] = []
  const pastMedian: number[] = []

  for (let t = -12; t <= 72; t += 1) {
    const score = riskAt(seed, t)
    const isPast = t <= h
    // deterministic wobble so the past looks observed rather than idealised
    const wobble = isPast ? Math.sin(t * 1.7 + seed.baseRisk) * 1.6 : 0
    const median = clamp(score + wobble, 0, 100)
    const spread = isPast ? 2 : 4 + (t - h) * 0.55
    fanTimes.push(hToTime(t))
    fanMedian.push(Math.round(median * 10) / 10)
    fanP10.push(Math.round(clamp(median - spread * 0.8, 0, 100) * 10) / 10)
    fanP90.push(Math.round(clamp(median + spread * 0.8, 0, 100) * 10) / 10)
    if (isPast) {
      pastTimes.push(hToTime(t))
      pastMedian.push(Math.round(median * 10) / 10)
    }
  }

  return { times: fanTimes, median: fanMedian, p10: fanP10, p90: fanP90, pastTimes, pastMedian }
}

export const ASSETS = ASSET_SEEDS
