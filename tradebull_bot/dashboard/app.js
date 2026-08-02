/* ─── TradeBull Pro · app.js ────────────────────────────────────────────────
   Polls data.json every 2 s, renders:
     - Stats bar (balance, P&L %, open trades, total trades)
     - Market signal chart  (7-day price series, colour-coded by trend)
     - Equity curve chart   (running balance over trade history)
     - Active positions table with Kelly fraction column
     - Algo reasoning log (terminal tab + positions tab + signals tab)
   ─────────────────────────────────────────────────────────────────────────── */

'use strict';

// ── State ──────────────────────────────────────────────────────────────────
let marketChart  = null; // will hold LightweightCharts instance (candles)
let equityChart  = null;
let lastTradeLen = 0;
let equityHistory = [];   // running balance series for equity curve
let pnlChart = null;
let candleSeries = null;
let markers = [];
let lastRenderedCandleTime = 0;

// ── Tab switching ──────────────────────────────────────────────────────────
function switchTab(name, linkEl) {
    document.querySelectorAll('.tab-content').forEach(el => el.classList.remove('active'));
    document.querySelectorAll('.nav-link').forEach(el => el.classList.remove('active'));
    const panel = document.getElementById('tab-' + name);
    if (panel) panel.classList.add('active');
    if (linkEl) linkEl.classList.add('active');
}

// ── Mobile sidebar ─────────────────────────────────────────────────────────
function toggleSidebar() {
    const sb  = document.getElementById('sidebar');
    const ov  = document.getElementById('sidebar-overlay');
    sb.classList.toggle('open');
    ov.classList.toggle('open');
}

// ── Helpers ─────────────────────────────────────────────────────────────────
const fmt = {
    usd:  v  => '$' + Number(v).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 }),
    pct:  v  => (v >= 0 ? '+' : '') + Number(v).toFixed(2) + '%',
    p3:   v  => '$' + Number(v).toFixed(3),
    kelly: v => (Number(v) * 100).toFixed(1) + '%',
};

function setColour(el, value) {
    el.classList.remove('positive', 'negative');
    el.classList.add(value >= 0 ? 'positive' : 'negative');
}

function sideClass(side = '') {
    return side.toLowerCase().includes('yes') || side.toLowerCase().includes('buy')
        ? 'col-buy' : 'col-sell';
}

function statusChip(status) {
    const map = { OPEN: 'chip-open', CLOSED: 'chip-closed', STUDY: 'chip-study' };
    const cls = map[status] || 'chip-closed';
    return `<span class="chip ${cls}">${status}</span>`;
}

function logClass(item) {
    if (item.side?.includes('ARB'))  return 'arb';
    if (item.status === 'OPEN')      return 'trade';
    if (item.status === 'STUDY')     return 'hold';
    if (item.status === 'CLOSED')    return 'hold';
    return 'sys';
}

// ── Chart: 7-day signal ─────────────────────────────────────────────────────
function synthesizeOHLC(points) {
    const pts = points.map(p => (typeof p === 'object' ? p : { t: Date.now()/1000, c: p, v: 0 }));
    const series = [];
    for (let i = 0; i < pts.length; i++) {
        const p = pts[i];
        const close = Number(p.c);
        const prevClose = i > 0 ? Number(pts[i - 1].c) : close;
        const high = Math.max(prevClose, close) * 1.015;
        const low = Math.min(prevClose, close) * 0.985;
        const open = prevClose;
        series.push({ time: Math.floor(p.t), open, high, low, close });
    }
    return series;
}

function ensureMarketChart() {
    const container = document.getElementById('marketChart');
    if (!container) return null;
    if (!marketChart) {
        container.innerHTML = '';
        marketChart = LightweightCharts.createChart(container, {
            layout: { backgroundColor: '#0f1417', textColor: '#d3d7db' },
            width: container.clientWidth, height: 320,
            rightPriceScale: { visible: true },
            timeScale: { timeVisible: true, secondsVisible: false }
        });
        candleSeries = marketChart.addCandlestickSeries({
            upColor: '#0ecb81', downColor: '#f6465d', borderVisible: false, wickUpColor: '#0ecb81', wickDownColor: '#f6465d'
        });
        window.addEventListener('resize', () => {
            try { marketChart.applyOptions({ width: container.clientWidth }); } catch (e) {}
        });
    }
    return marketChart;
}

