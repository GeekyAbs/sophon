import { useEffect, useRef } from 'react'

interface DotScreenProps {
  tone?: 'sun' | 'earth'
  density?: number
  pitch?: number
  className?: string
}

/**
 * The halftone "smoke screen": a procedural luminance field rendered as a
 * grid of dots on a canvas. Cheap enough for a demo, and it fades into the
 * page instead of ending on a hard edge.
 */
export function DotScreen({ tone = 'sun', density = 1, pitch = 7, className = '' }: DotScreenProps) {
  const ref = useRef<HTMLCanvasElement>(null)

  useEffect(() => {
    const canvas = ref.current
    const host = canvas?.parentElement
    if (!canvas || !host) return

    const draw = () => {
      const w = host.clientWidth
      const h = host.clientHeight
      if (!w || !h) return
      const dpr = Math.min(2, window.devicePixelRatio || 1)
      canvas.width = Math.round(w * dpr)
      canvas.height = Math.round(h * dpr)
      const ctx = canvas.getContext('2d')
      if (!ctx) return
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
      ctx.clearRect(0, 0, w, h)

      const cx = w / 2
      const cy = h / 2
      const R = Math.min(w, h) * 0.44
      const [r, g, b] = tone === 'sun' ? [255, 150, 70] : [143, 184, 232]

      for (let y = pitch / 2; y < h; y += pitch) {
        for (let x = pitch / 2; x < w; x += pitch) {
          const dx = (x - cx) / R
          const dy = (y - cy) / R
          const d = Math.sqrt(dx * dx + dy * dy)
          if (d > 1.15) continue
          const ang = Math.atan2(dy, dx)
          let lum = Math.max(0, 1 - d)
          // spherical shading + a little texture so it reads as a body, not a blob
          lum *= 0.82 + 0.18 * Math.sin(ang * 5 + d * 8)
          lum *= 0.85 + 0.15 * Math.sin(x * 0.13) * Math.cos(y * 0.11)
          lum = Math.pow(lum, 1.15) * density
          if (lum < 0.04) continue
          ctx.beginPath()
          ctx.arc(x, y, pitch * 0.46 * Math.min(1, lum * 1.3), 0, Math.PI * 2)
          ctx.fillStyle = `rgba(${r},${g},${b},${(0.1 + 0.8 * lum).toFixed(3)})`
          ctx.fill()
        }
      }
    }

    draw()
    const ro = new ResizeObserver(draw)
    ro.observe(host)
    return () => ro.disconnect()
  }, [tone, density, pitch])

  return <canvas ref={ref} className={`pointer-events-none absolute inset-0 h-full w-full ${className}`} aria-hidden />
}
