'use strict';

let marketChart = null;
let candleSeries = null;
let volumeSeries = null;
let equityChart = null;
let pnlChart = null;
let resizeObserver = null;
let lastTradeLen = 0;
let lastToastKey = '';
let chartMode = 'live';
let liveChartReady = false;
let activeSymbol = 'BTC/USDT';
let activeExchange = 'binance';
let activeTimeframe = '1m';

const fmt = {
    usd: value => '$' + Number(value || 0).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 }),
    pct: value => (Number(value || 0) >= 0 ? '+' : '') + Number(value || 0).toFixed(2) + '%',
    p3: value => '$' + Number(value || 0).toFixed(3),
    kelly: value => (Number(value || 0) * 100).toFixed(1) + '%',
};

function switchTab(name, linkEl) {
    document.querySelectorAll('.tab-content').forEach(element => element.classList.remove('active'));
    document.querySelectorAll('.nav-link').forEach(element => element.classList.remove('active'));
    document.getElementById(`tab-${name}`)?.classList.add('active');
    linkEl?.classList.add('active');
}

function toggleSidebar() {
    document.getElementById('sidebar')?.classList.toggle('open');
    document.getElementById('sidebar-overlay')?.classList.toggle('open');
}

function setColour(element, value) {
    if (!element) return;
    element.classList.remove('positive', 'negative');
    element.classList.add(Number(value || 0) >= 0 ? 'positive' : 'negative');
}

function sideClass(side = '') {
    const lower = String(side).toLowerCase();
    return lower.includes('yes') || lower.includes('buy') ? 'col-buy' : 'col-sell';
}

function statusChip(status = 'CLOSED') {
    const cls = { OPEN: 'chip-open', CLOSED: 'chip-closed', STUDY: 'chip-study' }[status] || 'chip-closed';
    return `<span class="chip ${cls}">${status}</span>`;
}

function logClass(item = {}) {
    const side = String(item.side || '');
    if (side.includes('ARB')) return 'arb';
    if (item.status === 'OPEN') return 'trade';
    if (item.status === 'STUDY') return 'hold';
    return 'sys';
}

function escapeHtml(value = '') {
    return String(value)
        .replaceAll('&', '&amp;')
        .replaceAll('<', '&lt;')
        .replaceAll('>', '&gt;');
}

function deterministicNoise(seed) {
    const value = Math.sin(Number(seed || 0) * 12.9898) * 43758.5453;
    return (value - Math.floor(value)) - 0.5;
}

function normalizePoint(point, fallbackTime) {
    if (point && typeof point === 'object') {
        return {
            time: Math.floor(Number(point.t || point.time || fallbackTime || Date.now() / 1000)),
            open: Number(point.open ?? point.o ?? point.c ?? point.close ?? 0),
            high: Number(point.high ?? point.h ?? point.c ?? point.close ?? 0),
            low: Number(point.low ?? point.l ?? point.c ?? point.close ?? 0),
            close: Number(point.close ?? point.c ?? point.open ?? point.o ?? 0),
            volume: Number(point.v ?? point.volume ?? 0),
            hasOhlc: point.open != null || point.high != null || point.low != null || point.close != null,
        };
    }
    return {
        time: Math.floor(Number(fallbackTime || Date.now() / 1000)),
        open: Number(point || 0),
        high: Number(point || 0),
        low: Number(point || 0),
        close: Number(point || 0),
        volume: 0,
        hasOhlc: false,
    };
}

