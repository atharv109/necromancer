import { useLayoutEffect, useRef, useState } from 'react'
import gsap from 'gsap'
import { IsoFigure, Solid } from './kit/react/draw'
import { useStillness } from './kit/react/live'
import art from './art'
import './kit/iso.css'

const stations = [
  { title: 'Find', description: 'Find candidates in the PyPI pool.' },
  { title: 'Check', description: 'Run the package on Python 3.8, its era.' },
  { title: 'Fix', description: 'Seal a spell over the recorded break.' },
  { title: 'Prove', description: 'Run its own tests again on Python 3.13.' },
]

export default function Machine({ counts, spell }: {
  counts: Record<string, number>
  spell?: { name: string; souls: number }
}) {
  const [active, setActive] = useState(0)
  const [light, setLight] = useState(false)
  const figure = useRef<HTMLDivElement>(null)
  const still = useStillness()
  const { width, height, parts } = art
  const back = 'not recorded'
  const readouts = [
    `${counts.Pool?.toLocaleString() ?? back} candidates`,
    `${counts['Worked on 3.8']?.toLocaleString() ?? back} worked in its era`,
    spell ? `${spell.name} · ${spell.souls} souls` : back,
    `${counts['Brought back']?.toLocaleString() ?? back} brought back`,
  ]

  useLayoutEffect(() => {
    const root = figure.current
    if (!root) return
    const context = gsap.context(() => {
      const targets = root.querySelectorAll<SVGPathElement>('[data-station] .iso-edge')
      gsap.to(targets, {
        opacity: (index: number) => Number(targets[index].closest('[data-station]')?.getAttribute('data-station')) === active ? 1 : 0.64,
        duration: still ? 0 : 0.36,
        ease: 'power2.out',
      })
    }, root)
    return () => context.revert()
  }, [active, still])

  return (
    <section aria-labelledby="machine-heading" className="machine iso" data-theme={light ? 'light' : 'dark'}>
      <div className="machine-heading">
        <h2 id="machine-heading">The mortuary machine</h2>
        <button type="button" onClick={() => setLight(!light)}>{light ? 'Dark' : 'Light'} drawing</button>
      </div>
      <div ref={figure} className="machine-art">
        <IsoFigure width={width} height={height} label="Four isometric stations on a steel transfer bed: intake hopper, era test cabinet, spell press and verification console">
          {parts.map(({ name, station, paths, tone }) => (
            <g key={name} data-station={station >= 0 ? station : undefined}>
              <Solid paths={paths} tone={tone === 'lo' ? 'lo' : tone === 'hi' ? 'hi' : 'mid'} lit={station === active && tone === 'hi'} />
            </g>
          ))}
        </IsoFigure>
      </div>
      <div className="station-controls" aria-label="Machine stations">
        {stations.map(({ title }, index) => (
          <button key={title} type="button" aria-pressed={active === index} onClick={() => setActive(index)}>{title}</button>
        ))}
      </div>
      <div className="machine-readout" aria-live="polite">
        <strong>{readouts[active]}</strong>
        <span>{stations[active].description}</span>
        {active === 3 && <span>{Object.entries(counts).filter(([label, count]) => count > 0 && /^(revived|restored)/.test(label)).map(([label, count]) => `${count.toLocaleString()} ${label}`).join(' · ')}</span>}
      </div>
    </section>
  )
}