function renderMarketChart(points, trades) {
    if (!points || points.length < 1) return;
    const series = synthesizeOHLC(points);
    ensureMarketChart();
    try {
        if (!candleSeries) return;

        // If we've never rendered before, do a full setData for the initial load.
        if (!lastRenderedCandleTime || lastRenderedCandleTime === 0) {
            candleSeries.setData(series);
            lastRenderedCandleTime = series[series.length - 1]?.time || 0;
        } else {
            // Incremental update: only update bars that are new or have changed
            for (let i = 0; i < series.length; i++) {
                const bar = series[i];
                // If bar.time is greater than lastRenderedCandleTime -> new bar, update it
                // If equal, update to refresh latest bar
                if (!bar || !bar.time) continue;
                if (bar.time > lastRenderedCandleTime) {
                    // add/update new bar
                    candleSeries.update(bar);
                } else if (bar.time === lastRenderedCandleTime) {
                    // refresh the existing last bar
                    candleSeries.update(bar);
                }
            }
            // If the incoming series' last time is behind our lastRendered, do a full reset
            const incomingLast = series[series.length - 1]?.time || 0;
            if (incomingLast < lastRenderedCandleTime) {
                candleSeries.setData(series);
            }
            lastRenderedCandleTime = series[series.length - 1]?.time || lastRenderedCandleTime;
        }

        // Build markers from recent trades
        const mk = [];
        if (trades && trades.length) {
            trades.slice(-30).forEach(t => {
                if (!t.timestamp) return;
                // attempt to parse HH:MM:SS into today's timestamp (approx)
                const parts = t.timestamp.split(':');
                let time = Math.floor(Date.now()/1000);
                if (parts.length === 3) {
                    const d = new Date();
                    d.setHours(parseInt(parts[0],10), parseInt(parts[1],10), parseInt(parts[2],10), 0);
                    time = Math.floor(d.getTime()/1000);
                }
                const isBuy = (t.side || '').toLowerCase().includes('buy') || (t.side || '').toLowerCase().includes('yes');
                mk.push({ time, position: 'belowBar', color: isBuy ? '#0ecb81' : '#f6465d', shape: isBuy ? 'arrowUp' : 'arrowDown', text: (t.market_id || '').toString().slice(0,6) });
            });
        }
        candleSeries.setMarkers(mk);
    } catch (e) { console.error('Chart render error', e); }
}

async function fetchCandles(exchange, symbol, timeframe, limit=100) {
    try {
        const q = `exchange=${encodeURIComponent(exchange)}&symbol=${encodeURIComponent(symbol)}&timeframe=${encodeURIComponent(timeframe)}&limit=${limit}`;
        const res = await fetch('/ohlc?' + q);
        const data = await res.json();
        if (data && data.series && data.series.length) {
            // convert to {t,c} style used elsewhere
            const pts = data.series.map(s => ({ t: s.t, c: s.close, open: s.open, high: s.high, low: s.low, v: s.v }));
            renderMarketChart(pts, window._liveData?.history || []);
            document.getElementById('chart-asset-name').textContent = `${symbol} @ ${exchange}`;
        }
    } catch (e) {
        console.error('fetchCandles error', e);
    }
}

function renderPnlChart(profits, losses) {
    const ctx = document.getElementById('pnlChart').getContext('2d');
    if (pnlChart) { pnlChart.destroy(); pnlChart = null; }
    pnlChart = new Chart(ctx, {
        type: 'bar',
        data: {
            labels: ['Profits', 'Losses'],
            datasets: [{ data: [profits, losses], backgroundColor: ['#0ecb81', '#f6465d'] }]
        },
        options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { y: { ticks: { color: '#5a6474' } } } }
    });
}

