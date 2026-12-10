import http from 'node:http'
import { readFile, stat } from 'node:fs/promises'
import { createReadStream } from 'node:fs'
import path from 'node:path'
import zlib from 'node:zlib'

const root = path.resolve(process.argv[2] || '/workspace/frontend/dist')
const port = Number(process.argv[3] || 8123)
const gzip = process.argv[4] === 'gzip'
const types = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8', '.json': 'application/json', '.svg': 'image/svg+xml', '.ico': 'image/x-icon' }

function send404(res) { res.writeHead(404); res.end('not found') }

http.createServer(async (req, res) => {
  try {
    let urlPath = decodeURIComponent(new URL(req.url, 'http://x').pathname)
    if (urlPath === '/') urlPath = '/index.html'
    const file = path.join(root, urlPath)
    if (!file.startsWith(root)) { res.writeHead(403); res.end(); return }
    let st
    try { st = await stat(file) } catch { send404(res); return }
    if (st.isDirectory()) {
      const idx = path.join(file, 'index.html')
      try { await stat(idx); return serveFile(idx, req, res) } catch { send404(res); return }
    }
    serveFile(file, req, res)
  } catch (e) {
    send404(res)
  }
}).listen(port, '127.0.0.1', () => console.log(`serving ${root} on ${port} gzip=${gzip}`))

async function serveFile(file, req, res) {
  const ext = path.extname(file)
  const type = types[ext] || 'application/octet-stream'
  const acceptGzip = gzip && /gzip/.test(req.headers['accept-encoding'] || '')
  if (acceptGzip && (ext === '.js' || ext === '.css' || ext === '.html')) {
    const buf = await readFile(file)
    zlib.gzip(buf, { level: 6 }, (err, gz) => {
      if (err) { res.writeHead(500); res.end(); return }
      res.writeHead(200, { 'Content-Type': type, 'Content-Encoding': 'gzip', 'Cache-Control': 'no-cache' })
      res.end(gz)
    })
  } else {
    res.writeHead(200, { 'Content-Type': type, 'Cache-Control': 'no-cache' })
    const stream = createReadStream(file)
    stream.on('error', () => { try { res.destroy() } catch {} })
    stream.pipe(res)
  }
}