function buildCandles(points = []) {
    const normalized = points
        .map((point, index) => normalizePoint(point, Date.now() / 1000 - ((points.length - index) * 60)))
        .filter(point => Number.isFinite(point.close) && point.close > 0)
        .sort((a, b) => a.time - b.time);

    if (!normalized.length) {
        return { candles: [], volumes: [] };
    }

    const closes = normalized.map(point => point.close);
    const typicalMove = closes.length > 1
        ? closes.slice(1).reduce((sum, close, index) => sum + Math.abs(close - closes[index]), 0) / (closes.length - 1)
        : Math.max(closes[0] * 0.01, 0.001);
    const floor = Math.max(Math.min(...closes) * 0.4, 0.0000001);

    const candles = normalized.map((point, index) => {
        if (point.hasOhlc) {
            const open = point.open || point.close;
            return {
                time: point.time,
                open,
                high: Math.max(point.high || point.close, open, point.close),
                low: Math.max(floor, Math.min(point.low || point.close, open, point.close)),
                close: point.close,
            };
        }

        const prevClose = index > 0 ? normalized[index - 1].close : point.close;
        const drift = point.close - prevClose;
        const jitterA = deterministicNoise(point.time + 17);
        const jitterB = deterministicNoise(point.time + 41);
        const bodyMove = Math.max(Math.abs(drift), typicalMove * (0.8 + Math.abs(jitterA)));
        const open = Math.max(floor, prevClose + (drift * 0.35) + (jitterA * bodyMove * 0.22));
        const wickSize = Math.max(bodyMove * 0.65, Math.abs(point.close - open) * 0.85, point.close * 0.0045);
        return {
            time: point.time,
            open,
            high: Math.max(open, point.close) + (wickSize * (0.75 + Math.abs(jitterA))),
            low: Math.max(floor, Math.min(open, point.close) - (wickSize * (0.7 + Math.abs(jitterB)))),
            close: point.close,
        };
    });

    const volumes = candles.map((candle, index) => {
        const supplied = normalized[index]?.volume || 0;
        const estimated = Math.max(Math.abs(candle.close - candle.open), candle.high - candle.low) * 1000;
        return {
            time: candle.time,
            value: supplied > 0 ? supplied : Number((estimated * (1.05 + Math.abs(deterministicNoise(candle.time + 99)))).toFixed(2)),
            color: candle.close >= candle.open ? 'rgba(14, 203, 129, 0.45)' : 'rgba(246, 70, 93, 0.45)',
        };
    });

    return { candles, volumes };
}

function ensureMarketChart() {
    const container = document.getElementById('marketChart');
    if (!container) return;

    if (!marketChart) {
        marketChart = LightweightCharts.createChart(container, {
            width: container.clientWidth || 860,
            height: container.clientHeight || 360,
            layout: {
                background: { type: 'solid', color: '#161a1e' },
                textColor: '#848e9c',
                fontFamily: 'Inter, -apple-system, BlinkMacSystemFont, sans-serif',
            },
            grid: {
                vertLines: { color: 'rgba(255,255,255,0.04)' },
                horzLines: { color: 'rgba(255,255,255,0.05)' },
            },
            crosshair: {
                mode: LightweightCharts.CrosshairMode.Normal,
                vertLine: { color: 'rgba(240, 185, 11, 0.28)', width: 1, labelBackgroundColor: '#f0b90b' },
                horzLine: { color: 'rgba(24, 144, 255, 0.28)', width: 1, labelBackgroundColor: '#1890ff' },
            },
            rightPriceScale: {
                borderColor: 'rgba(255,255,255,0.08)',
                scaleMargins: { top: 0.12, bottom: 0.26 },
            },
            timeScale: {
                borderColor: 'rgba(255,255,255,0.08)',
                timeVisible: true,
                secondsVisible: false,
                rightOffset: 6,
                barSpacing: 10,
            },
            handleScroll: true,
            handleScale: true,
        });

        candleSeries = marketChart.addCandlestickSeries({
            upColor: '#0ecb81',
            downColor: '#f6465d',
            borderUpColor: '#0ecb81',
            borderDownColor: '#f6465d',
            wickUpColor: '#0ecb81',
            wickDownColor: '#f6465d',
            priceLineVisible: true,
            lastValueVisible: true,
        });

        volumeSeries = marketChart.addHistogramSeries({
            priceFormat: { type: 'volume' },
            priceScaleId: '',
        });

        marketChart.priceScale('').applyOptions({
            scaleMargins: { top: 0.78, bottom: 0 },
            borderVisible: false,
        });

        resizeObserver = new ResizeObserver(entries => {
            const entry = entries[0];
            if (!entry || !marketChart) return;
            marketChart.applyOptions({
                width: Math.floor(entry.contentRect.width),
                height: Math.floor(entry.contentRect.height),
            });
        });
        resizeObserver.observe(container);
    }
}

