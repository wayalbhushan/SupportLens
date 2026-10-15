// SupportLens Single-Page Application Logic
// Read-only consumer of /api/health, /api/examples, and /api/results

const LABEL_MAPS = {
  connectivity_issue: "An internet or Wi-Fi problem",
  tv_content_access: "A TV or channel problem",
  billing_dispute: "A billing problem",
  account_access: "An account or login problem",
  appointment_installation: "A technician or installation request",
  complaint_no_request: "A complaint with no specific request",
  praise_thanks: "Praise or thanks",
  other: "Something outside what this agent handles",
  legal_regulatory: "Mentions a legal or regulatory complaint",
  physical_hazard: "Mentions a physical hazard",
  prolonged_outage: "Outage lasting two days or more",
  medical: "Mentions a medical dependency",
  business_critical: "Business operations are stopped"
};

const ICONS = {
  user: `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>`,
  check: `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>`,
  alert: `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>`
};

// Global state
let examplesData = [];
let resultsData = null;
let currentSlice = "stratum_a";
let exploreItems = [];
let exploreFiltered = [];
let explorePage = 1;
const ITEMS_PER_PAGE = 10;

// Escape HTML utility
function escapeHtml(str) {
  if (typeof str !== "string") return "";
  return str.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#039;");
}

// Parse evidence strings into customer text and brand reply pairs
function parseEvidence(evStr) {
  if (typeof evStr === "object" && evStr !== null) {
    return {
      id: evStr.tweet_id || "",
      customer: evStr.inbound_text || "",
      reply: evStr.response_text || ""
    };
  }
  if (typeof evStr !== "string") {
    return { id: "", customer: "", reply: "" };
  }
  const match = evStr.match(/^\[Tweet\s+(\d+)\]\s*Customer:\s*"([\s\S]*?)"\s*\|\s*VerizonSupport Reply:\s*"([\s\S]*?)"$/);
  if (match) {
    return { id: match[1], customer: match[2], reply: match[3] };
  }
  const parts = evStr.split(" | ");
  if (parts.length >= 2) {
    const cust = parts[0].replace(/^.*?Customer:\s*"?/, "").replace(/"?$/, "");
    const rep = parts[1].replace(/^.*?Reply:\s*"?/, "").replace(/"?$/, "");
    return { id: "", customer: cust, reply: rep };
  }
  return { id: "", customer: evStr, reply: "" };
}

// Initialize application on DOM ready
document.addEventListener("DOMContentLoaded", () => {
  initHealth();
  initExamples();
  initResults();
  initDialog();
});

// Check health endpoint for live inference mode
async function initHealth() {
  try {
    const res = await fetch("/api/health");
    if (!res.ok) return;
    const health = await res.json();
    const isLive = health.live_inference_ready === true;
    const noteEl = document.getElementById("custom-cached-note");
    const formEl = document.getElementById("custom-live-form");
    if (isLive) {
      if (noteEl) noteEl.style.display = "none";
      if (formEl) formEl.style.display = "block";
      initCustomInput();
    } else {
      if (noteEl) noteEl.style.display = "block";
      if (formEl) formEl.style.display = "none";
    }
  } catch (err) {
    // Keep cached notice on error
  }
}

