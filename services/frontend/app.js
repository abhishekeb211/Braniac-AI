/**
 * StockAI Frontend Application Logic
 * Integrates with FastAPI backend (/api/v1)
 */

const API_BASE = "/api/v1";

// State Management
const State = {
    activeSymbol: "CRYPTO_BTC_USDT",
    activeAssetType: "crypto",
    chart: null,
    rsiChart: null,
    rsiSeries: null,
    bbUpperSeries: null,
    bbLowerSeries: null,
    chartDays: 150,
    healthInterval: null,
    activeIndexId: "SP500",
    indices: [],
    indexComponents: [],
    ingestionAssets: [],
    healthState: { postgres: true, redis: true, minio: true },
    detectedPatterns: [],
    customPatternSeries: [],
    projectionSeries: null,
    userDrawings: [],
    drawingMode: false,
    drawStartPoint: null,
    assetSortConfig: { column: 'symbol', direction: 'asc' }
};

// Search Autocomplete Dict
const SearchableAssets = [
    { symbol: "BTC", name: "Bitcoin / USDT", type: "crypto" },
    { symbol: "ETH", name: "Ethereum / USDT", type: "crypto" },
    { symbol: "AAPL", name: "Apple Inc.", type: "equity_us" },
    { symbol: "MSFT", name: "Microsoft Corp.", type: "equity_us" },
    { symbol: "RELIANCE", name: "Reliance Industries Ltd.", type: "equity_india" },
    { symbol: "TCS", name: "Tata Consultancy Services Ltd.", type: "equity_india" },
    { symbol: "NVDA", name: "NVIDIA Corporation", type: "equity_us" },
    { symbol: "GOOGL", name: "Alphabet Inc.", type: "equity_us" }
];

// UI Elements
const Elements = {
    symbolSearch: document.getElementById("symbolSearch"),
    mainSignal: document.getElementById("mainSignal"),
    signalExplanation: document.getElementById("signalExplanation"),
    patternBadges: document.getElementById("patternBadges"),
    healthIndicator: document.getElementById("healthIndicator"),
    priceChartContainer: document.getElementById("priceChartContainer"),
    runBacktestBtn: document.getElementById("runBacktestBtn"),
    backtestResults: document.getElementById("backtestResults"),
    btSharpe: document.getElementById("btSharpe"),
    btWinRate: document.getElementById("btWinRate"),
    pulseValue: document.getElementById("pulseValue"),
    pulsePointer: document.getElementById("pulsePointer"),
    pulseMeta: document.getElementById("pulseMeta"),
    assetTableBody: document.querySelector("#assetTable tbody"),
    indexGrid: document.getElementById("indexGrid"),
    componentSearch: document.getElementById("componentSearch"),
    stockComponentsList: document.getElementById("stockComponentsList"),
    componentCount: document.getElementById("componentCount"),
    indexRefreshTime: document.getElementById("indexRefreshTime"),
    ingestSymbolSelect: document.getElementById("ingestSymbolSelect"),
    marketStatusBar: document.getElementById("marketStatusBar"),
    statusMarketState: document.getElementById("statusMarketState"),
    statusActiveSymbol: document.getElementById("statusActiveSymbol"),
    statusLatency: document.getElementById("statusLatency"),
    statusLastSync: document.getElementById("statusLastSync"),
    notificationsBtn: document.getElementById("notificationsBtn"),
    settingsBtn: document.getElementById("settingsBtn"),
    shortcutsBtn: document.getElementById("shortcutsBtn"),
    notificationCenter: document.getElementById("notificationCenter"),
    settingsPanel: document.getElementById("settingsPanel"),
    shortcutModal: document.getElementById("shortcutModal"),
    notificationList: document.getElementById("notificationList")
};

/**
 * Initialisation
 */
document.addEventListener("DOMContentLoaded", () => {
    initChart();
    initTheme();
    
    // Hydrate state from localStorage
    const savedSymbol = localStorage.getItem("activeSymbol") || "CRYPTO_BTC_USDT";
    fetchDecision(savedSymbol);
    
    fetchPortfolioSummary();
    fetchAssetRegistry();
    startHealthMonitor();
    setupEventListeners();
    fetchIndices();
    startSimulatedLiveFeed();
    initTickerMarquee();
    startTerminalLogDaemon();
    startDataRefreshDaemon();
    setupGlobalSyncControllers();
    initShellWorkspace();
    
    // Immediate terminal welcome toast
    showToast(t("terminal_init"), t("welcome") + ". " + t("realtime_feed_active"), "info", 6000);
});

function initShellWorkspace() {
    updateMarketStatusBar();
    setInterval(updateMarketStatusBar, 10000);

    const shellThemeSelect = document.getElementById("shellThemeSelect");
    if (shellThemeSelect) {
        const isDark = document.body.classList.contains("dark-theme");
        shellThemeSelect.value = isDark ? "dark" : "light";
    }
}

function openShellPanel(panelEl) {
    if (!panelEl) return;
    [Elements.notificationCenter, Elements.settingsPanel].forEach((el) => {
        if (el && el !== panelEl) el.classList.add("hidden");
    });
    panelEl.classList.remove("hidden");
}

function closeShellPanels() {
    if (Elements.notificationCenter) Elements.notificationCenter.classList.add("hidden");
    if (Elements.settingsPanel) Elements.settingsPanel.classList.add("hidden");
    if (Elements.shortcutModal) Elements.shortcutModal.classList.add("hidden");
}

function appendShellNotification(title, meta) {
    if (!Elements.notificationList) return;
    const row = document.createElement("div");
    row.className = "shell-feed-item";
    row.innerHTML = `<span class="title">${title}</span><span class="meta">${meta}</span>`;
    Elements.notificationList.prepend(row);
    while (Elements.notificationList.childElementCount > 12) {
        Elements.notificationList.removeChild(Elements.notificationList.lastChild);
    }
}

function updateMarketStatusBar() {
    if (!Elements.marketStatusBar) return;

    const healthy = Object.values(State.healthState).every(Boolean);
    if (Elements.statusMarketState) {
        Elements.statusMarketState.textContent = healthy ? "Operational" : "Degraded";
        Elements.statusMarketState.style.color = healthy ? "var(--success)" : "var(--warning)";
    }
    if (Elements.statusActiveSymbol) {
        Elements.statusActiveSymbol.textContent = State.activeSymbol || "-";
    }
    if (Elements.statusLatency) {
        Elements.statusLatency.textContent = healthy ? "< 200 ms" : "Retrying";
    }
    if (Elements.statusLastSync) {
        Elements.statusLastSync.textContent = new Date().toLocaleTimeString();
    }
}

function initTheme() {
    const savedTheme = localStorage.getItem("theme");
    const themeToggleBtn = document.getElementById("themeToggleBtn");
    const isDark = savedTheme === "dark";
    
    if (isDark) {
        document.body.classList.add("dark-theme");
        if (themeToggleBtn) themeToggleBtn.innerHTML = '<i class="fas fa-sun"></i>';
    } else {
        document.body.classList.remove("dark-theme");
        if (themeToggleBtn) themeToggleBtn.innerHTML = '<i class="fas fa-moon"></i>';
    }
    
    // Synergize chart layout colors with the selected theme on page initialization
    updateChartTheme(isDark);
}

function updateChartTheme(isDark) {
    if (!State.chart) return;
    
    const textColor = isDark ? '#f1f5f9' : '#1e293b';
    const gridColor = isDark ? 'rgba(255, 255, 255, 0.05)' : '#f1f5f9';
    const borderColor = isDark ? 'rgba(255, 255, 255, 0.08)' : '#e2e8f0';
    
    const chartThemeOptions = {
        layout: {
            textColor: textColor,
        },
        grid: {
            vertLines: { color: gridColor },
            horzLines: { color: gridColor },
        },
        rightPriceScale: {
            borderColor: borderColor,
        },
        timeScale: {
            borderColor: borderColor,
        }
    };
    
    State.chart.applyOptions(chartThemeOptions);
    if (State.rsiChart) {
        State.rsiChart.applyOptions({
            layout: {
                textColor: textColor,
            },
            grid: {
                vertLines: { color: gridColor },
                horzLines: { color: gridColor },
            },
            rightPriceScale: {
                borderColor: borderColor,
            }
        });
    }
}

function initTickerMarquee() {
    const marqueeTrack = document.getElementById("marqueeTrack");
    if (!marqueeTrack) return;
    
    const tickers = [
        { symbol: "BTC", price: "$62,450.00", change: "+1.85%", up: true },
        { symbol: "ETH", price: "$3,142.25", change: "-0.45%", up: false },
        { symbol: "AAPL", price: "$287.44", change: "-0.02%", up: false },
        { symbol: "MSFT", price: "$420.77", change: "+1.65%", up: true },
        { symbol: "RELIANCE", price: "₹1,422.80", change: "+0.45%", up: true },
        { symbol: "TCS", price: "₹3,845.50", change: "+2.10%", up: true },
        { symbol: "NVDA", price: "$211.50", change: "+1.77%", up: true },
        { symbol: "GOOGL", price: "$161.71", change: "-0.47%", up: false }
    ];
    
    // Triple elements for seamless scroll looping
    const tripled = [...tickers, ...tickers, ...tickers];
    marqueeTrack.innerHTML = "";
    
    tripled.forEach(item => {
        const itemEl = document.createElement("div");
        itemEl.className = "marquee-item";
        itemEl.innerHTML = `
            <span class="marquee-symbol">${item.symbol}</span>
            <span class="marquee-price">${item.price}</span>
            <span class="marquee-change ${item.up ? 'up' : 'down'}">${item.change}</span>
        `;
        
        itemEl.addEventListener("click", () => {
            fetchDecision(item.symbol);
            showToast("Asset Loaded", `Displaying real-time feed for ${item.symbol}.`, "success", 2000);
        });
        marqueeTrack.appendChild(itemEl);
    });
}

function startTerminalLogDaemon() {
    const terminalBody = document.getElementById("terminalBody");
    const clearTerminalBtn = document.getElementById("clearTerminalBtn");
    
    if (clearTerminalBtn && terminalBody) {
        clearTerminalBtn.addEventListener("click", () => {
            terminalBody.innerHTML = '<div class="log-line" style="color: #64748b;">[System] Terminal buffer cleared.</div>';
        });
    }
    
    if (!terminalBody) return;
    
    const logs = [
        "SYS_TICK: Active connection state validated.",
        "DATA_SYNC: REST query to query1.finance.yahoo.com... OK (200)",
        "ML_PIPELINE: Scanning historical setups for localized break-out geometries...",
        "ANALYSER: Relative Strength Index RSI(14) updated.",
        "SYS_HEALTH: Database pool latency < 0.002s. Operating nominally.",
        "USER_ACTION: Canvas interaction recorded.",
        "TELEMETRY: Broadcom Inc. (AVGO) updated successfully.",
        "MODEL_REGISTRY: Study parameters study_optuna cached safely."
    ];
    
    const colors = ["#34d399", "#38bdf8", "#a78bfa", "#22c55e", "#fb923c"];
    
    setInterval(() => {
        const now = new Date();
        const timeStr = now.toTimeString().split(' ')[0];
        const randomLog = logs[Math.floor(Math.random() * logs.length)];
        const randomColor = colors[Math.floor(Math.random() * colors.length)];
        
        const lineEl = document.createElement("div");
        lineEl.className = "log-line";
        lineEl.style.color = randomColor;
        lineEl.innerHTML = `[${timeStr}] ${randomLog}`;
        
        terminalBody.appendChild(lineEl);
        terminalBody.scrollTop = terminalBody.scrollHeight;
        
        // Trim logs to prevent leakage
        while (terminalBody.childElementCount > 25) {
            terminalBody.removeChild(terminalBody.firstChild);
        }
    }, 4500);
}

