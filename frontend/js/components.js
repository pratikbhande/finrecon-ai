const Components = {
    STEPS: [
        { num: 1, label: 'Classify', agent: 'orchestrator' },
        { num: 2, label: 'Resolve', agent: 'resolver' },
        { num: 3, label: 'Confidence', agent: 'confidence' },
        { num: 4, label: 'HITL Gate', agent: 'hitl_gate' },
        { num: 5, label: 'Human Review', agent: 'human_review' },
        { num: 6, label: 'Audit', agent: 'auditor' },
    ],

    createPipelineStepper() {
        const fragment = document.createDocumentFragment();
        this.STEPS.forEach((s, i) => {
            const step = document.createElement('div');
            step.className = 'step';
            step.id = `step-${s.num}`;
            const dot = document.createElement('div');
            dot.className = 'step-dot';
            dot.textContent = s.num;
            const label = document.createElement('div');
            label.className = 'step-label';
            label.textContent = s.label;
            step.appendChild(dot);
            step.appendChild(label);
            fragment.appendChild(step);
            if (i < this.STEPS.length - 1) {
                const conn = document.createElement('div');
                conn.className = 'step-connector';
                conn.id = `conn-${s.num}`;
                fragment.appendChild(conn);
            }
        });
        return fragment;
    },

    updateStepperStatus(stepNum, status) {
        const step = document.getElementById(`step-${stepNum}`);
        if (!step) return;
        step.className = `step ${status}`;
        if (status === 'done' && stepNum < 6) {
            const conn = document.getElementById(`conn-${stepNum}`);
            if (conn) conn.className = 'step-connector done';
        }
    },

    createConfidenceBars(factors) {
        const container = document.createElement('div');
        container.className = 'confidence-bars';
        const weights = { evidence_quality: 0.25, pattern_match: 0.20, rule_compliance: 0.25, historical_precedent: 0.15, data_completeness: 0.15 };
        for (const [name, data] of Object.entries(factors)) {
            const row = document.createElement('div');
            row.className = 'confidence-bar-row';
            const score = typeof data === 'object' ? (data.score || 0) : data;
            const reason = typeof data === 'object' ? (data.reason || '') : '';
            const pct = Math.round(score * 100);
            const colorClass = score >= 0.8 ? 'high' : score >= 0.6 ? 'medium' : 'low';
            const displayName = name.replace(/_/g, ' ');

            const labelEl = document.createElement('span');
            labelEl.className = 'confidence-bar-label';
            labelEl.title = reason;
            labelEl.textContent = `${displayName} (${(weights[name] || 0) * 100}%)`;

            const track = document.createElement('div');
            track.className = 'confidence-bar-track';
            const fill = document.createElement('div');
            fill.className = `confidence-bar-fill ${colorClass}`;
            fill.style.width = `${pct}%`;
            track.appendChild(fill);

            const scoreEl = document.createElement('span');
            scoreEl.className = 'confidence-bar-score';
            scoreEl.textContent = score.toFixed(2);

            row.appendChild(labelEl);
            row.appendChild(track);
            row.appendChild(scoreEl);
            container.appendChild(row);
        }
        return container;
    },

    createStatusBadge(status) {
        const badge = document.createElement('span');
        badge.className = 'badge';
        const map = {
            auto_approved: 'badge-green', human_approved: 'badge-blue',
            human_overridden: 'badge-yellow', pending_review: 'badge-yellow',
            manual_review: 'badge-red', escalated: 'badge-red',
            approve_match: 'badge-green', adjust_amount: 'badge-yellow',
            escalate: 'badge-red', reject: 'badge-red',
            low: 'badge-green', medium: 'badge-yellow', high: 'badge-red',
        };
        badge.classList.add(map[status] || 'badge-blue');
        badge.textContent = (status || 'unknown').replace(/_/g, ' ');
        return badge;
    },

    createResolutionCard(result) {
        const card = document.createElement('div');
        card.className = 'resolution-card fade-in';
        const res = result.resolution || result;

        const fields = [
            { label: 'Action', value: null, badge: res.action },
            { label: 'Confidence', value: (res.confidence_score || 0).toFixed(3), mono: true },
            { label: 'Status', value: null, badge: res.status },
            { label: 'Approved By', value: res.approved_by || 'N/A' },
            { label: 'Reasoning', value: res.reasoning || '', fullWidth: true },
            { label: 'Tools Used', value: (res.tools_consulted || []).join(', ') || 'None', mono: true },
            { label: 'Agent Rounds', value: String(res.agent_rounds || 0), mono: true },
            { label: 'Total Cost', value: `$${(result.total_cost_usd || 0).toFixed(4)}`, mono: true },
            { label: 'Trace ID', value: result.trace_id || '', mono: true },
        ];

        fields.forEach(f => {
            const div = document.createElement('div');
            div.className = `resolution-field${f.fullWidth ? ' full-width' : ''}`;
            const lbl = document.createElement('span');
            lbl.className = 'field-label';
            lbl.textContent = f.label;
            div.appendChild(lbl);
            const val = document.createElement('span');
            val.className = `field-value${f.mono ? ' mono' : ''}`;
            if (f.badge) {
                val.appendChild(this.createStatusBadge(f.badge));
            } else {
                val.textContent = f.value;
            }
            div.appendChild(val);
            card.appendChild(div);
        });

        if (res.evidence && res.evidence.length) {
            const evDiv = document.createElement('div');
            evDiv.className = 'resolution-field full-width';
            const evLbl = document.createElement('span');
            evLbl.className = 'field-label';
            evLbl.textContent = 'Evidence';
            evDiv.appendChild(evLbl);
            const ul = document.createElement('ul');
            ul.className = 'evidence-list';
            res.evidence.forEach(e => {
                const li = document.createElement('li');
                li.textContent = e;
                ul.appendChild(li);
            });
            evDiv.appendChild(ul);
            card.appendChild(evDiv);
        }

        const resCbFactors = result.confidence_breakdown
            ? (result.confidence_breakdown.factors || result.confidence_breakdown)
            : null;
        if (resCbFactors && typeof resCbFactors === 'object' && Object.keys(resCbFactors).length) {
            const cbDiv = document.createElement('div');
            cbDiv.className = 'resolution-field full-width';
            const cbLbl = document.createElement('span');
            cbLbl.className = 'field-label';
            cbLbl.textContent = 'Confidence Breakdown';
            cbDiv.appendChild(cbLbl);
            cbDiv.appendChild(this.createConfidenceBars(resCbFactors));
            card.appendChild(cbDiv);
        }
        return card;
    },

    createHITLReviewCard(data, onDecision) {
        const card = document.createElement('div');
        card.className = 'hitl-card fade-in';
        const exc = data.exception || {};
        const ai = data.ai_suggestion || {};

        const title = document.createElement('h3');
        title.textContent = `Exception: ${exc.id || ''}`;
        card.appendChild(title);

        const details = [
            `Invoice: ${exc.invoice_id || ''} — ${exc.currency || 'INR'} ${this.formatCurrency(exc.invoice_amount)}`,
            `Payment: ${exc.transaction_ref || ''} — ${exc.currency || 'INR'} ${this.formatCurrency(exc.payment_amount)}`,
            `Vendor: ${exc.vendor_name || ''} (${exc.vendor_id || ''})`,
        ];
        details.forEach(d => {
            const p = document.createElement('p');
            p.textContent = d;
            card.appendChild(p);
        });

        const hr = document.createElement('hr');
        hr.style.borderColor = 'var(--border)';
        hr.style.margin = '12px 0';
        card.appendChild(hr);

        const h4 = document.createElement('h4');
        h4.textContent = 'AI Suggestion';
        card.appendChild(h4);

        const actionP = document.createElement('p');
        const actionStrong = document.createElement('strong');
        actionStrong.textContent = 'Action: ';
        actionP.appendChild(actionStrong);
        actionP.appendChild(this.createStatusBadge(ai.action));
        card.appendChild(actionP);

        const confP = document.createElement('p');
        confP.textContent = `Confidence: ${(ai.confidence_score || 0).toFixed(3)}`;
        card.appendChild(confP);

        const reasonP = document.createElement('p');
        reasonP.textContent = `Reasoning: ${ai.reasoning || ''}`;
        card.appendChild(reasonP);

        const cbFactors = data.confidence_breakdown
            ? (data.confidence_breakdown.factors || data.confidence_breakdown)
            : null;
        if (cbFactors && typeof cbFactors === 'object' && Object.keys(cbFactors).length) {
            card.appendChild(this.createConfidenceBars(cbFactors));
        }

        const actions = document.createElement('div');
        actions.className = 'hitl-actions';

        const approveBtn = document.createElement('button');
        approveBtn.className = 'btn btn-success';
        approveBtn.textContent = 'Approve';
        approveBtn.addEventListener('click', () => onDecision({ decision: 'approved', action: ai.action, notes: '' }));

        const overrideBtn = document.createElement('button');
        overrideBtn.className = 'btn btn-warning';
        overrideBtn.textContent = 'Override';

        const escalateBtn = document.createElement('button');
        escalateBtn.className = 'btn btn-danger';
        escalateBtn.textContent = 'Escalate';
        escalateBtn.addEventListener('click', () => onDecision({ decision: 'escalated', action: 'escalate', notes: '' }));

        actions.appendChild(approveBtn);
        actions.appendChild(overrideBtn);
        actions.appendChild(escalateBtn);
        card.appendChild(actions);

        const overrideSection = document.createElement('div');
        overrideSection.className = 'hitl-override-section';

        const selLabel = document.createElement('label');
        selLabel.textContent = 'Override Action:';
        overrideSection.appendChild(selLabel);

        const select = document.createElement('select');
        select.id = 'hitl-override-action';
        ['approve_match', 'adjust_amount', 'reject', 'escalate'].forEach(a => {
            const opt = document.createElement('option');
            opt.value = a;
            opt.textContent = a.replace(/_/g, ' ');
            select.appendChild(opt);
        });
        overrideSection.appendChild(select);

        const notes = document.createElement('textarea');
        notes.className = 'hitl-notes';
        notes.id = 'hitl-notes';
        notes.placeholder = 'Notes (optional)...';
        overrideSection.appendChild(notes);

        const submitBtn = document.createElement('button');
        submitBtn.className = 'btn btn-primary';
        submitBtn.style.marginTop = '8px';
        submitBtn.textContent = 'Submit Override';
        submitBtn.addEventListener('click', () => {
            onDecision({ decision: 'overridden', action: select.value, notes: notes.value });
        });
        overrideSection.appendChild(submitBtn);
        card.appendChild(overrideSection);

        overrideBtn.addEventListener('click', () => overrideSection.classList.add('visible'));

        return card;
    },

    createTraceDetail(trace) {
        const container = document.createElement('div');
        container.className = 'trace-detail fade-in';
        const steps = trace.steps || [];
        steps.forEach(step => {
            const div = document.createElement('div');
            const statusClass = step.error ? (step.is_fallback ? 'fallback' : 'error') : 'done';
            div.className = `trace-step ${statusClass}`;

            const header = document.createElement('div');
            header.className = 'trace-step-header';
            const agentName = document.createElement('span');
            agentName.className = 'agent-name';
            agentName.textContent = step.agent_name;
            header.appendChild(agentName);
            if (step.model) {
                const modelTag = document.createElement('span');
                modelTag.className = 'model-tag';
                modelTag.textContent = step.model;
                header.appendChild(modelTag);
            }
            if (step.request_id) {
                const reqTag = document.createElement('span');
                reqTag.className = 'model-tag';
                reqTag.textContent = step.request_id;
                header.appendChild(reqTag);
            }
            div.appendChild(header);

            const meta = document.createElement('div');
            meta.className = 'trace-step-meta';
            const tokSpan = document.createElement('span');
            tokSpan.textContent = `Tokens: ${this.formatTokens(step.input_tokens || 0)}in / ${this.formatTokens(step.output_tokens || 0)}out`;
            meta.appendChild(tokSpan);
            if (step.cost_usd != null) {
                const costSpan = document.createElement('span');
                costSpan.textContent = `Cost: $${step.cost_usd.toFixed(6)}`;
                meta.appendChild(costSpan);
            }
            const latSpan = document.createElement('span');
            latSpan.textContent = `Latency: ${step.latency_ms || 0}ms`;
            meta.appendChild(latSpan);
            if (step.cache_read_tokens || step.cache_creation_tokens) {
                const cacheSpan = document.createElement('span');
                const parts = [];
                if (step.cache_creation_tokens) parts.push(`${this.formatTokens(step.cache_creation_tokens)} written`);
                if (step.cache_read_tokens) parts.push(`${this.formatTokens(step.cache_read_tokens)} read`);
                cacheSpan.textContent = `Cache: ${parts.join(' / ')}`;
                meta.appendChild(cacheSpan);
            }
            div.appendChild(meta);

            if (step.thinking_text) {
                const thinkHdr = document.createElement('div');
                thinkHdr.className = 'collapsible-header';
                thinkHdr.textContent = 'Thinking';
                const thinkBody = document.createElement('div');
                thinkBody.className = 'collapsible-body';
                const pre = document.createElement('div');
                pre.className = 'thinking-block';
                pre.textContent = step.thinking_text;
                thinkBody.appendChild(pre);
                thinkHdr.addEventListener('click', () => {
                    thinkHdr.classList.toggle('expanded');
                    thinkBody.classList.toggle('expanded');
                });
                div.appendChild(thinkHdr);
                div.appendChild(thinkBody);
            }

            if (step.tool_calls && step.tool_calls.length) {
                const tcList = document.createElement('div');
                tcList.className = 'tool-call-list';
                step.tool_calls.forEach(tc => {
                    const item = document.createElement('div');
                    item.className = 'tool-call-item';
                    const toolName = document.createElement('span');
                    toolName.className = 'tool-name';
                    toolName.textContent = tc.tool;
                    item.appendChild(toolName);
                    const latency = document.createElement('span');
                    latency.style.color = 'var(--text-muted)';
                    latency.textContent = ` ${tc.latency_ms || 0}ms`;
                    item.appendChild(latency);
                    tcList.appendChild(item);
                });
                div.appendChild(tcList);
            }

            if (step.pii_fields_redacted && step.pii_fields_redacted.length) {
                const piiDiv = document.createElement('div');
                piiDiv.style.margin = '4px 0';
                step.pii_fields_redacted.forEach(f => {
                    const tag = document.createElement('span');
                    tag.className = 'pii-tag';
                    tag.textContent = f;
                    piiDiv.appendChild(tag);
                });
                div.appendChild(piiDiv);
            }

            if (step.error) {
                const errDiv = document.createElement('div');
                errDiv.className = 'error-message';
                errDiv.textContent = step.error + (step.fallback_reason ? ` (${step.fallback_reason})` : '');
                div.appendChild(errDiv);
            }

            container.appendChild(div);
        });
        return container;
    },

    createMetricCard(label, value, colorClass) {
        const card = document.createElement('div');
        card.className = 'metric-card';
        const lbl = document.createElement('div');
        lbl.className = 'metric-label';
        lbl.textContent = label;
        const val = document.createElement('div');
        val.className = `metric-value ${colorClass || ''}`;
        val.textContent = value;
        card.appendChild(lbl);
        card.appendChild(val);
        return card;
    },

    formatCurrency(amount) {
        return (amount || 0).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    },

    formatTokens(count) {
        return (count || 0).toLocaleString();
    },
};
