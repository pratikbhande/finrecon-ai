const App = {
    ws: null,
    reconnectAttempts: 0,
    maxReconnectAttempts: 5,
    reconnectTimer: null,
    state: {
        samples: [],
        currentPage: 'dashboard',
    },

    init() {
        this.bindNavTabs();
        this.handleRoute();
        window.addEventListener('hashchange', () => this.handleRoute());
        Dashboard.init();
        Developer.init();
        this.connectWebSocket();
        this.loadSamples();
    },

    bindNavTabs() {
        document.querySelectorAll('.nav-tab').forEach(tab => {
            tab.addEventListener('click', () => {
                window.location.hash = '#' + tab.dataset.page;
            });
        });
    },

    handleRoute() {
        const hash = (window.location.hash || '#dashboard').replace('#', '');
        const page = (hash === 'developer') ? 'developer' : 'dashboard';
        this.state.currentPage = page;

        document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
        document.querySelectorAll('.nav-tab').forEach(t => t.classList.remove('active'));

        const pageEl = document.getElementById(page + '-page');
        if (pageEl) pageEl.classList.add('active');

        const tabEl = document.querySelector('.nav-tab[data-page="' + page + '"]');
        if (tabEl) tabEl.classList.add('active');
    },

    connectWebSocket() {
        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        const wsUrl = protocol + '//' + window.location.host + '/ws/pipeline';

        try {
            this.ws = new WebSocket(wsUrl);
        } catch (err) {
            console.error('WebSocket creation failed:', err);
            this.scheduleReconnect();
            return;
        }

        this.ws.onopen = () => {
            this.reconnectAttempts = 0;
            this.updateConnectionStatus(true);
        };

        this.ws.onclose = () => {
            this.updateConnectionStatus(false);
            this.scheduleReconnect();
        };

        this.ws.onerror = (err) => {
            console.error('WebSocket error:', err);
        };

        this.ws.onmessage = (event) => {
            try {
                const msg = JSON.parse(event.data);
                this.dispatch(msg);
            } catch (err) {
                console.error('Failed to parse WebSocket message:', err);
            }
        };
    },

    scheduleReconnect() {
        if (this.reconnectAttempts >= this.maxReconnectAttempts) {
            console.warn('Max reconnect attempts reached');
            return;
        }
        const delay = Math.min(1000 * Math.pow(2, this.reconnectAttempts), 30000);
        this.reconnectAttempts++;
        clearTimeout(this.reconnectTimer);
        this.reconnectTimer = setTimeout(() => this.connectWebSocket(), delay);
    },

    updateConnectionStatus(connected) {
        const indicator = document.getElementById('ws-status');
        const label = document.getElementById('ws-label');
        if (connected) {
            indicator.className = 'ws-indicator connected';
            label.textContent = 'Connected';
        } else {
            indicator.className = 'ws-indicator disconnected';
            label.textContent = 'Disconnected';
        }
    },

    dispatch(msg) {
        switch (msg.type) {
            case 'pipeline_step':
                Dashboard.handlePipelineStep(msg);
                break;
            case 'hitl_review_required':
                Dashboard.handleHITLReview(msg);
                break;
            case 'pipeline_completed':
                Dashboard.handlePipelineComplete(msg.result || msg);
                break;
            case 'pipeline_error':
            case 'error':
                Dashboard.handlePipelineError(msg);
                break;
            case 'hitl_decision_ack':
            case 'hitl_acknowledged':
            case 'tool_called':
                break;
            default:
                console.log('Unknown message type:', msg.type, msg);
        }
    },

    async loadSamples() {
        try {
            const resp = await fetch('/api/exceptions/samples');
            this.state.samples = await resp.json();
            Dashboard.populateSamples(this.state.samples);
        } catch (err) {
            console.error('Failed to load samples:', err);
        }
    },
};

document.addEventListener('DOMContentLoaded', () => App.init());
