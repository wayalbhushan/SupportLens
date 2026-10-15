/**
 * app/static/js/app.js
 * --------------------
 * SupportLens Demo UI Client Logic.
 * Handles tab navigation, accessible tablist, theme management,
 * cached replay vs live inference, visual pipeline rendering,
 * benchmark dashboard data, SVG chart rendering with accessible table fallback,
 * and paginated golden-set exploration with modal inspection.
 *
 * Rules: Zero emojis, zero em dashes.
 */

(function () {
  "use strict";

  // System Theme Preference Detection
  function getPreferredTheme() {
    try {
      const stored = localStorage.getItem("supportlens_theme");
      if (stored === "dark" || stored === "light") {
        return stored;
      }
    } catch (e) {
      // Storage unavailable
    }
    if (window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches) {
      return "dark";
    }
    return "light";
  }

  // State
  let appState = {
    theme: getPreferredTheme(),
    activeTab: "demo",
    health: null,
    curatedExamples: [],
    resultsData: null,
    activeStratum: "stratum_a", // 'stratum_a' or 'blended'
    // Explorer pagination & filtering
    filterIntent: "all",
    filterEscalate: "all",
    filterCorrect: "all",
    searchQuery: "",
    currentPage: 1,
    pageSize: 10,
    filteredItems: [],
    lastFocusedElement: null,
  };

  // DOM Elements
  const htmlEl = document.documentElement;
  const themeToggleBtn = document.getElementById("theme-toggle-btn");
  const tabBtnDemo = document.getElementById("tab-btn-demo");
  const tabBtnResults = document.getElementById("tab-btn-results");
  const panelDemo = document.getElementById("panel-demo");
  const panelResults = document.getElementById("panel-results");
  const backendStatusPill = document.getElementById("backend-status-pill");

  // Demo Tab Elements
  const customerInput = document.getElementById("customer-input");
  const charCounter = document.getElementById("char-counter");
  const exampleChipsContainer = document.getElementById("example-chips");
  const classifyBtn = document.getElementById("classify-btn");
  const clearBtn = document.getElementById("clear-btn");
  const executionModeBadge = document.getElementById("execution-mode-badge");
  const keysNoticeBanner = document.getElementById("keys-notice-banner");
  const pipelineContainer = document.getElementById("pipeline-container");
  const pipelineSourceTag = document.getElementById("pipeline-source-tag");

  // Pipeline Stage Elements
  const stageBadgeA = document.getElementById("stage-badge-a");
  const stageBadgeB = document.getElementById("stage-badge-b");
  const pathAIntent = document.getElementById("path-a-intent");
  const pathAReason = document.getElementById("path-a-reason");
  const pathBSeverity = document.getElementById("path-b-severity");
  const pathBReason = document.getElementById("path-b-reason");
  const escalateBadge = document.getElementById("escalate-decision-badge");
  const escalateReason = document.getElementById("escalate-reason");
  const replyDraftText = document.getElementById("reply-draft-text");
  const replyWordCount = document.getElementById("reply-word-count");
  const replySimTag = document.getElementById("reply-sim-tag");
  const evidenceCountBadge = document.getElementById("evidence-count-badge");
  const evidenceList = document.getElementById("evidence-list");

  // Dashboard Elements
  const sliceStratumABtn = document.getElementById("slice-stratum-a");
  const sliceBlendedBtn = document.getElementById("slice-blended");
  const filterIntent = document.getElementById("filter-intent");
  const filterEscalate = document.getElementById("filter-escalate");
  const filterCorrect = document.getElementById("filter-correct");
  const searchInput = document.getElementById("search-input");
  const datasetTbody = document.getElementById("dataset-tbody");
  const itemsCounter = document.getElementById("items-counter");
  const prevPageBtn = document.getElementById("prev-page-btn");
  const nextPageBtn = document.getElementById("next-page-btn");
  const pageIndicator = document.getElementById("page-indicator");
  const tradeoffFallbackTbody = document.getElementById("tradeoff-fallback-tbody");

  // Modal Elements
  const detailModal = document.getElementById("detail-modal");
  const modalCloseBtn = document.getElementById("modal-close-btn");
  const modalTitle = document.getElementById("modal-title");
  const modalStratumBadge = document.getElementById("modal-stratum-badge");
  const modalCustomerText = document.getElementById("modal-customer-text");
  const modalPredIntent = document.getElementById("modal-pred-intent");
  const modalTrueIntent = document.getElementById("modal-true-intent");
  const modalIntentReason = document.getElementById("modal-intent-reason");
  const modalSeverityPill = document.getElementById("modal-severity-pill");
  const modalEscalatePill = document.getElementById("modal-escalate-pill");
  const modalEscalateReason = document.getElementById("modal-escalate-reason");
  const modalReplyDraft = document.getElementById("modal-reply-draft");
  const modalEvidenceBox = document.getElementById("modal-evidence-box");
  const modalScoreG = document.getElementById("modal-score-g");
  const modalReasonG = document.getElementById("modal-reason-g");
  const modalScoreA = document.getElementById("modal-score-a");
  const modalReasonA = document.getElementById("modal-reason-a");
  const modalScoreB = document.getElementById("modal-score-b");
  const modalReasonB = document.getElementById("modal-reason-b");

  /* ==========================================================================
     Theme Management
     ========================================================================== */
  function applyTheme(theme) {
    appState.theme = theme;
    htmlEl.setAttribute("data-theme", theme);
    try {
      localStorage.setItem("supportlens_theme", theme);
    } catch (e) {
      // Ignored if storage is restricted
    }
  }

  themeToggleBtn.addEventListener("click", () => {
    applyTheme(appState.theme === "light" ? "dark" : "light");
  });

  // Listen to OS color scheme changes if user has not explicitly chosen
  if (window.matchMedia) {
    window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", (e) => {
      try {
        if (!localStorage.getItem("supportlens_theme")) {
          applyTheme(e.matches ? "dark" : "light");
        }
      } catch (err) {
        // Storage restricted
      }
    });
  }

  applyTheme(appState.theme);

  /* ==========================================================================
     Accessible Tab Navigation with Keyboard Arrow Support
     ========================================================================== */
  function switchTab(tabId) {
    appState.activeTab = tabId;
    if (tabId === "demo") {
      tabBtnDemo.classList.add("active");
      tabBtnDemo.setAttribute("aria-selected", "true");
      tabBtnDemo.setAttribute("tabindex", "0");
      tabBtnResults.classList.remove("active");
      tabBtnResults.setAttribute("aria-selected", "false");
      tabBtnResults.setAttribute("tabindex", "-1");
      panelDemo.classList.add("active");
      panelResults.classList.remove("active");
      tabBtnDemo.focus();
    } else {
      tabBtnResults.classList.add("active");
      tabBtnResults.setAttribute("aria-selected", "true");
      tabBtnResults.setAttribute("tabindex", "0");
      tabBtnDemo.classList.remove("active");
      tabBtnDemo.setAttribute("aria-selected", "false");
      tabBtnDemo.setAttribute("tabindex", "-1");
      panelResults.classList.add("active");
      panelDemo.classList.remove("active");
      tabBtnResults.focus();
      // Render dashboard chart and tables when visible
      renderDashboard();
    }
  }

  tabBtnDemo.addEventListener("click", () => switchTab("demo"));
  tabBtnResults.addEventListener("click", () => switchTab("results"));

  const tabs = [tabBtnDemo, tabBtnResults];
  tabs.forEach((tab, index) => {
    tab.addEventListener("keydown", (e) => {
      if (e.key === "ArrowRight") {
        e.preventDefault();
        const nextIndex = (index + 1) % tabs.length;
        switchTab(nextIndex === 0 ? "demo" : "results");
      } else if (e.key === "ArrowLeft") {
        e.preventDefault();
        const prevIndex = (index - 1 + tabs.length) % tabs.length;
        switchTab(prevIndex === 0 ? "demo" : "results");
      } else if (e.key === "Home") {
        e.preventDefault();
        switchTab("demo");
      } else if (e.key === "End") {
        e.preventDefault();
        switchTab("results");
      }
    });
  });

  /* ==========================================================================
     Character Counter for Inbound Customer Message
     ========================================================================== */
  function updateCharCounter() {
    const len = customerInput.value.length;
    charCounter.textContent = `${len} / 1000`;
    if (len > 950) {
      charCounter.className = "char-counter limit";
    } else if (len > 800) {
      charCounter.className = "char-counter warning";
    } else {
      charCounter.className = "char-counter";
    }
  }

  customerInput.addEventListener("input", updateCharCounter);

  /* ==========================================================================
     Backend Health & Initialization
     ========================================================================== */
  async function checkHealth() {
    try {
      const res = await fetch("/api/health");
      if (!res.ok) throw new Error("Health check failed");
      const data = await res.json();
      appState.health = data;

      backendStatusPill.className = "status-pill";
      if (data.mode === "live") {
        backendStatusPill.classList.add("online");
        backendStatusPill.querySelector(".status-text").textContent = "Live inference on";
        keysNoticeBanner.style.display = "none";
      } else {
        backendStatusPill.classList.add("cached");
        backendStatusPill.querySelector(".status-text").textContent = "Cached mode";
        keysNoticeBanner.style.display = "flex";
      }
    } catch (err) {
      backendStatusPill.className = "status-pill";
      backendStatusPill.querySelector(".status-text").textContent = "Offline";
    }
  }

  async function loadExamples() {
    try {
      const res = await fetch("/api/examples");
      if (!res.ok) throw new Error("Failed to load examples");
      const examples = await res.json();
      appState.curatedExamples = examples;
      renderExampleChips(examples);
    } catch (e) {
      console.error("Failed to load curated examples", e);
    }
  }

  function renderExampleChips(examples) {
    exampleChipsContainer.innerHTML = "";
    examples.forEach((ex) => {
      const chip = document.createElement("button");
      chip.className = "chip-btn";
      chip.type = "button";
      chip.innerHTML = `
        <span class="chip-tag">${escapeHtml(ex.tag)}</span>
        <span>${escapeHtml(ex.label)}</span>
      `;
      chip.title = ex.description;
      chip.addEventListener("click", () => {
        customerInput.value = ex.text;
        updateCharCounter();
        // Trigger classification with explicit cached replay ID
        runClassification({ text: ex.text, force_cached_id: ex.tweet_id });
      });
      exampleChipsContainer.appendChild(chip);
    });
  }

  /* ==========================================================================
     Classification & Visual Pipeline
     ========================================================================== */
  clearBtn.addEventListener("click", () => {
    customerInput.value = "";
    updateCharCounter();
    pipelineContainer.style.display = "none";
    executionModeBadge.style.display = "none";
    customerInput.focus();
  });

  customerInput.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
      e.preventDefault();
      runClassification({ text: customerInput.value });
    }
  });

  classifyBtn.addEventListener("click", () => {
    runClassification({ text: customerInput.value });
  });

  async function runClassification({ text, force_cached_id = null }) {
    const trimmed = (text || "").trim();
    if (!trimmed) {
      alert("Please enter a customer message or click one of the example chips.");
      customerInput.focus();
      return;
    }

    if (trimmed.length > 1000) {
      alert("Input text exceeds the maximum limit of 1000 characters.");
      customerInput.focus();
      return;
    }

    // Set UI loading state
    classifyBtn.disabled = true;
    classifyBtn.querySelector(".btn-text").textContent = "Processing...";
    classifyBtn.querySelector(".btn-spinner").style.display = "inline-block";

    // Show pipeline container with progressive pending state
    pipelineContainer.style.display = "flex";
    stageBadgeA.className = "stage-status-badge pending";
    stageBadgeA.textContent = "Classifying...";
    stageBadgeB.className = "stage-status-badge pending";
    stageBadgeB.textContent = "Extracting...";

    try {
      const response = await fetch("/api/classify", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: trimmed, force_cached_id }),
      });

      if (!response.ok) {
        const errJson = await response.json();
        if (response.status === 422 && (errJson.error === "cached_mode_only" || errJson.error === "api_key_missing")) {
          keysNoticeBanner.style.display = "flex";
          keysNoticeBanner.scrollIntoView({ behavior: "smooth" });
          alert(errJson.message || "Unseen text requires live inference. Please click one of the pre-selected golden example chips to test in cached mode.");
          pipelineContainer.style.display = "none";
          return;
        }
        if (response.status === 429) {
          alert("Rate limit exceeded. Live inference is capped at 5 requests per minute per IP.");
          pipelineContainer.style.display = "none";
          return;
        }
        throw new Error(errJson.message || `Server returned ${response.status}`);
      }

      const data = await response.json();
      renderPipelineResults(data);
    } catch (err) {
      alert(`Classification error: ${err.message}`);
      pipelineContainer.style.display = "none";
    } finally {
      classifyBtn.disabled = false;
      classifyBtn.querySelector(".btn-text").textContent = "Run Decoupled Pipeline";
      classifyBtn.querySelector(".btn-spinner").style.display = "none";
    }
  }

  function renderPipelineResults(data) {
    const isLive = data.execution_mode === "live_inference";

    // Visual badge distinguishing live from cached mode using SVG icons
    executionModeBadge.style.display = "inline-flex";
    executionModeBadge.className = `mode-badge ${isLive ? "live" : "cached"}`;
    
    const liveIconSvg = `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"></polygon></svg>`;
    const cachedIconSvg = `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><rect x="2" y="3" width="20" height="14" rx="2" ry="2"></rect><line x1="8" y1="21" x2="16" y2="21"></line><line x1="12" y1="17" x2="12" y2="21"></line></svg>`;

    executionModeBadge.innerHTML = isLive
      ? `${liveIconSvg}<span class="badge-label">Live Inference (Fresh API Call)</span>`
      : `${cachedIconSvg}<span class="badge-label">Cached Example Replay (Committed Data)</span>`;

    pipelineSourceTag.className = `mode-badge ${isLive ? "live" : "cached"}`;
    pipelineSourceTag.innerHTML = isLive
      ? `${liveIconSvg}<span>Live Execution via Gemini 3.5 Flash</span>`
      : `${cachedIconSvg}<span>Replaying Tweet ${data.tweet_id || ""} from Committed Cache</span>`;

    // Stage Badges Complete
    stageBadgeA.className = "stage-status-badge complete";
    stageBadgeA.textContent = "Complete";
    stageBadgeB.className = "stage-status-badge complete";
    stageBadgeB.textContent = "Complete";

    // Path A Content
    pathAIntent.textContent = data.path_a.intent || "other";
    pathAReason.textContent = data.path_a.reasoning || "Predicted via zero-shot intent classifier.";

    // Path B Content
    const sev = data.path_b.severity || "none";
    pathBSeverity.textContent = sev;
    pathBSeverity.className = `severity-pill ${sev === "none" ? "none" : "override"}`;
    pathBReason.textContent = data.path_b.reason || "Evaluated by independent zero-gated severity extractor.";

    // Orchestrator Decision
    const isEscalate = Boolean(data.orchestrator.escalate);
    escalateBadge.className = `decision-badge ${isEscalate ? "escalate" : "auto-handle"}`;
    const alertIconSvg = `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"></path><line x1="12" y1="9" x2="12" y2="13"></line><line x1="12" y1="17" x2="12.01" y2="17"></line></svg>`;
    const checkIconSvg = `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><polyline points="20 6 9 17 4 12"></polyline></svg>`;

    escalateBadge.innerHTML = isEscalate
      ? `${alertIconSvg}<span class="decision-text">HUMAN ESCALATE</span>`
      : `${checkIconSvg}<span class="decision-text">AUTO-HANDLE</span>`;
    escalateReason.textContent = data.orchestrator.reason || "Deterministic routing rule applied.";

    // Grounded Reply Draft
    const replyText = data.reply.draft || "No draft generated.";
    replyDraftText.textContent = replyText;
    const words = replyText.trim() ? replyText.trim().split(/\s+/).length : 0;
    replyWordCount.textContent = `${words} ${words === 1 ? "word" : "words"}`;

    const sim = Number(data.reply.retrieval_similarity || 0);
    replySimTag.textContent = `Sim: ${sim.toFixed(2)}`;

    // Retrieved Evidence
    const evList = data.reply.evidence_used || [];
    evidenceCountBadge.textContent = `${evList.length} ${evList.length === 1 ? "item" : "items"}`;
    evidenceList.innerHTML = "";
    if (evList.length === 0) {
      evidenceList.innerHTML = `<div class="evidence-item">No historical brand evidence retrieved. Standard prompt guidelines applied.</div>`;
    } else {
      evList.forEach((evText) => {
        const itemEl = document.createElement("div");
        itemEl.className = "evidence-item";
        itemEl.textContent = evText;
        evidenceList.appendChild(itemEl);
      });
    }

    // Scroll to pipeline smoothly
    pipelineContainer.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  /* ==========================================================================
     Tab 2: Results Dashboard Logic
     ========================================================================== */
  async function loadDashboardData() {
    if (appState.resultsData) return;
    renderTableSkeleton();
    try {
      const res = await fetch("/api/results");
      if (!res.ok) throw new Error("Failed to load results data");
      const data = await res.json();
      appState.resultsData = data;
      appState.filteredItems = data.items || [];
      renderDashboard();
    } catch (e) {
      renderTableError("Failed to load evaluation items from server.");
    }
  }

  function renderTableSkeleton() {
    datasetTbody.innerHTML = "";
    for (let i = 0; i < 5; i++) {
      const tr = document.createElement("tr");
      tr.className = "skeleton-row";
      tr.innerHTML = `
        <td colspan="8"><div class="skeleton-box"></div></td>
      `;
      datasetTbody.appendChild(tr);
    }
  }

  function renderTableError(msg) {
    datasetTbody.innerHTML = `
      <tr>
        <td colspan="8">
          <div class="error-state">
            <p>${escapeHtml(msg)}</p>
            <button id="retry-table-btn" class="retry-btn" type="button">Retry</button>
          </div>
        </td>
      </tr>
    `;
    const retryBtn = document.getElementById("retry-table-btn");
    if (retryBtn) {
      retryBtn.addEventListener("click", () => {
        appState.resultsData = null;
        loadDashboardData();
      });
    }
  }

  // Stratum toggle buttons
  sliceStratumABtn.addEventListener("click", () => {
    appState.activeStratum = "stratum_a";
    sliceStratumABtn.classList.add("active");
    sliceBlendedBtn.classList.remove("active");
    renderHeadlineCards();
    renderTradeoffChart();
  });

  sliceBlendedBtn.addEventListener("click", () => {
    appState.activeStratum = "blended";
    sliceBlendedBtn.classList.add("active");
    sliceStratumABtn.classList.remove("active");
    renderHeadlineCards();
    renderTradeoffChart();
  });

  function renderDashboard() {
    if (!appState.resultsData) {
      loadDashboardData();
      return;
    }
    renderHeadlineCards();
    renderTradeoffChart();
    applyFiltersAndRenderTable();
  }

  function renderHeadlineCards() {
    const data = appState.resultsData.headline_comparison[appState.activeStratum];
    if (!data) return;

    const b1 = data[0]; // Baseline 1 (Keyword)
    const b2 = data[1]; // Baseline 2 (Simple)
    const agent = data[2]; // SupportLens Agent

    document.getElementById("acc-b1").textContent = `${b1.intent_accuracy.toFixed(1)}%`;
    document.getElementById("acc-b2").textContent = `${b2.intent_accuracy.toFixed(1)}%`;
    document.getElementById("acc-agent").textContent = `${agent.intent_accuracy.toFixed(1)}%`;

    document.getElementById("f1-b1").textContent = b1.macro_f1.toFixed(3);
    document.getElementById("f1-b2").textContent = b2.macro_f1.toFixed(3);
    document.getElementById("f1-agent").textContent = agent.macro_f1.toFixed(3);

    document.getElementById("prec-b1").textContent = `${b1.escalation_precision.toFixed(1)}%`;
    document.getElementById("prec-b2").textContent = `${b2.escalation_precision.toFixed(1)}%`;
    document.getElementById("prec-agent").textContent = `${agent.escalation_precision.toFixed(1)}%`;

    document.getElementById("rec-b1").textContent = `${b1.escalation_recall.toFixed(1)}%`;
    document.getElementById("rec-b2").textContent = `${b2.escalation_recall.toFixed(1)}%`;
    document.getElementById("rec-agent").textContent = `${agent.escalation_recall.toFixed(1)}%`;

    // Compute dynamic delta labels in percentage points against both baselines separately
    const accDeltaB2 = (agent.intent_accuracy - b2.intent_accuracy).toFixed(1);
    const accDeltaB1 = (agent.intent_accuracy - b1.intent_accuracy).toFixed(1);
    document.getElementById("acc-deltas").innerHTML = `
      <span class="tag-success">+${accDeltaB2} pts vs Baseline 2 | +${accDeltaB1} pts vs Baseline 1</span>
    `;

    const f1DeltaB2 = (agent.macro_f1 - b2.macro_f1).toFixed(3);
    const f1DeltaB1 = (agent.macro_f1 - b1.macro_f1).toFixed(3);
    document.getElementById("f1-deltas").innerHTML = `
      <span class="tag-success">+${f1DeltaB2} vs Baseline 2 | +${f1DeltaB1} vs Baseline 1</span>
    `;

    const precDeltaB2 = (agent.escalation_precision - b2.escalation_precision).toFixed(1);
    const precDeltaB1 = (agent.escalation_precision - b1.escalation_precision).toFixed(1);
    document.getElementById("prec-deltas").innerHTML = `
      <span class="tag-success">+${precDeltaB2} pts vs Baseline 2 | +${precDeltaB1} pts vs Baseline 1</span>
    `;

    const recDeltaB2 = (agent.escalation_recall - b2.escalation_recall).toFixed(1);
    const recDeltaB1 = (agent.escalation_recall - b1.escalation_recall).toFixed(1);
    const b2RecSign = agent.escalation_recall >= b2.escalation_recall ? "+" : "";
    const b1RecSign = agent.escalation_recall >= b1.escalation_recall ? "+" : "";
    document.getElementById("rec-deltas").innerHTML = `
      <span class="tag-warning">${b2RecSign}${recDeltaB2} pts vs Baseline 2 | ${b1RecSign}${recDeltaB1} pts vs Baseline 1</span>
    `;
  }

  // Visualizing the "Safe in the wrong direction" Trade-off Chart (SVG + Accessible Table Fallback)
  function renderTradeoffChart() {
    const chartContainer = document.getElementById("tradeoff-chart");
    const data = appState.resultsData.headline_comparison[appState.activeStratum];
    if (!data) return;

    // Dimensions
    const width = 600;
    const height = 200;
    const padding = { top: 25, right: 30, bottom: 40, left: 50 };
    const chartW = width - padding.left - padding.right;
    const chartH = height - padding.top - padding.bottom;

    const systems = [
      { name: "Baseline 1 (Keyword)", prec: data[0].escalation_precision, rec: data[0].escalation_recall },
      { name: "Baseline 2 (Simple)", prec: data[1].escalation_precision, rec: data[1].escalation_recall },
      { name: "SupportLens Agent", prec: data[2].escalation_precision, rec: data[2].escalation_recall },
    ];

    const groupWidth = chartW / systems.length;
    const barW = 28;

    let svgHtml = `
      <svg viewBox="0 0 ${width} ${height}" preserveAspectRatio="xMidYMid meet" style="width: 100%; height: 100%;" role="img" aria-label="Cost Asymmetry grouped bar chart comparing precision and recall across systems">
        <!-- Y-Axis Gridlines & Labels -->
        <g class="gridlines">
    `;

    [0, 25, 50, 75, 100].forEach((val) => {
      const y = padding.top + chartH - (val / 100) * chartH;
      svgHtml += `
        <line x1="${padding.left}" y1="${y}" x2="${width - padding.right}" y2="${y}" stroke="var(--color-border)" stroke-dasharray="2 2" />
        <text x="${padding.left - 8}" y="${y + 4}" font-size="10" fill="var(--color-text-subtle)" text-anchor="end">${val}%</text>
      `;
    });

    svgHtml += `</g><g class="bars">`;

    systems.forEach((sys, i) => {
      const groupX = padding.left + i * groupWidth + (groupWidth / 2);
      
      // Precision Bar
      const precH = (sys.prec / 100) * chartH;
      const precY = padding.top + chartH - precH;
      const precX = groupX - barW - 2;

      // Recall Bar
      const recH = (sys.rec / 100) * chartH;
      const recY = padding.top + chartH - recH;
      const recX = groupX + 2;

      svgHtml += `
        <!-- ${sys.name} -->
        <rect x="${precX}" y="${precY}" width="${barW}" height="${precH}" fill="var(--color-primary)" rx="3">
          <title>${sys.name} Precision: ${sys.prec.toFixed(1)}%</title>
        </rect>
        <text x="${precX + barW / 2}" y="${precY - 4}" font-size="10" font-weight="700" fill="var(--color-primary)" text-anchor="middle">${sys.prec.toFixed(1)}%</text>

        <rect x="${recX}" y="${recY}" width="${barW}" height="${recH}" fill="var(--color-severity)" rx="3">
          <title>${sys.name} Recall: ${sys.rec.toFixed(1)}%</title>
        </rect>
        <text x="${recX + barW / 2}" y="${recY - 4}" font-size="10" font-weight="700" fill="var(--color-severity)" text-anchor="middle">${sys.rec.toFixed(1)}%</text>

        <!-- X Label -->
        <text x="${groupX}" y="${height - 10}" font-size="11" font-weight="600" fill="var(--color-text)" text-anchor="middle">${sys.name}</text>
      `;
    });

    svgHtml += `</g></svg>`;
    chartContainer.innerHTML = svgHtml;

    // Render accessible fallback data table directly below chart
    if (tradeoffFallbackTbody) {
      tradeoffFallbackTbody.innerHTML = systems
        .map(
          (sys) => `
          <tr>
            <td data-label="System"><strong>${escapeHtml(sys.name)}</strong></td>
            <td data-label="Escalation Precision">${sys.prec.toFixed(1)}%</td>
            <td data-label="Escalation Recall">${sys.rec.toFixed(1)}%</td>
          </tr>
        `
        )
        .join("");
    }
  }

  /* ==========================================================================
     Dataset Explorer: Filtering & Pagination
     ========================================================================== */
  filterIntent.addEventListener("change", (e) => {
    appState.filterIntent = e.target.value;
    appState.currentPage = 1;
    applyFiltersAndRenderTable();
  });

  filterEscalate.addEventListener("change", (e) => {
    appState.filterEscalate = e.target.value;
    appState.currentPage = 1;
    applyFiltersAndRenderTable();
  });

  filterCorrect.addEventListener("change", (e) => {
    appState.filterCorrect = e.target.value;
    appState.currentPage = 1;
    applyFiltersAndRenderTable();
  });

  searchInput.addEventListener("input", (e) => {
    appState.searchQuery = e.target.value.toLowerCase().trim();
    appState.currentPage = 1;
    applyFiltersAndRenderTable();
  });

  prevPageBtn.addEventListener("click", () => {
    if (appState.currentPage > 1) {
      appState.currentPage--;
      renderTableRows();
    }
  });

  nextPageBtn.addEventListener("click", () => {
    const totalPages = Math.ceil(appState.filteredItems.length / appState.pageSize) || 1;
    if (appState.currentPage < totalPages) {
      appState.currentPage++;
      renderTableRows();
    }
  });

  function applyFiltersAndRenderTable() {
    if (!appState.resultsData) return;
    const all = appState.resultsData.items || [];

    appState.filteredItems = all.filter((item) => {
      // 1. Intent filter
      if (appState.filterIntent !== "all" && item.pred_intent !== appState.filterIntent) {
        return false;
      }
      // 2. Escalation filter
      if (appState.filterEscalate !== "all") {
        const boolVal = appState.filterEscalate === "true";
        if (Boolean(item.pred_escalate) !== boolVal) return false;
      }
      // 3. Accuracy filter
      if (appState.filterCorrect !== "all") {
        const isMatch = Boolean(item.intent_correct);
        if (appState.filterCorrect === "correct" && !isMatch) return false;
        if (appState.filterCorrect === "mismatch" && isMatch) return false;
      }
      // 4. Search query
      if (appState.searchQuery) {
        const q = appState.searchQuery;
        const msg = String(item.text_clean || "").toLowerCase();
        const tid = String(item.tweet_id || "");
        if (!msg.includes(q) && !tid.includes(q)) return false;
      }
      return true;
    });

    renderTableRows();
  }

  function renderTableRows() {
    const total = appState.filteredItems.length;
    const totalPages = Math.ceil(total / appState.pageSize) || 1;
    appState.currentPage = Math.min(appState.currentPage, totalPages);

    const startIdx = (appState.currentPage - 1) * appState.pageSize;
    const endIdx = startIdx + appState.pageSize;
    const pageItems = appState.filteredItems.slice(startIdx, endIdx);

    const totalWord = total === 1 ? "item" : "items";
    itemsCounter.textContent = `Showing ${total === 0 ? 0 : startIdx + 1} to ${Math.min(endIdx, total)} of ${total} ${totalWord}`;
    pageIndicator.textContent = `Page ${appState.currentPage} of ${totalPages}`;
    prevPageBtn.disabled = appState.currentPage <= 1;
    nextPageBtn.disabled = appState.currentPage >= totalPages;

    datasetTbody.innerHTML = "";

    if (pageItems.length === 0) {
      datasetTbody.innerHTML = `
        <tr>
          <td colspan="8">
            <div class="empty-state">
              <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                <circle cx="11" cy="11" r="8"></circle>
                <line x1="21" y1="21" x2="16.65" y2="16.65"></line>
              </svg>
              <p class="empty-title">No matching records found</p>
              <p class="empty-sub">Adjust or clear your filters to display evaluation items.</p>
              <button id="reset-filters-btn" class="retry-btn" type="button">Reset Filters</button>
            </div>
          </td>
        </tr>
      `;
      const resetBtn = document.getElementById("reset-filters-btn");
      if (resetBtn) {
        resetBtn.addEventListener("click", () => {
          filterIntent.value = "all";
          filterEscalate.value = "all";
          filterCorrect.value = "all";
          searchInput.value = "";
          appState.filterIntent = "all";
          appState.filterEscalate = "all";
          appState.filterCorrect = "all";
          appState.searchQuery = "";
          appState.currentPage = 1;
          applyFiltersAndRenderTable();
        });
      }
      return;
    }

    pageItems.forEach((item) => {
      const isMatch = Boolean(item.intent_correct);
      const isEsc = Boolean(item.pred_escalate);
      const tr = document.createElement("tr");
      if (!isMatch) tr.classList.add("mismatch-row");

      const g = item.judge_groundedness > 0 ? item.judge_groundedness : "-";
      const a = item.judge_actionability > 0 ? item.judge_actionability : "-";
      const b = item.judge_brand > 0 ? item.judge_brand : "-";

      tr.innerHTML = `
        <td data-label="ID" style="font-family: monospace; font-weight: 600;">${item.tweet_id}</td>
        <td data-label="Message Snippet" class="cell-snippet" title="${escapeHtml(item.text_clean)}">${escapeHtml(item.text_clean)}</td>
        <td data-label="Predicted Intent"><span class="badge-tag" style="background-color: var(--color-primary-light); color: var(--color-primary);">${item.pred_intent}</span></td>
        <td data-label="Golden Intent"><span class="badge-tag" style="background-color: var(--color-bg); color: var(--color-text);">${item.true_intent}</span></td>
        <td data-label="Severity"><span class="badge-tag ${item.pred_severity === 'none' ? '' : 'severity-pill override'}">${item.pred_severity}</span></td>
        <td data-label="Escalate"><span class="badge-tag ${isEsc ? 'escalate' : 'autohandle'}">${isEsc ? 'Escalate' : 'Auto'}</span></td>
        <td data-label="Scores" style="font-family: monospace; white-space: nowrap;">${g} / ${a} / ${b}</td>
        <td data-label="Action"><button class="inspect-btn" type="button" data-id="${item.tweet_id}">Inspect</button></td>
      `;

      tr.querySelector(".inspect-btn").addEventListener("click", (e) => {
        appState.lastFocusedElement = e.currentTarget;
        openDetailModal(item);
      });

      datasetTbody.appendChild(tr);
    });
  }

  /* ==========================================================================
     Item Detail Modal Inspection with Focus Trap & Esc Handling
     ========================================================================== */
  function openDetailModal(item) {
    modalTitle.textContent = `Item Inspection: Tweet ${item.tweet_id}`;
    modalStratumBadge.textContent = `Stratum ${item.stratum || "A"}`;
    modalCustomerText.textContent = item.text_clean;

    modalPredIntent.textContent = item.pred_intent;
    modalTrueIntent.textContent = item.true_intent;
    modalIntentReason.textContent = item.path_a_reasoning || "Predicted via Path A intent classifier.";

    modalSeverityPill.textContent = item.pred_severity;
    modalSeverityPill.className = `severity-pill ${item.pred_severity === "none" ? "none" : "override"}`;

    const isEsc = Boolean(item.pred_escalate);
    modalEscalatePill.className = `decision-badge ${isEsc ? "escalate" : "auto-handle"}`;
    modalEscalatePill.textContent = isEsc ? "HUMAN ESCALATE" : "AUTO-HANDLE";
    modalEscalateReason.textContent = item.escalation_reason || "Deterministic routing policy applied.";

    modalReplyDraft.textContent = item.reply_draft || "No reply draft generated (excluded or non-applicable).";

    // Evidence
    modalEvidenceBox.innerHTML = "";
    const evList = item.resolved_evidence || [];
    if (evList.length === 0) {
      modalEvidenceBox.innerHTML = `<span style="color: var(--color-text-subtle);">No historical evidence retrieved.</span>`;
    } else {
      evList.forEach((evText) => {
        const p = document.createElement("p");
        p.textContent = evText;
        modalEvidenceBox.appendChild(p);
      });
    }

    // Judge Scores
    modalScoreG.textContent = item.judge_groundedness > 0 ? `Score ${item.judge_groundedness}` : "Not Evaluated";
    modalReasonG.textContent = item.judge_groundedness_reason || "-";

    modalScoreA.textContent = item.judge_actionability > 0 ? `Score ${item.judge_actionability}` : "Not Evaluated";
    modalReasonA.textContent = item.judge_actionability_reason || "-";

    modalScoreB.textContent = item.judge_brand > 0 ? `Score ${item.judge_brand}` : "Not Evaluated";
    modalReasonB.textContent = item.judge_brand_reason || "-";

    detailModal.style.display = "flex";
    document.body.style.overflow = "hidden";
    modalCloseBtn.focus();
  }

  function closeDetailModal() {
    detailModal.style.display = "none";
    document.body.style.overflow = "";
    if (appState.lastFocusedElement) {
      appState.lastFocusedElement.focus();
    }
  }

  modalCloseBtn.addEventListener("click", closeDetailModal);
  detailModal.addEventListener("click", (e) => {
    if (e.target === detailModal) closeDetailModal();
  });

  // Modal keyboard handling: Esc to close & focus trap
  window.addEventListener("keydown", (e) => {
    if (detailModal.style.display !== "flex") return;

    if (e.key === "Escape") {
      closeDetailModal();
      return;
    }

    if (e.key === "Tab") {
      const focusable = detailModal.querySelectorAll('button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])');
      if (focusable.length === 0) return;
      const first = focusable[0];
      const last = focusable[focusable.length - 1];

      if (e.shiftKey) {
        if (document.activeElement === first) {
          e.preventDefault();
          last.focus();
        }
      } else {
        if (document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      }
    }
  });

  /* ==========================================================================
     Utilities
     ========================================================================== */
  function escapeHtml(str) {
    if (!str) return "";
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  // Initial Boot
  checkHealth();
  loadExamples();
  loadDashboardData();
  updateCharCounter();

  if (window.location.hash === "#results") {
    switchTab("results");
  }

  window.addEventListener("hashchange", () => {
    if (window.location.hash === "#results") {
      switchTab("results");
    } else if (window.location.hash === "#demo" || !window.location.hash) {
      switchTab("demo");
    }
  });

})();

