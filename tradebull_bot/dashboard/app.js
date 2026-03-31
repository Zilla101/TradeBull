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
let marketChart  = null;
let equityChart  = null;
let lastTradeLen = 0;
let equityHistory = [];   // running balance series for equity curve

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
function renderMarketChart(points) {
    // Accept [{t,c,v}] objects or plain numbers
    const values = points.map(p => (typeof p === 'object' ? p.c : p));
    const labels = points.map((p, i) => {
        if (typeof p === 'object' && p.t) {
            const d = new Date(p.t * 1000);
            return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
        }
        return `D${i + 1}`;
    });

    const up     = values[values.length - 1] >= values[0];
    const lColor = up ? '#0ecb81' : '#f6465d';
    const bColor = up ? 'rgba(14,203,129,0.08)' : 'rgba(246,70,93,0.08)';

    const ctx = document.getElementById('marketChart').getContext('2d');
    if (marketChart) { marketChart.destroy(); marketChart = null; }

    marketChart = new Chart(ctx, {
        type: 'line',
        data: {
            labels,
            datasets: [{
                data: values,
                borderColor: lColor,
                backgroundColor: bColor,
                borderWidth: 2.5,
                fill: true,
                tension: 0.35,
                pointRadius: 3,
                pointHoverRadius: 5,
                pointBackgroundColor: '#1e2329',
                pointBorderColor: lColor,
            }]
        },
        options: {
            responsive: true, maintainAspectRatio: false,
            animation: { duration: 400 },
            scales: {
                x: { grid: { display: false }, ticks: { color: '#5a6474', font: { size: 10 } } },
                y: { grid: { color: '#2b3139' }, ticks: { color: '#5a6474', font: { size: 10 },
                     callback: v => v.toFixed(2) } }
            },
            plugins: { legend: { display: false },
                       tooltip: { backgroundColor: '#1e2329', borderColor: '#2b3139',
                                  borderWidth: 1, titleColor: '#eaecef', bodyColor: '#848e9c',
                                  callbacks: { label: ctx => ` ${ctx.parsed.y.toFixed(4)}` } } }
        }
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
        return; // silent — file may not exist yet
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

    // ── Market chart + meta ───────────────────────────────────────────────
    const lastStudy = [...history].reverse().find(t => t.study_points?.length > 0);
    if (lastStudy) {
        const pts = lastStudy.study_points;
        if (pts.length >= 2) renderMarketChart(pts);

        const confidence = lastStudy.confidence ?? 0;
        const kelly      = lastStudy.kelly_fraction ?? 0;
        document.getElementById('chart-asset-name').textContent =
            (lastStudy.market_id || 'Live Scan').substring(0, 36) + '…';
        document.getElementById('meta-confidence').textContent =
            `Confidence: ${(confidence * 100).toFixed(1)}%`;
        document.getElementById('meta-kelly').textContent =
            `Kelly f*: ${fmt.kelly(kelly)}`;
        document.getElementById('meta-trend').textContent =
            `Trend: ${pts[pts.length - 1] >= pts[0] ? '▲ Bullish' : '▼ Bearish'}`;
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
    const fullLog = document.getElementById('full-logs');
    fullLog.innerHTML = history.slice().reverse().map(it =>
        `<div class="log-row ${logClass(it)}">[${it.timestamp || '--:--:--'}] <strong>${it.side || '?'}</strong> · ${it.reason || it.status || ''}</div>`
    ).join('');
}

// ── Boot ─────────────────────────────────────────────────────────────────────
updateDashboard();
setInterval(updateDashboard, 2000);
