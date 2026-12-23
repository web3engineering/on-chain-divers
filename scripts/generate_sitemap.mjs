// Write sitemap.xml and robots.txt into the built site.
//
// Run after `vocs build`: every index.html in the output directory becomes one
// URL of the sitemap, so new pages are listed without any manual step.
//
//   node scripts/generate_sitemap.mjs docs/dist
import { readdirSync, readFileSync, writeFileSync } from 'node:fs'
import { join, relative, sep } from 'node:path'

const SITE = 'https://onchaindivers.com'
const dist = process.argv[2] ?? 'docs/dist'

function pages(dir) {
  const found = []
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    const path = join(dir, entry.name)
    if (entry.isDirectory()) found.push(...pages(path))
    else if (entry.name === 'index.html') found.push(path)
  }
  return found
}

const urls = pages(dist)
  // Skip pages that ask not to be indexed.
  .filter((file) => !/<meta[^>]+name="robots"[^>]+noindex/i.test(readFileSync(file, 'utf8')))
  .map((file) => {
    const dir = relative(dist, file).split(sep).slice(0, -1).join('/')
    return dir ? `${SITE}/${dir}/` : `${SITE}/`
  })
  .sort()

if (urls.length === 0) {
  console.error(`no pages found in ${dist}`)
  process.exit(1)
}

const sitemap =
  '<?xml version="1.0" encoding="UTF-8"?>\n' +
  '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
  urls.map((url) => `  <url><loc>${url}</loc></url>\n`).join('') +
  '</urlset>\n'

writeFileSync(join(dist, 'sitemap.xml'), sitemap)
writeFileSync(join(dist, 'robots.txt'), `User-agent: *\nAllow: /\n\nSitemap: ${SITE}/sitemap.xml\n`)
console.log(`sitemap: ${urls.length} pages`)
