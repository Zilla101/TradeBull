/* TradeBull Pro terminal — candlesticks + full trade ledger */
'use strict';

let candleChart = null;
let candleSeries = null;
let equityChart = null;
let equitySeries = null;
let lastTradeLen = 0;
let lastCandleKey = '';

function switchTab(name, linkEl) {
    document.querySelectorAll('.tab-content').forEach(el => el.classList.remove('active'));
    document.querySelectorAll('.nav-link').forEach(el => el.classList.remove('active'));
    const panel = document.getElementById('tab-' + name);
    if (panel) panel.classList.add('active');
    if (linkEl) linkEl.classList.add('active');
    // charts need resize after tab show
    setTimeout(() => {
        if (candleChart) candleChart.timeScale().fitContent();
        if (equityChart) equityChart.timeScale().fitContent();
    }, 50);
}

function toggleSidebar() {
    document.getElementById('sidebar')?.classList.toggle('open');
    document.getElementById('sidebar-overlay')?.classList.toggle('open');
}

const fmt = {
    usd: v => '$' + Number(v || 0).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 }),
    pct: v => (Number(v) >= 0 ? '+' : '') + Number(v || 0).toFixed(2) + '%',
    p3: v => Number(v || 0).toFixed(3),
    kelly: v => (Number(v || 0) * 100).toFixed(1) + '%',
};

function setColour(el, value) {
    if (!el) return;
    el.classList.remove('positive', 'negative');
    el.classList.add(Number(value) >= 0 ? 'positive' : 'negative');
}

function sideClass(side = '') {
    const s = String(side).toUpperCase();
    if (s.includes('ARB')) return 'col-arb';
    if (s.includes('YES') || s === 'BUY') return 'col-buy';
    return 'col-sell';
}

function statusChip(status) {
    const map = { OPEN: 'chip-open', CLOSED: 'chip-closed', STUDY: 'chip-study' };
    return `<span class="chip ${map[status] || 'chip-closed'}">${status}</span>`;
}

function resultChip(t) {
    if (t.status === 'OPEN') {
        const u = tradePnlUsd(t);
        if (u > 0.005) return `<span class="chip chip-open">UNREAL +</span>`;
        if (u < -0.005) return `<span class="chip chip-loss">UNREAL −</span>`;
        return `<span class="chip chip-study">FLAT</span>`;
    }
    const u = tradePnlUsd(t);
    if (u > 0.005) return `<span class="chip chip-win">WON</span>`;
    if (u < -0.005) return `<span class="chip chip-loss">LOST</span>`;
    return `<span class="chip chip-study">FLAT</span>`;
}

function tradePnlUsd(t) {
    const stake = Number(t.amount || 0);
    const pnlPct = Number(t.pnl || 0);
    if (t.pnl_usd != null) return Number(t.pnl_usd);
    return stake * (pnlPct / 100);
}

function tradeValue(t) {
    const stake = Number(t.amount || 0);
    if (t.status === 'CLOSED' && t.exit_balance_add != null) return Number(t.exit_balance_add);
    return stake + tradePnlUsd(t);
}

function logClass(item) {
    if (String(item.side || '').includes('ARB')) return 'arb';
    if (item.status === 'OPEN') return 'trade';
    if (item._kind === 'study' || item.status === 'STUDY') return 'hold';
    if (item.status === 'CLOSED') return 'hold';
    return 'sys';
}

/** Build OHLC candles from [{t,c,v}] close series */
function closesToCandles(points) {
    if (!points || !points.length) return [];
    const rows = points.map((p, i) => {
        if (typeof p === 'number') return { t: i + 1, c: p };
        return { t: Number(p.t) || (i + 1), c: Number(p.c ?? p.p ?? p.close ?? 0.5) };
    }).filter(r => r.c > 0 && r.c < 2);

    if (!rows.length) return [];

    // If few points, one candle per point (open=prev close)
    const candles = [];
    for (let i = 0; i < rows.length; i++) {
        const c = rows[i].c;
        const prev = i > 0 ? rows[i - 1].c : c;
        const o = prev;
        const h = Math.max(o, c) * (1 + 0.002);
        const l = Math.min(o, c) * (1 - 0.002);
        let time = rows[i].t;
        // Lightweight Charts wants unix seconds or business day
        if (time > 1e12) time = Math.floor(time / 1000);
        if (time < 1e9) {
            // synthetic day index → use sequential business days from epoch-ish
            time = { year: 2026, month: 1, day: Math.min(28, i + 1) };
        }
        candles.push({
            time,
            open: +o.toFixed(4),
            high: +h.toFixed(4),
            low: +l.toFixed(4),
            close: +c.toFixed(4),
        });
    }

    // Prefer real OHLC if provided
    if (points[0] && typeof points[0] === 'object' && points[0].o != null) {
        return points.map((p, i) => {
            let time = Number(p.t) || i + 1;
            if (time > 1e12) time = Math.floor(time / 1000);
            if (time < 1e9) time = { year: 2026, month: 1, day: Math.min(28, i + 1) };
            return {
                time,
                open: +Number(p.o).toFixed(4),
                high: +Number(p.h).toFixed(4),
                low: +Number(p.l).toFixed(4),
                close: +Number(p.c ?? p.close).toFixed(4),
            };
        });
    }
    return candles;
}