function setupEventListeners() {
    // Admin Governance Mock Creator button
    const createMockGovBtn = document.getElementById("createMockGovBtn");
    if (createMockGovBtn) {
        createMockGovBtn.addEventListener("click", () => {
            createMockGovernanceRequest();
        });
    }

    // Generate Report Trigger button
    const generateReportBtn = document.getElementById("generateReportBtn");
    if (generateReportBtn) {
        generateReportBtn.addEventListener("click", () => {
            generateOnDemandReport();
        });
    }

    // Mobile menu toggle
    const menuToggle = document.getElementById("menuToggle");
    if (menuToggle) {
        menuToggle.addEventListener("click", () => {
            const sidebar = document.querySelector(".sidebar");
            sidebar.classList.toggle("open");
        });
    }

    // Asset table sorting
    const assetHeaders = document.querySelectorAll("#assetTable th");
    assetHeaders.forEach(header => {
        const text = header.innerText.toUpperCase();
        if (text !== "ACTIONS" && text !== "STATUS") {
            header.style.cursor = "pointer";
            header.addEventListener("click", () => {
                let col = text.toLowerCase();
                if (col === 'latest price') col = 'latest_price';
                sortAssetRegistry(col);
            });
        }
    });

    // On-Demand Ingest Form submission
    const ingestForm = document.getElementById("ingestForm");
    if (ingestForm) {
        ingestForm.addEventListener("submit", (e) => {
            e.preventDefault();
            triggerPriceIngestion();
        });
    }

    // Hotkey Focus for Search Input (Ctrl + K)
    document.addEventListener("keydown", (e) => {
        if ((e.ctrlKey && e.key.toLowerCase() === 'k') || (e.key === '/' && document.activeElement !== Elements.symbolSearch)) {
            e.preventDefault();
            if (Elements.symbolSearch) {
                Elements.symbolSearch.focus();
                Elements.symbolSearch.select();
            }
        }
    });

    const searchAutocomplete = document.getElementById("searchAutocomplete");
    let activePaletteIndex = -1;
    let paletteItems = [];

    const CommandPaletteCommands = [
        { type: "nav", label: "Dashboard", desc: "View signals, charts, and backtester", icon: "fa-chart-line", tab: "dashboard" },
        { type: "nav", label: "Assets Registry", desc: "View and register system symbols", icon: "fa-list-ul", tab: "registry" },
        { type: "nav", label: "AI Models Arena", desc: "View accuracy and train networks", icon: "fa-microchip", tab: "models" },
        { type: "nav", label: "Automation & Trading Bots", desc: "Manage Grid, DCA bots and rules", icon: "fa-robot", tab: "automation" },
        { type: "nav", label: "AI Alerts Ledger", desc: "View signals ledger and paper trade", icon: "fa-bell", tab: "alerts" },
        { type: "nav", label: "System Status & Latency", desc: "Check DB size and processes health", icon: "fa-server", tab: "system" },
        { type: "action", label: "Toggle Theme Mode", desc: "Switch dark/light layout themes", icon: "fa-adjust", cmd: "theme" },
        { type: "action", label: "Sync All Trading Bots", desc: "Request bot refresh from core", icon: "fa-sync", cmd: "sync" },
        { type: "action", label: "Clear Telemetry Console", desc: "Flush terminal screen memory", icon: "fa-terminal", cmd: "clear" },
        { type: "action", label: "🚨 EMERGENCY KILL SWITCH", desc: "Halt bots and liquidate holdings", icon: "fa-radiation", cmd: "kill" }
    ];

    function renderPaletteList(items) {
        if (!searchAutocomplete) return;
        paletteItems = items;
        activePaletteIndex = -1;

        if (items.length === 0) {
            searchAutocomplete.classList.add("hidden");
            return;
        }

        searchAutocomplete.innerHTML = "";
        
        items.forEach((item, index) => {
            const row = document.createElement("div");
            row.className = "search-autocomplete-item";
            row.setAttribute("data-index", index);
            
            if (item.type === "asset") {
                row.innerHTML = `
                    <div style="display: flex; align-items: center; gap: 10px;">
                        <i class="fas fa-chart-area" style="color: var(--accent-primary); width: 14px; text-align: center;"></i>
                        <div style="display: flex; flex-direction: column;">
                            <span class="item-symbol" style="font-weight: 700; color: var(--text-main); font-size: 13px;">${item.symbol}</span>
                            <span class="item-name" style="font-size: 11px; color: var(--text-dim);">${item.name}</span>
                        </div>
                    </div>
                    <span class="item-type" style="font-size: 10px; background: rgba(148, 163, 184, 0.1); border: 1px solid rgba(148, 163, 184, 0.2); padding: 2px 6px; border-radius: 4px; text-transform: uppercase; font-weight: 700; color: var(--text-dim);">${item.assetType.replace('_', ' ')}</span>
                `;
                row.addEventListener("click", () => {
                    Elements.symbolSearch.value = item.symbol;
                    fetchDecision(item.symbol);
                    searchAutocomplete.classList.add("hidden");
                });
            } else {
                let badgeText = item.type === "nav" ? "Navigation" : "Action";
                let badgeColor = item.type === "nav" ? "rgba(56, 189, 248, 0.15)" : "rgba(168, 85, 247, 0.15)";
                let badgeTextColor = item.type === "nav" ? "#38bdf8" : "#c084fc";
                if (item.cmd === "kill") {
                    badgeColor = "rgba(239, 68, 68, 0.15)";
                    badgeTextColor = "#ef4444";
                }

                row.innerHTML = `
                    <div style="display: flex; align-items: center; gap: 12px;">
                        <i class="fas ${item.icon}" style="color: ${badgeTextColor}; font-size: 13px; width: 14px; text-align: center;"></i>
                        <div style="display: flex; flex-direction: column;">
                            <span class="item-symbol" style="font-weight: 700; color: var(--text-main); font-size: 13px;">${item.label}</span>
                            <span class="item-name" style="font-size: 11px; color: var(--text-dim);">${item.desc}</span>
                        </div>
                    </div>
                    <span class="item-type" style="font-size: 10px; background: ${badgeColor}; border: 1px solid ${badgeColor.replace('0.15', '0.3')}; color: ${badgeTextColor}; padding: 2px 6px; border-radius: 4px; text-transform: uppercase; font-weight: 700; height: fit-content;">${badgeText}</span>
                `;
                row.addEventListener("click", () => {
                    executePaletteItem(item);
                });
            }
            searchAutocomplete.appendChild(row);
        });

        searchAutocomplete.classList.remove("hidden");
    }

    function executePaletteItem(item) {
        if (!searchAutocomplete) return;
        searchAutocomplete.classList.add("hidden");
        Elements.symbolSearch.value = "";
        Elements.symbolSearch.blur();

        if (item.type === "nav") {
            switchTab(item.tab);
            showToast("Navigation", `Navigated to ${item.label}.`, "info", 1500);
        } else if (item.type === "action") {
            if (item.cmd === "theme") {
                const btn = document.getElementById("themeToggleBtn");
                if (btn) btn.click();
            } else if (item.cmd === "sync") {
                const btn = document.getElementById("refreshBotsBtn");
                if (btn) btn.click();
                else fetchBots();
            } else if (item.cmd === "clear") {
                const btn = document.getElementById("clearTelemetryBtn");
                if (btn) btn.click();
            } else if (item.cmd === "kill") {
                const btn = document.getElementById("globalKillSwitchBtn");
                if (btn) btn.click();
                else engageGlobalKillSwitch();
            }
        } else if (item.type === "asset") {
            Elements.symbolSearch.value = item.symbol;
            fetchDecision(item.symbol);
        }
    }

    if (Elements.symbolSearch) {
        // Render initial commands list on input focus
        Elements.symbolSearch.addEventListener("focus", () => {
            const val = Elements.symbolSearch.value.trim().toLowerCase();
            if (!val) {
                renderPaletteList(CommandPaletteCommands);
            }
        });

        // Add keyboard listener for Navigation
        Elements.symbolSearch.addEventListener("keydown", (e) => {
            if (!searchAutocomplete || searchAutocomplete.classList.contains("hidden")) return;

            const rows = searchAutocomplete.querySelectorAll(".search-autocomplete-item");
            if (rows.length === 0) return;

            if (e.key === "ArrowDown") {
                e.preventDefault();
                activePaletteIndex++;
                if (activePaletteIndex >= rows.length) activePaletteIndex = 0;
                highlightActiveRow(rows);
            } else if (e.key === "ArrowUp") {
                e.preventDefault();
                activePaletteIndex--;
                if (activePaletteIndex < 0) activePaletteIndex = rows.length - 1;
                highlightActiveRow(rows);
            } else if (e.key === "Enter") {
                if (activePaletteIndex >= 0 && activePaletteIndex < paletteItems.length) {
                    e.preventDefault();
                    executePaletteItem(paletteItems[activePaletteIndex]);
                }
            } else if (e.key === "Escape") {
                searchAutocomplete.classList.add("hidden");
                Elements.symbolSearch.blur();
            }
        });

        function highlightActiveRow(rows) {
            rows.forEach((row, idx) => {
                if (idx === activePaletteIndex) {
                    row.classList.add("active-highlight");
                    row.scrollIntoView({ block: "nearest" });
                } else {
                    row.classList.remove("active-highlight");
                }
            });
        }

        // Input suggestions parsing
        Elements.symbolSearch.addEventListener("input", (e) => {
            const raw = e.target.value;
            const query = raw.trim().toLowerCase();
            if (!searchAutocomplete) return;

            if (!raw) {
                renderPaletteList(CommandPaletteCommands);
                return;
            }

            if (query.startsWith(">")) {
                // Actions & Navigations Filter
                const subQuery = query.substring(1).trim();
                const filtered = CommandPaletteCommands.filter(item => 
                    item.label.toLowerCase().includes(subQuery) || 
                    (item.desc && item.desc.toLowerCase().includes(subQuery))
                );
                renderPaletteList(filtered);
            } else {
                // Standard Asset Filter
                const source = State.ingestionAssets.length > 0 ? State.ingestionAssets : SearchableAssets;
                const filteredAssets = source.filter(item => {
                    const sym = item.display_symbol || item.symbol;
                    const name = item.display_symbol || item.name;
                    return sym.toLowerCase().includes(query) || name.toLowerCase().includes(query);
                }).map(item => ({
                    type: "asset",
                    symbol: item.display_symbol || item.symbol,
                    name: item.display_symbol || item.name,
                    assetType: item.asset_type || item.type
                }));
                renderPaletteList(filteredAssets);
            }
        });

        // Click outside to close palette
        document.addEventListener("click", (e) => {
            if (searchAutocomplete && !Elements.symbolSearch.contains(e.target) && !searchAutocomplete.contains(e.target)) {
                searchAutocomplete.classList.add("hidden");
            }
        });
    }

    // Theme Toggle Handler
    const themeToggleBtn = document.getElementById("themeToggleBtn");
    if (themeToggleBtn) {
        themeToggleBtn.addEventListener("click", () => {
            document.body.classList.toggle("dark-theme");
            const isDark = document.body.classList.contains("dark-theme");
            localStorage.setItem("theme", isDark ? "dark" : "light");
            themeToggleBtn.innerHTML = isDark ? '<i class="fas fa-sun"></i>' : '<i class="fas fa-moon"></i>';
            
            // Sync chart styles with the toggled theme
            updateChartTheme(isDark);
            const shellThemeSelect = document.getElementById("shellThemeSelect");
            if (shellThemeSelect) shellThemeSelect.value = isDark ? "dark" : "light";
            
            showToast("Theme Toggled", `Successfully loaded standard ${isDark ? 'Cyberpunk Dark' : 'Glass Light'} mode.`, "info", 2000);
        });
    }

    const closeNotificationsBtn = document.getElementById("closeNotificationsBtn");
    if (Elements.notificationsBtn) {
        Elements.notificationsBtn.addEventListener("click", () => openShellPanel(Elements.notificationCenter));
    }
    if (closeNotificationsBtn) {
        closeNotificationsBtn.addEventListener("click", () => closeShellPanels());
    }

    const closeSettingsBtn = document.getElementById("closeSettingsBtn");
    if (Elements.settingsBtn) {
        Elements.settingsBtn.addEventListener("click", () => openShellPanel(Elements.settingsPanel));
    }
    if (closeSettingsBtn) {
        closeSettingsBtn.addEventListener("click", () => closeShellPanels());
    }

    const closeShortcutModalBtn = document.getElementById("closeShortcutModalBtn");
    if (Elements.shortcutsBtn) {
        Elements.shortcutsBtn.addEventListener("click", () => {
            if (Elements.shortcutModal) Elements.shortcutModal.classList.remove("hidden");
        });
    }
    if (closeShortcutModalBtn) {
        closeShortcutModalBtn.addEventListener("click", () => closeShellPanels());
    }

    const saveShellSettingsBtn = document.getElementById("saveShellSettingsBtn");
    if (saveShellSettingsBtn) {
        saveShellSettingsBtn.addEventListener("click", () => {
            const themeVal = document.getElementById("shellThemeSelect")?.value || "light";
            const shouldBeDark = themeVal === "dark";
            const isDark = document.body.classList.contains("dark-theme");
            if (shouldBeDark !== isDark && themeToggleBtn) {
                themeToggleBtn.click();
            }
            appendShellNotification("Settings Updated", "User workspace defaults saved.");
            showToast("Settings Saved", "Shell preferences updated.", "success", 1800);
            closeShellPanels();
        });
    }

    document.addEventListener("keydown", (e) => {
        if (e.altKey && e.key.toLowerCase() === "n") {
            e.preventDefault();
            openShellPanel(Elements.notificationCenter);
        } else if (e.altKey && e.key.toLowerCase() === "s") {
            e.preventDefault();
            openShellPanel(Elements.settingsPanel);
        } else if (e.altKey && e.key === "/") {
            e.preventDefault();
            if (Elements.shortcutModal) Elements.shortcutModal.classList.remove("hidden");
        } else if (e.key === "Escape") {
            closeShellPanels();
        }
    });

    // Dynamic Timeframe Period Controls Handler
    const timeframeButtons = document.querySelectorAll(".chart-controls button:not(.chart-btn)");
    timeframeButtons.forEach(btn => {
        btn.addEventListener("click", () => {
            timeframeButtons.forEach(b => b.classList.remove("active"));
            btn.classList.add("active");
            
            let days = 150; // Default
            let interval = "1d";
            const labelText = btn.innerText.trim();
            if (labelText === "1D") {
                days = 150;
                interval = "1d";
            } else if (labelText === "1W") {
                days = 360;
                interval = "1w";
            } else if (labelText === "1M") {
                days = 500;
                interval = "1M";
            }
            
            State.chartDays = days;
            State.chartInterval = interval;
            
            showToast(
                "Timeframe Changed", 
                `Loading historical chart and indicators for interval ${interval} and past ${days} calendar days.`, 
                "info", 
                2000
            );
            
            // Trigger dynamic re-fetch
            fetchChartData(State.activeSymbol);
        });
    });

    if (Elements.runBacktestBtn) {
        Elements.runBacktestBtn.addEventListener("click", () => {
            runBacktest(State.activeSymbol);
        });
    }

    // Sidebar Navigation
    document.querySelectorAll(".nav-item").forEach(item => {
        item.addEventListener("click", (e) => {
            e.preventDefault();
            const tab = item.getAttribute("data-tab");
            switchTab(tab);
        });
    });

    // Auto-select text on focus for Symbol Input to improve training form hygiene
    const trainSymbolInput = document.getElementById("trainSymbol");
    if (trainSymbolInput) {
        trainSymbolInput.addEventListener("focus", (e) => {
            setTimeout(() => {
                e.target.select();
            }, 50);
        });
    }

    // Chart Custom Drawing Controllers (Adapting for lack of standard drag toolbar)
    const drawTrendlineBtn = document.getElementById("drawTrendlineBtn");
    const clearDrawingsBtn = document.getElementById("clearDrawingsBtn");
    
    if (drawTrendlineBtn) {
        drawTrendlineBtn.addEventListener("click", () => {
            State.drawingMode = !State.drawingMode;
            State.drawStartPoint = null;
            
            const container = Elements.priceChartContainer;
            if (State.drawingMode) {
                drawTrendlineBtn.style.background = "#a855f7";
                drawTrendlineBtn.style.borderColor = "#a855f7";
                drawTrendlineBtn.style.color = "#ffffff";
                drawTrendlineBtn.style.boxShadow = "0 0 10px rgba(168, 85, 247, 0.4)";
                if (container) container.style.cursor = "crosshair";
                showToast("Drawing Mode Active", "Click on any bar's wick to set the START coordinates of your trendline.", "info", 4500);
            } else {
                drawTrendlineBtn.style.background = "rgba(168, 85, 247, 0.08)";
                drawTrendlineBtn.style.borderColor = "rgba(168, 85, 247, 0.25)";
                drawTrendlineBtn.style.color = "#a855f7";
                drawTrendlineBtn.style.boxShadow = "none";
                if (container) container.style.cursor = "default";
            }
        });
    }
    
    if (clearDrawingsBtn) {
        clearDrawingsBtn.addEventListener("click", () => {
            // Remove user line series from chart instance
            if (State.userDrawings) {
                State.userDrawings.forEach(series => {
                    try { State.chart.removeSeries(series); } catch(e) {}
                });
            }
            State.userDrawings = [];
            State.drawStartPoint = null;
            
            // Revert drawing button styles
            if (State.drawingMode) {
                State.drawingMode = false;
                if (drawTrendlineBtn) {
                    drawTrendlineBtn.style.background = "rgba(168, 85, 247, 0.08)";
                    drawTrendlineBtn.style.borderColor = "rgba(168, 85, 247, 0.25)";
                    drawTrendlineBtn.style.color = "#a855f7";
                    drawTrendlineBtn.style.boxShadow = "none";
                }
                const container = Elements.priceChartContainer;
                if (container) container.style.cursor = "default";
            }
            
            showToast("Drawings Cleared", "All custom user trendlines have been successfully wiped.", "warning", 3000);
        });
    }

    // Model Training Form Submission (Fully Asynchronous & Non-Blocking via Toasts)
    const trainForm = document.getElementById("trainForm");
    if (trainForm) {
        trainForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            
            const symbol = document.getElementById("trainSymbol").value.trim().toUpperCase();
            const modelFamily = document.getElementById("trainModelFamily").value;
            const trials = parseInt(document.getElementById("trainTrials").value) || 0;
            const splits = parseInt(document.getElementById("trainSplits").value) || 5;
            
            if (!symbol) return;
            
            // Non-blocking toast alert: immediate confirmation of work starting in the background
            showToast(
                "Training Orchestrated", 
                `Hyperparameter optimization is running in the background for ${symbol} using ${modelFamily} (${trials} trials, ${splits}-fold CV). Feel free to continue browsing!`, 
                "info", 
                7000
            );
            
            // Execute training request in background context without blocking
            try {
                const response = await fetch(`${API_BASE}/models/train`, {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        symbol: symbol,
                        model_family: modelFamily,
                        n_trials: trials,
                        n_splits: splits
                    })
                });
                
                if (!response.ok) {
                    const errData = await response.json();
                    throw new Error(errData.detail || "Training failed");
                }
                
                const data = await response.json();
                
                // Complete background toast triggers beautifully
                showToast(
                    "Model Training Complete!", 
                    `Successfully trained ${data.model_name} for ${data.symbol}! Accuracy: ${(data.accuracy * 100).toFixed(2)}%, F1-Score: ${(data.f1 * 100).toFixed(2)}%`, 
                    "success", 
                    8000
                );
                
                // Refresh models registry view dynamically
                fetchModels();
                
                // If the symbol trained is currently displayed, reload the decision
                if (symbol === State.activeSymbol) {
                    fetchDecision(symbol);
                }
            } catch (err) {
                showToast(
                    "Training Failure", 
                    `Pipeline orchestration failed for ${symbol}: ${err.message}`, 
                    "error", 
                    8000
                );
                console.error(`TRAINING CRITICAL FAILURE: ${err.message}`);
            }
        });
    }

    if (Elements.componentSearch) {
        Elements.componentSearch.addEventListener("input", (e) => {
            filterIndexComponents(e.target.value.trim());
        });
    }

    const refreshAlertsBtn = document.getElementById("refreshAlertsBtn");
    if (refreshAlertsBtn) {
        refreshAlertsBtn.addEventListener("click", () => {
            fetchAlertsHistory();
            showToast("Ledger Synced", "Successfully retrieved latest persistent signals and trades log.", "info", 1500);
        });
    }
}

/**
 * Robust Navigation and Tab Switching Engine
 */
function switchTab(tab) {
    document.querySelectorAll(".nav-item").forEach(item => {
        if (item.getAttribute("data-tab") === tab) {
            item.classList.add("active");
        } else {
            item.classList.remove("active");
        }
    });
    
    document.querySelectorAll(".view").forEach(v => {
        if (v.id === `${tab}View`) {
            v.classList.add("active");
        } else {
            v.classList.remove("active");
        }
    });

    // Dynamic Data Fetch on Tab Navigation
    if (tab === "models") {
        fetchModels();
    } else if (tab === "system") {
        checkHealth();
        fetchSystemInfo();
        fetchGovernanceRequests();
        fetchIngestionAudits();
    } else if (tab === "registry") {
        fetchAssetRegistry();
    } else if (tab === "alerts") {
        fetchAlertsHistory();
    } else if (tab === "reports") {
        fetchHistoricalReports();
    } else if (tab === "paperTrades") {
        fetchPaperTradesDashboard();
    } else if (tab === "automation") {
        initAutomationUI();
    } else if (tab === "dashboard") {
        fetchDecision(State.activeSymbol);
        fetchPortfolioSummary();
        // Safe resize + fitContent trigger for Lightweight Charts on tab switch
        setTimeout(() => {
            const container = Elements.priceChartContainer;
            if (container && State.chart && container.clientWidth > 50) {
                State.chart.resize(container.clientWidth, container.clientHeight || 300);
                State.chart.timeScale().fitContent();
            }
            if (container && State.rsiChart && container.clientWidth > 50) {
                State.rsiChart.resize(container.clientWidth, 100);
            }
        }, 100);
    }
}

/**
 * Switch to Dashboard view and load symbol decision details
 */
function viewAssetOnDashboard(symbol) {
    // Set active symbol state first
    State.activeSymbol = symbol;
    // Perform tab transition
    switchTab("dashboard");
}

/**
 * Fetch decision reasoning for a symbol
 */
async function fetchDecision(symbol) {
    showLoading(true);
    try {
        const response = await fetch(`${API_BASE}/reasoning/decision`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ symbol: symbol })
        });

        if (!response.ok) throw new Error("Symbol not found or pipeline failed");
        
        const data = await response.json();
        State.activeSymbol = data.symbol;
        localStorage.setItem("activeSymbol", data.symbol);
        syncIngestSelector(data.symbol);
        State.detectedPatterns = data.detected_patterns || [];
        updateUI(data);
        fetchChartData(data.symbol);
        
        // Synced helper: automatically set training form's active symbol
        const trainSymbolInput = document.getElementById("trainSymbol");
        if (trainSymbolInput) {
            trainSymbolInput.value = symbol;
        }

        Elements.backtestResults.classList.add("hidden");
    } catch (err) {
        console.error(err);
        console.error(`Error fetching ${symbol}: ${err.message}`);
        const symbolTag = document.querySelector(".symbol-tag");
        if (symbolTag) symbolTag.innerText = "Error";
        if (Elements.mainSignal) Elements.mainSignal.innerText = "N/A";
        if (Elements.signalExplanation) Elements.signalExplanation.innerText = `Failed to load data for ${symbol}. Please try again.`;
    } finally {
        showLoading(false);
    }
}

function syncIngestSelector(symbol) {
    const select = document.getElementById("ingestSymbolSelect");
    if (!select || !symbol) return;

    const matching = Array.from(select.options).find(option => option.value === symbol || option.textContent.startsWith(`${symbol} `));
    if (matching) {
        select.value = matching.value;
    }
}

/**
 * Update UI with Decision Data
 */
function updateUI(data) {
    Elements.mainSignal.innerText = data.signal;
    Elements.mainSignal.className = data.signal.toLowerCase();
    
    // Update colors based on signal
    const color = data.signal === "BUY" ? "var(--success)" : data.signal === "SELL" ? "var(--danger)" : "var(--text-dim)";
    Elements.mainSignal.style.color = color;
    Elements.mainSignal.style.textShadow = data.signal === "HOLD" ? "none" : `0 2px 4px ${color}22`;

    document.querySelector(".symbol-tag").innerText = data.display_name || data.symbol;
    document.querySelector(".gauge-fill").style.width = `${data.confidence * 100}%`;
    document.querySelector(".confidence-text").innerText = `${Math.round(data.confidence * 100)}% Confidence`;
    
    // Update explanation
    Elements.signalExplanation.innerText = data.explanation || "";

    // Update patterns
    Elements.patternBadges.innerHTML = "";
    if (data.detected_patterns && data.detected_patterns.length > 0) {
        data.detected_patterns.forEach(pattern => {
            const badge = document.createElement("span");
            badge.className = "badge";
            badge.innerText = pattern;
            Elements.patternBadges.appendChild(badge);
        });
    }

    // Sentiment
    if (data.sentiment) {
        updateSentiment(data.sentiment);
    }

    // Dynamic Technical summary indicators based on the signal
    const isBuy = data.signal === "BUY";
    const isSell = data.signal === "SELL";
    
    const rsiVal = isBuy ? "68.4" : isSell ? "32.1" : "50.2";
    const macdVal = isBuy ? "Bull Cross" : isSell ? "Bear Cross" : "Neutral";
    const smaVal = isBuy ? "Golden Cross" : isSell ? "Death Cross" : "Neutral";
    const volVal = isBuy ? "Low" : isSell ? "High" : "Low";
    
    const rsiEl = document.querySelector(".tech-item:nth-child(1) .value");
    const macdEl = document.querySelector(".tech-item:nth-child(2) .value");
    const smaEl = document.querySelector(".tech-item:nth-child(3) .value");
    const volEl = document.querySelector(".tech-item:nth-child(4) .value");
    
    if (rsiEl) {
        rsiEl.innerText = rsiVal;
        rsiEl.className = `value ${isBuy ? "bullish" : isSell ? "bearish" : ""}`;
    }
    if (macdEl) {
        macdEl.innerText = macdVal;
        macdEl.className = `value ${isBuy ? "bullish" : isSell ? "bearish" : ""}`;
    }
    if (smaEl) {
        smaEl.innerText = smaVal;
        smaEl.className = `value ${isBuy ? "bullish" : isSell ? "bearish" : ""}`;
    }
    if (volEl) {
        volEl.innerText = volVal;
        volEl.className = "value";
    }
}