function buildMarkers(trades, candleTimes) {
    if (!Array.isArray(trades) || !candleTimes.length) return [];

    const relevant = trades.filter(item => item.status === 'OPEN' || item.status === 'CLOSED').slice(-8);
    return relevant.map((trade, index) => {
        const time = candleTimes[Math.max(candleTimes.length - relevant.length + index, 0)] || candleTimes[candleTimes.length - 1];
        const isBuy = String(trade.side || '').toLowerCase().includes('buy') || String(trade.side || '').toLowerCase().includes('yes');
        return {
            time,
            position: isBuy ? 'belowBar' : 'aboveBar',
            color: isBuy ? '#0ecb81' : '#f6465d',
            shape: isBuy ? 'arrowUp' : 'arrowDown',
            text: isBuy ? 'Entry' : 'Exit',
        };
    });
}

function renderMarketChart(points, trades = []) {
    const { candles, volumes } = buildCandles(points);
    if (!candles.length) return;

    ensureMarketChart();
    if (!marketChart || !candleSeries || !volumeSeries) return;

    candleSeries.setData(candles);
    volumeSeries.setData(volumes);
    candleSeries.setMarkers(buildMarkers(trades, candles.map(candle => candle.time)));
    marketChart.timeScale().fitContent();
}

function renderPnlChart(profits, losses) {
    const canvas = document.getElementById('pnlChart');
    if (!canvas) return;

    if (pnlChart) {
        pnlChart.destroy();
    }

    pnlChart = new Chart(canvas.getContext('2d'), {
        type: 'bar',
        data: {
            labels: ['Profits', 'Losses'],
            datasets: [{
                data: [profits, losses],
                backgroundColor: ['rgba(14,203,129,0.82)', 'rgba(246,70,93,0.82)'],
                borderRadius: 8,
                borderSkipped: false,
            }],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { display: false },
                tooltip: {
                    backgroundColor: '#1e2329',
                    borderColor: 'rgba(255,255,255,0.08)',
                    borderWidth: 1,
                },
            },
            scales: {
                x: { ticks: { color: '#848e9c' }, grid: { display: false } },
                y: { ticks: { color: '#848e9c' }, grid: { color: 'rgba(255,255,255,0.06)' } },
            },
        },
    });
}

function buildEquitySeries(history, initial) {
    let running = Number(initial || 1000);
    const series = [running];

    history.forEach(item => {
        if (item.status === 'CLOSED') {
            running += Number(item.realized_pnl || 0);
            series.push(Math.max(0, running));
        } else if (item.status === 'OPEN') {
            const unrealized = Number(item.amount || 0) * (Number(item.pnl || 0) / 100);
            series.push(Math.max(0, running + unrealized));
        }
    });

    return series.length > 1 ? series : [running, running];
}

function renderEquityChart(series) {
    const canvas = document.getElementById('equityChart');
    if (!canvas) return;

    if (equityChart) {
        equityChart.destroy();
    }

    const up = series[series.length - 1] >= series[0];
    const stroke = up ? '#0ecb81' : '#f6465d';
    const fill = up ? 'rgba(14,203,129,0.12)' : 'rgba(246,70,93,0.12)';

    equityChart = new Chart(canvas.getContext('2d'), {
        type: 'line',
        data: {
            labels: series.map((_, index) => `#${index + 1}`),
            datasets: [{
                data: series,
                borderColor: stroke,
                backgroundColor: fill,
                fill: true,
                borderWidth: 2,
                pointRadius: 0,
                pointHoverRadius: 3,
                tension: 0.32,
            }],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            animation: { duration: 260 },
            plugins: {
                legend: { display: false },
                tooltip: {
                    backgroundColor: '#1e2329',
                    borderColor: 'rgba(255,255,255,0.08)',
                    borderWidth: 1,
                    callbacks: {
                        label: context => ` ${fmt.usd(context.parsed.y)}`,
                    },
                },
            },
            scales: {
                x: { display: false, grid: { display: false } },
                y: {
                    ticks: {
                        color: '#848e9c',
                        callback: value => '$' + Number(value).toFixed(0),
                    },
                    grid: { color: 'rgba(255,255,255,0.06)' },
                },
            },
        },
    });
}