// Live message input handler
function initCustomInput() {
  const textarea = document.getElementById("custom-textarea");
  const counter = document.getElementById("custom-counter");
  const btn = document.getElementById("custom-analyze-btn");
  if (!textarea || !btn) return;

  textarea.addEventListener("input", () => {
    if (counter) counter.textContent = `${textarea.value.length} / 1000`;
  });

  btn.addEventListener("click", async () => {
    const text = textarea.value.trim();
    if (!text) return;
    btn.disabled = true;
    btn.textContent = "Analyzing...";

    try {
      const res = await fetch("/api/classify", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text })
      });
      const data = await res.json();
      if (res.ok) {
        // Map live response to answer panel format
        const customResult = {
          intent: data.path_a ? data.path_a.intent : "other",
          reasoning: data.path_a ? data.path_a.reasoning : "",
          severity: data.path_b ? data.path_b.severity : "none",
          severity_reason: data.path_b ? data.path_b.reason : "",
          escalate: data.orchestrator ? data.orchestrator.escalate : false,
          escalation_reason: data.orchestrator ? data.orchestrator.reason : "",
          reply_draft: data.reply ? data.reply.draft : "",
          evidence_used: data.reply ? data.reply.evidence_used : []
        };
        renderAnswer(customResult);
      } else {
        alert(data.message || "Failed to analyze message");
      }
    } catch (e) {
      alert("Inference request failed");
    } finally {
      btn.disabled = false;
      btn.textContent = "Analyze message";
    }
  });
}

// Fetch and render curated examples
async function initExamples() {
  const listEl = document.getElementById("example-list");
  if (!listEl) return;

  try {
    const res = await fetch("/api/examples");
    if (!res.ok) throw new Error("Failed to load examples");
    examplesData = await res.json();

    if (!Array.isArray(examplesData) || examplesData.length === 0) {
      listEl.innerHTML = `<div class="error-msg">No examples available</div>`;
      return;
    }

    listEl.innerHTML = "";
    examplesData.forEach((ex, idx) => {
      const itemEl = document.createElement("div");
      itemEl.className = "example-item";
      itemEl.setAttribute("role", "radio");
      itemEl.setAttribute("aria-checked", idx === 0 ? "true" : "false");
      itemEl.setAttribute("tabindex", idx === 0 ? "0" : "-1");
      itemEl.dataset.index = idx;
      itemEl.innerHTML = `
        <p class="example-text">${escapeHtml(ex.text)}</p>
        <span class="example-caption">Tweet ${escapeHtml(String(ex.tweet_id))}</span>
      `;

      itemEl.addEventListener("click", () => {
        selectExample(idx);
      });

      listEl.appendChild(itemEl);
    });

    // Keyboard navigation for radiogroup
    listEl.addEventListener("keydown", (e) => {
      const items = Array.from(listEl.querySelectorAll(".example-item"));
      const currentIndex = items.findIndex((it) => it.getAttribute("aria-checked") === "true");
      let nextIndex = currentIndex;

      if (e.key === "ArrowDown" || e.key === "ArrowRight") {
        e.preventDefault();
        nextIndex = (currentIndex + 1) % items.length;
      } else if (e.key === "ArrowUp" || e.key === "ArrowLeft") {
        e.preventDefault();
        nextIndex = (currentIndex - 1 + items.length) % items.length;
      }

      if (nextIndex !== currentIndex) {
        selectExample(nextIndex);
        items[nextIndex].focus();
      }
    });

    // Render initial selected example
    selectExample(0, false);
  } catch (err) {
    listEl.innerHTML = `
      <div class="error-state">
        <p class="error-msg">Unable to load examples from server.</p>
        <button type="button" class="btn-outline" onclick="initExamples()">Try again</button>
      </div>
    `;
  }
}

// Select an example by index
function selectExample(index, animate = true) {
  const items = document.querySelectorAll("#example-list .example-item");
  items.forEach((it, idx) => {
    const isSelected = idx === index;
    it.setAttribute("aria-checked", isSelected ? "true" : "false");
    it.setAttribute("tabindex", isSelected ? "0" : "-1");
  });

  const selectedData = examplesData[index];
  if (!selectedData || !selectedData.cached_result) return;

  const contentEl = document.getElementById("answer-panel-content");
  if (!contentEl) return;

  if (animate) {
    contentEl.classList.add("fading");
    setTimeout(() => {
      renderAnswer(selectedData.cached_result);
      contentEl.classList.remove("fading");
    }, 120);
  } else {
    renderAnswer(selectedData.cached_result);
  }
}