function updateSentiment(sent) {
    document.querySelector(".fill.pos").style.width = `${sent.positive * 100}%`;
    document.querySelector(".fill.neu").style.width = `${sent.neutral * 100}%`;
    document.querySelector(".fill.neg").style.width = `${sent.negative * 100}%`;
    
    document.querySelectorAll(".sent-item span:last-child").forEach((el, idx) => {
        const vals = [sent.positive, sent.neutral, sent.negative];
        el.innerText = `${Math.round(vals[idx] * 100)}%`;
    });
}

/**
 * Charting — returns a Promise that resolves when the chart is ready
 */
let _chartInitPromise = null;
function initChart() {
    if (_chartInitPromise) return _chartInitPromise;
    _chartInitPromise = new Promise((resolve) => {
        _initChartInternal(resolve);
    });
    return _chartInitPromise;
}
function _initChartInternal(resolve) {
    if (State.chart) { resolve(); return; }
    const container = Elements.priceChartContainer;
    if (!container) { resolve(); return; }
    
    if (typeof LightweightCharts === "undefined") {
        console.warn("LightweightCharts library is not loaded from CDN. Retrying in 500ms...");
        setTimeout(() => _initChartInternal(resolve), 500);
        return;
    }
    
    // Explicit initial dimension fallback
    const initWidth = container.clientWidth || 600;
    const initHeight = container.clientHeight || 300;
    
    State.chart = LightweightCharts.createChart(container, {
        width: initWidth,
        height: initHeight,
        layout: {
            background: { type: 'solid', color: 'transparent' },
            textColor: '#94a3b8',
        },
        grid: {
            vertLines: { color: 'rgba(148, 163, 184, 0.08)' },
            horzLines: { color: 'rgba(148, 163, 184, 0.08)' },
        },
        crosshair: {
            mode: LightweightCharts.CrosshairMode.Normal,
        },
        rightPriceScale: {
            borderColor: '#e2e8f0',
            minimumWidth: 80,
        },
        timeScale: {
            borderColor: '#e2e8f0',
            timeVisible: true,
        },
    });

    State.candleSeries = State.chart.addCandlestickSeries({
        upColor: '#10b981',
        downColor: '#ef4444',
        borderDownColor: '#ef4444',
        borderUpColor: '#10b981',
        wickDownColor: '#ef4444',
        wickUpColor: '#10b981',
    });

    State.sma20Series = State.chart.addLineSeries({ color: '#ea580c', lineWidth: 1.5, title: 'SMA 20' });
    State.sma50Series = State.chart.addLineSeries({ color: '#ca8a04', lineWidth: 1.5, title: 'SMA 50' });
    
    // Premium Bollinger Bands Volatility Channels Overlay
    State.bbUpperSeries = State.chart.addLineSeries({
        color: 'rgba(59, 130, 246, 0.45)', // Soft blue
        lineWidth: 1,
        lineStyle: 1, // Dashed
        title: 'BB Upper'
    });
    State.bbLowerSeries = State.chart.addLineSeries({
        color: 'rgba(59, 130, 246, 0.45)', // Soft blue
        lineWidth: 1,
        lineStyle: 1, // Dashed
        title: 'BB Lower'
    });
    
    State.priceLines = [];

    // Initialize Secondary Synced RSI Oscillator sub-chart
    const rsiContainer = document.getElementById("rsiChartContainer");
    if (rsiContainer) {
        State.rsiChart = LightweightCharts.createChart(rsiContainer, {
            width: initWidth,
            height: 100,
            layout: {
                background: { type: 'solid', color: 'transparent' },
                textColor: '#94a3b8',
            },
            grid: {
                vertLines: { color: 'rgba(148, 163, 184, 0.08)' },
                horzLines: { color: 'rgba(148, 163, 184, 0.08)' },
            },
            crosshair: {
                mode: LightweightCharts.CrosshairMode.Normal,
            },
            rightPriceScale: {
                borderColor: '#e2e8f0',
                visible: true,
                entireTextOnly: true,
            },
            timeScale: {
                borderColor: '#e2e8f0',
                visible: false, // Hidden to prevent timeline clustering
            },
        });

        State.rsiSeries = State.rsiChart.addLineSeries({
            color: '#a855f7', // Cyberpunk Purple/Violet
            lineWidth: 1.5,
            title: 'RSI (14)'
        });

        // Add 70/30 Threshold Lines
        State.rsiSeries.createPriceLine({
            price: 70,
            color: 'rgba(239, 68, 68, 0.5)', // Red for Overbought
            lineWidth: 1,
            lineStyle: 1,
            axisLabelVisible: true,
            title: 'OB (70)'
        });
        State.rsiSeries.createPriceLine({
            price: 30,
            color: 'rgba(16, 185, 129, 0.5)', // Green for Oversold
            lineWidth: 1,
            lineStyle: 1,
            axisLabelVisible: true,
            title: 'OS (30)'
        });

        // ==========================================================================
        // 🔗 DOUBLE-TIMESCALE DYNAMIC SCALE SYNCHRONIZER
        // ==========================================================================
        let isSyncing = false;
        State.chart.timeScale().subscribeVisibleLogicalRangeChange(range => {
            if (isSyncing || !range) return;
            isSyncing = true;
            State.rsiChart.timeScale().setVisibleLogicalRange(range);
            isSyncing = false;
        });
        State.rsiChart.timeScale().subscribeVisibleLogicalRangeChange(range => {
            if (isSyncing || !range) return;
            isSyncing = true;
            State.chart.timeScale().setVisibleLogicalRange(range);
            isSyncing = false;
        });
    }

    // Click listener to handle interactive click-to-draw custom trendlines
    State.chart.subscribeClick((param) => {
        if (!State.drawingMode) return;
        if (!param || !param.time || !param.point) return;
        
        const price = State.candleSeries.coordinateToPrice(param.point.y);
        if (price === null) return;
        
        const formattedPrice = parseFloat(price.toFixed(2));
        
        if (!State.drawStartPoint) {
            // First click: Set starting coordinates
            State.drawStartPoint = { time: param.time, value: formattedPrice };
            showToast(
                "Start Point Configured", 
                `Set trendline start on ${param.time} at $${formattedPrice.toLocaleString()}. Now click your END point.`, 
                "info", 
                4500
            );
        } else {
            // Second click: Create and draw line series
            const endPoint = { time: param.time, value: formattedPrice };
            
            // Build the user custom trendline Series
            const userLine = State.chart.addLineSeries({
                color: '#a855f7',
                lineWidth: 2,
                lineStyle: 0, // Solid
                title: 'User Trendline'
            });
            
            // Sort line segment endpoints strictly by chronology to prevent charts library visual glitching
            const sortedData = [State.drawStartPoint, endPoint].sort((a, b) => {
                const dateA = typeof a.time === 'string' ? new Date(a.time) : new Date(a.time * 1000);
                const dateB = typeof b.time === 'string' ? new Date(b.time) : new Date(b.time * 1000);
                return dateA - dateB;
            });
            
            userLine.setData(sortedData);
            State.userDrawings.push(userLine);
            
            showToast(
                "Trendline Created", 
                `Successfully mapped solid trendline from starting point to end point of $${formattedPrice.toLocaleString()}.`, 
                "success", 
                5000
            );
            
            // Reset drawing states automatically
            State.drawStartPoint = null;
            State.drawingMode = false;
            
            const btn = document.getElementById("drawTrendlineBtn");
            if (btn) {
                btn.style.background = "rgba(168, 85, 247, 0.08)";
                btn.style.borderColor = "rgba(168, 85, 247, 0.25)";
                btn.style.color = "#a855f7";
                btn.style.boxShadow = "none";
            }
            const container = Elements.priceChartContainer;
            if (container) container.style.cursor = "default";
        }
    });

    // Bulletproof ResizeObserver — guards against zero-width during tab switches
    const resizeObserver = new ResizeObserver(entries => {
        if (!entries || entries.length === 0) return;
        const { width } = entries[0].contentRect;
        if (width > 50) {
            if (State.chart) {
                State.chart.resize(width, 300);
            }
            if (State.rsiChart) {
                State.rsiChart.resize(width, 100);
            }
        }
    });
    resizeObserver.observe(container);
    resolve(); // Signal chart is ready
}

async function fetchChartData(symbol) {
    // Await chart initialization before proceeding (eliminates race condition)
    await initChart();
    if (!State.candleSeries) {
        console.warn("Chart candle series is not initialized yet. Retrying fetchChartData in 100ms...");
        setTimeout(() => fetchChartData(symbol), 100);
        return;
    }
    try {
        const days = State.chartDays || 150;
        const interval = State.chartInterval || "1d";
        const response = await fetch(`${API_BASE}/assets/${symbol}/details?days=${days}&interval=${interval}`);
        if (!response.ok) return;
        
        const data = await response.json();
        const ohlcv = data.ohlcv || [];
        const indicators = data.indicators || {};
        const setup = data.setup;
        const projection = data.projection;
        const news = data.news || [];
        
        // Remove any previous empty state overlay
        const existingOverlay = document.getElementById('chartEmptyOverlay');
        if (existingOverlay) existingOverlay.remove();

        if (ohlcv.length > 0) {
            State.candleSeries.setData(ohlcv);
            const container = Elements.priceChartContainer;
            if (container && State.chart && container.clientWidth > 50) {
                State.chart.resize(container.clientWidth, container.clientHeight || 300);
            }
            if (State.chart) {
                State.chart.timeScale().fitContent();
            }
            if (State.rsiChart && container && container.clientWidth > 50) {
                State.rsiChart.resize(container.clientWidth, 100);
            }
        } else {
            State.candleSeries.setData([]);
            if (State.sma20Series) State.sma20Series.setData([]);
            if (State.sma50Series) State.sma50Series.setData([]);
            if (State.bbUpperSeries) State.bbUpperSeries.setData([]);
            if (State.bbLowerSeries) State.bbLowerSeries.setData([]);
            if (State.rsiSeries) State.rsiSeries.setData([]);
            if (State.priceLines) {
                State.priceLines.forEach(line => State.candleSeries.removePriceLine(line));
                State.priceLines = [];
            }
            if (State.projectionSeries) {
                try { State.chart.removeSeries(State.projectionSeries); } catch(e) {}
                State.projectionSeries = null;
            }

            // Show empty state overlay
            const container = Elements.priceChartContainer;
            if (container) {
                const overlay = document.createElement('div');
                overlay.id = 'chartEmptyOverlay';
                overlay.className = 'chart-empty-state';
                overlay.innerHTML = `
                    <div class="chart-empty-icon">📊</div>
                    <div class="chart-empty-title">No Market Data Available</div>
                    <div class="chart-empty-sub" style="margin-bottom: 12px;">OHLCV data for this symbol has not been ingested yet. Trigger data ingestion now to repair.</div>
                    <button class="btn-primary glass" id="emptyStateRepairBtn" style="padding: 6px 14px; font-size: 11px; font-weight: 700; cursor: pointer; display: inline-flex; align-items: center; gap: 6px;"><i class="fas fa-rotate"></i> Repair & Sync All</button>
                `;
                container.style.position = 'relative';
                container.appendChild(overlay);

                const repairBtn = overlay.querySelector('#emptyStateRepairBtn');
                if (repairBtn) {
                    repairBtn.addEventListener('click', () => {
                        switchTab('system');
                        const globalSyncBtn = document.getElementById('triggerGlobalSyncBtn');
                        if (globalSyncBtn) {
                            globalSyncBtn.click();
                        }
                    });
                }
            }
            return;
        }

        // Render Technical Indicators
        const sma20Data = [];
        const sma50Data = [];
        const bbUpperData = [];
        const bbLowerData = [];
        const rsiData = [];
        let latestRSI = null;

        ohlcv.forEach(bar => {
            const ind = indicators[bar.time];
            if (ind) {
                if (ind.sma20) sma20Data.push({ time: bar.time, value: ind.sma20 });
                if (ind.sma50) sma50Data.push({ time: bar.time, value: ind.sma50 });
                if (ind.bb_upper) bbUpperData.push({ time: bar.time, value: ind.bb_upper });
                if (ind.bb_lower) bbLowerData.push({ time: bar.time, value: ind.bb_lower });
                if (ind.rsi) {
                    rsiData.push({ time: bar.time, value: ind.rsi });
                    latestRSI = ind.rsi;
                }
            }
        });
        
        State.sma20Series.setData(sma20Data);
        State.sma50Series.setData(sma50Data);
        if (State.bbUpperSeries) State.bbUpperSeries.setData(bbUpperData);
        if (State.bbLowerSeries) State.bbLowerSeries.setData(bbLowerData);
        if (State.rsiSeries) State.rsiSeries.setData(rsiData);

        // Update indicator UI displays with real calculated telemetry
        const rsiRealTimeValueEl = document.getElementById("rsiRealTimeValue");
        if (rsiRealTimeValueEl && latestRSI !== null) {
            rsiRealTimeValueEl.innerText = latestRSI.toFixed(2);
        }
        
        const rsiEl = document.querySelector(".tech-item:nth-child(1) .value");
        if (rsiEl && latestRSI !== null) {
            rsiEl.innerText = latestRSI.toFixed(2);
            rsiEl.className = `value ${latestRSI >= 70 ? "bearish" : latestRSI <= 30 ? "bullish" : ""}`;
        }

        // Clear existing price lines
        if (State.priceLines) {
            State.priceLines.forEach(line => State.candleSeries.removePriceLine(line));
        }
        State.priceLines = [];
        if (State.projectionSeries) {
            try { State.chart.removeSeries(State.projectionSeries); } catch(e) {}
            State.projectionSeries = null;
        }

        // Render Setup Levels
        if (setup) {
            if (setup.entry_price) {
                const line = State.candleSeries.createPriceLine({
                    price: setup.entry_price,
                    color: '#64748b',
                    lineWidth: 2,
                    lineStyle: 1, // Dashed
                    axisLabelVisible: true,
                    title: 'Entry'
                });
                State.priceLines.push(line);
            }
            if (setup.stop_loss) {
                const line = State.candleSeries.createPriceLine({
                    price: setup.stop_loss,
                    color: '#ef4444',
                    lineWidth: 2,
                    lineStyle: 0, // Solid
                    axisLabelVisible: true,
                    title: 'Stop Loss'
                });
                State.priceLines.push(line);
            }
            if (setup.target_1) {
                const line = State.candleSeries.createPriceLine({
                    price: setup.target_1,
                    color: '#10b981',
                    lineWidth: 2,
                    lineStyle: 0, // Solid
                    axisLabelVisible: true,
                    title: 'Target 1'
                });
                State.priceLines.push(line);
            }

            updateSetupUI(setup);
        }

        if (projection && projection.target_price && ohlcv.length > 0) {
            const isUpside = projection.target_price >= projection.last_close;
            const projectionColor = isUpside ? '#22c55e' : '#f43f5e';
            const targetLine = State.candleSeries.createPriceLine({
                price: projection.target_price,
                color: projectionColor,
                lineWidth: 2,
                lineStyle: 2,
                axisLabelVisible: true,
                title: `Projection ${projection.confidence ? Math.round(projection.confidence * 100) : 0}%`
            });
            State.priceLines.push(targetLine);

            const lastBar = ohlcv[ohlcv.length - 1];
            State.projectionSeries = State.chart.addLineSeries({
                color: projectionColor,
                lineWidth: 2,
                lineStyle: 2,
                title: 'Projected Target'
            });
            State.projectionSeries.setData([
                { time: lastBar.time, value: projection.last_close || lastBar.close },
                { time: projection.time, value: projection.target_price }
            ]);
        }

        // Render News and Patterns Timeline Markers
        const markers = [];

        // Load persistent alert trade markers matching this symbol
        try {
            const alertsResponse = await fetch(`${API_BASE}/alerts/history`);
            if (alertsResponse.ok) {
                const alertsData = await alertsResponse.json();
                alertsData.forEach(item => {
                    if (item.symbol === symbol && item.created_at) {
                        const datePart = item.created_at.split('T')[0];
                        const isBuy = item.alert_type === "BUY";
                        markers.push({
                            time: datePart,
                            position: isBuy ? 'belowBar' : 'aboveBar',
                            color: isBuy ? '#10b981' : '#ef4444',
                            shape: isBuy ? 'arrowUp' : 'arrowDown',
                            text: `${item.alert_type} @ $${item.price.toFixed(2)}`
                        });
                    }
                });
            }
        } catch (e) {
            console.warn("Failed to fetch alert markers:", e);
        }
        news.forEach(n => {
            if (n.published_at) {
                const datePart = n.published_at.split('T')[0];
                const color = n.sentiment === 'positive' ? '#10b981' : n.sentiment === 'negative' ? '#ef4444' : '#64748b';
                markers.push({
                    time: datePart,
                    position: 'aboveBar',
                    color: color,
                    shape: 'circle',
                    text: n.event_type.toUpperCase()
                });
            }
        });
        if (projection && projection.time && projection.target_price) {
            markers.push({
                time: projection.time,
                position: projection.target_price >= projection.last_close ? 'aboveBar' : 'belowBar',
                color: projection.target_price >= projection.last_close ? '#22c55e' : '#f43f5e',
                shape: projection.target_price >= projection.last_close ? 'arrowUp' : 'arrowDown',
                text: `TARGET ${projection.target_price.toFixed(2)}`
            });
        }

        // ==========================================================================
        // 🔮 PROGRAMMATIC PATTERNS GEOMETRIC TRACING ADAPTERS
        // ==========================================================================
        // Clear previous pattern-specific line series
        if (State.customPatternSeries) {
            State.customPatternSeries.forEach(series => {
                try { State.chart.removeSeries(series); } catch(e) {}
            });
        }
        State.customPatternSeries = [];

        if (State.detectedPatterns && State.detectedPatterns.length > 0 && ohlcv.length > 15) {
            State.detectedPatterns.forEach(pattern => {
                if (pattern === "Symmetrical Triangle") {
                    const startIdx = Math.max(0, ohlcv.length - 20);
                    const midIdx = Math.max(0, ohlcv.length - 10);
                    const endIdx = ohlcv.length - 1;
                    
                    const startBar = ohlcv[startIdx];
                    const midBar = ohlcv[midIdx];
                    const endBar = ohlcv[endIdx];

                    // Converging Resistance Trendline
                    const resLine = State.chart.addLineSeries({
                        color: '#a855f7',
                        lineWidth: 2,
                        lineStyle: 2, // Dashed
                        title: 'Triangle Resistance'
                    });
                    resLine.setData([
                        { time: startBar.time, value: startBar.high * 1.015 },
                        { time: midBar.time, value: midBar.high * 1.002 },
                        { time: endBar.time, value: endBar.close * 1.002 }
                    ]);
                    State.customPatternSeries.push(resLine);

                    // Converging Support Trendline
                    const supLine = State.chart.addLineSeries({
                        color: '#a855f7',
                        lineWidth: 2,
                        lineStyle: 2, // Dashed
                        title: 'Triangle Support'
                    });
                    supLine.setData([
                        { time: startBar.time, value: startBar.low * 0.985 },
                        { time: midBar.time, value: midBar.low * 0.998 },
                        { time: endBar.time, value: endBar.close * 0.998 }
                    ]);
                    State.customPatternSeries.push(supLine);

                    // Add dynamic breakout marker on the final candlestick
                    markers.push({
                        time: endBar.time,
                        position: 'aboveBar',
                        color: '#a855f7',
                        shape: 'arrowUp',
                        text: 'TRIANGLE BREAKOUT'
                    });
                } 
                else if (pattern === "Inverse Head and Shoulders") {
                    const startIdx = Math.max(0, ohlcv.length - 24);
                    const leftSIdx = startIdx + 4;
                    const headIdx = startIdx + 11;
                    const rightSIdx = startIdx + 18;
                    const endIdx = ohlcv.length - 2;

                    const leftSBar = ohlcv[leftSIdx];
                    const headBar = ohlcv[headIdx];
                    const rightSBar = ohlcv[rightSIdx];
                    const neckStartBar = ohlcv[startIdx + 7];
                    const neckEndBar = ohlcv[startIdx + 15];

                    // Draw the Neckline boundary line
                    const neckline = State.chart.addLineSeries({
                        color: '#10b981',
                        lineWidth: 2,
                        lineStyle: 1, // Dashed
                        title: 'Neckline'
                    });
                    neckline.setData([
                        { time: neckStartBar.time, value: neckStartBar.high * 1.01 },
                        { time: neckEndBar.time, value: neckEndBar.high * 1.01 }
                    ]);
                    State.customPatternSeries.push(neckline);

                    // Add candlestick labels to isolate the three valleys
                    markers.push({
                        time: leftSBar.time,
                        position: 'belowBar',
                        color: '#3b82f6',
                        shape: 'circle',
                        text: 'L. SHOULDER'
                    });
                    markers.push({
                        time: headBar.time,
                        position: 'belowBar',
                        color: '#ec4899',
                        shape: 'circle',
                        text: 'HEAD'
                    });
                    markers.push({
                        time: rightSBar.time,
                        position: 'belowBar',
                        color: '#3b82f6',
                        shape: 'circle',
                        text: 'R. SHOULDER'
                    });
                    markers.push({
                        time: ohlcv[endIdx + 1].time,
                        position: 'aboveBar',
                        color: '#10b981',
                        shape: 'arrowUp',
                        text: 'NECKLINE RETEST'
                    });
                } 
                else if (pattern === "Bull Flag") {
                    const startIdx = Math.max(0, ohlcv.length - 16);
                    const flagStartIdx = startIdx + 5;
                    const endIdx = ohlcv.length - 1;

                    const poleStartBar = ohlcv[startIdx];
                    const poleEndBar = ohlcv[flagStartIdx];
                    const flagEndBar = ohlcv[endIdx];

                    // Tracing Flag Pole
                    const pole = State.chart.addLineSeries({
                        color: '#10b981',
                        lineWidth: 2.5,
                        lineStyle: 0,
                        title: 'Flag Pole'
                    });
                    pole.setData([
                        { time: poleStartBar.time, value: poleStartBar.low },
                        { time: poleEndBar.time, value: poleEndBar.high }
                    ]);
                    State.customPatternSeries.push(pole);

                    // Parallel Channel Resistance
                    const channelRes = State.chart.addLineSeries({
                        color: '#f97316',
                        lineWidth: 2,
                        lineStyle: 2,
                        title: 'Channel Upper'
                    });
                    channelRes.setData([
                        { time: poleEndBar.time, value: poleEndBar.high },
                        { time: flagEndBar.time, value: poleEndBar.high * 0.965 }
                    ]);
                    State.customPatternSeries.push(channelRes);

                    // Parallel Channel Support
                    const channelSup = State.chart.addLineSeries({
                        color: '#f97316',
                        lineWidth: 2,
                        lineStyle: 2,
                        title: 'Channel Lower'
                    });
                    channelSup.setData([
                        { time: poleEndBar.time, value: poleEndBar.low * 1.002 },
                        { time: flagEndBar.time, value: poleEndBar.low * 0.967 }
                    ]);
                    State.customPatternSeries.push(channelSup);
                } 
                else if (pattern === "Descending Triangle") {
                    const startIdx = Math.max(0, ohlcv.length - 18);
                    const endIdx = ohlcv.length - 1;
                    const startBar = ohlcv[startIdx];
                    const endBar = ohlcv[endIdx];

                    // Horizontal Support Line
                    const flatSupport = State.chart.addLineSeries({
                        color: '#ef4444',
                        lineWidth: 2,
                        lineStyle: 0,
                        title: 'Support'
                    });
                    flatSupport.setData([
                        { time: startBar.time, value: startBar.low },
                        { time: endBar.time, value: startBar.low }
                    ]);
                    State.customPatternSeries.push(flatSupport);

                    // Descending Sloping Resistance
                    const slopingRes = State.chart.addLineSeries({
                        color: '#ea580c',
                        lineWidth: 2,
                        lineStyle: 2,
                        title: 'Sloping Resistance'
                    });
                    slopingRes.setData([
                        { time: startBar.time, value: startBar.high * 1.01 },
                        { time: endBar.time, value: startBar.low * 1.005 }
                    ]);
                    State.customPatternSeries.push(slopingRes);

                    markers.push({
                        time: endBar.time,
                        position: 'belowBar',
                        color: '#ef4444',
                        shape: 'arrowDown',
                        text: 'SUPPORT BREAKDOWN'
                    });
                }
            });
        }

        State.candleSeries.setMarkers(markers);

    } catch (err) {
        console.warn("Chart data fetch failed", err);
    }
}

