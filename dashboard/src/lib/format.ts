const pad = (n: number) => String(n).padStart(2, '0')

/** "13:42" in UTC. */
export function fmtClock(unixSec: number): string {
  const d = new Date(unixSec * 1000)
  return `${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())}`
}

/** "22 Dec 13:42 UTC" */
export function fmtDateTime(unixSec: number): string {
  const d = new Date(unixSec * 1000)
  const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
  return `${d.getUTCDate()} ${months[d.getUTCMonth()]} ${fmtClock(unixSec)} UTC`
}

/** "T-6h" / "T+18h" */
export function fmtTPlus(h: number): string {
  return `${h < 0 ? 'T-' : 'T+'}${Math.abs(Math.round(h))}h`
}

export function fmtPct(v: number, digits = 0): string {
  return `${v.toFixed(digits)}%`
}

export function fmtNum(v: number, digits = 0): string {
  return v.toLocaleString('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits })
}