// ── Chart: equity curve ─────────────────────────────────────────────────────
function renderEquityChart(series) {
    const labels = series.map((_, i) => `#${i + 1}`);
    const ctx = document.getElementById('equityChart').getContext('2d');
    if (equityChart) { equityChart.destroy(); equityChart = null; }

    const first = series[0] ?? 1000;
    const last  = series[series.length - 1] ?? first;
    const up = last >= first;
    const lColor = up ? '#0ecb81' : '#f6465d';
    const bColor = up ? 'rgba(14,203,129,0.08)' : 'rgba(246,70,93,0.08)';

    equityChart = new Chart(ctx, {
        type: 'line',
        data: {
            labels,
            datasets: [{
                data: series,
                borderColor: lColor,
                backgroundColor: bColor,
                borderWidth: 2,
                fill: true,
                tension: 0.4,
                pointRadius: 2,
                pointHoverRadius: 4,
            }]
        },
        options: {
            responsive: true, maintainAspectRatio: false,
            animation: { duration: 300 },
            scales: {
                x: { display: false },
                y: { grid: { color: '#2b3139' },
                     ticks: { color: '#5a6474', font: { size: 10 },
                              callback: v => '$' + v.toFixed(0) } }
            },
            plugins: { legend: { display: false },
                       tooltip: { backgroundColor: '#1e2329', borderColor: '#2b3139',
                                  borderWidth: 1, titleColor: '#eaecef', bodyColor: '#848e9c',
                                  callbacks: { label: ctx => ` $${ctx.parsed.y.toFixed(2)}` } } }
        }
    });
}