function updateChartMeta(label, confidence, kelly, trend, source) {
    const asset = document.getElementById('chart-asset-name');
    const confidenceEl = document.getElementById('meta-confidence');
    const kellyEl = document.getElementById('meta-kelly');
    const trendEl = document.getElementById('meta-trend');
    const sourceEl = document.getElementById('meta-source');

    if (asset) asset.textContent = label || 'Live Market';
    if (confidenceEl) confidenceEl.textContent = `Confidence: ${(Number(confidence || 0) * 100).toFixed(1)}%`;
    if (kellyEl) kellyEl.textContent = `Kelly f*: ${fmt.kelly(kelly || 0)}`;
    if (trendEl) trendEl.textContent = trend || 'Trend: -';
    if (sourceEl) sourceEl.textContent = source || 'Source: live exchange';
}

function renderPositions(openTrades) {
    const tbody = document.getElementById('positions-body');
    const count = document.getElementById('positions-count');
    if (!tbody || !count) return;

    count.textContent = `${openTrades.length} Open`;
    tbody.innerHTML = openTrades.length ? openTrades.map(trade => {
        const pnl = Number(trade.pnl || 0);
        const entry = Number(trade.entry_price || 0.5);
        const current = Number(trade.current_price || entry);
        const kelly = Number(trade.kelly_fraction || 0);
        return `
            <tr>
                <td class="col-muted">${escapeHtml((trade.market_title || trade.market_id || 'LIVE').slice(0, 24))}</td>
                <td class="${sideClass(trade.side)}">${escapeHtml(trade.side || 'HOLD')}</td>
                <td>${fmt.p3(entry)}</td>
                <td>${fmt.p3(current)}</td>
                <td>${fmt.usd(trade.amount || 0)}</td>
                <td class="${kelly > 0.15 ? 'col-buy' : 'col-muted'}">${fmt.kelly(kelly)}</td>
                <td class="${pnl >= 0 ? 'col-pos' : 'col-neg'}">${fmt.pct(pnl)}</td>
                <td>${statusChip('OPEN')}</td>
            </tr>
        `;
    }).join('') : '<tr><td colspan="8" class="table-empty">No open positions. The bot is monitoring live markets.</td></tr>';
}

function renderLogs(history) {
    const mini = document.getElementById('logs');
    const full = document.getElementById('full-logs');

    if (mini) {
        mini.innerHTML = history.slice(-30).reverse().map(item =>
            `<div class="log-row ${logClass(item)}">[${escapeHtml(item.timestamp || '--:--:--')}] ${escapeHtml(item.side || '?')}: ${escapeHtml(item.reason || item.status || '')}</div>`
        ).join('');
    }

    if (full) {
        full.innerHTML = history.slice().reverse().map(item =>
            `<div class="log-row ${logClass(item)}">[${escapeHtml(item.timestamp || '--:--:--')}] <strong>${escapeHtml(item.side || '?')}</strong> · ${escapeHtml(item.reason || item.status || '')}</div>`
        ).join('');
    }
}

function showToast(message) {
    let container = document.getElementById('toast-container');
    if (!container) {
        container = document.createElement('div');
        container.id = 'toast-container';
        container.className = 'toast-container';
        document.body.appendChild(container);
    }

    const toast = document.createElement('div');
    toast.className = 'toast';
    toast.textContent = message;
    container.appendChild(toast);

    setTimeout(() => toast.classList.add('fade'), 3400);
    setTimeout(() => toast.remove(), 3900);
}

function maybeNotifyNewTrade(history) {
    if (history.length <= lastTradeLen) return;

    const latest = history[history.length - 1];
    lastTradeLen = history.length;
    if (!latest || latest.status !== 'OPEN') return;

    const key = `${latest.timestamp}-${latest.market_id || latest.instrument || ''}-${latest.side}`;
    if (key === lastToastKey) return;

    lastToastKey = key;
    showToast(`${latest.side} · ${latest.market_title || latest.market_id || latest.instrument || 'Live signal'}`);
    document.getElementById('tradeSound')?.play().catch(() => {});
}