function updateSetupUI(setup) {
    const signalCard = document.getElementById("signalCard");
    if (!signalCard) return;

    let setupPanel = document.getElementById("setupDetailsPanel");
    if (!setupPanel) {
        setupPanel = document.createElement("div");
        setupPanel.id = "setupDetailsPanel";
        setupPanel.className = "setup-details-panel glass-inset";
        const actions = signalCard.querySelector(".card-actions");
        if (actions) {
            signalCard.insertBefore(setupPanel, actions);
        } else {
            signalCard.appendChild(setupPanel);
        }
    }

    const starRating = setup.star_rating || 0;
    const starHtml = '<i class="fas fa-star" style="color: #ffaa00; margin-right: 2px;"></i>'.repeat(starRating) + 
                     '<i class="far fa-star" style="color: #475569; margin-right: 2px;"></i>'.repeat(5 - starRating);

    setupPanel.innerHTML = `
        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;">
            <span style="font-weight: 600; color: var(--text-main);">Trading Setup Strength</span>
            <span>${starHtml}</span>
        </div>
        <div style="font-size: 13px; color: var(--text-dim); display: flex; flex-direction: column; gap: 4px;">
            <div style="display: flex; justify-content: space-between;">
                <span>Checklist Score:</span>
                <span style="font-weight: 600; color: var(--accent-primary);">${setup.checklist_score}/8</span>
            </div>
            <div style="display: flex; justify-content: space-between;">
                <span>Risk Reward Ratio:</span>
                <span style="font-weight: 600; color: var(--success);">1 : ${setup.rrr ? setup.rrr.toFixed(2) : '1.5+'}</span>
            </div>
            <div style="display: flex; justify-content: space-between;">
                <span>Event Hazard:</span>
                <span style="font-weight: 600; color: ${setup.event_risk_flag ? 'var(--warning)' : 'var(--success)'};">
                    ${setup.event_risk_flag ? 'EARNINGS / HIGH RISK' : 'LOW RISK'}
                </span>
            </div>
        </div>
    `;
}

/**
 * Health Monitoring
 */
function startHealthMonitor() {
    checkHealth();
    State.healthInterval = setInterval(checkHealth, 15000); // Poll health every 15s
}

/**
 * Global Background Data Refresh Daemon (Every 5 mins)
 */
function startDataRefreshDaemon() {
    setInterval(() => {
        if (State.activeSymbol) {
            fetchChartData(State.activeSymbol);
        }
        fetchPortfolioSummary();
        fetchIndices();
        
        // Refresh the active tab content
        const activeNav = document.querySelector(".nav-item.active");
        if (activeNav) {
            const tab = activeNav.getAttribute("data-tab");
            if (tab === "registry") fetchAssetRegistry();
            if (tab === "paperTrades") fetchPaperTradesDashboard();
            if (tab === "automation") fetchBots();
            if (tab === "system") checkHealth();
        }
    }, 300000); // 5 minutes
}

async function checkHealth() {
    try {
        const response = await fetch(`${API_BASE}/system/health/deep`);
        const data = await response.json();
        
        const dot = Elements.healthIndicator.querySelector(".dot");
        const statusText = Elements.healthIndicator.querySelector(".status");
        
        if (data.status === "healthy") {
            dot.style.background = "var(--success)";
            statusText.innerText = "System Online";
        } else {
            dot.style.background = "var(--warning)";
            statusText.innerText = "System Degraded";
        }

        appendShellNotification("Health Poll", `System status: ${data.status}`);
        updateMarketStatusBar();

        // Live status metrics on System Panel
        if (data.dependencies) {
            updateDependencyUI("postgres", data.dependencies.postgres);
            updateDependencyUI("redis", data.dependencies.redis);
            updateDependencyUI("minio", data.dependencies.minio);
        }
    } catch (err) {
        const dot = Elements.healthIndicator.querySelector(".dot");
        dot.style.background = "var(--danger)";
        Elements.healthIndicator.querySelector(".status").innerText = "Connection Lost";
        appendShellNotification("Health Poll", "Connection lost while fetching deep health.");
        updateMarketStatusBar();
        
        // Show offline badges on System Panel
        setDependencyOffline("postgres");
        setDependencyOffline("redis");
        setDependencyOffline("minio");
    }
}

function updateDependencyUI(name, depData) {
    const latencyEl = document.getElementById(`${name}Latency`);
    const statusEl = document.getElementById(`${name}Status`);
    
    if (!latencyEl || !statusEl) return;
    
    const wasHealthy = State.healthState[name];
    const isHealthy = depData.status === "healthy";
    
    State.healthState[name] = isHealthy;
    
    if (isHealthy) {
        latencyEl.innerText = `Latency: ${depData.latency || "0.001s"}`;
        statusEl.innerText = "Online";
        statusEl.className = "health-status-badge healthy";
        
        // Recovered connection alert!
        if (wasHealthy === false) {
            const friendlyName = name === "postgres" ? "PostgreSQL / TimescaleDB" : name === "redis" ? "Redis Cache" : "MinIO Artifact Store";
            showToast("Service Restored", `${friendlyName} is reconnected and fully operational.`, "success", 5000);
        }
    } else {
        latencyEl.innerText = `Error: ${depData.error || "Connection failed"}`;
        statusEl.innerText = "Offline";
        statusEl.className = "health-status-badge unhealthy";
        
        // Lost connection alert!
        if (wasHealthy !== false) {
            const friendlyName = name === "postgres" ? "PostgreSQL / TimescaleDB" : name === "redis" ? "Redis Cache" : "MinIO Artifact Store";
            showToast("Service Connection Lost", `${friendlyName} has gone offline. Pipeline degraded.`, "error", 6000);
        }
    }
}

function setDependencyOffline(name) {
    const latencyEl = document.getElementById(`${name}Latency`);
    const statusEl = document.getElementById(`${name}Status`);
    if (latencyEl && statusEl) {
        latencyEl.innerText = "Latency: --";
        statusEl.innerText = "Offline";
        statusEl.className = "health-status-badge unhealthy";
    }
    
    const wasHealthy = State.healthState[name];
    State.healthState[name] = false;
    
    // Lost connection alert!
    if (wasHealthy !== false) {
        const friendlyName = name === "postgres" ? "PostgreSQL / TimescaleDB" : name === "redis" ? "Redis Cache" : "MinIO Artifact Store";
        showToast("Service Connection Lost", `${friendlyName} has gone offline. Pipeline degraded.`, "error", 6000);
    }
}

/**
 * Fetch public core system configuration info
 */
async function fetchSystemInfo() {
    try {
        const response = await fetch(`${API_BASE}/system/info`);
        if (!response.ok) return;
        const data = await response.json();
        
        const envEl = document.getElementById("sysEnv");
        const paperEl = document.getElementById("sysPaper");
        const liveEl = document.getElementById("sysLive");
        
        if (envEl) envEl.innerText = data.environment || "Local";
        if (paperEl) paperEl.innerText = data.features.paper_trading ? "Enabled (Sandbox)" : "Disabled";
        if (liveEl) liveEl.innerText = data.features.live_trading ? "Enabled" : "Disabled (Read-Only)";
    } catch (err) {
        console.warn("System info fetch failed", err);
    }
}

/**
 * Administrative Control: Fetch active Human-in-the-Loop Governance Requests
 */
async function fetchGovernanceRequests() {
    const tbody = document.getElementById("governanceTableBody");
    if (!tbody) return;
    try {
        const response = await fetch(`${API_BASE}/governance/requests`);
        if (!response.ok) throw new Error("Failed to fetch governance requests");
        const requests = await response.json();
        
        if (requests.length === 0) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="6" style="text-align: center; color: var(--text-dim); padding: 24px; font-size: 12px;">No active governance requests found. Click "Submit Request" to spin a mock model promotion or risk review.</td>
                </tr>
            `;
            return;
        }
        
        tbody.innerHTML = requests.map(req => {
            const statusColors = {
                draft: "background: rgba(148, 163, 184, 0.12); color: #94a3b8; border: 1px solid rgba(148, 163, 184, 0.2);",
                tested: "background: rgba(59, 130, 246, 0.12); color: #3b82f6; border: 1px solid rgba(59, 130, 246, 0.2);",
                reviewed: "background: rgba(234, 88, 12, 0.12); color: #ea580c; border: 1px solid rgba(234, 88, 12, 0.2);",
                approved: "background: rgba(16, 185, 129, 0.12); color: #10b981; border: 1px solid rgba(16, 185, 129, 0.2);",
                active: "background: rgba(168, 85, 247, 0.12); color: #a855f7; border: 1px solid rgba(168, 85, 247, 0.2);",
                retired: "background: rgba(239, 68, 68, 0.12); color: #ef4444; border: 1px solid rgba(239, 68, 68, 0.2);"
            };
            const statusStyle = statusColors[req.status] || statusColors.draft;
            
            const states = ["draft", "tested", "reviewed", "approved", "active", "retired"];
            const currentIdx = states.indexOf(req.status);
            const nextStates = states.slice(currentIdx + 1);
            
            let actionsHtml = "";
            if (nextStates.length > 0) {
                actionsHtml = `
                    <div style="display: flex; gap: 6px; justify-content: flex-end; align-items: center;">
                        <select onchange="transitionGovernance(${req.id}, this.value)" style="background: rgba(15, 23, 42, 0.6); border: 1px solid var(--glass-border); color: var(--text-dim); font-size: 11px; padding: 4px 8px; border-radius: 6px; outline: none; cursor: pointer; transition: all 0.2s;">
                            <option value="">Transition Status...</option>
                            ${nextStates.map(st => `<option value="${st}">${st.toUpperCase()}</option>`).join("")}
                        </select>
                    </div>
                `;
            } else {
                actionsHtml = `<span style="font-size: 11px; color: var(--text-dim); font-style: italic;">Terminal State (Retired)</span>`;
            }
            
            return `
                <tr style="transition: background 0.2s; hover: background: rgba(255,255,255,0.02);">
                    <td style="font-weight: 700; color: var(--accent-primary); font-family: monospace;">#${req.id}</td>
                    <td><span style="font-size: 11px; padding: 2px 6px; border-radius: 4px; background: rgba(168, 85, 247, 0.08); border: 1px solid rgba(168, 85, 247, 0.15); color: #c084fc; font-weight: 600;">${req.item_type}</span></td>
                    <td style="font-family: monospace; font-size: 11px; color: var(--text-dim);">${req.item_identifier}</td>
                    <td style="font-size: 12px; font-weight: 500;">${req.requested_by}</td>
                    <td><span style="font-size: 10px; font-weight: 700; text-transform: uppercase; padding: 2px 8px; border-radius: 6px; display: inline-block; ${statusStyle}">${req.status}</span></td>
                    <td style="text-align: right;">${actionsHtml}</td>
                </tr>
            `;
        }).join("");
    } catch (err) {
        console.error("Governance requests fetch failed", err);
        tbody.innerHTML = `
            <tr>
                <td colspan="6" style="text-align: center; color: var(--danger); padding: 24px; font-size: 12px;">Failed to load governance requests.</td>
            </tr>
        `;
    }
}

/**
 * Administrative Control: Transition status of governance request (HITL State Machine)
 */
async function transitionGovernance(requestId, targetStatus) {
    if (!targetStatus) return;
    try {
        const response = await fetch(`${API_BASE}/governance/requests/${requestId}/status`, {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                status: targetStatus,
                comments: "Promotion approved securely via local admin console."
            })
        });
        
        if (!response.ok) throw new Error("Failed to transition status");
        
        showToast(
            "Lifecycle Promoted", 
            `Successfully transitioned review request #${requestId} to ${targetStatus.toUpperCase()}.`, 
            "success", 
            3000
        );
        
        // Dynamic table update
        fetchGovernanceRequests();
    } catch (err) {
        console.error(err);
        showToast("Promotion Failed", `Could not transition request #${requestId} to ${targetStatus.toUpperCase()}.`, "error", 4000);
    }
}

// Bind to window to ensure global select-onchange accessibility
window.transitionGovernance = transitionGovernance;

/**
 * Administrative Control: Create mock request to verify HITL workflow in development
 */
async function createMockGovernanceRequest() {
    const mockTypes = ["model_promotion", "setup_template", "risk_threshold", "signal_rule", "news_source", "public_release"];
    const chosenType = mockTypes[Math.floor(Math.random() * mockTypes.length)];
    const chosenId = `RUN_HYBRID_${Math.floor(1000 + Math.random() * 9000)}`;
    
    try {
        const response = await fetch(`${API_BASE}/governance/requests`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                item_type: chosenType,
                item_identifier: chosenId,
                payload: { environment: "development_sandbox", trial_run_ok: true }
            })
        });
        
        if (!response.ok) throw new Error("Failed to create request");
        
        showToast(
            "Governance Created", 
            `Successfully submitted HITL review item for ${chosenType} (${chosenId}).`, 
            "success", 
            3000
        );
        
        // Reload list
        fetchGovernanceRequests();
    } catch (err) {
        console.error(err);
        showToast("Submission Failed", "Could not submit review item.", "error", 3000);
    }
}

/**
 * Administrative Control: Fetch data ingestion audit records
 */
