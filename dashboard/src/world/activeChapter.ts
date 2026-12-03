/*
 * The current chapter id, for consumers outside the scroll flow (the narrator,
 * worker C's sub-pages). Exposed two ways:
 *   - <body data-chapter="how"> attribute (CSS / plain DOM readers)
 *   - a tiny subscribe store: subscribeActiveChapter(fn), getActiveChapter()
 * Home25D's rail ticker writes it on chapter change only.
 */
type Sub = (id: string) => void

let current = 'hero'
const subs = new Set<Sub>()

export function setActiveChapter(id: string) {
  if (!id || id === current) return
  current = id
  document.body.dataset.chapter = id
  subs.forEach((fn) => fn(id))
}

export function getActiveChapter() {
  return current
}

export function subscribeActiveChapter(fn: Sub) {
  subs.add(fn)
  return () => {
    subs.delete(fn)
  }
}
