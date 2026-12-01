// Compact per-chapter heights shared by the DOM track and the camera spline.
export type ChapterId = 'ch1' | 'ch2' | 'ch3' | 'ch4' | 'ch5' | 'ch6' | 'ch7'
export const CHAPTER_VH: Record<ChapterId, number> = { ch1: 170, ch2: 100, ch3: 100, ch4: 100, ch5: 320, ch6: 100, ch7: 130 }
export const CHAPTER_IDS = Object.keys(CHAPTER_VH) as ChapterId[]
export const TOTAL_VH = CHAPTER_IDS.reduce((sum, id) => sum + CHAPTER_VH[id], 0)
// Bounds as scroll fractions; pose list = chapter starts plus a mid-ch5 crane pose.
export const BOUNDS: number[] = CHAPTER_IDS.map((_, i) => CHAPTER_IDS.slice(0, i).reduce((s, id) => s + CHAPTER_VH[id], 0) / TOTAL_VH)
export const CH5 = { start: BOUNDS[4], end: BOUNDS[5] }
export const RISE_TRIGGER = CH5.start - 0.01
/** scroll fraction of the rising shot: the camera reaches it and the counter starts */
export const RISING_SHOT = 0.655