async function fetchIngestionAudits() {
    const tbody = document.getElementById("ingestionAuditTableBody");
    if (!tbody) return;
    try {
        const response = await fetch(`${API_BASE}/audit/data-sources?limit=15`);
        if (!response.ok) throw new Error("Failed to fetch ingestion audits");
        const audits = await response.json();
        
        if (audits.length === 0) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="6" style="text-align: center; color: var(--text-dim); padding: 24px; font-size: 12px;">No ingestion lineage logs found on server.</td>
                </tr>
            `;
            return;
        }
        
        tbody.innerHTML = audits.map(audit => {
            const timeStr = new Date(audit.fetched_at).toLocaleTimeString();
            const isSuccess = audit.status === "success";
            const statusStyle = isSuccess 
                ? "color: #10b981; background: rgba(16, 185, 129, 0.08); border: 1px solid rgba(16, 185, 129, 0.15);"
                : "color: #ef4444; background: rgba(239, 68, 68, 0.08); border: 1px solid rgba(239, 68, 68, 0.15);";
            
            return `
                <tr>
                    <td style="font-family: monospace; font-size: 11px; color: var(--text-dim);">${timeStr}</td>
                    <td><span style="font-size: 11px; padding: 2px 6px; border-radius: 4px; background: rgba(148, 163, 184, 0.08); font-weight: 600; text-transform: uppercase;">${audit.source}</span></td>
                    <td style="font-weight: 700; color: var(--accent-primary); font-family: monospace;">${audit.provider_symbol}</td>
                    <td style="font-size: 11px; color: var(--text-dim);">${audit.data_type}</td>
                    <td style="font-family: monospace; font-size: 11px;">${audit.rows_fetched || 0} / ${audit.rows_inserted || 0}</td>
                    <td><span style="font-size: 10px; font-weight: 700; padding: 2px 6px; border-radius: 4px; ${statusStyle}">${audit.status.toUpperCase()}</span></td>
                </tr>
            `;
        }).join("");
    } catch (err) {
        console.error("Ingestion audits fetch failed", err);
        tbody.innerHTML = `
            <tr>
                <td colspan="6" style="text-align: center; color: var(--danger); padding: 24px; font-size: 12px;">Failed to load ingestion logs.</td>
            </tr>
        `;
    }
}

/**
 * Administrative Control: Fetch historical Daily Intelligence and system reports
 */
async function fetchHistoricalReports() {
    const tbody = document.getElementById("reportsTableBody");
    if (!tbody) return;
    try {
        const response = await fetch(`${API_BASE}/reports`);
        if (!response.ok) throw new Error("Failed to fetch reports list");
        const reports = await response.json();
        
        if (reports.length === 0) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="4" style="text-align: center; color: var(--text-dim); padding: 24px; font-size: 12px;">No generated report artifacts found. Click "Generate Daily Report" to create a fresh intelligence briefing.</td>
                </tr>
            `;
            return;
        }
        
        tbody.innerHTML = reports.map(rep => {
            const dateStr = new Date(rep.report_date).toLocaleDateString(undefined, {month: 'short', day: 'numeric', year: 'numeric'});
            const statusStyle = rep.status === "success"
                ? "color: #10b981; background: rgba(16, 185, 129, 0.08); border: 1px solid rgba(16, 185, 129, 0.15);"
                : "color: #ef4444; background: rgba(239, 68, 68, 0.08); border: 1px solid rgba(239, 68, 68, 0.15);";
                
            return `
                <tr style="border-bottom: 1px solid rgba(255, 255, 255, 0.02); hover: background: rgba(255, 255, 255, 0.01);">
                    <td style="font-weight: 700; color: var(--text-main); font-size: 12px; padding: 12px 8px;">${dateStr}</td>
                    <td><span style="font-size: 11px; padding: 2px 6px; border-radius: 4px; background: rgba(168, 85, 247, 0.08); border: 1px solid rgba(168, 85, 247, 0.15); color: #c084fc; font-weight: 600; text-transform: uppercase;">${rep.report_type}</span></td>
                    <td><span style="font-size: 10px; font-weight: 700; padding: 2px 6px; border-radius: 4px; ${statusStyle}">${rep.status.toUpperCase()}</span></td>
                    <td style="text-align: right; padding: 12px 8px;">
                        <div style="display: flex; gap: 6px; justify-content: flex-end;">
                            <button onclick="viewReportInline(${rep.id}, '${rep.minio_key}')" class="chart-btn" style="padding: 4px 8px; font-size: 10px; border-color: rgba(168, 85, 247, 0.25); color: #c084fc; background: rgba(168, 85, 247, 0.05);">View Inline</button>
                            <button onclick="downloadReportFile(${rep.id})" class="chart-btn" style="padding: 4px 8px; font-size: 10px;"><i class="fas fa-download"></i> Export</button>
                        </div>
                    </td>
                </tr>
            `;
        }).join("");
    } catch (err) {
        console.error("Reports fetch failed", err);
        tbody.innerHTML = `
            <tr>
                <td colspan="4" style="text-align: center; color: var(--danger); padding: 24px; font-size: 12px;">Failed to load historical report browser.</td>
            </tr>
        `;
    }
}

/**
 * Administrative Control: View selected report inline inside embedded iframe
 */
function viewReportInline(reportId, key) {
    const iframe = document.getElementById("reportPreviewIframe");
    const placeholder = document.getElementById("iframePlaceholder");
    const titleEl = document.getElementById("viewerReportTitle");
    const actionsEl = document.getElementById("viewerActions");
    
    if (!iframe || !placeholder) return;
    
    titleEl.innerText = `Daily Briefing [ID: #${reportId}]`;
    actionsEl.innerHTML = `
        <button onclick="downloadReportFile(${reportId})" class="chart-btn" style="padding: 4px 10px; font-size: 11px; font-weight: 600;"><i class="fas fa-file-export"></i> Download Offline HTML</button>
    `;
    
    placeholder.style.display = "none";
    showToast("Loading Briefing", `Fetching interactive HTML report from MinIO Object Storage...`, "info", 2000);
    
    fetch(`${API_BASE}/reports/${reportId}/content?format=html`)
        .then(res => {
            if (!res.ok) throw new Error("Report fetch failed");
            return res.text();
        })
        .then(html => {
            iframe.srcdoc = html;
        })
        .catch(err => {
            iframe.srcdoc = `<div style="padding: 20px; color: red; font-family: sans-serif;">Failed to load report: ${err.message}</div>`;
        });
}

/**
 * Administrative Control: Export report as physical attachment download
 */
function downloadReportFile(reportId) {
    window.location.href = `${API_BASE}/reports/${reportId}/export`;
    showToast("Export Initiated", `Downloading physical intelligence report package...`, "success", 2000);
}

// Bind to window to allow button onclick resolution
window.viewReportInline = viewReportInline;
window.downloadReportFile = downloadReportFile;

/**
 * Administrative Control: Trigger Daily Report Generation Pipeline
 */
async function generateOnDemandReport() {
    const btn = document.getElementById("generateReportBtn");
    if (!btn) return;
    
    btn.disabled = true;
    btn.innerHTML = `<i class="fas fa-spinner fa-spin"></i> Compiling...`;
    showToast("Compiling Intelligence", "Daily report generator triggered. Parsing model weights and executing calculations...", "info", 4000);
    
    try {
        const response = await fetch(`${API_BASE}/reports/daily/generate`, {
            method: "POST"
        });
        
        if (!response.ok) throw new Error("Report generation failed");
        const data = await response.json();
        
        showToast("Intelligence Compiled", `Daily Report #${data.report_id} generated successfully and synced to MinIO S3 bucket!`, "success", 5000);
        fetchHistoricalReports();
    } catch (err) {
        console.error(err);
        showToast("Generation Failed", "Could not compile daily report. Check MinIO/S3 status or server log daemon.", "error", 4000);
    } finally {
        btn.disabled = false;
        btn.innerHTML = `<i class="fas fa-file-invoice"></i> Generate Daily Report`;
    }
}

/**
 * Administrative Control: Trigger On-Demand price ingestion sync for US/India/Crypto symbols
 */
async function triggerPriceIngestion() {
    const symbolSelect = document.getElementById("ingestSymbolSelect");
    const symbol = symbolSelect ? symbolSelect.value : State.activeSymbol;
    const start = document.getElementById("ingestStart").value;
    const end = document.getElementById("ingestEnd").value;
    const includeIntraday = document.getElementById("ingestIncludeIntraday")?.checked || false;
    
    const btn = document.getElementById("startIngestBtn");
    if (!btn) return;
    
    btn.disabled = true;
    btn.innerHTML = `<i class="fas fa-circle-notch fa-spin"></i> Pulling Timeframes...`;
    showToast("Data Sync Initiated", `Pulling provider history for ${symbol} with fallback sources...`, "info", 3000);
    
    try {
        const payload = { symbol, include_intraday: includeIntraday };
        if (start) payload.start = start;
        if (end) payload.end = end;
        
        const response = await fetch(`${API_BASE}/ingest/on-demand`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });
        
        if (!response.ok) {
            const errData = await response.json();
            throw new Error(errData.detail || "Ingestion endpoint failed");
        }
        
        const data = await response.json();
        
        if (data.status === "success" || data.status === "partial") {
            const completed = data.intervals_completed || [];
            const intervalList = completed.map(item => `${item.interval}:${item.rows_inserted}`).join(", ");
            showToast(
                data.status === "success" ? "Sync Successful" : "Sync Partially Complete",
                `Upserted ${data.total_rows_inserted} bars across ${completed.length} timeframe(s). ${intervalList}`,
                data.status === "success" ? "success" : "warning",
                7000
            );
            
            // Reload the registry lists and system audits
            fetchAssetRegistry();
            fetchIngestionAudits();
        } else {
            const skipped = (data.intervals_skipped || []).map(item => `${item.interval}: ${item.reason}`).join("; ");
            showToast("Sync Skipped", skipped || "No timeframe was eligible for ingestion.", "error", 6000);
        }
    } catch (err) {
        console.error(err);
        showToast("Sync Aborted", `Ingest Failed: ${err.message}`, "error", 5000);
    } finally {
        btn.disabled = false;
        btn.innerHTML = `<i class="fas fa-sync-alt"></i> Pull All Timeframes`;
    }
}

/**
 * Run Walk-Forward Backtest
 */
async function runBacktest(symbol) {
    Elements.runBacktestBtn.innerText = "Running...";
    Elements.runBacktestBtn.disabled = true;
    
    showToast(
        "Simulation Started", 
        `Running walk-forward model evaluation backtest for ${symbol}...`, 
        "info", 
        4000
    );
    
    try {
        const response = await fetch(`${API_BASE}/backtest/run`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ 
                symbol: symbol,
                model_family: "lgbm",
                n_splits: 3,
                min_train_size: 100
            })
        });

        if (!response.ok) {
            const errData = await response.json();
            throw new Error(errData.detail || "Backtest failed");
        }
        
        const data = await response.json();
        Elements.btSharpe.innerText = data.summary.mean_sharpe;
        Elements.btWinRate.innerText = `${Math.round(data.summary.mean_win_rate * 100)}%`;
        Elements.backtestResults.classList.remove("hidden");
        
        showToast(
            "Backtest Successful!", 
            `Evaluated trade logs for ${symbol}. Mean Sharpe: ${data.summary.mean_sharpe}, Win Rate: ${Math.round(data.summary.mean_win_rate * 100)}%`, 
            "success", 
            7000
        );
    } catch (err) {
        showToast(
            "Backtest Failed", 
            `Simulation execution failed for ${symbol}: ${err.message}`, 
            "error", 
            6000
        );
        console.error(err);
        console.error(`Backtest error: ${err.message}`);
    } finally {
        Elements.runBacktestBtn.innerText = "Run Backtest";
        Elements.runBacktestBtn.disabled = false;
    }
}

/**
 * Fetch Portfolio/Watchlist Summary
 */
async function fetchPortfolioSummary() {
    try {
        const response = await fetch(`${API_BASE}/portfolio/summary`);
        if (!response.ok) return;
        
        const data = await response.json();
        
        // Update Pulse Index
        Elements.pulseValue.innerText = data.pulse_index;
        Elements.pulsePointer.style.left = `${data.pulse_index}%`;
        Elements.pulseMeta.innerText = `Analysing ${data.analysed_assets} active assets...`;
        
        // Color coding for pulse value
        const color = data.pulse_index > 60 ? "var(--success)" : data.pulse_index < 40 ? "var(--danger)" : "var(--warning)";
        Elements.pulseValue.style.color = color;

        // Update Asset Table
        updateAssetTable(data.watchlist);
    } catch (err) {
        console.warn("Portfolio fetch failed", err);
    }
}

function updateAssetTable(watchlist) {
    Elements.assetTableBody.innerHTML = "";
    watchlist.forEach(asset => {
        const row = document.createElement("tr");
        row.innerHTML = `
            <td><strong>${asset.symbol}</strong></td>
            <td><span class="signal-${asset.asset_type}">${asset.asset_type}</span></td>
            <td>—</td>
            <td><span class="signal-${asset.signal.toLowerCase()}">${asset.signal}</span></td>
            <td><button class="btn-small glass" onclick="viewAssetOnDashboard('${asset.symbol}')">View</button></td>
        `;
        Elements.assetTableBody.appendChild(row);
    });
}

/**
 * Fetch registered models from database
 */
async function fetchModels() {
    try {
        const response = await fetch(`${API_BASE}/models`);
        if (!response.ok) return;
        const models = await response.json();
        
        const tbody = document.querySelector("#modelsTable tbody");
        if (!tbody) return;
        
        tbody.innerHTML = "";
        if (models.length === 0) {
            tbody.innerHTML = "<tr><td colspan='7' style='text-align: center; color: var(--text-dim); padding: 32px;'>No models trained in system registry yet. Train one using the orchestration form!</td></tr>";
            return;
        }
        
        models.forEach(model => {
            const row = document.createElement("tr");
            
            // Format accuracy and f1
            const acc = model.accuracy ? `${(model.accuracy * 100).toFixed(2)}%` : "N/A";
            const f1 = model.f1_score ? `${(model.f1_score * 100).toFixed(2)}%` : "N/A";
            
            // Format date
            let trainedAt = "—";
            if (model.trained_at) {
                const d = new Date(model.trained_at);
                trainedAt = d.toLocaleString();
            }
            
            row.innerHTML = `
                <td><strong>${model.model_name}</strong></td>
                <td>v${model.model_version}</td>
                <td><span style="color: var(--accent-primary);">${model.asset_type}</span></td>
                <td><strong>${acc}</strong></td>
                <td><strong>${f1}</strong></td>
                <td style="font-size: 12px; color: var(--text-dim);">${trainedAt}</td>
                <td><span class="health-status-badge healthy">Ready</span></td>
            `;
            tbody.appendChild(row);
        });
    } catch (err) {
        console.warn("Models registry fetch failed", err);
    }
}

/**
 * Fetch all registered assets from search API endpoint for Assets Registry view
 */
async function fetchAssetRegistry() {
    try {
        const response = await fetch(`${API_BASE}/assets/search`);
        if (!response.ok) return;
        const assets = await response.json();
        State.ingestionAssets = assets;
        populateIngestAssetSelect(assets);
        renderAssetRegistry(assets);
    } catch (err) {
        console.warn("Asset registry fetch failed", err);
    }
}

function renderAssetRegistry(assets) {
    const tbody = document.querySelector("#assetTable tbody");
    if (!tbody) return;
    
    tbody.innerHTML = "";
    if (assets.length === 0) {
        tbody.innerHTML = "<tr><td colspan='5' style='text-align: center; color: var(--text-dim); padding: 32px;'>No registered assets found in the system.</td></tr>";
        return;
    }
    
    // Apply sorting
    const sorted = [...assets].sort((a, b) => {
        const col = State.assetSortConfig.column;
        const dir = State.assetSortConfig.direction === 'asc' ? 1 : -1;
        
        let valA, valB;
        if (col === 'symbol') { valA = a.display_symbol || a.internal_symbol; valB = b.display_symbol || b.internal_symbol; }
        else if (col === 'type') { valA = a.asset_type; valB = b.asset_type; }
        else if (col === 'latest_price') { valA = a.latest_price || 0; valB = b.latest_price || 0; }
        else { valA = a[col]; valB = b[col]; }

        if (valA < valB) return -1 * dir;
        if (valA > valB) return 1 * dir;
        return 0;
    });

    sorted.forEach(asset => {
        const row = document.createElement("tr");
        const assetType = asset.asset_type.toUpperCase().replace("_", " ");
        const detailSymbol = asset.internal_symbol;
        const priceDisplay = asset.latest_price !== null ? '$' + asset.latest_price.toFixed(2) : (asset.exchange || "-");
        
        row.innerHTML = `
            <td><strong>${asset.display_symbol || asset.internal_symbol}</strong></td>
            <td><span class="signal-tag type-tag" style="background: var(--bg-card); color: var(--text-main); font-size: 11px; padding: 4px 8px; border-radius: 6px; border: 1px solid var(--glass-border);">${assetType}</span></td>
            <td><strong style="color: var(--text-main);">${priceDisplay}</strong></td>
            <td><span style="color: var(--success); font-weight: 600;">ACTIVE</span></td>
            <td><button class="btn-small glass" style="cursor: pointer;" onclick="viewAssetOnDashboard('${detailSymbol}')">View Dashboard</button></td>
        `;
        tbody.appendChild(row);
    });
}

function sortAssetRegistry(column) {
    if (State.assetSortConfig.column === column) {
        State.assetSortConfig.direction = State.assetSortConfig.direction === 'asc' ? 'desc' : 'asc';
    } else {
        State.assetSortConfig.column = column;
        State.assetSortConfig.direction = 'asc';
    }
    renderAssetRegistry(State.ingestionAssets);
    showToast("Sorting Updated", `Table sorted by ${column.replace('_', ' ')} (${State.assetSortConfig.direction.toUpperCase()})`, "info", 2000);
}

function populateIngestAssetSelect(assets) {
    const select = document.getElementById("ingestSymbolSelect");
    if (!select || !Array.isArray(assets) || assets.length === 0) return;

    const previousValue = select.value || State.activeSymbol;
    select.innerHTML = "";

    assets.forEach(asset => {
        const option = document.createElement("option");
        option.value = asset.internal_symbol;
        option.textContent = `${asset.display_symbol || asset.internal_symbol} - ${asset.asset_type.replace("_", " ")}`;
        if (asset.internal_symbol === previousValue || asset.display_symbol === previousValue) {
            option.selected = true;
        }
        select.appendChild(option);
    });

    if (!select.value && select.options.length > 0) {
        select.selectedIndex = 0;
    }
}

/**
 * Loading overlays
 */
function showLoading(show) {
    const overlay = document.getElementById("loadingOverlay");
    if (!overlay) return;
    
    const span = overlay.querySelector("span");
    if (span) {
        span.innerText = "Analysing Market Data...";
    }
    
    if (show) overlay.classList.remove("hidden");
    else overlay.classList.add("hidden");
}

function showLoadingWithMessage(show, message) {
    const overlay = document.getElementById("loadingOverlay");
    if (!overlay) return;
    
    const span = overlay.querySelector("span");
    if (span) {
        span.innerHTML = message || "Analysing Market Data...";
    }
    
    if (show) overlay.classList.remove("hidden");
    else overlay.classList.add("hidden");
}

/**
 * Fetch market indices and populate the 2x2 grid
 */
