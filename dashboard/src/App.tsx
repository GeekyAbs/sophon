import { useEffect, useState } from 'react'
import { AssetDrawer } from './components/AssetDrawer'
import { ScenarioScrubber } from './components/layout/ScenarioScrubber'
import { Sidebar } from './components/layout/Sidebar'
import { TopBar } from './components/layout/TopBar'
import { MAX_H } from './data/mock/scenario'
import { SCREENS, screenDef, type ScreenKey } from './lib/screens'
import { Atmosphere } from './screens/Atmosphere'
import { Assets } from './screens/Assets'
import { Heliosphere } from './screens/Heliosphere'
import { Orbits } from './screens/Orbits'
import { Reports } from './screens/Reports'
import { RiskOverview } from './screens/RiskOverview'
import { Solar } from './screens/Solar'
import { useScenarioStore } from './store/scenario'

function Screen({ screen }: { screen: ScreenKey }) {
  switch (screen) {
    case 'solar':
      return <Solar />
    case 'heliosphere':
      return <Heliosphere />
    case 'atmosphere':
      return <Atmosphere />
    case 'orbits':
      return <Orbits />
    case 'assets':
      return <Assets />
    case 'reports':
      return <Reports />
    default:
      return <RiskOverview />
  }
}

function screenFromHash(): ScreenKey {
  const key = window.location.hash.replace(/^#\/?/, '')
  return (SCREENS.find((s) => s.key === key)?.key ?? 'overview') as ScreenKey
}

export default function App() {
  const [screen, setScreen] = useState<ScreenKey>(screenFromHash)
  const playing = useScenarioStore((s) => s.playing)

  const navigate = (key: ScreenKey) => {
    setScreen(key)
    if (window.location.hash !== `#${key}`) window.history.replaceState(null, '', `#${key}`)
  }

  useEffect(() => {
    const onHash = () => setScreen(screenFromHash())
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])

  // Playback loop: every screen reads the same scrubber clock.
  useEffect(() => {
    if (!playing) return
    const id = window.setInterval(() => {
      const { hours, speed } = useScenarioStore.getState()
      const next = hours + speed * 0.1
      if (next >= MAX_H) {
        useScenarioStore.setState({ hours: MAX_H, playing: false })
      } else {
        useScenarioStore.setState({ hours: Math.round(next * 4) / 4 })
      }
    }, 100)
    return () => window.clearInterval(id)
  }, [playing])

  return (
    <div className="relative z-10 grid h-full grid-cols-[232px_1fr] max-[1280px]:grid-cols-[76px_1fr]">
      <Sidebar screen={screen} onNavigate={navigate} />
      <div className="flex min-h-0 min-w-0 flex-col">
        <TopBar screen={screenDef(screen)} onNavigate={navigate} />
        <ScenarioScrubber />
        <main className="min-h-0 flex-1 overflow-y-auto px-[22px] pt-[22px] pb-10">
          <div key={screen}>
            <Screen screen={screen} />
          </div>
        </main>
      </div>
      <AssetDrawer />
    </div>
  )
}
