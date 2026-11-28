# Manual QA checklist

| Test | Expected | Result | Notes |
| :--- | :--- | :--- | :--- |
| Launch `make demo` with no `GEMINI_API_KEY` | Sidebar shows "Live mode off: replay only"; no errors | | |
| Click each example button on Try it | Result card updates with intent, AUTO/ESCALATE badge, reason code, reply, and `source: replay` | | |
| Click "A case the agent gets wrong" | Replays the misclassified Stratum A item cleanly | | |
| Expand evidence E1-E5 on Try it | Shows retrieved customer/brand tweet pairs or general-guidelines notice | | |
| Submit custom text in replay mode | Falls back to nearest cached golden example (`source: replay`) | | |
| Submit >500 chars or exceed 5 live calls (live mode) | Shows notice and falls back to nearest cached golden example (`source: fallback`) | | |
| Open Results page | Shows Stratum A table with 95% CIs, per-intent F1 bar chart, and confusion matrix | | |
| Move Trade-off slider (0.30 to 0.90) | Auto-handle rate and unsafe auto-handle rate recompute cleanly | | |
| Test Explorer filters (system, intent, correctness, unsafe only) | Table updates; selecting a row shows gold labels, all 3 systems, and judge scores | | |
| Open Judge check page | Shows weighted kappa, exact %, within-1 %; low-agreement dimensions greyed out with reason | | |
| Open How it works page | Shows pipeline diagram, top 5 failure modes, misleading-number notes, and decision log | | |
| Check 375px phone viewport | All pages readable with no horizontal overflow; footer visible | | |