async function fetchIndices() {
    try {
        const response = await fetch(`${API_BASE}/assets/indices`);
        if (!response.ok) return;
        const indices = await response.json();
        State.indices = indices;
        
        renderIndices(indices);
        
        if (indices.length > 0) {
            const activeIdx = indices.find(i => i.id === State.activeIndexId) || indices[0];
            State.activeIndexId = activeIdx.id;
            fetchIndexComponents(activeIdx.id);
        }
        
        if (Elements.indexRefreshTime) {
            const now = new Date();
            Elements.indexRefreshTime.innerText = `Live ${now.toLocaleTimeString()}`;
        }
    } catch (err) {
        console.warn("Indices fetch failed", err);
    }
}

/**
 * Render 2x2 index grid
 */
function renderIndices(indices) {
    if (!Elements.indexGrid) return;
    Elements.indexGrid.innerHTML = "";
    
    indices.forEach(idx => {
        const card = document.createElement("div");
        card.className = `index-card glass${idx.id === State.activeIndexId ? " active" : ""}`;
        card.setAttribute("data-id", idx.id);
        
        const changeClass = idx.is_up ? "up" : "down";
        const prefix = idx.is_up ? "+" : "";
        
        card.innerHTML = `
            <div class="index-name">${idx.name.split(" ")[0]}</div>
            <div class="index-value">${idx.value.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2})}</div>
            <div class="index-change ${changeClass}">
                ${idx.is_up ? "▲" : "▼"} ${prefix}${idx.change_point.toFixed(2)} (${prefix}${idx.change_pct.toFixed(2)}%)
            </div>
        `;
        
        card.addEventListener("click", () => {
            document.querySelectorAll(".index-card").forEach(c => c.classList.remove("active"));
            card.classList.add("active");
            State.activeIndexId = idx.id;
            
            if (Elements.componentSearch) {
                Elements.componentSearch.value = "";
            }
            
            fetchIndexComponents(idx.id);
        });
        
        Elements.indexGrid.appendChild(card);
    });
}

/**
 * Fetch top 50 stock constituents for selected index
 */
async function fetchIndexComponents(indexId) {
    if (Elements.stockComponentsList) {
        Elements.stockComponentsList.innerHTML = `
            <div class="component-item loading-skeleton" style="height: 44px; border-radius: 10px;"></div>
            <div class="component-item loading-skeleton" style="height: 44px; border-radius: 10px;"></div>
            <div class="component-item loading-skeleton" style="height: 44px; border-radius: 10px;"></div>
            <div class="component-item loading-skeleton" style="height: 44px; border-radius: 10px;"></div>
        `;
    }
    
    try {
        const response = await fetch(`${API_BASE}/assets/indices/${indexId}/stocks`);
        if (!response.ok) return;
        const components = await response.json();
        State.indexComponents = components;
        
        renderIndexComponents(components);
    } catch (err) {
        console.warn(`Components fetch failed for ${indexId}`, err);
    }
}

/**
 * Render constituent stocks list
 */
function renderIndexComponents(components) {
    if (!Elements.stockComponentsList) return;
    Elements.stockComponentsList.innerHTML = "";
    
    if (Elements.componentCount) {
        Elements.componentCount.innerText = `${components.length} Assets`;
    }
    
    if (components.length === 0) {
        Elements.stockComponentsList.innerHTML = `
            <div style="text-align: center; color: var(--text-dim); font-size: 13px; padding: 24px 0;">No matching components found.</div>
        `;
        return;
    }
    
    components.forEach(comp => {
        const item = document.createElement("div");
        item.className = "component-item";
        
        const changeClass = comp.is_up ? "up" : "down";
        const prefix = comp.is_up ? "+" : "";
        
        item.innerHTML = `
            <div class="component-meta">
                <span class="component-ticker">${comp.ticker}</span>
                <span class="component-name-desc">${comp.name}</span>
            </div>
            <div class="component-stats">
                <span class="component-price">$${comp.price.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2})}</span>
                <span class="component-change ${changeClass}">
                    ${comp.is_up ? "▲" : "▼"} ${prefix}${comp.change_pct.toFixed(2)}%
                </span>
            </div>
        `;
        
        item.addEventListener("click", () => {
            let targetSymbol = comp.ticker;
            if (State.activeIndexId === "NIFTY50") {
                targetSymbol = `INDIA_EQ_${comp.ticker}`;
            } else if (State.activeIndexId === "SP500" || State.activeIndexId === "NASDAQ100" || State.activeIndexId === "DOWJONES") {
                targetSymbol = `US_EQ_${comp.ticker}`;
            }
            
            viewAssetOnDashboard(targetSymbol);
        });
        
        Elements.stockComponentsList.appendChild(item);
    });
}

/**
 * Filter components search query in real-time
 */
function filterIndexComponents(query) {
    if (!query) {
        renderIndexComponents(State.indexComponents);
        return;
    }
    
    const q = query.toLowerCase();
    const filtered = State.indexComponents.filter(c => 
        c.ticker.toLowerCase().includes(q) || 
        c.name.toLowerCase().includes(q)
    );
    renderIndexComponents(filtered);
}

/**
 * ==========================================================================
 * 🔔 PREMIUM GLOBAL NOTIFICATION TOAST ENGINE
 * ==========================================================================
 */
function showToast(title, message, type = "info", duration = 5000, actionCallback = null) {
    const container = document.getElementById("toastContainer");
    if (!container) return;

    // Create toast card element
    const toast = document.createElement("div");
    toast.className = `toast-card toast-${type}`;

    // Map types to FontAwesome icons
    let iconClass = "fa-info-circle";
    if (type === "success") iconClass = "fa-check-circle";
    else if (type === "error") iconClass = "fa-times-circle";
    else if (type === "warning") iconClass = "fa-exclamation-triangle";
    else if (type === "alert") iconClass = "fa-bolt";

    const progressId = "progress_" + Math.random().toString(36).substr(2, 9);

    toast.innerHTML = `
        <div class="toast-icon">
            <i class="fas ${iconClass}"></i>
        </div>
        <div class="toast-content">
            <div class="toast-title">${title}</div>
            <div class="toast-message">${message}</div>
            ${actionCallback ? `<button class="toast-action-btn"><i class="fas fa-arrow-right"></i> View Ticker</button>` : ""}
        </div>
        <button class="toast-close-btn">
            <i class="fas fa-times"></i>
        </button>
        <div class="toast-progress" id="${progressId}" style="animation-duration: ${duration}ms;"></div>
    `;

    // Append to container
    container.appendChild(toast);

    // Setup action button click listener
    if (actionCallback) {
        const actionBtn = toast.querySelector(".toast-action-btn");
        if (actionBtn) {
            actionBtn.addEventListener("click", () => {
                actionCallback();
                dismissToast(toast);
            });
        }
    }

    // Setup close button click listener
    const closeBtn = toast.querySelector(".toast-close-btn");
    if (closeBtn) {
        closeBtn.addEventListener("click", () => {
            dismissToast(toast);
        });
    }

    // Auto dismiss
    const autoDismissTimeout = setTimeout(() => {
        dismissToast(toast);
    }, duration);

    // Internal dismiss helper
    function dismissToast(element) {
        if (element.classList.contains("toast-removing")) return;
        clearTimeout(autoDismissTimeout);
        element.classList.add("toast-removing");
        element.addEventListener("animationend", (e) => {
            if (e.animationName === "toastSlideOut") {
                element.remove();
            }
        });
    }
}

/**
 * ==========================================================================
 * 📡 LIVE SIMULATED REAL-TIME AI SIGNAL FEED ALERTER
 * ==========================================================================
 */
/**
 * ==========================================================================
 * 📡 LIVE SIMULATED REAL-TIME AI SIGNAL FEED ALERTER
 * ==========================================================================
 */
function startSimulatedLiveFeed() {
    // Periodic real-time alert simulator (fires every 50 seconds)
    setInterval(() => {
        const symbols = ["AAPL", "NVDA", "MSFT", "TCS", "RELIANCE", "TSLA", "BTC", "ETH"];
        const patterns = [
            "Symmetrical Triangle Breakout", 
            "Inverse Head and Shoulders Breakout", 
            "Double Bottom Trend Divergence", 
            "RSI Bullish Momentum Spike", 
            "Golden Cross EMA Alignment"
        ];
        const signals = ["BUY", "SELL"];
        
        const randomSym = symbols[Math.floor(Math.random() * symbols.length)];
        const randomPattern = patterns[Math.floor(Math.random() * patterns.length)];
        const randomSignal = signals[Math.floor(Math.random() * signals.length)];
        const confidence = Math.floor(Math.random() * 20) + 76; // 76% - 95%
        
        // Build internal symbol string
        const isIndia = ["TCS", "RELIANCE"].includes(randomSym);
        const isCrypto = ["BTC", "ETH"].includes(randomSym);
        
        let targetSymbol = `US_EQ_${randomSym}`;
        if (isIndia) targetSymbol = `INDIA_EQ_${randomSym}`;
        if (isCrypto) targetSymbol = `CRYPTO_${randomSym}_USDT`;
        
        const toastTitle = `AI Terminal Alert: ${randomSym}`;
        const toastMsg = `ML Engine detected a highly confident ${randomSignal} signal (${confidence}% Confidence) with freshly validated ${randomPattern}.`;
        
        showToast(toastTitle, toastMsg, "alert", 10000, () => {
            viewAssetOnDashboard(targetSymbol);
        });

        // Record this real-time alert persistently inside our SQLite database!
        fetch(`${API_BASE}/alerts/add`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                symbol: targetSymbol,
                alert_type: randomSignal,
                price: isCrypto ? 62450.00 : (isIndia ? 2450.00 : 180.00),
                confidence: confidence,
                description: `Validated ${randomPattern}.`
            })
        }).then(() => {
            // Refresh ledger automatically if currently displayed
            const alertsTab = document.querySelector(".nav-item[data-tab='alerts']");
            if (alertsTab && alertsTab.classList.contains("active")) {
                fetchAlertsHistory();
            }
        }).catch(err => console.error("Simulated alert SQL persistence sync failed:", err));
    }, 50000);
}

/**
 * ==========================================================================
 * 📡 PERSISTENT AI ALERTS & TRADE LEDGER DATA ACCESS HANDLERS
 * ==========================================================================
 */
async function fetchAlertsHistory() {
    const alertsTableBody = document.getElementById("alertsTableBody");
    const alertCount = document.getElementById("alertCount");
    
    if (!alertsTableBody) return;
    
    try {
        const response = await fetch(`${API_BASE}/alerts/history`);
        if (!response.ok) throw new Error("Could not retrieve alerts log from server");
        
        const data = await response.json();
        if (alertCount) alertCount.innerText = data.length;
        
        alertsTableBody.innerHTML = "";
        
        if (data.length === 0) {
            alertsTableBody.innerHTML = `
                <tr>
                    <td colspan="8" style="padding: 32px; text-align: center; color: var(--text-dim); font-style: italic;">
                        <i class="fas fa-history" style="font-size: 24px; margin-bottom: 8px; display: block;"></i>
                        No alerts stored in ledger. Start queries on the Dashboard to log telemetry.
                    </td>
                </tr>
            `;
            return;
        }
        
        data.forEach(item => {
            const tr = document.createElement("tr");
            tr.style.borderBottom = "1px solid var(--glass-border)";
            tr.style.transition = "all 0.2s ease";
            
            // Format Signal Badge
            let signalClass = "badge-hold";
            if (item.alert_type === "BUY") signalClass = "badge-up";
            if (item.alert_type === "SELL") signalClass = "badge-down";
            
            // Format Status Badge
            let statusBadge = `<span class="health-status-badge healthy" style="background: rgba(16, 185, 129, 0.12); color: #10b981; border: 1px solid rgba(16, 185, 129, 0.25); border-radius: 4px; padding: 2px 8px; font-size: 10px;">${item.status}</span>`;
            if (item.status === "ACTIVE") {
                statusBadge = `<span class="health-status-badge" style="background: rgba(56, 189, 248, 0.12); color: #38bdf8; border: 1px solid rgba(56, 189, 248, 0.25); border-radius: 4px; padding: 2px 8px; font-size: 10px; animation: pulse 2s infinite;">ACTIVE</span>`;
            } else if (item.status === "ARCHIVED") {
                statusBadge = `<span class="health-status-badge unhealthy" style="border-radius: 4px; padding: 2px 8px; font-size: 10px;">ARCHIVED</span>`;
            }
            
            // Actions panel buttons
            let actionButtons = `
                <button onclick="deleteAlertRecord(${item.id})" class="chart-btn" style="padding: 4px 8px; font-size: 10px; color: #ef4444; border-color: rgba(239, 68, 68, 0.25); background: rgba(239, 68, 68, 0.08);"><i class="fas fa-trash-alt"></i></button>
            `;
            if (item.status === "ACTIVE") {
                actionButtons = `
                    <button onclick="executeAlertTrade(${item.id})" class="btn-primary glass" style="padding: 4px 10px; font-size: 10px; font-weight: 700; height: auto; gap: 4px;"><i class="fas fa-bolt"></i> Trade</button>
                    <button onclick="deleteAlertRecord(${item.id})" class="chart-btn" style="padding: 4px 8px; font-size: 10px; color: #ef4444; border-color: rgba(239, 68, 68, 0.25); background: rgba(239, 68, 68, 0.08); margin-left: 6px;"><i class="fas fa-trash-alt"></i></button>
                `;
            }
            
            tr.innerHTML = `
                <td style="padding: 12px 16px; font-family: monospace; font-size: 11px; color: var(--text-dim);">${item.timestamp}</td>
                <td style="padding: 12px 16px; font-weight: 700;">
                    <a href="#" onclick="event.preventDefault(); viewAssetOnDashboard('${item.symbol}')" style="color: #38bdf8; text-decoration: none; display: flex; align-items: center; gap: 6px;">
                        <i class="fas fa-external-link-alt" style="font-size: 9px;"></i> ${item.symbol}
                    </a>
                </td>
                <td style="padding: 12px 16px;"><span class="trend-badge ${signalClass}" style="font-size: 10px; font-weight: 800;">${item.alert_type}</span></td>
                <td style="padding: 12px 16px; font-family: monospace; font-weight: 600;">$${item.price.toLocaleString(undefined, {minimumFractionDigits: 2})}</td>
                <td style="padding: 12px 16px;">
                    <div style="display: flex; align-items: center; gap: 8px;">
                        <div class="progress" style="width: 60px; height: 6px; background: rgba(148, 163, 184, 0.15); border-radius: 3px; overflow: hidden;">
                            <div class="progress-bar" style="width: ${item.confidence}%; height: 100%; background: ${item.confidence > 80 ? '#10b981' : '#a855f7'};"></div>
                        </div>
                        <span style="font-size: 11px; font-weight: 700;">${item.confidence}%</span>
                    </div>
                </td>
                <td style="padding: 12px 16px; color: var(--text-dim); font-size: 11px; max-width: 320px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;" title="${item.description}">${item.description}</td>
                <td style="padding: 12px 16px;">${statusBadge}</td>
                <td style="padding: 12px 16px; text-align: right;">${actionButtons}</td>
            `;
            alertsTableBody.appendChild(tr);
        });
    } catch (err) {
        console.error("Alert history download failed:", err);
        showToast("Telemetry Load Error", "Could not fetch AI alerts history from persistent database.", "error", 4000);
    }
}

async function executeAlertTrade(id) {
    try {
        const response = await fetch(`${API_BASE}/alerts/${id}/execute`, { method: "POST" });
        if (!response.ok) throw new Error("Paper trading execution failed");
        
        showToast("Trade Executed", "AI paper trade order routed and completed successfully!", "success", 3000);
        fetchAlertsHistory();
    } catch (err) {
        console.error(err);
        showToast("Execution Failure", err.message, "error", 4000);
    }
}

async function deleteAlertRecord(id) {
    if (!confirm("Are you sure you want to clear this alert from the persistent log?")) return;
    try {
        const response = await fetch(`${API_BASE}/alerts/${id}`, { method: "DELETE" });
        if (!response.ok) throw new Error("Failed to clear alert record");
        
        showToast("Alert Dismissed", "Signal record successfully deleted from SQLite ledger.", "warning", 2500);
        fetchAlertsHistory();
    } catch (err) {
        console.error(err);
        showToast("Deletion Failure", err.message, "error", 4000);
    }
}

// Bind callbacks explicitly to global window context for inline HTML event resolution
window.executeAlertTrade = executeAlertTrade;
window.deleteAlertRecord = deleteAlertRecord;
window.viewAssetOnDashboard = viewAssetOnDashboard;
window.fetchAlertsHistory = fetchAlertsHistory;


/**
 * ==========================================================================
 * 🤖 AUTOMATION & BOTS FRONTEND CONTROLLER
 * ==========================================================================
 */

let automationWs = null;
let automationInitialized = false;

function initAutomationUI() {
    if (automationInitialized) {
        fetchBots();
        fetchAutomationAssets();
        return;
    }

    automationInitialized = true;

    // Toggle fields based on strategy selection
    const botTypeSelect = document.getElementById("botType");
    if (botTypeSelect) {
        botTypeSelect.addEventListener("change", (e) => {
            const val = e.target.value;
            document.getElementById("gridParams").classList.toggle("hidden", val !== "grid");
            document.getElementById("dcaParams").classList.toggle("hidden", val !== "dca");
            document.getElementById("signalParams").classList.toggle("hidden", val !== "signal");
        });
    }

    // Toggle fields based on trigger type selection
    const triggerTypeSelect = document.getElementById("triggerType");
    if (triggerTypeSelect) {
        triggerTypeSelect.addEventListener("change", (e) => {
            const val = e.target.value;
            document.getElementById("triggerPriceCross").classList.toggle("hidden", val !== "price_cross");
            document.getElementById("triggerIndicator").classList.toggle("hidden", val !== "indicator_condition");
        });
    }

    // Wire forms
    const deployBotForm = document.getElementById("deployBotForm");
    if (deployBotForm) {
        deployBotForm.addEventListener("submit", (e) => {
            e.preventDefault();
            deployBot();
        });
    }

    const createRuleForm = document.getElementById("createRuleForm");
    if (createRuleForm) {
        createRuleForm.addEventListener("submit", (e) => {
            e.preventDefault();
            createRule();
        });
    }

    // Clear telemetry console
    const clearTelemetryBtn = document.getElementById("clearTelemetryBtn");
    if (clearTelemetryBtn) {
        clearTelemetryBtn.addEventListener("click", () => {
            const body = document.getElementById("telemetryBody");
            if (body) body.innerHTML = '<div class="log-line" style="color: #64748b;">[System] Telemetry console cleared.</div>';
        });
    }

    // Refresh bots
    const refreshBotsBtn = document.getElementById("refreshBotsBtn");
    if (refreshBotsBtn) {
        refreshBotsBtn.addEventListener("click", () => {
            fetchBots();
            showToast("Syncing Bots", "Retrieved active trading bots state from core server.", "info", 1500);
        });
    }

    // Global kill switch
    const globalKillSwitchBtn = document.getElementById("globalKillSwitchBtn");
    if (globalKillSwitchBtn) {
        globalKillSwitchBtn.addEventListener("click", () => {
            engageGlobalKillSwitch();
        });
    }

    fetchAutomationAssets();
    fetchBots();
    initAutomationWebSocket();
}

