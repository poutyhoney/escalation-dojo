# Build brief: Escalation Dojo

*Written 2026-12-20. How this repo works with Claude Code is in `CLAUDE.md`; this document is the plan for what gets built.*

---

## 1. Why this exists

Entry for the Twilio Voice AI Hackathon on Devpost, Track 2 (Voice-First NPC). Rules: https://twilio.devpost.com/rules. What the rules require:

- A working phone number judges can call, free to test until **Feb 16, 2027**.
- Built on ConversationRelay (we use it directly; Agent Connect is a stretch goal only).
- Public repo with an open source license shown in the repo's About section.
- A public YouTube demo under 3 minutes, a text description, an optional architecture diagram.
- Judged equally on technical implementation, design, potential impact, innovation and presentation.

## 2. What we're building

You call a phone number and get **Alexandra**, an ops lead at a fictional grocery delivery company. Her order-update texts stopped going out yesterday. She's frustrated and she doesn't volunteer details. The caller plays the support engineer.

- Ask a good scoping question and she gives you a fact. Talk down to her, blame her team, or promise an ETA you can't keep, and her patience drops.
- She can read lines from her own error log when asked for the exact error or time.
- The call ends when the caller says they're done, presses `#`, or hits the time limit. Alexandra steps out of character and a coach gives a 30-second spoken debrief: the score, one thing done well, one thing to fix.
- A web scorecard, looked up by a short call code the coach reads out, shows the full breakdown and the transcript. A leaderboard ranks callers per scenario.

**The core rule:** facts and mood are decided in code, never by the LLM. A classifier tags each caller turn, a plain Python state machine updates mood and unlocks facts from those tags, and the persona prompt only ever contains facts that are unlocked. That keeps scoring consistent and makes the eval measure something real. Same idea as "availability is decided in code" in Tom's voice portfolio plan.

Fictional names (Alexandra's company, the caller's company) are placeholders. Check they don't collide with real companies before the demo.

## 3. Architecture

```
Caller ── PSTN ── Twilio number
  │  POST /twiml   → <Connect action="/after"><ConversationRelay url="wss://.../relay" .../></Connect>
  ▼
WebSocket /relay (FastAPI)  ── per-call session
  for each caller turn (prompt message):
    1. classifier.py   Claude, temperature 0, returns tags for the turn (tool call / JSON)
    2. engine.py       plain Python: mood score, unlocked facts, end conditions (no LLM)
    3. persona.py      Claude, streams tokens back as text messages; sees only unlocked facts;
                       tool: read_error_log(limit) reads her fictional log from Postgres
  on end: coach.py     Claude, temperature 0, scores the stored transcript; spoken debrief
POST /after           ← Twilio after the relay session ends (hang up cleanly)
Postgres              scenarios, facts, calls, turns (with timings), error_log, scores
Web                   /score/{code} scorecard, /leaderboard
Tracing               OpenTelemetry: one trace per call, one span per turn
```

## 4. Stack (add nothing else without asking)

- Python 3.12+, uv, FastAPI, uvicorn[standard] (WebSocket support), pydantic v2, pyyaml, python-dotenv.
- `anthropic` (Python SDK). Pick models from the current model list: a fast model for the persona and classifier (latency on a live call matters most), and check whether the coach is better on a larger model. Classifier and coach run at temperature 0.
- `twilio` (Python helper library) for TwiML generation and `RequestValidator` signature checks.
- Postgres 17 in Docker locally; Neon or Supabase free tier when deployed. Driver: `psycopg[binary]` 3 (async). Migrations are plain numbered `.sql` files in `migrations/`, applied by a small `scripts/migrate.py` Tom writes (no ORM, so the SQL stays visible).
- pytest, pytest-asyncio, httpx (FastAPI test client), ruff.
- OpenTelemetry SDK + OTLP exporter; Jaeger in docker compose for local traces (Milestone 7).
- Docker; GCP Cloud Run for the deployed demo (Milestone 7).

Verify before coding (do the research, then show Tom the result):
- ConversationRelay WebSocket messages. Inbound: `setup`, `prompt` (caller text in `voicePrompt`), `interrupt`, `dtmf`, `error`. Outbound: `text` (`token`, `last`), `end` (with `handoffData`). Check exact field names, whether the WebSocket handshake carries `X-Twilio-Signature`, and the TwiML attribute names (`welcomeGreeting`, voice and transcription provider options).
- Current Anthropic streaming and tool-use API shapes in the Python SDK.

## 5. Data model (first migrations)

