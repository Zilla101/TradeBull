/**
 * Phase H — Shadow MM analytics charts (Chart.js)
 * Polls /api/shadow/bundle and labels all views as simulated execution.
 */
(function () {
    'use strict';

    const POLL_MS = 5000;
    const charts = {};
    let pollTimer = null;
    let lastBundle = null;

    const COLORS = {
        green: '#0ecb81',
        red: '#f6465d',
        gold: '#f0b90b',
        blue: '#1890ff',
        muted: '#848e9c',
        grid: 'rgba(54,61,71,0.5)',
        text: '#848e9c',
    };

    function fmtUsd(v) {
        if (v == null || Number.isNaN(v)) return '—';
        const n = Number(v);
        const sign = n >= 0 ? '+' : '';
        return sign + '$' + n.toFixed(2);
    }

    function fmtPct(v) {
        if (v == null || Number.isNaN(v)) return '—';
        return (Number(v) * 100).toFixed(1) + '%';
    }

    function fmtMs(v) {
        if (v == null || Number.isNaN(v)) return '—';
        return Number(v).toFixed(0) + ' ms';
    }

    function baseOptions(yTitle) {
        return {
            responsive: true,
            maintainAspectRatio: false,
            animation: { duration: 250 },
            plugins: {
                legend: {
                    labels: { color: COLORS.text, boxWidth: 10, font: { size: 11 } },
                },
            },
            scales: {
                x: {
                    ticks: { color: COLORS.text, maxTicksLimit: 8, font: { size: 10 } },
                    grid: { color: COLORS.grid },
                },
                y: {
                    ticks: { color: COLORS.text, font: { size: 10 } },
                    grid: { color: COLORS.grid },
                    title: yTitle
                        ? { display: true, text: yTitle, color: COLORS.text, font: { size: 10 } }
                        : undefined,
                },
            },
        };
    }

    function upsertChart(id, config) {
        const canvas = document.getElementById(id);
        if (!canvas || typeof Chart === 'undefined') return null;
        if (charts[id]) {
            charts[id].data = config.data;
            charts[id].options = config.options || charts[id].options;
            charts[id].update('none');
            return charts[id];
        }
        charts[id] = new Chart(canvas.getContext('2d'), config);
        return charts[id];
    }

    function setKpis(summary) {
        const m = (summary && summary.metrics) || {};
        const netEl = document.getElementById('sh-net-pnl');
        if (netEl) {
            netEl.textContent = fmtUsd(m.net_pnl);
            netEl.className = 'stat-value ' + ((m.net_pnl || 0) >= 0 ? 'positive' : 'negative');
        }
        const fr = document.getElementById('sh-fill-rate');
        if (fr) fr.textContent = m.fill_rate == null ? '—' : fmtPct(m.fill_rate);
        const dd = document.getElementById('sh-max-dd');
        if (dd) dd.textContent = m.max_drawdown == null ? '—' : fmtPct(m.max_drawdown);
        const p95 = document.getElementById('sh-lat-p95');
        if (p95) p95.textContent = fmtMs(m.latency_p95_ms);
        const wr = document.getElementById('sh-win-rate');
        if (wr) wr.textContent = m.win_rate == null ? '—' : fmtPct(m.win_rate);
        const sh = document.getElementById('sh-sharpe');
        if (sh) sh.textContent = m.sharpe == null ? '—' : Number(m.sharpe).toFixed(2);

        const db = document.getElementById('shadow-db-status');
        if (db) {
            const ok = summary && summary.db_exists;
            db.textContent = ok ? 'DB: ready' : 'DB: empty — run seed_shadow_demo.py';
            db.className = 'badge ' + (ok ? 'neutral' : '');
        }
        const disc = document.getElementById('shadow-disclaimer');
        if (disc && summary && summary.disclaimer) {
            disc.textContent = summary.disclaimer;
        }
    }

    function renderPnl(pnl) {
        const pts = (pnl && pnl.points) || [];
        const labels = pts.map((_, i) => i + 1);
        const net = pts.map((p) => p.cumulative_net);
        const theo = [];
        let t = 0;
        pts.forEach((p) => {
            t += p.theoretical_pnl || 0;
            theo.push(t);
        });
        upsertChart('shPnlChart', {
            type: 'line',
            data: {
                labels,
                datasets: [
                    {
                        label: 'Net (exec-aware)',
                        data: net,
                        borderColor: COLORS.green,
                        backgroundColor: 'rgba(14,203,129,0.08)',
                        fill: true,
                        tension: 0.2,
                        pointRadius: 0,
                    },
                    {
                        label: 'Theoretical',
                        data: theo,
                        borderColor: COLORS.gold,
                        borderDash: [4, 4],
                        fill: false,
                        tension: 0.2,
                        pointRadius: 0,
                    },
                ],
            },
            options: baseOptions('USD'),
        });
    }

    function renderDrawdown(pnl) {
        const dd = (pnl && pnl.drawdown_curve) || [];
        const labels = dd.map((_, i) => i + 1);
        upsertChart('shDdChart', {
            type: 'line',
            data: {
                labels,
                datasets: [
                    {
                        label: 'Drawdown',
                        data: dd.map((x) => x * 100),
                        borderColor: COLORS.red,
                        backgroundColor: 'rgba(246,70,93,0.12)',
                        fill: true,
                        tension: 0.2,
                        pointRadius: 0,
                    },
                ],
            },
            options: baseOptions('%'),
        });
    }

    function renderFillRate(fr) {
        const pts = (fr && fr.points) || [];
        upsertChart('shFillRateChart', {
            type: 'line',
            data: {
                labels: pts.map((p) => p.n),
                datasets: [
                    {
                        label: 'Fill rate',
                        data: pts.map((p) => (p.fill_rate || 0) * 100),
                        borderColor: COLORS.blue,
                        backgroundColor: 'rgba(24,144,255,0.1)',
                        fill: true,
                        tension: 0.25,
                        pointRadius: 0,
                    },
                ],
            },
            options: baseOptions('%'),
        });
    }

    function renderLatency(lat) {
        const bins = (lat && lat.bins) || [];
        const counts = (lat && lat.counts) || [];
        upsertChart('shLatencyChart', {
            type: 'bar',
            data: {
                labels: bins.map((b) => Number(b).toFixed(0)),
                datasets: [
                    {
                        label: 'Events',
                        data: counts,
                        backgroundColor: 'rgba(240,185,11,0.55)',
                        borderColor: COLORS.gold,
                        borderWidth: 1,
                    },
                ],
            },
            options: baseOptions('count'),
        });
    }

    function renderSlip(slip) {
        const bins = (slip && slip.bins) || [];
        const counts = (slip && slip.counts) || [];
        upsertChart('shSlipChart', {
            type: 'bar',
            data: {
                labels: bins.map((b) => Number(b).toFixed(1)),
                datasets: [
                    {
                        label: 'Fills',
                        data: counts,
                        backgroundColor: 'rgba(24,144,255,0.45)',
                        borderColor: COLORS.blue,
                        borderWidth: 1,
                    },
                ],
            },
            options: baseOptions('count'),
        });
    }

    function renderWinLoss(wl) {
        upsertChart('shWinLossChart', {
            type: 'doughnut',
            data: {
                labels: ['Wins', 'Losses'],
                datasets: [
                    {
                        data: [wl.wins || 0, wl.losses || 0],
                        backgroundColor: [COLORS.green, COLORS.red],
                        borderWidth: 0,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { labels: { color: COLORS.text } },
                },
            },
        });
    }

    function renderExposure(pos) {
        const exp = (pos && pos.exposure_by_market) || [];
        upsertChart('shExposureChart', {
            type: 'bar',
            data: {
                labels: exp.map((e) => (e.market_id || '').slice(0, 16)),
                datasets: [
                    {
                        label: 'Notional $',
                        data: exp.map((e) => e.notional_usd || 0),
                        backgroundColor: 'rgba(14,203,129,0.45)',
                        borderColor: COLORS.green,
                        borderWidth: 1,
                    },
                ],
            },
            options: baseOptions('USD'),
        });
    }

    function renderHeatmap(hm) {
        // Chart.js has no native heatmap — render as grouped bars by depth bucket
        const matrix = (hm && hm.matrix) || [];
        const xLabels = (hm && hm.x_labels) || [];
        const yLabels = (hm && hm.y_labels) || [];
        const datasets = yLabels.map((y, yi) => ({
            label: y,
            data: (matrix[yi] || []).map((v) => (v || 0) * 100),
            backgroundColor:
                yi === 0
                    ? 'rgba(246,70,93,0.55)'
                    : yi === 1
                      ? 'rgba(240,185,11,0.55)'
                      : 'rgba(14,203,129,0.55)',
        }));
        upsertChart('shHeatmapChart', {
            type: 'bar',
            data: { labels: xLabels, datasets },
            options: baseOptions('fill %'),
        });
    }

    function renderTables(bundle) {
        const fillsBody = document.getElementById('sh-fills-body');
        if (fillsBody) {
            const rows = (bundle.fills && bundle.fills.rows) || [];
            fillsBody.innerHTML = rows
                .slice(0, 20)
                .map((r) => {
                    return `<tr>
                        <td>${r.side || ''}</td>
                        <td>${r.fill_price != null ? Number(r.fill_price).toFixed(3) : '—'}</td>
                        <td>${r.fill_size != null ? Number(r.fill_size).toFixed(2) : '—'}</td>
                        <td>${r.slip_bps != null ? Number(r.slip_bps).toFixed(1) : '—'}</td>
                        <td>${r.adverse_bps != null ? Number(r.adverse_bps).toFixed(1) : '—'}</td>
                        <td>${r.liquidity || ''}</td>
                        <td>${r.fee_usd != null ? Number(r.fee_usd).toFixed(3) : '—'}</td>
                    </tr>`;
                })
                .join('');
            if (!rows.length) {
                fillsBody.innerHTML =
                    '<tr><td colspan="7" style="color:var(--text-muted)">No shadow fills yet. Run: python seed_shadow_demo.py</td></tr>';
            }
        }

        const posBody = document.getElementById('sh-pos-body');
        const posCount = document.getElementById('sh-pos-count');
        if (posBody) {
            const rows = (bundle.positions && bundle.positions.rows) || [];
            if (posCount) posCount.textContent = String(rows.length);
            posBody.innerHTML = rows
                .map((r) => {
                    return `<tr>
                        <td>${(r.market_id || '').slice(0, 18)}</td>
                        <td>${r.side || ''}</td>
                        <td>${Number(r.qty || 0).toFixed(2)}</td>
                        <td>${r.avg_price != null ? Number(r.avg_price).toFixed(3) : '—'}</td>
                        <td>${r.mark_price != null ? Number(r.mark_price).toFixed(3) : '—'}</td>
                        <td>${r.notional_usd != null ? Number(r.notional_usd).toFixed(2) : '—'}</td>
                    </tr>`;
                })
                .join('');
            if (!rows.length) {
                posBody.innerHTML =
                    '<tr><td colspan="6" style="color:var(--text-muted)">No open positions in shadow ledger</td></tr>';
            }
        }
    }

    async function refresh() {
        try {
            const res = await fetch('/api/shadow/bundle', { cache: 'no-store' });
            if (!res.ok) throw new Error('HTTP ' + res.status);
            const bundle = await res.json();
            lastBundle = bundle;
            setKpis(bundle.summary || {});
            renderPnl(bundle.pnl);
            renderDrawdown(bundle.pnl);
            renderFillRate(bundle.fill_rate);
            renderLatency(bundle.latency);
            renderSlip(bundle.slippage);
            renderWinLoss(bundle.win_loss || {});
            renderExposure(bundle.positions);
            renderHeatmap(bundle.heatmap);
            renderTables(bundle);
        } catch (err) {
            const db = document.getElementById('shadow-db-status');
            if (db) db.textContent = 'API offline — start dashboard_server.py';
            console.warn('shadow refresh failed', err);
        }
    }

    function startPolling() {
        if (pollTimer) clearInterval(pollTimer);
        refresh();
        pollTimer = setInterval(refresh, POLL_MS);
    }

    function onReady() {
        const btn = document.getElementById('btn-shadow-refresh');
        if (btn) btn.addEventListener('click', refresh);

        // Hook tab switch if present
        const orig = window.switchTab;
        if (typeof orig === 'function') {
            window.switchTab = function (name, linkEl) {
                orig(name, linkEl);
                if (name === 'shadow') refresh();
            };
        }

        // If shadow tab is visible at load
        const tab = document.getElementById('tab-shadow');
        if (tab && tab.classList.contains('active')) startPolling();
        else {
            // still warm cache
            setTimeout(refresh, 800);
            pollTimer = setInterval(refresh, POLL_MS);
        }
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', onReady);
    } else {
        onReady();
    }

    window.TradeBullShadowCharts = { refresh, getLastBundle: () => lastBundle };
})();
