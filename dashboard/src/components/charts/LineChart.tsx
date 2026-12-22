import { useMemo } from 'react'
import uPlot from 'uplot'
import { baseAxes, relativeHoursAxis, UPlotChart } from './UPlotChart'

export interface LineSeries {
  label: string
  color: string
  values: Array<number | null>
  dash?: number[]
  width?: number
}

interface LineChartProps {
  times: number[]
  series: LineSeries[]
  nowTime: number
  height?: number
  yLabel?: string
}

/** Generic multi-line uPlot chart for the quiet-vs-storm comparisons. */
export function LineChart({ times, series, nowTime, height = 170, yLabel }: LineChartProps) {
  const data = useMemo<uPlot.AlignedData>(
    () => [times, ...series.map((s) => s.values)] as uPlot.AlignedData,
    [times, series],
  )

  const options = useMemo<uPlot.Options>(
    () => ({
      width: 600,
      height,
      padding: [8, 10, 0, 0],
      cursor: { y: false, points: { size: 4 } },
      legend: { show: true, live: false },
      scales: { x: { time: true } },
      axes: baseAxes([
        relativeHoursAxis(nowTime),
        { label: yLabel, labelSize: 12, labelFont: '9px "JetBrains Mono", monospace' },
      ]),
      series: [
        {},
        ...series.map((s) => ({
          label: s.label,
          stroke: s.color,
          width: s.width ?? 1.5,
          dash: s.dash,
          points: { show: false },
        })),
      ],
    }),
    [height, nowTime, series, yLabel],
  )

  return <UPlotChart data={data} options={options} height={height} />
}