function ensureCandleChart() {
    const el = document.getElementById('candleChart');
    if (!el || typeof LightweightCharts === 'undefined') return null;
    if (candleChart) return candleChart;
    candleChart = LightweightCharts.createChart(el, {
        layout: {
            background: { type: 'solid', color: '#0a0f14' },
            textColor: '#8b9bb4',
            fontFamily: "Inter, system-ui, sans-serif",
        },
        grid: {
            vertLines: { color: 'rgba(255,255,255,0.04)' },
            horzLines: { color: 'rgba(255,255,255,0.04)' },
        },
        crosshair: { mode: LightweightCharts.CrosshairMode.Normal },
        rightPriceScale: { borderColor: 'rgba(255,255,255,0.08)' },
        timeScale: { borderColor: 'rgba(255,255,255,0.08)', timeVisible: true },
        width: el.clientWidth,
        height: el.clientHeight || 320,
    });
    candleSeries = candleChart.addCandlestickSeries({
        upColor: '#00ff9f',
        downColor: '#ff4757',
        borderUpColor: '#00ff9f',
        borderDownColor: '#ff4757',
        wickUpColor: '#00ff9f',
        wickDownColor: '#ff4757',
    });
    window.addEventListener('resize', () => {
        if (candleChart && el) {
            candleChart.applyOptions({ width: el.clientWidth, height: el.clientHeight || 320 });
        }
    });
    return candleChart;
}

function ensureEquityChart() {
    const el = document.getElementById('equityChart');
    if (!el || typeof LightweightCharts === 'undefined') return null;
    if (equityChart) return equityChart;
    equityChart = LightweightCharts.createChart(el, {
        layout: {
            background: { type: 'solid', color: '#0a0f14' },
            textColor: '#8b9bb4',
        },
        grid: {
            vertLines: { color: 'rgba(255,255,255,0.04)' },
            horzLines: { color: 'rgba(255,255,255,0.04)' },
        },
        rightPriceScale: { borderColor: 'rgba(255,255,255,0.08)' },
        timeScale: { borderColor: 'rgba(255,255,255,0.08)', visible: false },
        width: el.clientWidth,
        height: el.clientHeight || 320,
    });
    equitySeries = equityChart.addAreaSeries({
        lineColor: '#00f0ff',
        topColor: 'rgba(0,240,255,0.25)',
        bottomColor: 'rgba(0,240,255,0.02)',
        lineWidth: 2,
    });
    window.addEventListener('resize', () => {
        if (equityChart && el) {
            equityChart.applyOptions({ width: el.clientWidth, height: el.clientHeight || 320 });
        }
    });
    return equityChart;
}

function renderCandles(points, key) {
    ensureCandleChart();
    if (!candleSeries) return;
    const candles = closesToCandles(points);
    if (candles.length < 1) return;
    if (key && key === lastCandleKey) {
        candleSeries.setData(candles);
    } else {
        candleSeries.setData(candles);
        lastCandleKey = key || '';
        candleChart.timeScale().fitContent();
    }
}

function renderEquity(series) {
    ensureEquityChart();
    if (!equitySeries || !series.length) return;
    const data = series.map((v, i) => ({
        time: i + 1,
        value: Number(v),
    }));
    // lightweight charts needs sequential business day-like times for numeric
    const mapped = series.map((v, i) => ({
        time: Math.floor(Date.now() / 1000) - (series.length - i) * 60,
        value: Number(v),
    }));
    equitySeries.setData(mapped);
    equityChart.timeScale().fitContent();
}

function ledgerStats(history) {
    let stakedOpen = 0, unreal = 0, won = 0, lost = 0, wonN = 0, lostN = 0, flatN = 0;
    history.forEach(t => {
        if (t.status === 'OPEN') {
            stakedOpen += Number(t.amount || 0);
            unreal += tradePnlUsd(t);
        } else if (t.status === 'CLOSED') {
            const u = tradePnlUsd(t);
            if (u > 0.005) { won += u; wonN++; }
            else if (u < -0.005) { lost += Math.abs(u); lostN++; }
            else flatN++;
        }
    });
    return { stakedOpen, unreal, won, lost, wonN, lostN, flatN };
}

