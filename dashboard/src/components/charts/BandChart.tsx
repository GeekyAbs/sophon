import { useMemo } from 'react'
import uPlot from 'uplot'
import { baseAxes, relativeHoursAxis, UPlotChart } from './UPlotChart'

interface BandChartProps {
  times: number[]
  median: number[]
  p10: number[]
  p90: number[]
  nowTime: number
  height?: number
  color?: string
  bandFill?: string
  yLabel?: string
  ySplits?: (u: uPlot, axisIdx: number, scaleMin: number, scaleMax: number) => number[]
}

/** A median line with a p10-p90 uncertainty band - used for solar wind and distance. */
export function BandChart({
  times,
  median,
  p10,
  p90,
  nowTime,
  height = 170,
  color = '#f9a94b',
  bandFill = 'rgba(249, 169, 75, 0.13)',
  yLabel,
  ySplits,
}: BandChartProps) {
  const data = useMemo<uPlot.AlignedData>(() => [times, p90, p10, median], [times, p10, p90, median])

  const options = useMemo<uPlot.Options>(
    () => ({
      width: 600,
      height,
      padding: [8, 10, 0, 0],
      cursor: { y: false, points: { size: 4 } },
      legend: { show: false },
      scales: { x: { time: true } },
      axes: baseAxes([
        relativeHoursAxis(nowTime),
        {
          label: yLabel,
          labelSize: 14,
          labelFont: '9px "JetBrains Mono", monospace',
          ...(ySplits ? { splits: ySplits } : {}),
        },
      ]),
      series: [
        {},
        { label: 'P90', stroke: 'transparent', points: { show: false } },
        { label: 'P10', stroke: 'transparent', points: { show: false } },
        { label: 'Median', stroke: color, width: 1.6, points: { show: false } },
      ],
      bands: [{ series: [1, 2], fill: bandFill }],
    }),
    [height, nowTime, color, bandFill, yLabel, ySplits],
  )

  return <UPlotChart data={data} options={options} height={height} />
}
