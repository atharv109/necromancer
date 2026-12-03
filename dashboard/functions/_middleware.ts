// Per-page share tags (crawlers run no JS) and a real 404 status for unknown
// routes. Only HTML documents are touched; assets and /api pass straight through.
import { NOT_FOUND, pageMeta } from '../src/pageMeta'

type Ctx = { request: Request; next: () => Promise<Response> }

const set = (content: string) => ({ element: (el: Element) => { el.setAttribute('content', content) } })

export const onRequest = async ({ request, next }: Ctx): Promise<Response> => {
  const response = await next()
  const url = new URL(request.url)
  if (request.method !== 'GET' || url.pathname.startsWith('/api/')) return response
  if (!(response.headers.get('content-type') ?? '').includes('text/html')) return response

  const meta = pageMeta(url.pathname)
  const { title, description } = meta ?? NOT_FOUND
  const image = `${url.origin}/brand/og-card.png`
  const rewritten = new HTMLRewriter()
    .on('title', { element: (el) => { el.setInnerContent(title) } })
    .on('meta[name="description"]', set(description))
    .on('meta[property="og:title"]', set(title))
    .on('meta[property="og:description"]', set(description))
    .on('meta[property="og:image"]', set(image))
    .on('meta[name="twitter:title"]', set(title))
    .on('meta[name="twitter:description"]', set(description))
    .on('meta[name="twitter:image"]', set(image))
    .on('head', { element: (el) => { el.append(`<meta property="og:url" content="${url.origin}${url.pathname}" />`, { html: true }) } })
    .transform(response)
  if (meta) return rewritten
  return new Response(rewritten.body, { status: 404, headers: rewritten.headers })
}