async function updateDashboard() {
    let data;
    try {
        const res = await fetch('data.json?_=' + Date.now());
        if (!res.ok) throw new Error('HTTP ' + res.status);
        data = await res.json();
    } catch (e) {
        document.getElementById('logs').innerHTML =
            `<div class="log-row sys">[SYS] Waiting for bot data… (${e.message})</div>`;
        return;
    }

    const summary = data.summary || {};
    const history = data.history || [];
    const studies = data.studies || [];
    const candles = data.candles || data.market_candles || [];
    const initial = Number(summary.initial_capital || 1000);
    const cash = Number(summary.current_balance ?? initial);
    const equity = Number(summary.equity ?? cash);
    const realized = Number(summary.realized_pnl || 0);
    const openTrades = history.filter(t => t.status === 'OPEN');
    const closedTrades = history.filter(t => t.status === 'CLOSED');
    const allTrades = history.filter(t => t.status === 'OPEN' || t.status === 'CLOSED');
    const stats = ledgerStats(history);

    // Stats
    document.getElementById('balance').textContent = fmt.usd(equity);
    document.getElementById('cash').textContent = fmt.usd(cash);
    const realEl = document.getElementById('realized');
    realEl.textContent = fmt.usd(realized);
    setColour(realEl, realized);
    const unEl = document.getElementById('unrealized');
    unEl.textContent = fmt.usd(stats.unreal);
    setColour(unEl, stats.unreal);
    document.getElementById('staked').textContent = fmt.usd(stats.stakedOpen);
    document.getElementById('trade-counts').textContent =
        `${openTrades.length} / ${allTrades.length}`;
    document.getElementById('engine-status').textContent =
        openTrades.length ? `● ${openTrades.length} OPEN` : '● SCANNING';

    const roi = ((equity - initial) / initial) * 100;
    const roiBadge = document.getElementById('roi-badge');
    if (roiBadge) {
        roiBadge.textContent = `ROI ${fmt.pct(roi)}`;
        roiBadge.className = 'badge ' + (roi >= 0 ? '' : 'neutral');
    }

    // Candles
    const focus = openTrades[openTrades.length - 1]
        || allTrades[allTrades.length - 1]
        || null;
    let pts = candles.length ? candles : (focus?.study_points || focus?.candles || data.last_candles || []);
    // also try studies for chart history
    if ((!pts || pts.length < 2) && studies.length) {
        /* keep empty */
    }
    if (pts && pts.length >= 2) {
        renderCandles(pts, focus?.market_id || 'mkt');
        document.getElementById('chart-asset-name').textContent =
            (focus?.title || 'Market').toString().substring(0, 48);
        document.getElementById('meta-confidence').textContent =
            `p_true: ${((focus?.confidence || focus?.estimated_p || 0) * 100).toFixed(1)}%`;
        document.getElementById('meta-kelly').textContent =
            `Kelly: ${fmt.kelly(focus?.kelly_fraction || 0)}`;
        document.getElementById('meta-trend').textContent =
            focus ? `${focus.side} · stake ${fmt.usd(focus.amount)}` : '—';
    } else {
        document.getElementById('chart-asset-name').textContent = 'Waiting for price history…';
    }

    // Equity series
    const eqSeries = [initial];
    let c = initial;
    allTrades.forEach(t => {
        if (t.status === 'OPEN') {
            c -= Number(t.amount || 0);
            eqSeries.push(c + tradeValue(t));
        } else {
            // closed: stake already removed earlier path — rebuild from cash path
            eqSeries.push(c + tradePnlUsd(t)); // approximate step
        }
    });
    // cleaner rebuild
    const simple = [initial];
    let cashRun = initial;
    allTrades.forEach(t => {
        if (t.status === 'OPEN') {
            cashRun -= Number(t.amount || 0);
            simple.push(cashRun + tradeValue(t));
        } else if (t.status === 'CLOSED') {
            // when closed, returned value was added back in bot; approximate from realized
            cashRun += tradeValue(t);
            simple.push(cashRun);
        }
    });
    if (simple.length === 1) simple.push(equity);
    else simple[simple.length - 1] = equity;
    renderEquity(simple);

    // Open mini table
    const openBody = document.getElementById('open-body');
    document.getElementById('open-mini-count').textContent = String(openTrades.length);
    openBody.innerHTML = openTrades.length
        ? openTrades.map(t => {
            const pnl = tradePnlUsd(t);
            const pnlPct = Number(t.pnl || 0);
            return `<tr>
                <td title="${(t.title||'').replace(/"/g,'')}">${(t.title||'—').toString().substring(0,32)}</td>
                <td class="${sideClass(t.side)}">${t.side}</td>
                <td>${fmt.p3(t.entry_price)}</td>
                <td>${fmt.p3(t.current_price ?? t.entry_price)}</td>
                <td>${fmt.usd(t.amount)}</td>
                <td>${fmt.usd(tradeValue(t))}</td>
                <td class="${pnl>=0?'col-pos':'col-neg'}">${fmt.usd(pnl)}</td>
                <td class="${pnlPct>=0?'col-pos':'col-neg'}">${fmt.pct(pnlPct)}</td>
            </tr>`;
        }).join('')
        : `<tr><td colspan="8" class="empty-row">No open positions — bot scanning for edge…</td></tr>`;

    // Full ledger
    const ledgerSum = document.getElementById('ledger-summary');
    ledgerSum.innerHTML = `
        <div class="ledger-pill"><span>Total staked (open)</span><strong>${fmt.usd(stats.stakedOpen)}</strong></div>
        <div class="ledger-pill"><span>Unrealized</span><strong class="${stats.unreal>=0?'positive':'negative'}">${fmt.usd(stats.unreal)}</strong></div>
        <div class="ledger-pill"><span>Won (${stats.wonN})</span><strong class="positive">${fmt.usd(stats.won)}</strong></div>
        <div class="ledger-pill"><span>Lost (${stats.lostN})</span><strong class="negative">${fmt.usd(stats.lost)}</strong></div>
        <div class="ledger-pill"><span>Net realized</span><strong class="${realized>=0?'positive':'negative'}">${fmt.usd(realized)}</strong></div>
    `;

    const tbody = document.getElementById('positions-body');
    document.getElementById('positions-count').textContent =
        `${openTrades.length} open · ${closedTrades.length} closed`;
    const rows = [...allTrades].reverse();
    tbody.innerHTML = rows.length
        ? rows.map(t => {
            const pnl = tradePnlUsd(t);
            const pnlPct = Number(t.pnl || 0);
            const exitMark = t.status === 'CLOSED'
                ? (t.exit_price ?? t.current_price ?? t.entry_price)
                : (t.current_price ?? t.entry_price);
            return `<tr>
                <td class="col-muted mono">${t.timestamp || '—'}</td>
                <td title="${(t.title||'').replace(/"/g,'')}">${(t.title||t.market_id||'—').toString().substring(0,36)}</td>
                <td class="${sideClass(t.side)}">${t.side}</td>
                <td class="mono">${fmt.p3(t.entry_price)}</td>
                <td class="mono">${fmt.p3(exitMark)}</td>
                <td class="mono">${fmt.usd(t.amount)}</td>
                <td class="mono">${fmt.usd(tradeValue(t))}</td>
                <td class="mono ${pnl>=0?'col-pos':'col-neg'}">${fmt.usd(pnl)}</td>
                <td class="mono ${pnlPct>=0?'col-pos':'col-neg'}">${fmt.pct(pnlPct)}</td>
                <td>${resultChip(t)}</td>
                <td>${statusChip(t.status)}</td>
            </tr>`;
        }).join('')
        : `<tr><td colspan="11" class="empty-row">No trades yet. Keep the paper bot running.</td></tr>`;

    // Logs
    const feed = [
        ...history.map(it => ({ ...it, _kind: it.status === 'STUDY' ? 'study' : 'trade' })),
        ...studies.map(it => ({ ...it, _kind: 'study' })),
    ].sort((a, b) => String(b.timestamp || '').localeCompare(String(a.timestamp || '')));

    const renderLog = (it) => {
        const tag = it._kind === 'study' ? 'SCAN' : (it.side || '?');
        const title = it.title ? ` · ${String(it.title).substring(0, 40)}` : '';
        const body = it.reason || it.status || '';
        return `<div class="log-row ${logClass(it)}">[${it.timestamp || '--:--'}] <strong>${tag}</strong>${title}<br><span class="log-detail">${body}</span></div>`;
    };
    document.getElementById('logs').innerHTML =
        feed.slice(0, 50).map(renderLog).join('') ||
        `<div class="log-row sys">[SYS] Quant brain idle</div>`;
    const full = document.getElementById('full-logs');
    if (full) full.innerHTML = feed.map(renderLog).join('') || '';
}

updateDashboard();
setInterval(updateDashboard, 2000);