// Render answer panel content
function renderAnswer(res) {
  const intentPlainEl = document.getElementById("answer-intent-plain");
  const intentRawEl = document.getElementById("answer-intent-raw");
  const handlerBox = document.getElementById("answer-handler-box");
  const handlerTitle = document.getElementById("answer-handler-title");
  const handlerText = document.getElementById("answer-handler-text");
  const handlerReason = document.getElementById("answer-handler-reason");
  const handlerAlert = document.getElementById("answer-handler-alert");
  const alertText = document.getElementById("answer-alert-text");
  const replyText = document.getElementById("answer-reply-text");
  const replyCaption = document.getElementById("answer-reply-caption");
  const pathAEl = document.getElementById("decision-path-a");
  const pathBEl = document.getElementById("decision-path-b");
  const evidenceList = document.getElementById("decision-evidence-list");

  // a. Need
  const rawIntent = res.intent || "other";
  if (intentPlainEl) intentPlainEl.textContent = LABEL_MAPS[rawIntent] || rawIntent;
  if (intentRawEl) intentRawEl.textContent = rawIntent;

  // b. Handler
  const isEscalate = Boolean(res.escalate);
  if (handlerBox) {
    handlerBox.className = `handler-box ${isEscalate ? "human" : "auto"}`;
  }
  if (handlerTitle && handlerText) {
    handlerTitle.innerHTML = `${isEscalate ? ICONS.user : ICONS.check}<span>${isEscalate ? "A person on the support team" : "Handled automatically"}</span>`;
  }

  // Clean prefix from escalation reason
  let reasonClean = res.escalation_reason || "";
  reasonClean = reasonClean.replace(/^(Escalated:\s*|Auto-handled:\s*)/i, "");
  if (handlerReason) handlerReason.textContent = reasonClean;

  // Severity alert
  const severity = res.severity || "none";
  if (severity !== "none" && handlerAlert && alertText) {
    handlerAlert.style.display = "inline-flex";
    alertText.textContent = LABEL_MAPS[severity] || severity;
  } else if (handlerAlert) {
    handlerAlert.style.display = "none";
  }

  // c. Reply
  if (replyText) replyText.textContent = res.reply_draft || "";

  const evidenceItems = res.evidence_used || [];
  const evCount = Array.isArray(evidenceItems) ? evidenceItems.length : 0;
  if (replyCaption) {
    if (evCount === 0) {
      replyCaption.textContent = "No close earlier reply was found, so this follows general support guidelines.";
    } else if (evCount === 1) {
      replyCaption.textContent = "Drafted from 1 earlier reply";
    } else {
      replyCaption.textContent = `Drafted from ${evCount} earlier replies`;
    }
  }

  // Details disclosure
  if (pathAEl) pathAEl.textContent = res.reasoning || "Reasoning recorded during inference.";
  if (pathBEl) {
    if (severity !== "none") {
      pathBEl.textContent = res.severity_reason || LABEL_MAPS[severity] || severity;
    } else {
      pathBEl.textContent = "No urgent risk found.";
    }
  }

  // Evidence pairs in two columns
  if (evidenceList) {
    evidenceList.innerHTML = "";
    if (evCount === 0) {
      evidenceList.innerHTML = `<p class="example-caption">No historical replies referenced.</p>`;
    } else {
      evidenceItems.forEach((ev) => {
        const parsed = parseEvidence(ev);
        const pairEl = document.createElement("div");
        pairEl.className = "evidence-pair";
        pairEl.innerHTML = `
          <div>
            <div class="evidence-col-title">Customer tweet${parsed.id ? ` (${parsed.id})` : ""}</div>
            <p>${escapeHtml(parsed.customer)}</p>
          </div>
          <div>
            <div class="evidence-col-title">Brand reply</div>
            <p>${escapeHtml(parsed.reply)}</p>
          </div>
        `;
        evidenceList.appendChild(pairEl);
      });
    }
  }
}

