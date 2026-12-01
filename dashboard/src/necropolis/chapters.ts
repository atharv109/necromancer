// Compact per-chapter heights shared by the DOM track and the camera spline.
// `ex` is the ezodf explainer, acted out in the scene right after the hero.
export type ChapterId = 'ch1' | 'ex' | 'ch2' | 'ch3' | 'ch4' | 'ch5' | 'ch6' | 'ch7'
export const CHAPTER_VH: Record<ChapterId, number> = { ch1: 170, ex: 600, ch2: 100, ch3: 100, ch4: 100, ch5: 320, ch6: 100, ch7: 130 }
export const CHAPTER_IDS = Object.keys(CHAPTER_VH) as ChapterId[]
export const TOTAL_VH = CHAPTER_IDS.reduce((sum, id) => sum + CHAPTER_VH[id], 0)
// Bounds as scroll fractions; pose list = chapter starts plus a mid-ch5 crane pose.
export const BOUNDS: number[] = CHAPTER_IDS.map((_, i) => CHAPTER_IDS.slice(0, i).reduce((s, id) => s + CHAPTER_VH[id], 0) / TOTAL_VH)
const startOf = (id: ChapterId) => BOUNDS[CHAPTER_IDS.indexOf(id)]
const endOf = (id: ChapterId) => BOUNDS[CHAPTER_IDS.indexOf(id) + 1] ?? 1
export const CH5 = { start: startOf('ch5'), end: endOf('ch5') }
export const EX = { start: startOf('ex'), end: endOf('ex') }
export const RISE_TRIGGER = CH5.start - 0.01
/**
 * The district poses were authored against the track without the explainer.
 * mapAuthored takes one of those old fractions to the same place on this track:
 * everything past the hero moves down by the explainer's height.
 */
const AUTHORED_VH = TOTAL_VH - CHAPTER_VH.ex
export const mapAuthored = (f: number): number => {
  const vh = f * AUTHORED_VH
  return (vh <= CHAPTER_VH.ch1 ? vh : vh + CHAPTER_VH.ex) / TOTAL_VH
}
/** scroll fraction of the rising shot: the camera reaches it and the counter starts */
export const RISING_SHOT = mapAuthored(0.655)
