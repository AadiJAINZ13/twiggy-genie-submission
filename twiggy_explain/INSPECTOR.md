# Step 50: visual decision inspector

The account UI has a new keyboard-accessible Decision tab (Cart / Activity / Analytics / Decision). It projects latest-turn evidence already returned by authenticated tools rather than displaying hidden model reasoning. Graph nodes, edge provenance, route paths, Pareto count/labels and normalized regret, negotiation proposals, and independent What-If count meters are supported. Regular search shows matching count and displayed options with requested filters. Effective constraint checks appear when provided by existing per-dish explanation data.

The web NDJSON response adds a decision field with a bounded, allowlisted summary. Existing choices, cart and consent flow are unchanged. No new MCP tool, endpoint, storage or external call is required. Report resets on every chat turn and account/profile changes; interrupted turns clear evidence. Preview confirmations stay in the Cart tab. The inspector does not submit actions. Existing UI graph rendering now handles absent textual match terms and Pareto search cannot be saved as a literal search via its result button.

Visuals use native DOM elements with textContent (not injected HTML) and accessible meter labels. Light/dark themes, mobile layout and keyboard navigation are preserved in both mirrored account UI trees. There is no model chain-of-thought, raw provider prompt, token or account identifier in the summary.

## Verify
- python -m unittest twiggy_explain.test_inspector step12.test_ui_contract -v
- node step12/check_ui.cjs
- python -m twiggy_explain.inspector_check
- python check_all.py
Real HTTP/MCP/web inspector integration is pending on Windows. Browser/device visual validation is deferred until authorized final demo; mock DOM is not a real browser. See docs/step50_checks.json.