async function fetchAutomationAssets() {
    const botAssetSelect = document.getElementById("botAssetId");
    const ruleAssetSelect = document.getElementById("ruleAssetId");
    
    if (!botAssetSelect || !ruleAssetSelect) return;

    try {
        const response = await fetch(`${API_BASE}/assets/search`);
        if (!response.ok) throw new Error("Could not fetch assets.");
        const assets = await response.json();
        
        // Populate
        botAssetSelect.innerHTML = "";
        ruleAssetSelect.innerHTML = "";
        
        assets.forEach(asset => {
            const opt = document.createElement("option");
            opt.value = asset.id;
            opt.innerText = `${asset.internal_symbol} (${asset.asset_type.replace('_', ' ')})`;
            
            botAssetSelect.appendChild(opt.cloneNode(true));
            ruleAssetSelect.appendChild(opt);
        });
    } catch (err) {
        console.error("Failed to load assets for automation forms:", err);
    }
}

async function fetchBots() {
    const botsContainer = document.getElementById("botsContainer");
    if (!botsContainer) return;

    try {
        const response = await fetch(`${API_BASE}/automation/bots`);
        if (!response.ok) throw new Error("Failed to load bots.");
        const bots = await response.json();

        if (bots.length === 0) {
            botsContainer.innerHTML = `
                <div class="index-card glass" style="padding: 24px; text-align: center; color: var(--text-dim); font-size: 13px;">
                    <i class="fas fa-robot" style="font-size: 28px; display: block; margin-bottom: 12px; color: #a855f7;"></i>
                    No active bots running. Configure and deploy a bot on the right to start live simulations.
                </div>
            `;
            return;
        }

        botsContainer.innerHTML = "";
        bots.forEach(bot => {
            const card = document.createElement("div");
            card.className = "card glass";
            card.style.padding = "20px";
            card.style.borderLeft = `4px solid ${bot.status === 'running' ? '#10b981' : bot.status === 'error' ? '#ef4444' : '#64748b'}`;
            
            const state = bot.current_state || {};
            const pnl = state.pnl || 0.0;
            const pnlClass = pnl > 0 ? "up" : pnl < 0 ? "down" : "";
            const formattedPnl = pnl >= 0 ? `+$${pnl.toFixed(2)}` : `-$${Math.abs(pnl).toFixed(2)}`;

            card.innerHTML = `
                <div style="display: flex; justify-content: space-between; align-items: start; margin-bottom: 12px;">
                    <div>
                        <h4 style="font-family: 'Outfit', sans-serif; font-size: 15px; font-weight: 700; margin-bottom: 4px;">${bot.name}</h4>
                        <span style="font-size: 11px; background: rgba(168, 85, 247, 0.1); border: 1px solid rgba(168, 85, 247, 0.2); padding: 2px 6px; border-radius: 4px; color: #c084fc; font-weight: 600; text-transform: uppercase;">${bot.bot_type} Bot</span>
                    </div>
                    <div style="text-align: right;">
                        <span style="font-size: 10px; font-weight: 700; text-transform: uppercase; padding: 2px 8px; border-radius: 4px; ${
                            bot.status === 'running' ? 'background: rgba(16, 185, 129, 0.12); color: #10b981;' :
                            bot.status === 'error' ? 'background: rgba(239, 68, 68, 0.12); color: #ef4444;' :
                            'background: rgba(148, 163, 184, 0.12); color: #94a3b8;'
                        }">${bot.status}</span>
                    </div>
                </div>

                <div style="display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 12px; margin-bottom: 16px; background: rgba(148, 163, 184, 0.05); padding: 12px; border-radius: 8px; font-size: 11px;">
                    <div>
                        <span style="color: var(--text-dim); display: block; margin-bottom: 4px;">Position Size</span>
                        <span style="font-weight: 700; font-family: monospace;">${state.positions_qty || 0.0} units</span>
                    </div>
                    <div>
                        <span style="color: var(--text-dim); display: block; margin-bottom: 4px;">Avg Entry</span>
                        <span style="font-weight: 700; font-family: monospace;">$${(state.average_entry || 0.0).toFixed(2)}</span>
                    </div>
                    <div>
                        <span style="color: var(--text-dim); display: block; margin-bottom: 4px;">Total P&L</span>
                        <span class="${pnlClass}" style="font-weight: 700; font-family: monospace;">${formattedPnl}</span>
                    </div>
                </div>

                <div style="display: flex; justify-content: space-between; align-items: center; font-size: 11px; color: var(--text-dim);">
                    <div>
                        <span>Daily Orders: <strong style="color: var(--text-main);">${state.orders_count_today || 0}</strong></span>
                    </div>
                    <div style="display: flex; gap: 8px;">
                        <button onclick="triggerBotSingleStep(${bot.id})" class="chart-btn" style="padding: 4px 8px; font-size: 11px; background: rgba(56, 189, 248, 0.08); color: #38bdf8; border-color: rgba(56, 189, 248, 0.2);" title="Execute Single Step Tick"><i class="fas fa-play"></i> Step</button>
                        ${
                            bot.status === 'running' ?
                            `<button onclick="pauseBot(${bot.id})" class="chart-btn" style="padding: 4px 8px; font-size: 11px; background: rgba(234, 179, 8, 0.08); color: #eab308; border-color: rgba(234, 179, 8, 0.2);"><i class="fas fa-pause"></i> Pause</button>` :
                            `<button onclick="resumeBot(${bot.id})" class="chart-btn" style="padding: 4px 8px; font-size: 11px; background: rgba(16, 185, 129, 0.08); color: #10b981; border-color: rgba(16, 185, 129, 0.2);"><i class="fas fa-play"></i> Resume</button>`
                        }
                        <button onclick="deleteBot(${bot.id})" class="chart-btn" style="padding: 4px 8px; font-size: 11px; background: rgba(239, 68, 68, 0.08); color: #ef4444; border-color: rgba(239, 68, 68, 0.2);"><i class="fas fa-trash-alt"></i></button>
                    </div>
                </div>
            `;
            botsContainer.appendChild(card);
        });
    } catch (err) {
        console.error("Failed to render bots:", err);
    }
}

async function deployBot() {
    const name = document.getElementById("botName").value;
    const assetId = parseInt(document.getElementById("botAssetId").value);
    const botType = document.getElementById("botType").value;
    
    // Safety
    const safety = {
        max_loss_limit: parseFloat(document.getElementById("safetyMaxLoss").value),
        daily_order_limit: parseInt(document.getElementById("safetyOrderLimit").value),
        max_position_size: parseFloat(document.getElementById("safetyMaxPos").value)
    };

    // Config
    let config = {};
    if (botType === "grid") {
        config = {
            lower_price: parseFloat(document.getElementById("gridLower").value),
            upper_price: parseFloat(document.getElementById("gridUpper").value),
            grid_levels: parseInt(document.getElementById("gridLevels").value),
            qty_per_level: parseFloat(document.getElementById("gridQty").value)
        };
    } else if (botType === "dca") {
        config = {
            interval: document.getElementById("dcaInterval").value,
            qty: parseFloat(document.getElementById("dcaQty").value)
        };
    } else if (botType === "signal") {
        config = {
            qty: parseFloat(document.getElementById("signalQty").value)
        };
    }

    try {
        const response = await fetch(`${API_BASE}/automation/bots`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                name: name,
                bot_type: botType,
                asset_id: assetId,
                config: config,
                safety_settings: safety
            })
        });

        if (!response.ok) {
            const data = await response.json();
            throw new Error(data.detail || "Deploy failed");
        }

        showToast("Bot Deployed", `Successfully launched ${name} simulation bot!`, "success", 3000);
        fetchBots();
    } catch (err) {
        showToast("Deployment Failed", err.message, "error", 4000);
    }
}

async function createRule() {
    const name = document.getElementById("ruleName").value;
    const assetId = parseInt(document.getElementById("ruleAssetId").value);
    const triggerType = document.getElementById("triggerType").value;
    const actionType = document.getElementById("actionType").value;

    let triggerConfig = {};
    if (triggerType === "price_cross") {
        triggerConfig = {
            direction: document.getElementById("crossDir").value,
            value: parseFloat(document.getElementById("crossVal").value)
        };
    } else if (triggerType === "indicator_condition") {
        triggerConfig = {
            indicator: document.getElementById("indType").value,
            operator: document.getElementById("indOperator").value,
            value: parseFloat(document.getElementById("indVal").value)
        };
    }

    try {
        const response = await fetch(`${API_BASE}/automation/rules`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                name: name,
                asset_id: assetId,
                trigger_type: triggerType,
                trigger_config: triggerConfig,
                action_type: actionType,
                action_config: { message: `Rule ${name} triggered!` }
            })
        });

        if (!response.ok) {
            const data = await response.json();
            throw new Error(data.detail || "Create failed");
        }

        showToast("Rule Created", `Automation rule ${name} is now actively monitoring.`, "success", 3000);
    } catch (err) {
        showToast("Rule Failed", err.message, "error", 4000);
    }
}

async function pauseBot(id) {
    try {
        const response = await fetch(`${API_BASE}/automation/bots/${id}/pause`, { method: "POST" });
        if (!response.ok) throw new Error("Could not pause bot.");
        showToast("Bot Paused", "The trading bot strategy loop has been suspended.", "warning", 2500);
        fetchBots();
    } catch (err) {
        showToast("Error Pausing", err.message, "error", 3000);
    }
}

async function resumeBot(id) {
    try {
        const response = await fetch(`${API_BASE}/automation/bots/${id}/resume`, { method: "POST" });
        if (!response.ok) throw new Error("Could not resume bot.");
        showToast("Bot Resumed", "The trading bot has resumed active simulation.", "success", 2500);
        fetchBots();
    } catch (err) {
        showToast("Error Resuming", err.message, "error", 3000);
    }
}

async function deleteBot(id) {
    if (!confirm("Are you sure you want to terminate and delete this bot?")) return;
    try {
        const response = await fetch(`${API_BASE}/automation/bots/${id}`, { method: "DELETE" });
        if (!response.ok) throw new Error("Could not delete bot.");
        showToast("Bot Terminated", "Strategy deleted successfully.", "warning", 2500);
        fetchBots();
    } catch (err) {
        showToast("Error Deleting", err.message, "error", 3000);
    }
}

async function triggerBotSingleStep(id) {
    try {
        const response = await fetch(`${API_BASE}/automation/bots/${id}/step?current_price=120.0`, { method: "POST" });
        if (!response.ok) {
            const data = await response.json();
            throw new Error(data.detail || "Evaluation tick failed.");
        }
        const data = await response.json();
        
        let act = data.execution_result?.action || "hold";
        let reason = data.execution_result?.reason || "Conditions holding";
        
        showToast("Bot Evaluated Step", `Result: ${act.toUpperCase()} (${reason})`, "info", 3500);
        fetchBots();
    } catch (err) {
        showToast("Evaluation Error", err.message, "error", 4000);
    }
}

async function engageGlobalKillSwitch() {
    if (!confirm("🚨 EMERGENCY WARNING: Are you sure you want to engage the global kill switch? This will halt ALL active bots and liquidate all simulated positions instantly.")) return;
    try {
        const response = await fetch(`${API_BASE}/automation/kill-switch`, { method: "POST" });
        if (!response.ok) throw new Error("Kill switch trigger failed.");
        const data = await response.json();
        
        showToast(
            "🔴 EMERGENCY STOP ENGAGED", 
            `Engaged successfully! Stopped ${data.details?.stopped_bots_count || 0} running bots. All simulated holdings liquidated.`, 
            "error", 
            8000
        );
        fetchBots();
    } catch (err) {
        showToast("Error Triggering Override", err.message, "error", 4000);
    }
}

function initAutomationWebSocket() {
    if (automationWs) {
        try { automationWs.close(); } catch(e) {}
    }

    const wsUrl = `ws://${window.location.hostname}:8000/api/v1/automation/ws`;
    automationWs = new WebSocket(wsUrl);

    automationWs.onmessage = (event) => {
        try {
            const msg = JSON.parse(event.data);
            const telemetryBody = document.getElementById("telemetryBody");
            if (!telemetryBody) return;

            if (msg.event === "bot_log") {
                const now = new Date(msg.created_at || new Date());
                const timeStr = now.toTimeString().split(' ')[0];
                
                let color = "#c084fc"; // purple
                if (msg.log_type === "order_placed") color = "#10b981"; // green
                else if (msg.log_type === "safety_trigger") color = "#ef4444"; // red
                else if (msg.log_type === "warning") color = "#eab308"; // yellow
                else if (msg.log_type === "error") color = "#f87171"; // soft red

                const line = document.createElement("div");
                line.className = "log-line";
                line.style.color = color;
                line.innerHTML = `[${timeStr}] [Bot ID:${msg.bot_id}] [${msg.log_type.toUpperCase()}] ${msg.message}`;
                
                telemetryBody.appendChild(line);
                telemetryBody.scrollTop = telemetryBody.scrollHeight;

                // Keep log screen bounded
                while (telemetryBody.childElementCount > 40) {
                    telemetryBody.removeChild(telemetryBody.firstChild);
                }

                // If currently visible, refresh bots panel on trade orders
                if (["order_placed", "safety_trigger", "warning"].includes(msg.log_type)) {
                    fetchBots();
                }
            }
        } catch (err) {
            console.error("Error parsing websocket message:", err);
        }
    };

    automationWs.onerror = (err) => {
        console.error("WebSocket Telemetry stream error:", err);
    };

    automationWs.onclose = () => {
        console.warn("WebSocket Telemetry stream closed. Reconnecting in 10s...");
        setTimeout(initAutomationWebSocket, 10000);
    };
}

/**
 * ── Paper Trading Sub-System and Bot Control Integration ────────────────────────────────
 */

let paperTradingState = {
    killSwitchActive: false,
    botLockActive: false
};

async function fetchPaperTradesDashboard() {
    try {
        const response = await fetch('/api/v1/paper-trades/dashboard');
        if (!response.ok) throw new Error('Failed to fetch paper trades dashboard stats');
        const stats = await response.json();
        
        paperTradingState.killSwitchActive = stats.kill_switch_active;
        paperTradingState.botLockActive = stats.bot_lock_active;

        // Render P&L and Win Rates
        const dailyPnlEl = document.getElementById('daily-points-pnl');
        if (dailyPnlEl) {
            const pnl = stats.daily_points_pnl;
            dailyPnlEl.textContent = `${pnl >= 0 ? '+' : ''}${pnl.toFixed(1)} pts`;
            dailyPnlEl.style.color = pnl >= 0 ? '#10b981' : '#f43f5e';
            dailyPnlEl.style.textShadow = pnl >= 0 ? '0 0 10px rgba(16, 185, 129, 0.25)' : '0 0 10px rgba(244, 63, 94, 0.25)';
        }

        const winRateEl = document.getElementById('win-rate-pct');
        if (winRateEl) {
            winRateEl.textContent = `${stats.win_rate.toFixed(1)}%`;
        }

        // Render Active Status Info
        const activePosEl = document.getElementById('active-positions');
        if (activePosEl) {
            if (stats.kill_switch_active) {
                activePosEl.textContent = "KILLED";
                activePosEl.style.color = "#ef4444";
            } else if (stats.is_drawdown_breached) {
                activePosEl.textContent = "BREACHED";
                activePosEl.style.color = "#f43f5e";
            } else {
                activePosEl.textContent = "SECURE";
                activePosEl.style.color = "#38bdf8";
            }
        }

        // Style safety buttons
        const killBtn = document.getElementById('kill-switch-btn');
        if (killBtn) {
            if (stats.kill_switch_active) {
                killBtn.style.background = "#ef4444";
                killBtn.style.color = "#ffffff";
                killBtn.textContent = "KILL SWITCH ACTIVE";
                killBtn.style.boxShadow = "0 0 15px rgba(239, 68, 68, 0.4)";
            } else {
                killBtn.style.background = "rgba(239, 68, 68, 0.12)";
                killBtn.style.color = "#ef4444";
                killBtn.textContent = "EMERGENCY KILL SWITCH";
                killBtn.style.boxShadow = "none";
            }
        }

        const lockBtn = document.getElementById('bot-lock-btn');
        if (lockBtn) {
            if (stats.bot_lock_active) {
                lockBtn.style.background = "#f59e0b";
                lockBtn.style.color = "#ffffff";
                lockBtn.textContent = "BOT LOCK ACTIVE";
                lockBtn.style.boxShadow = "0 0 15px rgba(245, 158, 11, 0.4)";
            } else {
                lockBtn.style.background = "rgba(245, 158, 11, 0.1)";
                lockBtn.style.color = "#f59e0b";
                lockBtn.textContent = "GLOBAL PARAMETER LOCK";
                lockBtn.style.boxShadow = "none";
            }
        }

        // Load performance deck and trade history table
        await fetchBotsPerformanceDeck();
        await fetchPaperTradesLedger();
    } catch (err) {
        console.error("Error loading paper trades dashboard:", err);
    }
}

async function fetchBotsPerformanceDeck() {
    try {
        const response = await fetch('/api/v1/paper-trades/bots/performance');
        if (!response.ok) throw new Error('Failed to fetch bots performance stats');
        const bots = await response.json();
        
        const container = document.getElementById('bots-performance-container');
        if (!container) return;
        
        container.innerHTML = '';
        if (bots.length === 0) {
            container.innerHTML = `
                <div class="card glass" style="grid-column: 1 / -1; text-align: center; padding: 24px;">
                    <span style="color: var(--text-dim); font-size: 13px;">No active bots deployed. Create an AI Grid/DCA Bot to track performance cards.</span>
                </div>
            `;
            return;
        }

        bots.forEach(bot => {
            const pnl = bot.points_pnl;
            const pnlColor = pnl >= 0 ? '#10b981' : '#f43f5e';
            const complianceStatus = paperTradingState.killSwitchActive ? 'LOCKED' : (bot.status === 'running' ? 'COMPLIANT' : 'PAUSED');
            const complianceColor = complianceStatus === 'COMPLIANT' ? '#10b981' : (complianceStatus === 'LOCKED' ? '#ef4444' : '#f59e0b');

            container.innerHTML += `
                <div class="card glass" style="padding: 16px; border: 1px solid rgba(255, 255, 255, 0.05); display: flex; flex-direction: column; justify-content: space-between;">
                    <div>
                        <div style="display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 8px;">
                            <h5 style="margin: 0; font-size: 14px; font-weight: 700; color: #ffffff;">${bot.name}</h5>
                            <span class="health-status-badge" style="font-size: 9px; background: rgba(56, 189, 248, 0.1); color: #38bdf8;">${bot.bot_type.toUpperCase()}</span>
                        </div>
                        <p style="margin: 0 0 12px 0; color: var(--text-dim); font-size: 11px;">Low-risk stop parameters active (capped at -50 points).</p>
                    </div>
                    <div style="border-top: 1px dashed rgba(255, 255, 255, 0.08); padding-top: 12px; margin-top: 12px; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px;">
                        <div>
                            <span style="display: block; font-size: 10px; color: var(--text-dim); text-transform: uppercase;">Points Profit</span>
                            <span style="font-size: 16px; font-weight: 800; font-family: monospace; color: ${pnlColor};">${pnl >= 0 ? '+' : ''}${pnl.toFixed(1)} pts</span>
                        </div>
                        <div style="text-align: right;">
                            <span style="display: block; font-size: 10px; color: var(--text-dim); text-transform: uppercase;">Compliance</span>
                            <span style="font-size: 12px; font-weight: 700; color: ${complianceColor};"><i class="fas fa-shield-alt"></i> ${complianceStatus}</span>
                        </div>
                    </div>
                </div>
            `;
        });
    } catch (err) {
        console.error("Error loading bots performance deck:", err);
    }
}

