import { useMemo, useRef } from 'react'
import uPlot from 'uplot'
import type { AssetRisk } from '../../data/mock/types'
import { baseAxes, relativeHoursAxis, UPlotChart } from './UPlotChart'

interface FanChartProps {
  fan: AssetRisk['fan']
  nowTime: number
  arrivalStart: number
  arrivalEnd: number
  height?: number
}

/**
 * Risk forecast fan: solid observed past, dashed median, layered ensemble
 * ribbons and the predicted CME arrival window marked on the x axis.
 */
export function FanChart({ fan, nowTime, arrivalStart, arrivalEnd, height = 190 }: FanChartProps) {
  const marker = useRef({ nowTime, arrivalStart, arrivalEnd })
  marker.current = { nowTime, arrivalStart, arrivalEnd }

  const data = useMemo<uPlot.AlignedData>(() => {
    const n = fan.times.length
    const p25 = Array.from({ length: n }, (_, i) =>
      fan.median[i] - (fan.median[i] - fan.p10[i]) * 0.5,
    )
    const p75 = Array.from({ length: n }, (_, i) =>
      fan.median[i] + (fan.p90[i] - fan.median[i]) * 0.5,
    )
    const past = fan.times.map((t, i) => (t <= nowTime ? fan.median[i] : null))
    return [fan.times, fan.p90, p75, fan.median, p25, fan.p10, past]
  }, [fan, nowTime])

  const options = useMemo<uPlot.Options>(() => {
    const drawMarkers = (u: uPlot) => {
      const { ctx } = u
      const { left, top, width, height: h } = u.bbox
      const { arrivalStart: a1, arrivalEnd: a2, nowTime: now } = marker.current
      const x1 = u.valToPos(a1, 'x', true)
      const x2 = u.valToPos(a2, 'x', true)
      const xn = u.valToPos(now, 'x', true)
      ctx.save()
      ctx.beginPath()
      ctx.rect(left, top, width, h)
      ctx.clip()

      ctx.fillStyle = 'rgba(255, 138, 61, 0.06)'
      ctx.fillRect(x1, top, x2 - x1, h)
      ctx.strokeStyle = 'rgba(255, 138, 61, 0.45)'
      ctx.setLineDash([3, 4])
      ctx.lineWidth = 1
      ctx.beginPath()
      ctx.moveTo(x1, top)
      ctx.lineTo(x1, top + h)
      ctx.moveTo(x2, top)
      ctx.lineTo(x2, top + h)
      ctx.stroke()

      ctx.strokeStyle = 'rgba(183, 211, 242, 0.55)'
      ctx.setLineDash([])
      ctx.beginPath()
      ctx.moveTo(xn, top)
      ctx.lineTo(xn, top + h)
      ctx.stroke()
      ctx.restore()
    }

    return {
      width: 600,
      height,
      padding: [8, 12, 0, 0],
      cursor: { y: false, points: { size: 5 } },
      legend: { show: false },
      scales: { x: { time: true }, y: { range: [0, 100] } },
      axes: baseAxes([
        relativeHoursAxis(nowTime),
        { splits: () => [0, 25, 50, 75, 100], size: 34 },
      ]),
      series: [
        {},
        { label: 'P90', stroke: 'transparent', points: { show: false } },
        { label: 'P75', stroke: 'transparent', points: { show: false } },
        { label: 'Median', stroke: '#f9a94b', width: 1.4, dash: [5, 4], points: { show: false } },
        { label: 'P25', stroke: 'transparent', points: { show: false } },
        { label: 'P10', stroke: 'transparent', points: { show: false } },
        { label: 'Observed', stroke: '#8fb8e8', width: 1.8, points: { show: false } },
      ],
      bands: [
        { series: [1, 5], fill: 'rgba(242, 106, 27, 0.10)' },
        { series: [2, 4], fill: 'rgba(242, 106, 27, 0.16)' },
      ],
      hooks: { draw: [drawMarkers] },
    }
  }, [height, nowTime])

  return <UPlotChart data={data} options={options} height={height} />
}