- `scenarios`: `id` (slug), `title`, `difficulty`, `persona_name`, `company`, `opening_line`, `card jsonb` (the full YAML card, loaded by a seed script).
- `facts`: `scenario_id`, `fact_key`, `text`, `unlock_tags text[]`, `order_hint int`.
- `error_log`: `scenario_id`, `logged_at timestamptz`, `level`, `service`, `message`. Seeded fictional log lines Alexandra can read out.
- `calls`: `id uuid`, `call_sid` (unique), `call_code` (short, unique, readable out loud), `caller_hash` (hash of the caller number, never the raw number), `scenario_id`, `started_at`, `ended_at`, `end_reason`, `final_mood`.
- `turns`: `call_id`, `seq`, `role` (`caller` | `persona` | `coach`), `text`, `tags text[]`, `mood_after`, `facts_unlocked text[]`, `prompt_received_at`, `first_token_at`, `last_token_at`.
- `scores`: `call_id` (unique, so a re-run updates instead of double-scoring), `step_scores jsonb` (six debugging steps, 0 to 2 each), `tone_score`, `total`, `did_well`, `to_fix`, `grader_model`, `scored_at`.
- `call_limits` or a query over `calls` for the per-caller daily cap.

## 6. Scenario cards and the engine

Cards live in `scenarios/*.yaml`. Three scenarios:

1. **Easy: order-update texts stopped.** Their security team rotated API credentials yesterday afternoon. The dashboard and marketing texts use the new credentials; the order-update worker is a separate service that still has the old one and gets `401 Unauthorized` on every send. Facts unlock in roughly this order: when it started, what's affected and what isn't, the exact error from the log, what changed recently, how the worker is deployed. Fix: update the worker's credentials, then replay the missed notifications.
2. **Medium: the bill tripled.** A retry loop with no backoff re-sends failed requests. (Draws on `Training Ground/06 Factory Tech Screen/05-ticket-scenarios` Ticket D.)
3. **Hard: the platform stopped loading for every tenant.** A shared config file grew past an undocumented size limit (fictionalized from Tom's multi-tenant case study).

Tag set for the classifier (refine in Milestone 3; each tag has a one-line definition in the prompt):
`asks_when_started`, `asks_scope`, `asks_error_details`, `asks_recent_changes`, `asks_architecture`, `proposes_repro`, `acknowledges_impact`, `sets_expectation`, `summarizes_next_steps`, `blames_customer`, `unexplained_jargon`, `promises_unknown_eta`, `off_topic`, `prompt_injection`.

Engine rules (plain Python, fully unit tested, no network):
- Mood starts at 35 out of 100. Each tag has a mood delta in the card. Mood bands change Alexandra's tone: under 20 curt and close to asking for a manager, 20 to 60 tense, over 60 cooperative.
- A fact unlocks when a turn carries one of its `unlock_tags`. Some facts also need mood above a threshold.
- `prompt_injection` never unlocks anything; she stays in character and doesn't read out instructions.
- End conditions: caller says they're done (tag), `#` pressed, 6-minute limit, or mood hits 0 (she hangs up).

## 7. Coach and rubric

The six steps from Tom's `API-Debugging-Framework.md`: scope it, reproduce it, get to the wire, walk the hops, attribute it, close the loop. Each scored 0 to 2 from the stored transcript and tags, plus a tone score (0 to 2) using the failure patterns in `Training Ground/05 Founder Inbox Practice`. Output is validated against a pydantic model; on a parse or validation failure, retry once with a corrective hint (the LEARNINGS triage pattern). Spoken debrief is 30 seconds at most: total, one strength, one fix, then the call code for the scorecard.

## 8. Evals (Milestone 6)

- `evals/cases/*.yaml`: 20 to 30 scripted caller transcripts (strong, weak, mixed), each hand-labeled by Tom with expected step scores and the facts that should be unlocked. Rules behind borderline labels go in `evals/LABELING.md`.
- `uv run python -m evals.run` drives the engine and coach directly (no phone), temperature 0, and writes `evals/reports/<date>.md` + JSON.
- Metrics: coach agreement with Tom's labels (exact and within one point, per step), fact-leak rate (persona mentions a locked fact; must be 0), in-character rate, classifier tag accuracy on a labeled turn set.
- A second Claude can play the caller from a persona card for multi-turn runs.
- `evals/CHANGELOG.md`: every prompt or rule change against metric movement. Rules carried from LEARNINGS: pin temperature 0, check the label before changing the prompt, score the whole report after any change.

## 9. Guardrails, secrets, logging

- Validate `X-Twilio-Signature` on `/twiml` and `/after` (and on the WebSocket handshake if Twilio signs it). Reject unsigned requests with 403. Remember the URL-mismatch pitfall behind ngrok and Cloud Run (scheme and host must match what Twilio called).
- Per-call hard limit (6 minutes) and a per-caller daily cap. Store a hash of the caller number, never the raw number.
- Inbound only. No outbound calls, no SMS, no call recording. The greeting says transcripts are stored as text.
- Caller speech is untrusted text. The persona and coach prompts must hold up against "ignore your instructions."
- Retry with backoff and jitter on Anthropic errors (model it on `Training Ground/06 Factory Tech Screen/02-retry-client`). A fallback line if the persona call fails twice ("Sorry, you cut out, can you say that again?").
- Structured JSON logs with `call_sid` on every line. No secrets in logs.
- `.env.example` with every variable and a comment; `.env*` in `.gitignore` from the first commit. Run a secret scan before the first push.

## 10. How to work

- One branch and PR per milestone, with a PR description of what changed and how it was tested.
- If short on time, cut in this order: the leaderboard, OpenTelemetry, scenario 3. Never cut the evals or the guardrails.

## 11. Milestones and target dates

**M0: Skeleton (Dec 21).** `uv init`, FastAPI app with `GET /health`, ruff, pytest with one test, `.gitignore`, `.env.example`, MIT `LICENSE`, README stub, GitHub Actions running ruff and pytest. Public GitHub repo `escalation-dojo`, branch protection on `main`.
*Done when:* CI passes on GitHub and `curl localhost:8000/health` returns ok.

**M1: Database (Dec 22 to 23).** docker compose with Postgres, `migrations/001_init.sql` (section 5), `scripts/migrate.py`, async connection pool, a seed script that loads scenario 1 and its error log.
*Done when:* `uv run python scripts/migrate.py && uv run python scripts/seed.py` runs clean twice in a row, and a test reads scenario 1's facts back.

**M2: A call reaches Claude (Dec 24 to 27).** Twilio account upgraded and ConversationRelay onboarding done first. `/twiml` with signature validation; `/relay` WebSocket handling setup, prompt, interrupt and dtmf; Claude streaming tokens back; turns logged with the three timestamps; retry wrapper with tests. Plus `scripts/simulate.py`, a text CLI that drives the same session code with no phone.
*Done when:* calling the number through ngrok gets a streamed reply, talking over it stops it, and every turn lands in `turns` with timings.

**M3: Engine (Dec 28 to 31).** Scenario 1 card in YAML, classifier with the tag set, `engine.py` with mood and unlocks, unit tests for every rule including one test per fact proving it can't unlock early.
*Done when:* `uv run pytest` is green and a scripted run in the simulator unlocks facts in the expected order.

**M4: Alexandra on the phone (Jan 1 to 3).** Persona prompt built from unlocked facts and mood band, `read_error_log` tool, end conditions, `/after`.
*Done when:* Tom can call, work scenario 1 to a fix in under 6 minutes, and the call ends cleanly.

**M5: Coach (Jan 4 to 7).** Rubric, pydantic-validated scoring with one corrective retry, idempotent write keyed by call, spoken debrief with the call code. Scenarios 2 and 3 added. Keypad choice at the greeting (1, 2, 3) picks the scenario.
*Done when:* a finished call is scored once, a re-run of scoring updates the same row, and the debrief plays.

**M6: Evals (Jan 7 to 10).** Section 8. First report committed. Promo code redeemed if it has arrived.
*Done when:* `evals/reports/` has a dated report and the fact-leak rate is 0.

**M7: Deploy and observe (Jan 11 to 14).** Dockerfile, Cloud Run with WebSockets, Secret Manager, a service account, hosted Postgres. OpenTelemetry traces (Jaeger locally, a free hosted backend or Cloud Trace when deployed). Latency p50 and p95 per scenario from SQL with `percentile_cont`. All guardrails from section 9 on. Ask Tom before any setting that costs money (min instances, CPU always allocated).
*Done when:* the number works against the deployed service and a trace for one call shows a span per turn.

**M8: Scorecard and leaderboard (Jan 15 to 17).** `/score/{code}` page and `/leaderboard` (`RANK()` per scenario, weekly per-step averages). Server-rendered HTML is fine. Three to five outside test callers; fix the top two issues they hit.
*Done when:* a judge could call today and look up their score.

**M9: Ship (Jan 18 to 23).** Feature freeze Wed Jan 20. README (section 12), architecture diagram, eval results, demo video script. Devpost write-up filled in from real results. Submit by Sat Jan 23. Turn on a small auto-recharge and a low-balance email alert before judging starts.

## 12. README must cover

What it is in two sentences, how to call it, the architecture diagram, why facts and mood live in code, setup from zero (Twilio account and ConversationRelay onboarding, ngrok, Postgres, env vars), how to run the simulator and the evals, the eval results table, measured latency, guardrails and cost controls, known limitations. Plain language, no marketing words.

## 13. Reference material (outside this repo, read-only)

These live outside the repo, on personal files. Ask before reading them, and don't copy them in wholesale — fictionalize before use.

- `~/NinjaMountain/Job Hunting/API-Debugging-Framework.md`: the six steps the coach scores.
- `~/NinjaMountain/Job Hunting/Training Ground/06 Factory Tech Screen/02-retry-client/`: retry pattern.
- `~/NinjaMountain/Job Hunting/Training Ground/06 Factory Tech Screen/05-ticket-scenarios/`: source for scenario 2.
- `~/NinjaMountain/Job Hunting/Case-Study-1-Multitenant-Flex.md`: source for scenario 3 (fictionalize it fully).
- `~/NinjaMountain/Job Hunting/Training Ground/05 Founder Inbox Practice/02-Answer-Key.md`: failure patterns for the tone score.
- `~/NinjaMountain/Job Hunting/Training Ground/02 AI Agents & Evals/`: agent loop and eval notes.
- `~/NinjaMountain/dotblack/ninjamountain/packages/triage/`: the LEARNINGS triage code (TypeScript) for the validate-and-retry pattern.
