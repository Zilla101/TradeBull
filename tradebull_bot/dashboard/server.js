/**
 * TradeBull dashboard static server.
 * Binds 0.0.0.0 so phones/laptops on the same Wi‑Fi can connect.
 *
 *   node server.js
 *   set PORT=3000 & node server.js
 */
const http = require('http');
const fs = require('fs');
const path = require('path');
const os = require('os');

const PORT = Number(process.env.PORT || 3000);
const HOST = process.env.HOST || '0.0.0.0';
const ROOT = __dirname;

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.jfif': 'image/jpeg',
  '.ico': 'image/x-icon',
  '.svg': 'image/svg+xml',
  '.webp': 'image/webp',
  '.db': 'application/octet-stream',
};

function lanIPs() {
  const ips = [];
  const ifaces = os.networkInterfaces();
  for (const name of Object.keys(ifaces)) {
    for (const iface of ifaces[name] || []) {
      if (iface.family === 'IPv4' && !iface.internal) {
        ips.push(iface.address);
      }
    }
  }
  return ips;
}

function safeJoin(root, urlPath) {
  const cleaned = decodeURIComponent(urlPath.split('?')[0]).replace(/\.\./g, '');
  const full = path.normalize(path.join(root, cleaned));
  if (!full.startsWith(root)) return null;
  return full;
}

const server = http.createServer((req, res) => {
  // CORS + no-cache (live dashboard)
  const headersBase = {
    'Access-Control-Allow-Origin': '*',
    'Access-Control-Allow-Methods': 'GET, OPTIONS',
    'Cache-Control': 'no-cache, no-store, must-revalidate',
    Pragma: 'no-cache',
    Expires: '0',
  };

  if (req.method === 'OPTIONS') {
    res.writeHead(204, headersBase);
    res.end();
    return;
  }

  let urlPath = (req.url || '/').split('?')[0];
  if (urlPath === '/') urlPath = '/index.html';

  // Health / status for multi-device checks
  if (urlPath === '/api/health' || urlPath === '/health') {
    let dataSummary = null;
    try {
      const raw = fs.readFileSync(path.join(ROOT, 'data.json'), 'utf8');
      const j = JSON.parse(raw);
      dataSummary = j.summary || null;
    } catch (_) {
      /* empty */
    }
    const body = JSON.stringify(
      {
        ok: true,
        service: 'TradeBull dashboard',
        host: HOST,
        port: PORT,
        lan: lanIPs(),
        time: new Date().toISOString(),
        summary: dataSummary,
      },
      null,
      2
    );
    res.writeHead(200, { ...headersBase, 'Content-Type': 'application/json' });
    res.end(body);
    return;
  }

  const filePath = safeJoin(ROOT, urlPath);
  if (!filePath || !fs.existsSync(filePath) || fs.statSync(filePath).isDirectory()) {
    res.writeHead(404, { ...headersBase, 'Content-Type': 'text/plain' });
    res.end('404 Not Found');
    return;
  }

  fs.readFile(filePath, (err, data) => {
    if (err) {
      res.writeHead(404, { ...headersBase, 'Content-Type': 'text/plain' });
      res.end('404 Not Found');
      return;
    }
    const ext = path.extname(filePath).toLowerCase();
    res.writeHead(200, {
      ...headersBase,
      'Content-Type': MIME[ext] || 'application/octet-stream',
    });
    res.end(data);
  });
});

server.listen(PORT, HOST, () => {
  const ips = lanIPs();
  console.log('');
  console.log('========================================');
  console.log('  TradeBull Dashboard Server');
  console.log('========================================');
  console.log(`  Local:   http://localhost:${PORT}`);
  console.log(`  Local:   http://127.0.0.1:${PORT}`);
  if (ips.length) {
    ips.forEach((ip) => console.log(`  Network: http://${ip}:${PORT}`));
  } else {
    console.log('  Network: (no LAN IPv4 found)');
  }
  console.log(`  Health:  http://localhost:${PORT}/api/health`);
  console.log('========================================');
  console.log('  Same Wi‑Fi phones/PCs: use Network URL');
  console.log('  Ctrl+C to stop');
  console.log('========================================');
  console.log('');
});

server.on('error', (err) => {
  if (err.code === 'EADDRINUSE') {
    console.error(`[ERROR] Port ${PORT} already in use. Set PORT=3001 or stop the other process.`);
  } else {
    console.error('[ERROR]', err);
  }
  process.exit(1);
});