// Fetch results dataset and initialize benchmarks, dot plot, table, and explore
async function initResults() {
  try {
    const res = await fetch("/api/results");
    if (!res.ok) throw new Error("Failed to load results");
    resultsData = await res.json();

    // Populate Limits section from API data
    if (resultsData.limits) {
      populateLimits(resultsData.limits);
    }

    // Set up slice buttons
    const btnStratumA = document.getElementById("slice-stratum-a");
    const btnBlended = document.getElementById("slice-blended");

    if (btnStratumA && btnBlended) {
      btnStratumA.addEventListener("click", () => {
        setSlice("stratum_a");
      });
      btnBlended.addEventListener("click", () => {
        setSlice("blended");
      });
    }

    // Initial render of current slice
    renderSliceData();

    // Initialize explore table
    if (Array.isArray(resultsData.items)) {
      exploreItems = resultsData.items;
      initExplore();
    }
  } catch (err) {
    const leadEl = document.getElementById("results-lead");
    if (leadEl) leadEl.textContent = "Evaluation results could not be loaded from the server.";
  }
}

// Populate limits from /api/results fields
function populateLimits(limits) {
  const precEl = document.getElementById("limit-precision-text");
  const scopeEl = document.getElementById("limit-scope-text");
  const simEl = document.getElementById("limit-similarity-text");
  const judgeEl = document.getElementById("limit-judge-text");

  if (precEl) {
    const missed = Math.round(100 - limits.recall_stratum_a);
    precEl.textContent = `SupportLens was tuned to escalate conservatively, achieving high precision (${limits.precision_stratum_a}% on random tweets, ${limits.precision_blended}% overall). But precision alone is misleading: about ${missed} in 100 customer messages that genuinely required a human agent were instead handled automatically (${limits.recall_stratum_a}% recall). In customer support operations, recall is the metric that governs customer retention.`;
  }
  if (scopeEl) {
    scopeEl.textContent = `SupportLens is scoped exclusively to Verizon FiOS wireline, television, broadband, and home landline services. Purely cellular and wireless inquiries were filtered out upstream prior to evaluation (${limits.wireless_dropped_pct}% measured corpus drop). None of the performance benchmarks generalize to mobile wireless support.`;
  }
  if (simEl) {
    simEl.textContent = `In ${limits.low_similarity_pct}% of cases (${limits.low_similarity_count} of ${limits.total_replies} replies), the closest historical brand reply retrieved from the corpus had a similarity score below 0.50. When lexical grounding is weak, the model relies on general customer service guidelines rather than repeating specific past agent responses.`;
  }
  if (judgeEl) {
    judgeEl.textContent = `An independent AI judge scored all 200 drafted replies. When calibrated against manual human ratings across a dedicated ${limits.judge_test_set_size}-reply validation sample, agreement was fair on ${limits.judge_fair_dimensions_count} of ${limits.judge_total_dimensions} dimensions (groundedness and brand voice) and substantial on actionability. AI judge scores should be treated as directional diagnostics rather than absolute truth.`;
  }
}

// Switch slice and update UI
function setSlice(sliceKey) {
  if (currentSlice === sliceKey) return;
  currentSlice = sliceKey;

  const btnStratumA = document.getElementById("slice-stratum-a");
  const btnBlended = document.getElementById("slice-blended");

  if (btnStratumA && btnBlended) {
    btnStratumA.classList.toggle("active", sliceKey === "stratum_a");
    btnStratumA.setAttribute("aria-selected", sliceKey === "stratum_a" ? "true" : "false");
    btnBlended.classList.toggle("active", sliceKey === "blended");
    btnBlended.setAttribute("aria-selected", sliceKey === "blended" ? "true" : "false");
  }

  renderSliceData();
}