// ── Main update loop ────────────────────────────────────────────────────────
async function updateDashboard() {
    let data;
    try {
        const res = await fetch('data.json?_=' + Date.now());
        data = await res.json();
    } catch {
        // fallback to in-memory live push (Socket.IO) if fetch fails
        if (window._liveData) {
            data = window._liveData;
        } else {
            return; // nothing to render yet
        }
    }

    const summary  = data.summary  || {};
    const history  = data.history  || [];
    const initial  = summary.initial_capital  || 1000;
    const balance  = summary.current_balance  || initial;
    const openTrades = history.filter(t => t.status === 'OPEN');

    // ── Stats bar ──────────────────────────────────────────────────────────
    document.getElementById('balance').textContent = fmt.usd(balance);

    const roi = ((balance - initial) / initial) * 100;
    const roiEl = document.getElementById('roi');
    roiEl.textContent = fmt.pct(roi);
    setColour(roiEl, roi);

    document.getElementById('active-trades').textContent = openTrades.length;
    document.getElementById('total-trades').textContent  = history.length;

    // ── Equity curve series ────────────────────────────────────────────────
    // Rebuild from trades: start at initial capital, subtract/add each closed amount
    {
        let running = initial;
        const eq = [initial];
        history.forEach(t => {
            if (t.status === 'OPEN' || t.status === 'CLOSED') {
                const amt = t.amount || 0;
                const pnl = t.pnl   || 0;
                running += (pnl / 100) * amt;
                eq.push(Math.max(0, running));
            }
        });
        if (eq.length > 1) renderEquityChart(eq);
    }

    // ── Sound on new trade ────────────────────────────────────────────────
    if (history.length > lastTradeLen) {
        const last = history[history.length - 1];
        if (last?.status === 'OPEN') {
            document.getElementById('tradeSound')
                .play().catch(() => {});
        }
        lastTradeLen = history.length;
    }

    // Visual toast on new OPEN trades
    if (history.length > 0) {
        const last = history[history.length - 1];
        if (last?.status === 'OPEN') {
            showToast(`${last.side} · ${last.market_id || last.instrument || ''}`);
        }
    }

    // ── Market chart + meta ───────────────────────────────────────────────
    const lastStudy = [...history].reverse().find(t => t.study_points?.length > 0);
    if (lastStudy) {
        const pts = lastStudy.study_points;
        // ensure we can render even if only a single close price is available
        if (pts.length >= 1) renderMarketChart(pts, history);

        const confidence = lastStudy.confidence ?? 0;
        const kelly      = lastStudy.kelly_fraction ?? lastStudy.kelly ?? 0;
        document.getElementById('chart-asset-name').textContent =
            (lastStudy.market_id || 'Live Scan').substring(0, 36) + '…';
        document.getElementById('meta-confidence').textContent =
            `Confidence: ${(confidence * 100).toFixed(1)}%`;
        document.getElementById('meta-kelly').textContent =
            `Kelly f*: ${fmt.kelly(kelly)}`;
        try {
            const first = pts[0].c ?? pts[0].close;
            const last = pts[pts.length - 1].c ?? pts[pts.length - 1].close;
            document.getElementById('meta-trend').textContent = `Trend: ${last >= first ? '▲ Bullish' : '▼ Bearish'}`;
        } catch (e) { document.getElementById('meta-trend').textContent = 'Trend: —'; }
    }

    // ── Positions table ───────────────────────────────────────────────────
    const tbody = document.getElementById('positions-body');
    const countEl = document.getElementById('positions-count');
    countEl.textContent = openTrades.length + ' Open';

    tbody.innerHTML = openTrades.length
        ? openTrades.map(t => {
            const pnl   = t.pnl ?? 0;
            const entry = t.entry_price   ?? 0.5;
            const curr  = t.current_price ?? entry;
            const kelly = t.kelly_fraction ?? 0;
            return `
            <tr>
                <td class="col-muted">${(t.market_id || 'ALPHA').substring(0, 22)}</td>
                <td class="${sideClass(t.side)}">${t.side}</td>
                <td>${fmt.p3(entry)}</td>
                <td>${fmt.p3(curr)}</td>
                <td>${fmt.usd(t.amount || 0)}</td>
                <td class="${kelly > 0.15 ? 'col-buy' : 'col-muted'}">${fmt.kelly(kelly)}</td>
                <td class="${pnl >= 0 ? 'col-pos' : 'col-neg'}">${fmt.pct(pnl)}</td>
                <td>${statusChip('OPEN')}</td>
            </tr>`;
        }).join('')
        : `<tr><td colspan="8" style="text-align:center;color:var(--text-muted);padding:24px">
               No open positions — bot is scanning markets…
           </td></tr>`;

    // ── Algo log (terminal tab) ────────────────────────────────────────────
    const miniLog = document.getElementById('logs');
    miniLog.innerHTML = history.slice(-30).reverse().map(it =>
        `<div class="log-row ${logClass(it)}">[${it.timestamp || '--:--:--'}] ${it.side || '?'}: ${it.reason || it.status || ''}</div>`
    ).join('');

    // ── Full signal log (signals tab) ─────────────────────────────────────
    // ── P&L breakdown (realized profits vs losses) ─────────────────────────
    try {
        // Prefer server-side aggregated totals when available
        let profits = 0, losses = 0;
        if (summary.total_profit !== undefined || summary.total_loss !== undefined) {
            profits = summary.total_profit || 0;
            losses = Math.abs(summary.total_loss || 0);
        } else {
            const realized = history.filter(t => t.status === 'CLOSED');
            profits = realized.reduce((s, t) => (t.realized_pnl && t.realized_pnl > 0) ? s + t.realized_pnl : s, 0);
            losses = Math.abs(realized.reduce((s, t) => (t.realized_pnl && t.realized_pnl < 0) ? s + t.realized_pnl : s, 0));
        }
        document.getElementById('gross-pnl').textContent = `Profit: ${fmt.usd(profits)} · Loss: ${fmt.usd(losses)}`;
        renderPnlChart(profits, losses);
    } catch (e) {
        console.error('P&L render error', e);
    }
    const fullLog = document.getElementById('full-logs');
    fullLog.innerHTML = history.slice().reverse().map(it =>
        `<div class="log-row ${logClass(it)}">[${it.timestamp || '--:--:--'}] <strong>${it.side || '?'}</strong> · ${it.reason || it.status || ''}</div>`
    ).join('');
}

// Socket.IO live updates (preferred)
let socket;
try {
    socket = io('http://localhost:8001');
    socket.on('connect', () => console.log('Socket connected'));
    socket.on('update', (data) => {
        try { window._liveData = data; updateFromData(data); } catch(e) { console.error(e); }
    });
} catch(e) {
    console.log('Socket.IO not available, falling back to polling');
}

// Auto-fetch a live BTC/USDT 1m chart on page load for immediate visuals
window.addEventListener('load', () => {
    try { fetchCandles('binance', 'BTC/USDT', '1m', 200); } catch(e){}
});