function renderStudyChart(history) {
    const lastStudy = [...history].reverse().find(item => Array.isArray(item.study_points) && item.study_points.length > 0);
    if (!lastStudy) {
        updateChartMeta(`${activeSymbol} @ ${activeExchange}`, 0, 0, 'Trend: awaiting data', `Source: ${activeExchange} ${activeTimeframe}`);
        return;
    }

    renderMarketChart(lastStudy.study_points, history);
    const first = Number(lastStudy.study_points[0]?.c ?? lastStudy.study_points[0]?.close ?? 0);
    const last = Number(lastStudy.study_points[lastStudy.study_points.length - 1]?.c ?? lastStudy.study_points[lastStudy.study_points.length - 1]?.close ?? 0);
    const trend = last >= first ? 'Trend: ▲ Bullish structure' : 'Trend: ▼ Bearish structure';
    updateChartMeta(
        lastStudy.market_title || lastStudy.market_id || 'Study market',
        lastStudy.confidence || 0,
        lastStudy.kelly_fraction || 0,
        trend,
        `Source: ${lastStudy.data_source || lastStudy.evidence_quality || 'study feed'}`
    );
}

function renderDashboard(data) {
    window._liveData = data;

    const summary = data.summary || {};
    const history = Array.isArray(data.history) ? data.history : [];
    const initial = Number(summary.initial_capital || 1000);
    const balance = Number(summary.current_balance || initial);
    const openTrades = history.filter(item => item.status === 'OPEN');
    const roi = ((balance - initial) / initial) * 100;

    document.getElementById('balance').textContent = fmt.usd(balance);
    document.getElementById('active-trades').textContent = openTrades.length;
    document.getElementById('total-trades').textContent = history.length;

    const roiEl = document.getElementById('roi');
    roiEl.textContent = fmt.pct(roi);
    setColour(roiEl, roi);

    renderEquityChart(buildEquitySeries(history, initial));
    renderPositions(openTrades);
    renderLogs(history);
    maybeNotifyNewTrade(history);

    const profits = Number(summary.total_profit || history.reduce((sum, item) => sum + Math.max(Number(item.realized_pnl || 0), 0), 0));
    const losses = Math.abs(Number(summary.total_loss || history.reduce((sum, item) => sum + Math.min(Number(item.realized_pnl || 0), 0), 0)));
    document.getElementById('gross-pnl').textContent = `Profit: ${fmt.usd(profits)} · Loss: ${fmt.usd(losses)}`;
    renderPnlChart(profits, losses);

    if (chartMode !== 'live' || !liveChartReady) {
        renderStudyChart(history);
    }
}

async function readDashboardData() {
    try {
        const response = await fetch(`data.json?_=${Date.now()}`);
        if (!response.ok) {
            throw new Error(`HTTP ${response.status}`);
        }
        return await response.json();
    } catch (error) {
        if (window._liveData) {
            return window._liveData;
        }
        throw error;
    }
}

async function updateDashboard() {
    try {
        renderDashboard(await readDashboardData());
    } catch (error) {
        console.error('dashboard refresh error', error);
    }
}

async function fetchCandles(exchange, symbol, timeframe, limit = 240) {
    activeExchange = exchange;
    activeSymbol = symbol;
    activeTimeframe = timeframe;

    try {
        const query = new URLSearchParams({
            exchange,
            symbol,
            timeframe,
            limit: String(limit),
        });
        const response = await fetch(`/ohlc?${query.toString()}`);
        const payload = await response.json();

        if (payload.error) {
            throw new Error(payload.error);
        }
        if (!Array.isArray(payload.series) || !payload.series.length) {
            throw new Error('No OHLC data returned');
        }

        chartMode = 'live';
        liveChartReady = true;
        renderMarketChart(payload.series, window._liveData?.history || []);

        const first = Number(payload.series[0]?.close || 0);
        const last = Number(payload.series[payload.series.length - 1]?.close || 0);
        const trend = last >= first ? 'Trend: ▲ Live buyers in control' : 'Trend: ▼ Live sellers in control';
        updateChartMeta(`${symbol} @ ${exchange}`, 0, 0, trend, `Source: ${exchange} ${timeframe} candles`);
        await fetchAndRenderOrderbook(exchange, symbol);
    } catch (error) {
        chartMode = 'study';
        liveChartReady = false;
        showToast(`Live feed unavailable for ${symbol}. Falling back to study chart.`);
        console.error('fetchCandles error', error);
        if (window._liveData) {
            renderStudyChart(window._liveData.history || []);
        }
    }
}

