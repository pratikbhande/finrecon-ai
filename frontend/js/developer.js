const Developer = {
    init() {
        this.bindTabs();
        this.bindRefreshButtons();
        this.bindEvalControls();
        this.loadTraces();
        this.loadCost();
    },

    bindTabs() {
        document.querySelectorAll('.dev-tab').forEach(tab => {
            tab.addEventListener('click', () => {
                document.querySelectorAll('.dev-tab').forEach(t => t.classList.remove('active'));
                document.querySelectorAll('.dev-panel').forEach(p => p.classList.remove('active'));
                tab.classList.add('active');
                const panel = document.getElementById(tab.dataset.tab + '-panel');
                if (panel) panel.classList.add('active');

                const loaders = { traces: 'loadTraces', audit: 'loadAudit', cost: 'loadCost', eval: 'loadPastEvals' };
                const fn = loaders[tab.dataset.tab];
                if (fn) this[fn]();
            });
        });
    },

    bindRefreshButtons() {
        document.getElementById('refresh-traces').addEventListener('click', () => this.loadTraces());
        document.getElementById('refresh-audit').addEventListener('click', () => this.loadAudit());
        document.getElementById('refresh-cost').addEventListener('click', () => this.loadCost());
    },

    bindEvalControls() {
        document.getElementById('run-eval-btn').addEventListener('click', () => this.runEval());
        document.getElementById('refresh-eval').addEventListener('click', () => this.loadPastEvals());
    },

    async loadTraces() {
        try {
            const resp = await fetch('/api/traces?limit=50');
            const data = await resp.json();
            this.renderTraces(data.traces || data || []);
        } catch (err) {
            console.error('Failed to load traces:', err);
        }
    },

    renderTraces(traces) {
        const tbody = document.getElementById('traces-tbody');
        const empty = document.getElementById('traces-empty');
        const detail = document.getElementById('trace-detail');
        tbody.textContent = '';
        detail.textContent = '';
        detail.classList.add('hidden');

        if (!traces.length) {
            empty.classList.remove('hidden');
            return;
        }
        empty.classList.add('hidden');

        traces.forEach(t => {
            const tr = document.createElement('tr');
            tr.style.cursor = 'pointer';

            const cells = [
                { text: t.trace_id || '', cls: 'mono' },
                { text: t.exception_id || '' },
                { badge: t.final_status || t.status || '' },
                { text: (t.final_confidence || t.confidence_score || 0).toFixed(3), cls: 'mono' },
                { text: Components.formatTokens((t.total_input_tokens || 0) + (t.total_output_tokens || 0)) },
                { text: '$' + (t.total_cost_usd || 0).toFixed(4), cls: 'mono' },
                { text: t.created_at ? new Date(t.created_at).toLocaleString() : '' },
            ];

            cells.forEach(c => {
                const td = document.createElement('td');
                if (c.badge) {
                    td.appendChild(Components.createStatusBadge(c.badge));
                } else {
                    td.textContent = c.text;
                    if (c.cls) td.className = c.cls;
                }
                tr.appendChild(td);
            });

            tr.addEventListener('click', () => this.loadTraceDetail(t.trace_id));
            tbody.appendChild(tr);
        });
    },

    async loadTraceDetail(traceId) {
        try {
            const resp = await fetch('/api/traces/' + encodeURIComponent(traceId));
            const trace = await resp.json();
            const detail = document.getElementById('trace-detail');
            detail.textContent = '';
            detail.classList.remove('hidden');

            const header = document.createElement('div');
            header.style.display = 'flex';
            header.style.justifyContent = 'space-between';
            header.style.alignItems = 'center';
            header.style.marginBottom = '12px';

            const title = document.createElement('h3');
            title.textContent = 'Trace: ' + traceId;
            header.appendChild(title);

            const closeBtn = document.createElement('button');
            closeBtn.className = 'btn btn-secondary';
            closeBtn.textContent = 'Close';
            closeBtn.addEventListener('click', () => {
                detail.classList.add('hidden');
                detail.textContent = '';
            });
            header.appendChild(closeBtn);
            detail.appendChild(header);

            detail.appendChild(Components.createTraceDetail(trace));
        } catch (err) {
            console.error('Failed to load trace detail:', err);
        }
    },

    async loadAudit() {
        const riskFilter = document.getElementById('audit-risk-filter').value;
        const reviewerFilter = document.getElementById('audit-reviewer-filter').value;
        let url = '/api/audit?limit=50';
        if (riskFilter) url += '&risk_level=' + encodeURIComponent(riskFilter);
        if (reviewerFilter) url += '&reviewer=' + encodeURIComponent(reviewerFilter);

        try {
            const resp = await fetch(url);
            const entries = await resp.json();
            this.renderAudit(entries);
        } catch (err) {
            console.error('Failed to load audit:', err);
        }
    },

    renderAudit(entries) {
        const tbody = document.getElementById('audit-tbody');
        const empty = document.getElementById('audit-empty');
        tbody.textContent = '';

        if (!entries.length) {
            empty.classList.remove('hidden');
            return;
        }
        empty.classList.add('hidden');

        entries.forEach(e => {
            const tr = document.createElement('tr');
            const ai = e.ai_suggestion || {};
            const human = e.human_decision || {};

            const cells = [
                { text: String(e.id || '') },
                { text: e.exception_id || '' },
                { badge: human.action || ai.action || e.decision || '' },
                { badge: e.risk_level || '' },
                { text: e.reviewer || '' },
                { text: e.audit_summary || '' },
            ];

            cells.forEach(c => {
                const td = document.createElement('td');
                if (c.badge) {
                    td.appendChild(Components.createStatusBadge(c.badge));
                } else {
                    td.textContent = c.text;
                }
                tr.appendChild(td);
            });

            tbody.appendChild(tr);
        });
    },

    async runEval() {
        const version = document.getElementById('eval-version-select').value;
        const btn = document.getElementById('run-eval-btn');
        btn.disabled = true;
        btn.textContent = 'Running...';

        try {
            const resp = await fetch('/api/eval/run', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ prompt_version: version }),
            });
            const result = await resp.json();
            this.renderEvalResult(result);
        } catch (err) {
            console.error('Eval failed:', err);
            const empty = document.getElementById('eval-empty');
            empty.textContent = 'Evaluation failed: ' + err.message;
            empty.classList.remove('hidden');
        } finally {
            btn.disabled = false;
            btn.textContent = 'Run Benchmark';
        }
    },

    renderEvalResult(result) {
        const metricsRow = document.getElementById('eval-metrics');
        metricsRow.textContent = '';
        metricsRow.classList.remove('hidden');

        const metrics = [
            { label: 'Accuracy', value: ((result.accuracy || 0) * 100).toFixed(1) + '%', cls: '' },
            { label: 'Avg Confidence', value: (result.avg_confidence || 0).toFixed(3), cls: '' },
            { label: 'Total Cost', value: '$' + (result.total_cost || 0).toFixed(4), cls: '' },
            { label: 'Exceptions', value: String(result.total_exceptions || 0), cls: '' },
        ];

        metrics.forEach(m => {
            metricsRow.appendChild(Components.createMetricCard(m.label, m.value, m.cls));
        });

        const results = result.results || [];
        if (!results.length) return;

        const table = document.getElementById('eval-table');
        table.classList.remove('hidden');
        const tbody = document.getElementById('eval-tbody');
        tbody.textContent = '';
        document.getElementById('eval-empty').classList.add('hidden');

        results.forEach(r => {
            const tr = document.createElement('tr');
            const expected = r.expected_action || '-';
            const actual = r.action || '-';
            const match = expected === actual;

            const cells = [
                r.exception_id || '',
                expected,
                null,
                null,
                (r.confidence_score || 0).toFixed(3),
            ];

            cells.forEach((text, i) => {
                const td = document.createElement('td');
                if (i === 2) {
                    td.appendChild(Components.createStatusBadge(actual));
                } else if (i === 3) {
                    const matchSpan = document.createElement('span');
                    matchSpan.textContent = match ? '✓' : '✗';
                    matchSpan.style.color = match ? 'var(--accent-green)' : 'var(--accent-red)';
                    matchSpan.style.fontWeight = 'bold';
                    td.appendChild(matchSpan);
                } else {
                    td.textContent = text;
                    if (i === 4) td.className = 'mono';
                }
                tr.appendChild(td);
            });

            tbody.appendChild(tr);
        });
    },

    async loadPastEvals() {
        try {
            const resp = await fetch('/api/eval/results');
            const data = await resp.json();
            const container = document.getElementById('past-evals');
            container.textContent = '';

            if (!data.runs || !data.runs.length) {
                const p = document.createElement('p');
                p.className = 'empty-state';
                p.textContent = 'No past evaluation runs.';
                container.appendChild(p);
                return;
            }

            data.runs.forEach(run => {
                const card = document.createElement('div');
                card.className = 'card';
                card.style.marginTop = '12px';

                const header = document.createElement('div');
                header.className = 'card-header';
                const h3 = document.createElement('h3');
                h3.textContent = run.prompt_version + ' — ' + new Date(run.created_at).toLocaleString();
                header.appendChild(h3);
                card.appendChild(header);

                const body = document.createElement('div');
                body.className = 'card-body';
                const pre = document.createElement('pre');
                pre.style.fontSize = '12px';
                pre.style.color = 'var(--text-secondary)';
                const summary = run.summary || {};
                pre.textContent = JSON.stringify(summary, null, 2);
                body.appendChild(pre);
                card.appendChild(body);

                container.appendChild(card);
            });
        } catch (err) {
            console.error('Failed to load past evals:', err);
        }
    },

    async loadCost() {
        try {
            const resp = await fetch('/api/stats/cost');
            const data = await resp.json();
            this.renderCost(data);
        } catch (err) {
            console.error('Failed to load cost data:', err);
        }
    },

    renderCost(data) {
        const metricsRow = document.getElementById('cost-metrics');
        metricsRow.textContent = '';

        const metrics = [
            { label: 'Total Cost', value: '$' + (data.total_cost_usd || 0).toFixed(4), cls: '' },
            { label: 'Avg Cost/Exception', value: '$' + (data.avg_cost_per_exception || 0).toFixed(4), cls: '' },
            { label: 'Cache Savings', value: '$' + (data.cache_savings_usd || 0).toFixed(4), cls: 'success' },
            { label: 'Cache Hit Rate', value: ((data.cache_hit_rate || 0) * 100).toFixed(1) + '%', cls: '' },
        ];

        metrics.forEach(m => {
            metricsRow.appendChild(Components.createMetricCard(m.label, m.value, m.cls));
        });

        const tbody = document.getElementById('cost-tbody');
        const empty = document.getElementById('cost-empty');
        tbody.textContent = '';

        const breakdown = data.agent_breakdown || {};
        const agents = Object.entries(breakdown);

        if (!agents.length) {
            empty.classList.remove('hidden');
            return;
        }
        empty.classList.add('hidden');

        agents.forEach(([agent, stats]) => {
            const tr = document.createElement('tr');
            const modelShort = (stats.model || '').replace('claude-', '').replace(/-\d+$/, '');
            const cells = [
                agent,
                modelShort,
                Components.formatTokens(stats.input_tokens || 0),
                Components.formatTokens(stats.output_tokens || 0),
                String(stats.calls || 0),
                '$' + (stats.cost_usd || 0).toFixed(4),
                (stats.avg_latency_ms || 0).toFixed(0) + 'ms',
                Components.formatTokens(stats.cache_creation_tokens || 0),
                Components.formatTokens(stats.cache_read_tokens || 0),
            ];

            cells.forEach(text => {
                const td = document.createElement('td');
                td.textContent = text;
                tr.appendChild(td);
            });

            tbody.appendChild(tr);
        });
    },
};
