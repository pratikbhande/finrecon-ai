const Dashboard = {
    currentTraceId: null,
    recentResolutions: [],

    init() {
        this.bindSampleSelect();
        this.bindForm();
    },

    bindSampleSelect() {
        const select = document.getElementById('sample-select');
        select.addEventListener('change', () => {
            const idx = select.value;
            if (idx === '') return;
            const exc = App.state.samples[parseInt(idx)];
            if (!exc) return;
            document.getElementById('exc-id').value = exc.id || '';
            document.getElementById('exc-invoice-id').value = exc.invoice_id || '';
            document.getElementById('exc-invoice-amount').value = exc.invoice_amount || '';
            document.getElementById('exc-payment-amount').value = exc.payment_amount || '';
            document.getElementById('exc-vendor-name').value = exc.vendor_name || '';
            document.getElementById('exc-vendor-id').value = exc.vendor_id || '';
            document.getElementById('exc-txn-ref').value = exc.transaction_ref || '';
            document.getElementById('exc-invoice-date').value = exc.invoice_date || '';
            document.getElementById('exc-payment-date').value = exc.payment_date || '';
            document.getElementById('exc-payment-terms').value = exc.payment_terms || '';
            document.getElementById('exc-currency').value = exc.currency || 'INR';
        });
    },

    bindForm() {
        const form = document.getElementById('exception-form');
        form.addEventListener('submit', (e) => {
            e.preventDefault();
            this.processException();
        });
    },

    processException() {
        if (!App.ws || App.ws.readyState !== WebSocket.OPEN) {
            alert('WebSocket not connected. Please wait and try again.');
            return;
        }

        const exception = {
            id: document.getElementById('exc-id').value || 'EXC-CUSTOM-001',
            invoice_id: document.getElementById('exc-invoice-id').value || '',
            invoice_amount: parseFloat(document.getElementById('exc-invoice-amount').value) || 0,
            payment_amount: parseFloat(document.getElementById('exc-payment-amount').value) || 0,
            vendor_name: document.getElementById('exc-vendor-name').value || '',
            vendor_id: document.getElementById('exc-vendor-id').value || '',
            transaction_ref: document.getElementById('exc-txn-ref').value || '',
            invoice_date: document.getElementById('exc-invoice-date').value || '',
            payment_date: document.getElementById('exc-payment-date').value || '',
            payment_terms: document.getElementById('exc-payment-terms').value || 'Net 30',
            currency: document.getElementById('exc-currency').value || 'INR',
        };

        const promptVersion = document.getElementById('exc-prompt-version').value;

        this.resetPipeline();

        App.ws.send(JSON.stringify({
            type: 'process_exception',
            exception: exception,
            prompt_version: promptVersion,
        }));

        document.getElementById('process-btn').disabled = true;
        document.getElementById('process-btn').textContent = 'Processing...';
    },

    resetPipeline() {
        const pipelineSection = document.getElementById('pipeline-section');
        pipelineSection.classList.remove('hidden');

        const stepper = document.getElementById('pipeline-stepper');
        stepper.textContent = '';
        stepper.appendChild(Components.createPipelineStepper());

        document.getElementById('hitl-section').classList.add('hidden');
        document.getElementById('hitl-content').textContent = '';
        document.getElementById('result-section').classList.add('hidden');
        document.getElementById('result-content').textContent = '';
        document.getElementById('current-trace-id').textContent = '';
    },

    handlePipelineStep(data) {
        const stepMap = {
            orchestrator: 1,
            resolver: 2,
            confidence: 3,
            hitl_gate: 4,
            human_review: 5,
            auditor: 6,
        };

        const stepNum = stepMap[data.agent] || stepMap[data.step];
        if (!stepNum) return;

        if (data.trace_id) {
            this.currentTraceId = data.trace_id;
            document.getElementById('current-trace-id').textContent = data.trace_id;
        }

        let status = 'active';
        if (data.status === 'completed' || data.status === 'done') status = 'done';
        else if (data.status === 'error') status = 'error';
        else if (data.status === 'skipped') status = 'done';

        Components.updateStepperStatus(stepNum, status);
    },

    handleHITLReview(data) {
        document.getElementById('hitl-section').classList.remove('hidden');
        const container = document.getElementById('hitl-content');
        container.textContent = '';

        const card = Components.createHITLReviewCard(data, (decision) => {
            this.submitHITLDecision(data.exception_id || data.exception?.id, decision);
        });
        container.appendChild(card);

        Components.updateStepperStatus(5, 'active');
    },

    submitHITLDecision(exceptionId, decision) {
        if (!App.ws || App.ws.readyState !== WebSocket.OPEN) return;

        App.ws.send(JSON.stringify({
            type: 'hitl_decision',
            exception_id: exceptionId,
            decision: decision.decision,
            action: decision.action,
            notes: decision.notes || '',
        }));

        const container = document.getElementById('hitl-content');
        container.textContent = '';
        const msg = document.createElement('p');
        msg.style.color = 'var(--accent-green)';
        msg.textContent = 'Decision submitted. Waiting for pipeline to continue...';
        container.appendChild(msg);

        Components.updateStepperStatus(5, 'done');
    },

    handlePipelineComplete(data) {
        document.getElementById('process-btn').disabled = false;
        document.getElementById('process-btn').textContent = '▶ Process Exception';

        document.getElementById('hitl-section').classList.add('hidden');

        const resultSection = document.getElementById('result-section');
        resultSection.classList.remove('hidden');
        const resultContent = document.getElementById('result-content');
        resultContent.textContent = '';

        const card = Components.createResolutionCard(data);
        resultContent.appendChild(card);

        this.addRecentResolution(data);
    },

    handlePipelineError(data) {
        document.getElementById('process-btn').disabled = false;
        document.getElementById('process-btn').textContent = '▶ Process Exception';

        const resultSection = document.getElementById('result-section');
        resultSection.classList.remove('hidden');
        const resultContent = document.getElementById('result-content');
        resultContent.textContent = '';

        const errDiv = document.createElement('div');
        errDiv.className = 'error-message';
        errDiv.textContent = data.error || 'Pipeline processing failed.';
        resultContent.appendChild(errDiv);
    },

    addRecentResolution(data) {
        this.recentResolutions.unshift(data);
        if (this.recentResolutions.length > 20) this.recentResolutions.pop();
        this.renderRecentTable();
    },

    renderRecentTable() {
        const tbody = document.getElementById('recent-tbody');
        const empty = document.getElementById('recent-empty');
        tbody.textContent = '';

        if (this.recentResolutions.length === 0) {
            empty.classList.remove('hidden');
            return;
        }
        empty.classList.add('hidden');

        this.recentResolutions.forEach(data => {
            const res = data.resolution || data;
            const tr = document.createElement('tr');

            const cells = [
                data.trace_id || '-',
                res.exception_id || data.exception_id || '-',
                null,
                (res.confidence_score || 0).toFixed(3),
                null,
                '$' + (data.total_cost_usd || 0).toFixed(4),
            ];

            cells.forEach((text, i) => {
                const td = document.createElement('td');
                if (i === 2) {
                    td.appendChild(Components.createStatusBadge(res.action));
                } else if (i === 4) {
                    td.appendChild(Components.createStatusBadge(res.status));
                } else {
                    td.textContent = text;
                    if (i === 0 || i === 3 || i === 5) td.className = 'mono';
                }
                tr.appendChild(td);
            });

            tbody.appendChild(tr);
        });
    },

    populateSamples(samples) {
        const select = document.getElementById('sample-select');
        samples.forEach((exc, i) => {
            const opt = document.createElement('option');
            opt.value = String(i);
            opt.textContent = exc.id + ' — ' + (exc.vendor_name || 'Unknown') +
                ' — INR ' + Components.formatCurrency(exc.invoice_amount);
            select.appendChild(opt);
        });
    },
};