// Render lead text, dot plot, table, and summary for active slice
function renderSliceData() {
  if (!resultsData || !resultsData.headline_comparison) return;
  const sliceList = resultsData.headline_comparison[currentSlice] || [];
  if (sliceList.length < 3) return;

  const kw = sliceList[0];
  const ml = sliceList[1];
  const sl = sliceList[2];

  const n = currentSlice === "stratum_a" ? 120 : 200;
  const leadEl = document.getElementById("results-lead");
  if (leadEl) {
    leadEl.textContent = `On ${n} randomly chosen tweets it picked the right category ${sl.intent_accuracy.toFixed(1)}% of the time. A keyword matcher scored ${kw.intent_accuracy.toFixed(1)}%.`;
  }

  const summaryEl = document.getElementById("results-summary-sentence");
  if (summaryEl) {
    const missed = Math.round(100 - sl.escalation_recall);
    summaryEl.textContent = `SupportLens rarely sends a tweet to a person unnecessarily (${sl.escalation_precision.toFixed(1)}% precision), but about ${missed} in 100 tweets that needed a person were handled automatically (${sl.escalation_recall.toFixed(1)}% recall).`;
  }

  // Update comparison table values
  const setCell = (id, val, isPct = true) => {
    const el = document.getElementById(id);
    if (el) el.textContent = isPct ? `${val.toFixed(1)}%` : val.toFixed(3);
  };

  setCell("row-acc-kw", kw.intent_accuracy);
  setCell("row-acc-ml", ml.intent_accuracy);
  setCell("row-acc-sl", sl.intent_accuracy);

  setCell("row-f1-kw", kw.macro_f1, false);
  setCell("row-f1-ml", ml.macro_f1, false);
  setCell("row-f1-sl", sl.macro_f1, false);

  setCell("row-prec-kw", kw.escalation_precision);
  setCell("row-prec-ml", ml.escalation_precision);
  setCell("row-prec-sl", sl.escalation_precision);

  setCell("row-rec-kw", kw.escalation_recall);
  setCell("row-rec-ml", ml.escalation_recall);
  setCell("row-rec-sl", sl.escalation_recall);

  // Render Dot Plot SVG
  renderDotPlot(kw, ml, sl);
}

// Render SVG Dot Plot
function renderDotPlot(kw, ml, sl) {
  const svg = document.getElementById("dot-plot-svg");
  if (!svg) return;

  const rows = [
    {
      title: "Picks the right category",
      term: "(accuracy)",
      kw: kw.intent_accuracy,
      ml: ml.intent_accuracy,
      sl: sl.intent_accuracy,
      y: 40
    },
    {
      title: "Catches tweets that need a person",
      term: "(recall)",
      kw: kw.escalation_recall,
      ml: ml.escalation_recall,
      sl: sl.escalation_recall,
      y: 105
    },
    {
      title: "Sends the right tweets to a person",
      term: "(precision)",
      kw: kw.escalation_precision,
      ml: ml.escalation_precision,
      sl: sl.escalation_precision,
      y: 170
    }
  ];

  const startX = 310;
  const endX = 850;
  const plotWidth = endX - startX;

  const getX = (val) => startX + (Math.max(0, Math.min(100, val)) / 100) * plotWidth;

  let markup = "";

  // Gridlines & Axis labels
  [0, 25, 50, 75, 100].forEach((pct) => {
    const x = getX(pct);
    markup += `
      <line x1="${x}" y1="16" x2="${x}" y2="195" stroke="var(--rule)" stroke-width="1" />
      <text x="${x}" y="215" text-anchor="middle" fill="var(--ink-3)" font-family="IBM Plex Sans, system-ui, sans-serif" font-size="12px">${pct}%</text>
    `;
  });

  // Rows and markers
  rows.forEach((r) => {
    // Row background hairline guide
    markup += `
      <line x1="${startX}" y1="${r.y}" x2="${endX}" y2="${r.y}" stroke="var(--rule)" stroke-width="1" />
      <text x="0" y="${r.y + 4}" fill="var(--ink)" font-family="IBM Plex Sans, system-ui, sans-serif" font-size="14px" font-weight="500">
        ${r.title} <tspan fill="var(--ink-3)" font-weight="400">${r.term}</tspan>
      </text>
    `;

    const xKw = getX(r.kw);
    const xMl = getX(r.ml);
    const xSl = getX(r.sl);

    // Keyword matcher: hollow circle
    markup += `
      <circle cx="${xKw}" cy="${r.y}" r="5" stroke="var(--ink-3)" stroke-width="1.5" fill="var(--paper)" />
      <text x="${xKw}" y="${r.y - 9}" text-anchor="middle" fill="var(--ink-3)" font-family="IBM Plex Sans, system-ui, sans-serif" font-size="11px">${r.kw.toFixed(1)}%</text>
    `;

    // Simple ML: hollow diamond
    markup += `
      <rect x="${xMl}" y="${r.y - 5.5}" width="8" height="8" stroke="var(--ink-3)" stroke-width="1.5" fill="var(--paper)" transform="rotate(45 ${xMl} ${r.y - 5.5})" />
      <text x="${xMl}" y="${r.y + 18}" text-anchor="middle" fill="var(--ink-3)" font-family="IBM Plex Sans, system-ui, sans-serif" font-size="11px">${r.ml.toFixed(1)}%</text>
    `;

    // SupportLens: filled circle, larger
    markup += `
      <circle cx="${xSl}" cy="${r.y}" r="7" fill="var(--accent)" />
      <text x="${xSl}" y="${r.y - 11}" text-anchor="middle" fill="var(--accent)" font-family="IBM Plex Sans, system-ui, sans-serif" font-size="12px" font-weight="600">${r.sl.toFixed(1)}%</text>
    `;
  });

  svg.innerHTML = markup;
}

