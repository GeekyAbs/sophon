import { useMemo } from 'react'
import uPlot from 'uplot'
import { baseAxes, relativeHoursAxis, UPlotChart } from './UPlotChart'

interface BarChartProps {
  times: number[]
  values: number[]
  peakIndex?: number
  nowTime: number
  height?: number
  yLabel?: string
}

/**
 * Bars for a probability series. The peak is drawn as a second bar series on
 * top of the dim base bars, so the eye lands on the maximum.
 */
export function BarChart({ times, values, peakIndex, nowTime, height = 170, yLabel }: BarChartProps) {
  const peak = peakIndex ?? values.indexOf(Math.max(...values))
  const data = useMemo<uPlot.AlignedData>(
    () => [times, values, values.map((v, i) => (i === peak ? v : null))],
    [times, values, peak],
  )

  const options = useMemo<uPlot.Options>(() => {
    const bars = uPlot.paths.bars!({ size: [0.55, 12], align: 0, radius: 0.35 })
    return {
      width: 600,
      height,
      padding: [8, 10, 0, 0],
      cursor: { y: false, points: { show: false } },
      legend: { show: false },
      scales: { x: { time: true } },
      axes: baseAxes([
        relativeHoursAxis(nowTime),
        { label: yLabel, labelSize: 12, labelFont: '9px "JetBrains Mono", monospace' },
      ]),
      series: [
        {},
        { label: 'Probability', stroke: 'rgba(255, 200, 160, 0.22)', fill: 'rgba(255, 200, 160, 0.14)', paths: bars, points: { show: false } },
        { label: 'Peak', stroke: '#f9a94b', fill: '#f9a94b', paths: bars, points: { show: false } },
      ],
    }
  }, [height, nowTime, yLabel])

  return <UPlotChart data={data} options={options} height={height} />
}
