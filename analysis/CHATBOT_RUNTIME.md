# Chatbot runtime check

Date: 2026-12-07. No credential value is recorded here.

- Started the restored top-level CampusFest Growth Center with its local Groq launcher. The key is read only by the server process and is never sent to the browser.
- Live Groq completion passed in a headless Edge end-to-end run using the current workspace context. The rendered response contained actual bold markup, with no literal `**` or `__` Markdown markers.
- Live task proposal passed: Groq returned a task proposal, the task remained absent until the user confirmed, and it appeared in the work queue after confirmation.
- The suite also exercised dashboard navigation and export, goal edits and goal-gap recalculation, campaign edits and threshold calls, all plan inputs and presets, planned campaign add/edit/delete, task add/edit/delete/tick/status/filter/owner, API state synchronization, and reload persistence.
- `analysis/verify_chat.py` separately passed the SSE/API contract, model/auth headers, live workspace context, read-only workbook query, and SQL write guard.
- Verification was performed with isolated temporary server state, so the demonstration workspace database remained untouched. App state will remain server-persisted at `data/workspace.db` during normal use.

Run `analysis/run_browser_e2e.py` for the headless live UI suite; `analysis/verify_app.cjs` and `analysis/verify_chat.py` for code and API checks.