// Explore Table & Pagination
function initExplore() {
  const searchInput = document.getElementById("explore-search");
  const filterDisagree = document.getElementById("explore-filter-disagree");
  const prevBtn = document.getElementById("explore-prev-btn");
  const nextBtn = document.getElementById("explore-next-btn");

  const applyFilters = () => {
    const q = (searchInput ? searchInput.value : "").trim().toLowerCase();
    const onlyDisagree = filterDisagree ? filterDisagree.checked : false;

    exploreFiltered = exploreItems.filter((item) => {
      if (onlyDisagree) {
        const intentMismatch = item.true_intent !== item.pred_intent;
        const escMismatch = Boolean(item.true_escalate) !== Boolean(item.pred_escalate);
        if (!intentMismatch && !escMismatch) return false;
      }
      if (q) {
        const text = (item.text_clean || "").toLowerCase();
        const id = String(item.tweet_id || "");
        if (!text.includes(q) && !id.includes(q)) return false;
      }
      return true;
    });

    explorePage = 1;
    renderExploreTable();
  };

  if (searchInput) searchInput.addEventListener("input", applyFilters);
  if (filterDisagree) filterDisagree.addEventListener("change", applyFilters);

  if (prevBtn) {
    prevBtn.addEventListener("click", () => {
      if (explorePage > 1) {
        explorePage--;
        renderExploreTable();
      }
    });
  }

  if (nextBtn) {
    nextBtn.addEventListener("click", () => {
      const maxPages = Math.ceil(exploreFiltered.length / ITEMS_PER_PAGE) || 1;
      if (explorePage < maxPages) {
        explorePage++;
        renderExploreTable();
      }
    });
  }

  applyFilters();
}

