import { create } from 'zustand'
import { DEFAULT_H } from '../data/mock/scenario'

export type PlaybackSpeed = 1 | 4 | 16

interface ScenarioState {
  /** Scrubber position, hours relative to "now". */
  hours: number
  playing: boolean
  speed: PlaybackSpeed
  selectedAssetId: string | null
  drawerOpen: boolean
  setHours: (h: number) => void
  togglePlaying: () => void
  setSpeed: (s: PlaybackSpeed) => void
  selectAsset: (id: string | null) => void
  closeDrawer: () => void
}

export const useScenarioStore = create<ScenarioState>((set) => ({
  hours: DEFAULT_H,
  playing: false,
  speed: 4,
  selectedAssetId: 'SAT-0421',
  drawerOpen: false,
  setHours: (hours) => set({ hours }),
  togglePlaying: () => set((s) => ({ playing: !s.playing })),
  setSpeed: (speed) => set({ speed }),
  selectAsset: (selectedAssetId) =>
    set({ selectedAssetId, drawerOpen: selectedAssetId !== null }),
  closeDrawer: () => set({ drawerOpen: false }),
}))