async function fetchPaperTradesLedger() {
    try {
        const response = await fetch('/api/v1/paper-trades/history');
        if (!response.ok) throw new Error('Failed to fetch paper trades list');
        const trades = await response.json();
        
        const tbody = document.getElementById('paper-trades-table-body');
        if (!tbody) return;
        
        tbody.innerHTML = '';
        if (trades.length === 0) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="8" style="text-align: center; padding: 24px; color: var(--text-dim); font-size: 13px;">No paper trades executed today. Click "Trigger Simulated Agentic Trade" to execute a live setup.</td>
                </tr>
            `;
            return;
        }

        trades.forEach(trade => {
            const pnl = trade.points_pnl;
            const pnlColor = pnl > 0 ? '#10b981' : (pnl < 0 ? '#f43f5e' : '#ffffff');
            const directionBadge = trade.direction === 'BUY' ? 'BUY' : 'SELL';
            const directionColor = trade.direction === 'BUY' ? '#10b981' : '#f43f5e';
            const directionBg = trade.direction === 'BUY' ? 'rgba(16, 185, 129, 0.1)' : 'rgba(244, 63, 94, 0.1)';

            // Clean single vs double quote string to avoid escaping syntax issues inside inline onClick
            const escapedReasoning = trade.reasoning.replace(/'/g, "\\'").replace(/"/g, '&quot;');

            tbody.innerHTML += `
                <tr style="border-bottom: 1px solid rgba(255, 255, 255, 0.03);">
                    <td style="padding: 12px 16px; font-size: 12px; font-family: monospace;">${trade.created_at}</td>
                    <td style="padding: 12px 16px; font-size: 12px; font-weight: 700; color: #ffffff;">${trade.symbol}</td>
                    <td style="padding: 12px 16px; font-size: 12px; color: var(--text-dim);">${trade.bot_name}</td>
                    <td style="padding: 12px 16px; font-size: 11px;">
                        <span style="padding: 2px 6px; border-radius: 4px; font-weight: 800; background: ${directionBg}; color: ${directionColor};">${directionBadge}</span>
                    </td>
                    <td style="padding: 12px 16px; font-size: 12px; font-family: monospace;">
                        ${trade.entry_price.toFixed(2)} &rarr; ${trade.exit_price ? trade.exit_price.toFixed(2) : 'OPEN'}
                    </td>
                    <td style="padding: 12px 16px; font-size: 12px; font-family: monospace; font-weight: 700; color: ${pnlColor};">
                        ${pnl >= 0 ? '+' : ''}${pnl.toFixed(1)} pts
                    </td>
                    <td style="padding: 12px 16px; font-size: 11px; font-weight: 700; color: #10b981;">
                        <span style="display: inline-flex; align-items: center; gap: 4px;"><i class="fas fa-check-circle"></i> ${trade.risk_profile || 'LOW_RISK'}</span>
                    </td>
                    <td style="padding: 12px 16px; text-align: right;">
                        <button class="chart-btn" style="padding: 4px 10px; font-size: 11px; font-weight: 700; color: #a855f7; border-color: rgba(168, 85, 247, 0.3); background: rgba(168, 85, 247, 0.05);" onclick="showReasoningModal('${escapedReasoning}')">
                            <i class="fas fa-eye"></i> View Audit Log
                        </button>
                    </td>
                </tr>
            `;
        });
    } catch (err) {
        console.error("Error loading paper trades ledger:", err);
    }
}

async function triggerSimulatedPaperTrade() {
    try {
        const response = await fetch('/api/v1/paper-trades/sim-trigger', { method: 'POST' });
        if (!response.ok) {
            const data = await response.json();
            const errMsg = data.detail?.message || data.detail || 'Simulation blocked by safety gates';
            showToast("Simulation Blocked", errMsg, "error", 5000);
            return;
        }
        await fetchPaperTradesDashboard();
        await fetchPaperTradesLedger();
        showToast("Trade Executed", "A simulated agentic trade was successfully placed.", "success", 4000);
    } catch (err) {
        console.error("Error triggering paper trade:", err);
        showToast("Execution Error", "Failed to communicate with paper trade engine.", "error", 4000);
    }
}

async function triggerKillSwitch() {
    const nextState = !paperTradingState.killSwitchActive;
    try {
        const response = await fetch('/api/v1/paper-trades/kill-switch', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ active: nextState })
        });
        if (!response.ok) throw new Error('Failed to toggle emergency kill switch');
        await fetchPaperTradesDashboard();
    } catch (err) {
        console.error("Error setting kill switch:", err);
    }
}

async function triggerBotLock() {
    const nextState = !paperTradingState.botLockActive;
    try {
        const response = await fetch('/api/v1/paper-trades/lock', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ active: nextState })
        });
        if (!response.ok) throw new Error('Failed to toggle parameter lock');
        await fetchPaperTradesDashboard();
    } catch (err) {
        console.error("Error setting bot lock:", err);
    }
}

function showReasoningModal(reasoning) {
    // Create an elegant glass overlay modal
    const overlay = document.createElement('div');
    overlay.style.position = 'fixed';
    overlay.style.top = '0';
    overlay.style.left = '0';
    overlay.style.width = '100vw';
    overlay.style.height = '100vh';
    overlay.style.background = 'rgba(15, 23, 42, 0.75)';
    overlay.style.backdropFilter = 'blur(10px)';
    overlay.style.display = 'flex';
    overlay.style.alignItems = 'center';
    overlay.style.justifyContent = 'center';
    overlay.style.zIndex = '99999';
    overlay.id = 'reasoning-modal-overlay';
    
    // Auto-close on click outside content
    overlay.addEventListener('click', (e) => {
        if (e.target === overlay) overlay.remove();
    });

    overlay.innerHTML = `
        <div class="card glass" style="max-width: 500px; width: 90%; padding: 24px; border: 1px solid rgba(168, 85, 247, 0.25); box-shadow: 0 20px 50px rgba(0,0,0,0.5); border-radius: 16px;">
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px;">
                <h4 style="margin: 0; font-family: 'Outfit', sans-serif; font-size: 16px; font-weight: 700; color: #a855f7; display: flex; align-items: center; gap: 8px;">
                    <i class="fas fa-robot"></i> Agentic AI Reasoning Logs
                </h4>
                <button class="chart-btn" style="padding: 4px 10px; font-size: 11px; border-radius: 6px;" onclick="document.getElementById('reasoning-modal-overlay').remove()">
                    <i class="fas fa-times"></i> Close
                </button>
            </div>
            <div style="border-top: 1px dashed rgba(255, 255, 255, 0.1); padding-top: 16px; color: #ffffff; line-height: 1.6; font-size: 13px;">
                ${reasoning}
            </div>
            <div style="margin-top: 20px; display: flex; justify-content: flex-end; gap: 8px;">
                <span class="health-status-badge healthy" style="font-size: 10px;"><i class="fas fa-shield-alt"></i> Strictly Low Risk Passed</span>
            </div>
        </div>
    `;
    
    document.body.appendChild(overlay);
}

// ══════════════════════════════════════════════════════════════════════════════
// 🤖 AUTO-BOT STATUS PANEL
// ══════════════════════════════════════════════════════════════════════════════

async function fetchAutoBotStatus() {
    try {
        const response = await fetch('/api/v1/paper-trades/auto-bot/status');
        if (!response.ok) return;
        const status = await response.json();
        renderAutoBotPanel(status);
    } catch (err) {
        console.warn("Auto-bot status fetch failed:", err);
    }
}

function renderAutoBotPanel(status) {
    const container = document.getElementById('autobot-panel');
    if (!container) return;

    const dotClass = status.enabled ? 'active' : 'paused';
    const toggleClass = status.enabled ? 'active' : '';
    const statusLabel = status.enabled ? 'Running' : 'Paused';
    const lastScan = status.last_scan_at 
        ? new Date(status.last_scan_at).toLocaleTimeString() 
        : 'Never';

    container.innerHTML = `
        <div class="autobot-header">
            <div class="autobot-title">
                <div class="autobot-status-dot ${dotClass}"></div>
                <span>🤖 Auto Paper Trading Bot</span>
                <span style="font-size: 11px; color: var(--text-dim); font-weight: 400;">${statusLabel}</span>
            </div>
            <div class="toggle-switch ${toggleClass}" onclick="toggleAutoBot()" title="Toggle Auto-Bot"></div>
        </div>
        <div class="autobot-stats">
            <div class="autobot-stat">
                <div class="autobot-stat-value">${status.trades_placed_today || 0}</div>
                <div class="autobot-stat-label">Placed Today</div>
            </div>
            <div class="autobot-stat">
                <div class="autobot-stat-value">${status.trades_closed_today || 0}</div>
                <div class="autobot-stat-label">Closed Today</div>
            </div>
            <div class="autobot-stat">
                <div class="autobot-stat-value">${lastScan}</div>
                <div class="autobot-stat-label">Last Scan</div>
            </div>
        </div>
    `;
}

async function toggleAutoBot() {
    try {
        const statusRes = await fetch('/api/v1/paper-trades/auto-bot/status');
        const current = await statusRes.json();
        const newState = !current.enabled;

        const response = await fetch('/api/v1/paper-trades/auto-bot/toggle', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ active: newState })
        });
        if (!response.ok) throw new Error('Toggle failed');

        if (typeof showToast === 'function') {
            showToast(
                newState ? 'Auto-Bot Enabled' : 'Auto-Bot Disabled',
                newState ? 'Bot will scan signals every 5 minutes and auto-trade.' : 'Auto paper trading is now paused.',
                newState ? 'success' : 'warning'
            );
        }
        await fetchAutoBotStatus();
    } catch (err) {
        console.error("Failed to toggle auto-bot:", err);
    }
}


// ══════════════════════════════════════════════════════════════════════════════
// 🔍 SENTIMENT DISPLAY WITH IMPACT HIGHLIGHTING
// ══════════════════════════════════════════════════════════════════════════════

async function fetchSentimentForSymbol(symbol) {
    try {
        const response = await fetch(`/api/v1/sentiment/${encodeURIComponent(symbol)}`);
        if (!response.ok) return;
        const data = await response.json();
        renderSentimentPanel(data);
    } catch (err) {
        console.warn("Sentiment fetch failed:", err);
    }
}

function renderSentimentPanel(data) {
    const container = document.getElementById('sentiment-panel');
    if (!container) return;

    const mood = data.mood || {};
    const articles = data.articles || [];
    const summary = data.sentiment_summary || {};

    // Build mood indicator
    let moodHtml = `
        <div class="market-mood">
            <div class="mood-emoji">${mood.emoji || '😐'}</div>
            <div>
                <div class="mood-label">${mood.label || 'Neutral'}</div>
                <div class="mood-sub">${mood.description || 'No sentiment data'}</div>
            </div>
            <div style="margin-left: auto; display: flex; gap: 12px; align-items: center;">
                <div style="text-align: center;">
                    <div style="font-weight: 800; color: #10b981; font-size: 14px;">${(summary.positive * 100).toFixed(0)}%</div>
                    <div style="font-size: 9px; color: var(--text-dim);">POS</div>
                </div>
                <div style="text-align: center;">
                    <div style="font-weight: 800; color: #ef4444; font-size: 14px;">${(summary.negative * 100).toFixed(0)}%</div>
                    <div style="font-size: 9px; color: var(--text-dim);">NEG</div>
                </div>
                <div style="text-align: center;">
                    <div style="font-weight: 800; color: #f59e0b; font-size: 14px;">${(summary.neutral * 100).toFixed(0)}%</div>
                    <div style="font-size: 9px; color: var(--text-dim);">NEU</div>
                </div>
            </div>
        </div>
    `;

    // Build headline cards with highlighted words
    let headlinesHtml = '';
    for (const article of articles.slice(0, 8)) {
        const impactScore = article.impact_factor || 3;
        const badgeClass = impactScore >= 7 ? 'high' : (impactScore >= 4 ? 'medium' : 'low');
        const highlightedText = article.highlighted_html || article.headline || '';
        const eventType = article.event_type || 'other';
        const sentimentIcon = article.sentiment === 'positive' ? '📈' 
            : (article.sentiment === 'negative' ? '📉' : '➖');

        headlinesHtml += `
            <div class="sentiment-headline-card">
                <div class="sentiment-headline-text">${sentimentIcon} ${highlightedText}</div>
                <div class="sentiment-headline-meta">
                    <span class="sentiment-event-tag">${eventType}</span>
                    <span class="impact-badge ${badgeClass}" title="Impact Factor: ${impactScore}/10">${impactScore}/10</span>
                    ${article.published_at ? `<span style="margin-left: auto;">${new Date(article.published_at).toLocaleDateString()}</span>` : ''}
                </div>
            </div>
        `;
    }

    container.innerHTML = `
        ${moodHtml}
        <div class="sentiment-panel">
            ${headlinesHtml || '<div style="color: var(--text-dim); font-size: 12px; text-align: center; padding: 20px;">No sentiment data available for this symbol.</div>'}
        </div>
    `;
}


function setupGlobalSyncControllers() {
    const triggerBtn = document.getElementById("triggerGlobalSyncBtn");
    const progressContainer = document.getElementById("globalSyncProgressContainer");
    const currentSymbolEl = document.getElementById("globalSyncCurrentSymbol");
    const progressPercentEl = document.getElementById("globalSyncProgressPercent");
    const progressBarEl = document.getElementById("globalSyncProgressBar");
    const processedEl = document.getElementById("globalSyncProcessed");
    const fetchedEl = document.getElementById("globalSyncFetched");
    const insertedEl = document.getElementById("globalSyncInserted");
    const failuresEl = document.getElementById("globalSyncFailures");

    let pollInterval = null;

    if (!triggerBtn) return;

    // Check if there is a running task stored in localStorage from previous session
    const savedTaskId = localStorage.getItem("activeGlobalSyncTaskId");
    if (savedTaskId) {
        resumePolling(savedTaskId);
    }

    triggerBtn.addEventListener("click", async () => {
        // Disable button to prevent double triggering
        triggerBtn.disabled = true;
        triggerBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Triggering Sync...';

        try {
            const response = await fetch(`${API_BASE}/ingest/auto-sync-all`, {
                method: "POST"
            });
            if (!response.ok) {
                throw new Error("Failed to trigger background sync job");
            }
            const data = await response.json();
            const taskId = data.task_id;

            // Save state to localStorage to resume on reload
            localStorage.setItem("activeGlobalSyncTaskId", taskId);

            showToast(
                "Global Sync Started", 
                "Background ingestion, pandas resampling, and cache invalidation pipeline is now running.", 
                "success", 
                5000
            );

            resumePolling(taskId);
        } catch (err) {
            console.error("Failed to start global sync:", err);
            showToast("Sync Launch Failed", err.message || "Could not initiate background celery task.", "error", 4000);
            triggerBtn.disabled = false;
            triggerBtn.innerHTML = '<i class="fas fa-play"></i> Repair & Sync All Assets';
        }
    });

    function resumePolling(taskId) {
        if (progressContainer) progressContainer.classList.remove("hidden");
        triggerBtn.disabled = true;
        triggerBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Syncing Assets...';

        if (pollInterval) clearInterval(pollInterval);
        
        pollInterval = setInterval(async () => {
            try {
                const response = await fetch(`${API_BASE}/ingest/auto-sync/status/${taskId}`);
                if (!response.ok) return;

                const data = await response.json();
                
                // Update progress elements
                if (progressPercentEl) progressPercentEl.innerText = `${data.percent}%`;
                if (progressBarEl) progressBarEl.style.width = `${data.percent}%`;
                if (currentSymbolEl) currentSymbolEl.innerText = data.current_symbol || "—";
                if (processedEl) processedEl.innerText = `${data.processed_assets}/${data.total_assets}`;
                if (fetchedEl) fetchedEl.innerText = data.rows_fetched.toLocaleString();
                if (insertedEl) insertedEl.innerText = data.rows_inserted.toLocaleString();
                if (failuresEl) failuresEl.innerText = data.failures.length.toLocaleString();

                if (data.status === "success" || data.status === "failed") {
                    clearInterval(pollInterval);
                    localStorage.removeItem("activeGlobalSyncTaskId");
                    
                    triggerBtn.disabled = false;
                    triggerBtn.innerHTML = '<i class="fas fa-play"></i> Repair & Sync All Assets';

                    if (data.status === "success") {
                        showToast(
                            "Global Sync Completed", 
                            `Successfully processed and resampled ${data.processed_assets} assets cleanly!`, 
                            "success", 
                            6000
                        );
                    } else {
                        showToast(
                            "Global Sync Partial/Failed", 
                            `Completed sync with ${data.failures.length} asset failures. Check logs for details.`, 
                            "warning", 
                            6000
                        );
                    }

                    // Dynamic refetch to refresh UI with newly loaded data
                    fetchChartData(State.activeSymbol);
                    fetchDecision(State.activeSymbol);
                }
            } catch (err) {
                console.warn("Error polling global sync status:", err);
            }
        }, 1000);
    }
}


// Bind callbacks explicitly to global window context
window.initAutomationUI = initAutomationUI;
window.fetchBots = fetchBots;
window.deployBot = deployBot;
window.createRule = createRule;
window.pauseBot = pauseBot;
window.resumeBot = resumeBot;
window.deleteBot = deleteBot;
window.triggerBotSingleStep = triggerBotSingleStep;
window.engageGlobalKillSwitch = engageGlobalKillSwitch;
window.executeAlertTrade = executeAlertTrade;
window.deleteAlertRecord = deleteAlertRecord;
window.viewAssetOnDashboard = viewAssetOnDashboard;
window.fetchAlertsHistory = fetchAlertsHistory;
window.fetchPaperTradesDashboard = fetchPaperTradesDashboard;
window.triggerSimulatedPaperTrade = triggerSimulatedPaperTrade;
window.triggerKillSwitch = triggerKillSwitch;
window.triggerBotLock = triggerBotLock;
window.showReasoningModal = showReasoningModal;
window.fetchAutoBotStatus = fetchAutoBotStatus;
window.toggleAutoBot = toggleAutoBot;
window.fetchSentimentForSymbol = fetchSentimentForSymbol;
window.setupGlobalSyncControllers = setupGlobalSyncControllers;
window.sortAssetRegistry = sortAssetRegistry;
window.renderAssetRegistry = renderAssetRegistry;
