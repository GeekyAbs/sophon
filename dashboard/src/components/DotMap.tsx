import { useMemo } from 'react'
import { geoContains } from 'd3-geo'
import { feature } from 'topojson-client'
import type { GeometryCollection, Topology } from 'topojson-specification'
import landTopo from 'world-atlas/land-110m.json'
import { ASSET_SEEDS } from '../data/mock/assets'
import type { AssetRisk } from '../data/mock/types'
import { riskColor } from './StatusPill'

const W = 900
const H = 430
const LAT_TOP = 84
const LAT_BOTTOM = -60

const projX = (lon: number) => ((lon + 180) / 360) * W
const projY = (lat: number) => ((LAT_TOP - lat) / (LAT_TOP - LAT_BOTTOM)) * H

const topo = landTopo as unknown as Topology<{ land: GeometryCollection }>
const land = feature(topo, topo.objects.land)

interface DotMapProps {
  assets: AssetRisk[]
  selectedId?: string | null
  onSelect?: (id: string) => void
  showArcs?: boolean
  className?: string
}

/**
 * Dot-matrix world map. Land is a grid of small dots, assets are ice-blue
 * nodes whose halo takes the risk colour, and the CME front is a warm
 * gradient rolling in from the sun side.
 */
export function DotMap({ assets, selectedId, onSelect, showArcs = true, className = '' }: DotMapProps) {
  const dots = useMemo(() => {
    const out: Array<{ x: number; y: number }> = []
    for (let lat = LAT_TOP - 2; lat >= LAT_BOTTOM; lat -= 2.4) {
      for (let lon = -180; lon <= 180; lon += 2.4) {
        if (geoContains(land, [lon, lat])) out.push({ x: projX(lon), y: projY(lat) })
      }
    }
    return out
  }, [])

  const byId = useMemo(() => new Map(ASSET_SEEDS.map((s) => [s.id, s])), [])
  const nodes = assets
    .map((a) => ({ risk: a, seed: byId.get(a.assetId) }))
    .filter((n): n is { risk: AssetRisk; seed: (typeof ASSET_SEEDS)[number] } => !!n.seed)
  const labelled = new Set(
    [...nodes]
      .sort((a, b) => b.risk.score - a.risk.score)
      .slice(0, 3)
      .map((n) => n.risk.assetId),
  )

  return (
    <svg
      viewBox={`0 0 ${W} ${H}`}
      role="img"
      aria-label="Dot-matrix world map with satellite positions coloured by risk"
      className={className}
    >
      <defs>
        <radialGradient id="cme-front" cx="1" cy="0.5" r="0.7">
          <stop offset="0%" stopColor="#f26a1b" stopOpacity="0.28" />
          <stop offset="55%" stopColor="#c94f0e" stopOpacity="0.1" />
          <stop offset="100%" stopColor="#c94f0e" stopOpacity="0" />
        </radialGradient>
        <linearGradient id="arc" x1="1" y1="0" x2="0" y2="0">
          <stop offset="0%" stopColor="#f9a94b" stopOpacity="0.55" />
          <stop offset="100%" stopColor="#8fb8e8" stopOpacity="0.35" />
        </linearGradient>
        <radialGradient id="earth-halo" cx="0.5" cy="0.5" r="0.5">
          <stop offset="0%" stopColor="#8fb8e8" stopOpacity="0.22" />
          <stop offset="100%" stopColor="#8fb8e8" stopOpacity="0" />
        </radialGradient>
      </defs>

      {/* CME front sweeping in from the sun side */}
      <rect x="0" y="0" width={W} height={H} fill="url(#cme-front)" />

      {/* land dots */}
      <g fill="rgba(185, 168, 156, 0.32)">
        {dots.map((d, i) => (
          <circle key={i} cx={d.x} cy={d.y} r={1.15} />
        ))}
      </g>

      {/* arcs from the sun side to each asset */}
      {showArcs &&
        nodes.map(({ seed }) => {
          const nx = projX(seed.lon)
          const ny = projY(seed.lat)
          const sx = W - 24
          const sy = H * 0.5
          const cx = (sx + nx) / 2 + 30
          const cy = Math.min(sy, ny) - 70
          return (
            <path
              key={`arc-${seed.id}`}
              d={`M ${sx} ${sy} Q ${cx} ${cy} ${nx} ${ny}`}
              fill="none"
              stroke="url(#arc)"
              strokeWidth="1"
              strokeDasharray="2 4"
            />
          )
        })}

      {/* asset nodes */}
      {nodes.map(({ risk, seed }) => {
        const x = projX(seed.lon)
        const y = projY(seed.lat)
        const color = riskColor[risk.state]
        const halo = 6 + risk.score / 14
        const selected = selectedId === seed.id
        return (
          <g
            key={seed.id}
            className="cursor-pointer"
            onClick={() => onSelect?.(seed.id)}
            role="button"
            tabIndex={0}
            aria-label={`${seed.name}, risk ${risk.score} ${risk.state}`}
            onKeyDown={(e) => {
              if (e.key === 'Enter' || e.key === ' ') onSelect?.(seed.id)
            }}
          >
            <title>{`${seed.name} - ${risk.score} (${risk.state})`}</title>
            <circle cx={x} cy={y} r={16} fill="transparent" />
            <circle cx={x} cy={y} r={halo + 4} fill={`${color}14`} />
            <circle
              cx={x}
              cy={y}
              r={halo}
              fill="none"
              stroke={color}
              strokeOpacity={0.65}
              strokeWidth={selected ? 1.8 : 1}
            />
            <circle cx={x} cy={y} r={3.1} fill="#b7d3f2" stroke="#0e0807" strokeWidth={1} />
            {(labelled.has(seed.id) || selected) && (
              <text
                x={x + halo + 5}
                y={y + 3}
                fontSize="9.5"
                fontFamily="JetBrains Mono, monospace"
                fill={selected ? '#f6ede6' : '#b9a89c'}
              >
                {seed.name}
              </text>
            )}
          </g>
        )
      })}

      {/* soft earth glow around the selected node */}
      {selectedId &&
        (() => {
          const seed = byId.get(selectedId)
          if (!seed) return null
          const x = projX(seed.lon)
          const y = projY(seed.lat)
          return <circle cx={x} cy={y} r={34} fill="url(#earth-halo)" pointerEvents="none" />
        })()}
    </svg>
  )
}
