import { useRef, type ComponentPropsWithoutRef } from 'react'
import { useNear } from './defer'

type Props = Omit<ComponentPropsWithoutRef<'img'>, 'src' | 'srcSet'> & {
  art: string
  /** hold the request back (no src) while true */
  hold?: boolean
  /** a phone AVIF exists beside the WebP */
  avif?: boolean
  /** A pre-feathered phone variant for portrait ground layers. */
  feathered?: boolean
}

// loading="lazy" also waits until the image's chapter is within one screen:
// the browser's own lazy margin is several screens wide.
export default function LayerImage({ art, hold, loading, avif, feathered, ...props }: Props) {
  const ref = useRef<HTMLImageElement>(null)
  const lazy = loading === 'lazy'
  const near = useNear(ref, lazy)
  const show = !hold && (!lazy || near)
  return (
    <picture style={{ display: 'contents' }}>
      {show && feathered && <source media="(max-width: 720px) and (max-aspect-ratio: 1/1)" srcSet={`/art/mobile/${art}-feathered.webp`} />}
      {show && avif && <source media="(max-width: 720px)" type="image/avif" srcSet={`/art/mobile/${art}.avif`} />}
      {show && <source media="(max-width: 720px)" srcSet={`/art/mobile/${art}.webp`} />}
      <img ref={ref} src={show ? `/art/${art}.webp` : undefined} {...props} />
    </picture>
  )
}