function renderExploreTable() {
  const tbody = document.getElementById("explore-table-body");
  const indicator = document.getElementById("explore-page-indicator");
  const prevBtn = document.getElementById("explore-prev-btn");
  const nextBtn = document.getElementById("explore-next-btn");
  if (!tbody) return;

  const total = exploreFiltered.length;
  const maxPages = Math.ceil(total / ITEMS_PER_PAGE) || 1;
  if (explorePage > maxPages) explorePage = maxPages;

  const startIdx = (explorePage - 1) * ITEMS_PER_PAGE;
  const pageItems = exploreFiltered.slice(startIdx, startIdx + ITEMS_PER_PAGE);

  if (indicator) indicator.textContent = `Page ${explorePage} of ${maxPages}`;
  if (prevBtn) prevBtn.disabled = explorePage <= 1;
  if (nextBtn) nextBtn.disabled = explorePage >= maxPages;

  tbody.innerHTML = "";
  if (pageItems.length === 0) {
    tbody.innerHTML = `<tr><td colspan="5" style="text-align: center; padding: 20px; color: var(--ink-3);">No matching tweets found.</td></tr>`;
    return;
  }

  pageItems.forEach((item) => {
    const tr = document.createElement("tr");
    tr.className = "clickable";
    const decisionText = item.pred_escalate ? "Escalated" : "Auto-handled";

    tr.innerHTML = `
      <td data-label="Tweet">${escapeHtml(String(item.tweet_id))}</td>
      <td data-label="Message" class="example-text">${escapeHtml(item.text_clean || "")}</td>
      <td data-label="Agent said">${escapeHtml(item.pred_intent || "")}</td>
      <td data-label="My label">${escapeHtml(item.true_intent || "")}</td>
      <td data-label="Decision">${escapeHtml(decisionText)}</td>
    `;

    tr.addEventListener("click", () => {
      openTweetDialog(item);
    });

    tbody.appendChild(tr);
  });
}

// Dialog inspection for single tweet item
function initDialog() {
  const dialog = document.getElementById("tweet-dialog");
  const closeBtn = document.getElementById("dialog-close-btn");
  if (!dialog) return;

  if (closeBtn) {
    closeBtn.addEventListener("click", () => {
      dialog.close();
    });
  }

  dialog.addEventListener("click", (e) => {
    const rect = dialog.getBoundingClientRect();
    if (
      e.clientX < rect.left ||
      e.clientX > rect.right ||
      e.clientY < rect.top ||
      e.clientY > rect.bottom
    ) {
      dialog.close();
    }
  });
}

function openTweetDialog(item) {
  const dialog = document.getElementById("tweet-dialog");
  if (!dialog) return;

  const titleEl = document.getElementById("dialog-tweet-title");
  const textEl = document.getElementById("dialog-tweet-text");
  const predIntentEl = document.getElementById("dialog-pred-intent");
  const trueIntentEl = document.getElementById("dialog-true-intent");
  const decisionEl = document.getElementById("dialog-decision");
  const reasonEl = document.getElementById("dialog-escalation-reason");
  const replyEl = document.getElementById("dialog-reply-text");
  const judgeEl = document.getElementById("dialog-judge-reasoning");

  if (titleEl) titleEl.textContent = `Tweet ${item.tweet_id || ""}`;
  if (textEl) textEl.textContent = item.text_clean || "";
  if (predIntentEl) predIntentEl.textContent = `${LABEL_MAPS[item.pred_intent] || item.pred_intent} (${item.pred_intent})`;
  if (trueIntentEl) trueIntentEl.textContent = `${LABEL_MAPS[item.true_intent] || item.true_intent} (${item.true_intent})`;
  if (decisionEl) decisionEl.textContent = item.pred_escalate ? "Escalated to human support" : "Handled automatically";
  if (reasonEl) reasonEl.textContent = item.escalation_reason || "";
  if (replyEl) replyEl.textContent = item.reply_draft || "No draft recorded.";

  if (judgeEl) {
    const reasons = [
      item.judge_groundedness_reason ? `Groundedness (${item.judge_groundedness}/4): ${item.judge_groundedness_reason}` : "",
      item.judge_actionability_reason ? `Actionability (${item.judge_actionability}/4): ${item.judge_actionability_reason}` : "",
      item.judge_brand_reason ? `Brand voice (${item.judge_brand}/4): ${item.judge_brand_reason}` : ""
    ].filter(Boolean);
    judgeEl.textContent = reasons.join(" | ") || "Judge evaluation ratings not recorded for this row.";
  }

  dialog.showModal();
}