document.getElementById('btn-continuous')?.addEventListener('click', () => {
    showToast('To run continuous demo: open PowerShell and run: $env:RUN_CONTINUOUSLY=1; .\\.venv\\Scripts\\python.exe -u demo_runner.py');
});

// Simple toast helper
function showToast(msg) {
    const containerId = 'toast-container';
    let c = document.getElementById(containerId);
    if (!c) {
        c = document.createElement('div');
        c.id = containerId;
        c.style.position = 'fixed';
        c.style.right = '18px';
        c.style.top = '18px';
        c.style.zIndex = 9999;
        document.body.appendChild(c);
    }
    const el = document.createElement('div');
    el.className = 'toast';
    el.textContent = msg;
    el.style.background = 'linear-gradient(90deg, rgba(14,203,129,0.08), rgba(24,144,255,0.06))';
    el.style.color = '#eaecef';
    el.style.padding = '8px 12px';
    el.style.marginTop = '8px';
    el.style.borderRadius = '8px';
    el.style.boxShadow = '0 6px 18px rgba(2,6,12,0.45)';
    c.appendChild(el);
    setTimeout(() => { el.style.opacity = 0; setTimeout(() => el.remove(), 400); }, 5000);
}

async function fetchAndRenderOrderbook(exchange='binance', symbol='BTC/USDT'){
    try{
        const q = `exchange=${encodeURIComponent(exchange)}&symbol=${encodeURIComponent(symbol)}`;
        const res = await fetch('/orderbook?' + q);
        const j = await res.json();
        const container = document.getElementById('orderbook-rows');
        if (!container) return;
        if (j.error) { container.textContent = 'Orderbook error'; return; }
        // render simple rows
        let html = '<div style="display:flex;justify-content:space-between;font-size:11px;color:var(--text-muted)"><div>BIDS</div><div>ASKS</div></div>';
        const max = Math.max(j.bids.length, j.asks.length);
        html += '<div style="display:flex;gap:12px;margin-top:6px">';
        html += '<div style="flex:1">';
        for(let i=0;i<max;i++){
            const b = j.bids[i];
            html += `<div style="color:var(--green);font-size:12px">${b? b.price.toFixed(4): ''} <span style='color:var(--text-muted)'>${b?b.size:''}</span></div>`;
        }
        html += '</div>';
        html += '<div style="flex:1">';
        for(let i=0;i<max;i++){
            const a = j.asks[i];
            html += `<div style="color:var(--red);font-size:12px">${a? a.price.toFixed(4): ''} <span style='color:var(--text-muted)'>${a?a.size:''}</span></div>`;
        }
        html += '</div></div>';
        container.innerHTML = html;
    }catch(e){ console.error('orderbook fetch error', e); }
}

// initial orderbook load and periodic refresh
fetchAndRenderOrderbook('binance', 'BTC/USDT');
setInterval(()=> fetchAndRenderOrderbook('binance','BTC/USDT'), 5000);

// Toolbar bindings
document.getElementById('btn-fetch')?.addEventListener('click', () => {
    const ex = document.getElementById('select-exchange').value;
    const sym = document.getElementById('input-symbol').value;
    const tf = document.getElementById('select-timeframe').value;
    fetchCandles(ex, sym, tf, 200);
});

// polling fallback
updateDashboard();
setInterval(updateDashboard, 5000); // 5s polling to reduce UI thrash

// helper to reuse parsing logic when receiving socket data
function updateFromData(data) {
    // reuse updateDashboard internals by writing file to window and calling updateDashboard
    // for simplicity, set a global and call updateDashboard which will try fetch first then fallback to window._liveData
    window._liveData = data;
    // call rendering logic similar to updateDashboard but use cached data
    try {
        // temporarily override fetch by returning the provided data
        // simpler: set data.json? we'll call a simpler renderer
        const res = data;
        // duplicate minimal render logic: update stats and charts
    // We'll just call updateDashboard which will try fetch and if fails use window._liveData
    updateDashboard();
    } catch (e) {
        console.error('Live update render error', e);
    }
}
