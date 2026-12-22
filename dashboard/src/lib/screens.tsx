import type { ComponentType, SVGProps } from 'react'
import {
  ActivityIcon,
  FileIcon,
  GlobeIcon,
  LayersIcon,
  OrbitIcon,
  SatelliteIcon,
  SunIcon,
} from '../components/icons'

export type ScreenKey =
  | 'overview'
  | 'solar'
  | 'heliosphere'
  | 'atmosphere'
  | 'orbits'
  | 'assets'
  | 'reports'

export interface ScreenDef {
  key: ScreenKey
  label: string
  short: string
  Icon: ComponentType<SVGProps<SVGSVGElement> & { size?: number }>
  badge?: number
}

export const SCREENS: ScreenDef[] = [
  { key: 'overview', label: 'Risk Overview', short: 'Overview', Icon: ActivityIcon, badge: 3 },
  { key: 'solar', label: 'Solar (Surya)', short: 'Solar', Icon: SunIcon, badge: 1 },
  { key: 'heliosphere', label: 'Heliosphere', short: 'Heliosphere', Icon: GlobeIcon, badge: 1 },
  { key: 'atmosphere', label: 'Atmosphere', short: 'Atmosphere', Icon: LayersIcon },
  { key: 'orbits', label: 'Orbits', short: 'Orbits', Icon: OrbitIcon },
  { key: 'assets', label: 'Assets', short: 'Assets', Icon: SatelliteIcon, badge: 8 },
  { key: 'reports', label: 'Reports', short: 'Reports', Icon: FileIcon, badge: 6 },
]

export const screenDef = (key: ScreenKey): ScreenDef =>
  SCREENS.find((s) => s.key === key) ?? SCREENS[0]
