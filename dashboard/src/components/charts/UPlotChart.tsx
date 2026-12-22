import { useEffect, useRef } from 'react'
import uPlot from 'uplot'

export const TICK = '#7a6a5f'
export const GRID = 'rgba(255, 200, 160, 0.07)'
export const AXIS_FONT = '10px "JetBrains Mono", monospace'

/** Shared dark-paper axis styling, with optional per-axis overrides. */
export function baseAxes(overrides: Array<Partial<uPlot.Axis>> = []): uPlot.Axis[] {
  const axis = (i: number): uPlot.Axis => ({
    stroke: TICK,
    font: AXIS_FONT,
    grid: { stroke: GRID, width: 1 },
    ticks: { stroke: GRID, width: 1, size: 4 },
    ...overrides[i],
  })
  return [axis(0), axis(1)]
}

/** X axis labels as hours relative to "now" (T+18h), not wall clock. */
export function relativeHoursAxis(now: number): Partial<uPlot.Axis> {
  return {
    values: (_u, splits) =>
      splits.map((v) => {
        const h = (v - now) / 3600
        return `${h >= 0 ? 'T+' : 'T-'}${Math.abs(Math.round(h))}h`
      }),
  }
}

interface UPlotChartProps {
  data: uPlot.AlignedData
  options: uPlot.Options
  height?: number
  className?: string
}

/**
 * One uPlot wrapper for the whole app. The plot is created once per mount
 * and fed new data with setData(), so scrubbing the scenario timeline does
 * not tear down and rebuild every chart on each frame.
 */
export function UPlotChart({ data, options, height = 200, className = '' }: UPlotChartProps) {
  const hostRef = useRef<HTMLDivElement>(null)
  const plotRef = useRef<uPlot | null>(null)
  const optionsRef = useRef(options)
  optionsRef.current = options

  useEffect(() => {
    const host = hostRef.current
    if (!host) return
    const width = Math.max(host.clientWidth, 320)
    const u = new uPlot({ ...optionsRef.current, width, height }, data, host)
    plotRef.current = u
    const ro = new ResizeObserver(() => {
      u.setSize({ width: Math.max(host.clientWidth, 320), height })
    })
    ro.observe(host)
    return () => {
      ro.disconnect()
      u.destroy()
      plotRef.current = null
    }
    // data intentionally excluded: the effect below updates it in place
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [height])

  useEffect(() => {
    plotRef.current?.setData(data)
  }, [data])

  return <div ref={hostRef} className={`w-full ${className}`} style={{ height }} />
}
