import type { ComponentPropsWithoutRef } from 'react'

type Props = Omit<ComponentPropsWithoutRef<'img'>, 'src' | 'srcSet'> & { art: string }

export default function LayerImage({ art, ...props }: Props) {
  return (
    <picture style={{ display: 'contents' }}>
      <source media="(max-width: 720px)" srcSet={`/art/mobile/${art}.webp`} />
      <img src={`/art/${art}.webp`} {...props} />
    </picture>
  )
}