async function fetchAndRenderOrderbook(exchange = 'binance', symbol = 'BTC/USDT') {
    const container = document.getElementById('orderbook-rows');
    if (!container) return;

    const title = document.getElementById('orderbook-title');
    if (title) {
        title.textContent = `${symbol} order book`;
    }

    try {
        const query = new URLSearchParams({ exchange, symbol });
        const response = await fetch(`/orderbook?${query.toString()}`);
        const payload = await response.json();

        if (payload.error) {
            throw new Error(payload.error);
        }

        const bids = Array.isArray(payload.bids) ? payload.bids.slice(0, 8) : [];
        const asks = Array.isArray(payload.asks) ? payload.asks.slice(0, 8) : [];
        const depth = Math.max(bids.length, asks.length);

        let html = '<div class="orderbook-header"><span>Bids</span><span>Asks</span></div><div class="orderbook-grid">';
        html += '<div class="orderbook-side">';
        for (let index = 0; index < depth; index += 1) {
            const bid = bids[index];
            html += `<div class="orderbook-row bid"><span>${bid ? Number(bid.price).toFixed(4) : '-'}</span><span>${bid ? Number(bid.size).toFixed(4) : '-'}</span></div>`;
        }
        html += '</div><div class="orderbook-side">';
        for (let index = 0; index < depth; index += 1) {
            const ask = asks[index];
            html += `<div class="orderbook-row ask"><span>${ask ? Number(ask.price).toFixed(4) : '-'}</span><span>${ask ? Number(ask.size).toFixed(4) : '-'}</span></div>`;
        }
        html += '</div></div>';
        container.innerHTML = html;
    } catch (error) {
        container.innerHTML = '<div class="orderbook-empty">Order book unavailable. Start the dashboard server for live exchange depth.</div>';
        console.error('orderbook fetch error', error);
    }
}

function connectSocket() {
    try {
        const socket = io('http://localhost:8001');
        socket.on('update', data => renderDashboard(data));
        socket.on('connect_error', () => console.log('Socket unavailable, using polling only'));
    } catch (error) {
        console.log('Socket.IO unavailable, using polling');
    }
}

function bindUi() {
    const metaRow = document.getElementById('chart-meta');
    if (metaRow && !document.getElementById('meta-source')) {
        const source = document.createElement('span');
        source.className = 'meta-item';
        source.id = 'meta-source';
        source.textContent = 'Source: live exchange';
        metaRow.appendChild(source);
    }

    document.getElementById('btn-fetch')?.addEventListener('click', () => {
        const exchange = document.getElementById('select-exchange')?.value || 'binance';
        const symbol = document.getElementById('input-symbol')?.value || 'BTC/USDT';
        const timeframe = document.getElementById('select-timeframe')?.value || '1m';
        fetchCandles(exchange, symbol, timeframe, 240);
    });

    document.getElementById('btn-continuous')?.addEventListener('click', () => {
        showToast('Run the demo loop with: $env:RUN_CONTINUOUSLY=1; .\\.venv\\Scripts\\python.exe -u demo_runner.py');
    });
}

bindUi();
connectSocket();
updateDashboard();
setInterval(updateDashboard, 5000);
setInterval(() => fetchAndRenderOrderbook(activeExchange, activeSymbol), 5000);

window.addEventListener('load', () => {
    fetchCandles(activeExchange, activeSymbol, activeTimeframe, 240);
});
