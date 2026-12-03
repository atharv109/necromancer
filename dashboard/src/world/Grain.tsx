/*
 * Shared film grain over the whole viewport (home world + sub-pages).
 * Each instance carries its own filter id so several can coexist.
 */
export default function Grain({ id = 'world-grain' }: { id?: string }) {
  return (
    <svg className="world-grain" aria-hidden="true">
      <filter id={id}>
        <feTurbulence type="fractalNoise" baseFrequency="0.8" numOctaves="2" stitchTiles="stitch" />
        <feColorMatrix type="saturate" values="0" />
      </filter>
      <rect width="100%" height="100%" filter={`url(#${id})`} />
    </svg>
  )
}
