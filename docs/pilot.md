# Pilot: Onboarding Assistant (Telegram bot)

**Document version:** 1.0  
**Recommended pilot duration:** 4–6 weeks

The goal of the pilot is to verify, on a limited audience, that the bot reduces the load on HR and mentors, gives accurate answers based on the knowledge base, and safely escalates complex questions before scaling to all new employees.

## 1. Pilot launch conditions

### 1.1 Organizational

- A pilot owner (HR / L&D / IT) and a content owner (knowledge base editor) are approved.
- A working group is formed: HR, 1–2 mentors, an IT representative (access), and the Telegram admin chat administrator.
- The pilot calendar, communication channel (chat/email), and escalation review process are agreed (human response SLA — recommended: up to 4 business hours during working hours).
- New employees in the pilot cohort are informed: the bot is the first channel for typical onboarding questions; the bot does not replace legal, medical, or personal consultations.

### 1.2 Technical

- The bot is deployed in a stable environment (VPS/cloud), the process is managed by systemd/supervisor, and logs are available to the responsible person.
- The required `.env` variables are filled in: `OPENAI_API_KEY`, `TELEGRAM_BOT_TOKEN`, `ADMIN_ALERT_CHAT_ID`; if Google is used, synchronization of the prompt, scenarios, and knowledge base is configured.
- Company departments are defined in `src/departments.py`; the knowledge base and scenarios match the client's real processes (see `docs/data_management.md`).
- Admin chat for escalation: the bot is added, notifications arrive, and on-call staff are assigned to review escalations.
- Backup: SQLite (`employee_requests_log`), `cache/`, and Google Sheets export according to the client's policy (at least weekly).

### 1.3 Legal and security

- A personal data processing policy is agreed (employee question texts, SQLite logs, transfer to OpenAI).
- Topic restrictions are fixed in the system prompt (what the bot does not handle).
- If necessary, the SOCKS proxy and corporate network policies are verified.

### 1.4 Pilot scope

- Only employees on probation (or the first N days after joining) from the agreed departments/locations.
- Language: English (if multilingual, a separate phase after the pilot).
- Channel: Telegram (other channels are out of scope for the pilot).

## 2. Traffic segment

Recommended share: 15% of new employees (acceptable range 10–20%).

How to calculate "traffic" in the onboarding context:

- Base: all employees who start during the pilot period in the target departments (from `COMPANY_DEPARTMENTS` or an agreed subset).
- In the pilot: every second person on the start list (≈50%) OR an explicit list from HR (≈15–20% of the cohort) — an explicit list is preferable to avoid department bias.

Example with 20 starts per month across 3 departments:

- Pilot: 3–4 people (15–20%), evenly distributed across departments where possible.
- Control group: the rest follow the current process (HR/mentor) to compare load and response time (HR survey; a bot is not required).

Sample sufficiency criterion for metrics:

- At least 80 unique dialogs (questions) during the pilot, OR
- At least 30 active users with ≥2 questions each.

If the threshold is not reached within 4 weeks, extend the pilot by 2 weeks or expand the cohort to 25% with the pilot owner's approval.

## 3. Request types assigned to the bot

The bot handles employee questions only (not administration commands). Classification by scenario: `procedures` | `access` | `general`.

### Included in the pilot (yes)

- **`procedures`**
  - Vacation, sick leave, schedule, company policies.
  - Probation period: review stages, onboarding checklists.
  - Where to submit a request in the HR portal, approval timelines.
- **`access`**
  - Corporate email, messenger, VPN, CRM, portal, SSO.
  - Badge, equipment, initial setup of work tools.
- **`general`**
  - Department contacts, mentors, HR partners.
  - Office, culture, events for new employees, internal channels.

### Excluded from the pilot (no — route directly to a person / ServiceDesk)

- Salary, personal amounts, performance review disputes.
- Legal, medical, conflict, and disciplinary topics.
- Individual exceptions to policies ("can I have a special schedule?").
- Urgent security incidents and access blocks with downtime risk.

For excluded topics, state in the welcome message and FAQ: "please contact …".

### Hybrid model (recommended)

- The bot is the first contact for the whitelist above.
- If `confidence < CONFIDENCE_THRESHOLD` (default `0.65`), automatic escalation to `ADMIN_ALERT_CHAT_ID` without guessing an answer.
- HR maintains a "golden set" of 50–100 reference questions to evaluate accuracy (see section 5).

## 4. Pre-launch gate

All items are mandatory (Yes/No in the acceptance checklist):

### Content

- [ ] The knowledge base covers ≥80% of typical questions in the pilot scenarios (audit using the HR checklist).
- [ ] The system prompt and `scenario_guidance.json` are approved by HR/IT.
- [ ] Departments in `departments.py` match the client's org chart.
- [ ] Contacts and procedures for each pilot department are present in the knowledge base.

### Quality

- [ ] Golden set run (≥50 questions): the share of answers rated by HR as "correct or partially correct" is ≥75% on staging (see the accuracy metric).
- [ ] The share of false automatic answers at confidence ≥ threshold is no higher than 5% on staging.
- [ ] Escalation: 100% of test low-confidence questions reach the admin chat.
- [ ] RAG: for 10 control questions, the sources in `rag_sources` match the expected knowledge base blocks.

### Technical

- [ ] `pytest`: all tests are green (target: 100% pass; at the pilot release, record the number, for example, 42 passed).
- [ ] Successful startup: Google synchronization (if used), ChromaDB reindexing, writing to local files.
- [ ] Telegram smoke test: 10 manual scenarios from the README/examples (01–06).
- [ ] Monitoring: alert if the bot process fails; log rotation.

### Operations

- [ ] Employee instructions (1 page): how to write to the bot, what not to ask.
- [ ] Instructions for admin chat on-call staff: how to close escalations and where to transfer knowledge base gaps.
- [ ] Knowledge base update process (frequency, responsible person).

Without completing the gate, the pilot does not start — only staging with the internal team.

## 5. Metrics system

Collection frequency: weekly snapshot + final report at the end of the pilot.  
Sources: SQLite (`employee_requests_log`), admin chat, surveys, HR time tracking.

### 5.1 Accuracy

**Definition:** the share of bot answers that an expert (HR/mentor) rates as "correct" or "correct with minor caveats" without harmful hallucinations.

**How to measure:**

A) **Golden set** (offline, before and during the pilot)

- 50–100 questions with reference answers from the client.
- Run through the bot (staging); rating: Correct / Partially correct / Incorrect / Escalation.
- `Accuracy@golden = (Correct + 0.5 × Partially correct) / N`.

B) **Live audit sample** (weekly)

- A random sample of 20 dialogs from SQLite where `used_operator_fallback = 0`.
- Two independent raters (HR + mentor); disagreements are resolved by a third judge.
- Record: incorrect fact, outdated contact, wrong department/scenario.

C) **Log proxies**

- `Escalation rate = used_operator_fallback / all requests`.
- `Re-ask rate`: the same question (normalized hash) repeated within 24 hours — an indicator of dissatisfaction with the answer (based on cache/category in the logs).

**Targets by the end of the pilot:**

- `Accuracy@golden` ≥ 80%
- Live audit ≥ 75% "correct or partially correct"
- Share of "incorrect" with harmful advice = 0 (GO blocker)

### 5.2 Speed

**Definition:** time from the employee's message to the bot's answer (or escalation).

**How to measure:**

- p50 and p95 response time — based on timestamps in the logs (if necessary, add a `response_time_ms` field to SQLite for the pilot period).
- For escalations — time to the first human response in the admin chat (manual tracking).

**Targets:**

- p50 automatic answer ≤ 15 s
- p95 automatic answer ≤ 45 s
- Escalation: notification to the admin chat ≤ 30 s; human response ≤ 4 h (business hours)

### 5.3 Automation / deflection

**Definition:** the share of requests resolved without HR/mentor involvement in a 1:1 conversation.

**How to measure:**

- `Automation rate = 1 − (escalations + manual follow-ups after the bot answer) / all requests`
- From SQLite:
  - `used_operator_fallback = 1` → not automated
  - `category = "cache"` or a successful RAG answer without subsequent escalation → automated
- Comparison with the control group: the number of new-hire contacts with HR during the first 30 days (HR survey every 2 weeks).

**Targets:**

- Automation rate ≥ 60% on whitelist questions
- Reduction in HR contacts in the pilot cohort ≥ 20% vs. control (if data is available)

### 5.4 Satisfaction (CSAT)

**Definition:** the employee's and HR's subjective assessment of the bot's usefulness.

**How to measure:**

- Micro-survey after the 3rd and 7th bot answer (Telegram inline, 1–5 scale): "Did the answer help?" — optional in the pilot MVP; at minimum, a final survey.
- Final CSAT (end of week 2 and end of the pilot): 3 questions, 1–5 scale:
  1. Clarity of answers
  2. Speed of getting information
  3. Willingness to recommend the bot to a colleague (eNPS-style 0–10 optional)
- HR CSAT (weekly, 1 question): "Does the bot reduce routine work?" 1–5.

**Targets:**

- Employee CSAT ≥ 4.0 / 5 (average)
- HR CSAT ≥ 3.5 / 5
- Share of ratings 1–2 ≤ 15%

### 5.5 Economics

**Definition:** comparison of pilot costs and the expected time savings for HR/mentors.

**How to measure:**

Costs (monthly, estimate):

- OpenAI API (classification + generation + embeddings tokens) — from the provider dashboard or calculation: average number of requests × average request cost.
- Infrastructure (VPS, proxy).
- Labor: knowledge base editor, escalation on-call staff (hours × rate).

Benefits (estimate):

- HR minutes saved = (automated requests) × (average manual response time, minutes — measure on 10 cases before the pilot, typically 8–15 min).
- HR minute cost = the client's internal rate.

Metrics:

- `Cost per resolved query = total costs / number successfully closed by the bot`.
- `Pilot ROI = (hours saved × rate − costs) / costs × 100%`.
- Payback period — when extrapolated to 100% of the new-hire cohort.

**Targets (for the scale-up GO decision):**

- Cost per resolved query below the cost of 10 minutes of HR work.
- Forecast ROI when scaling to all new hires is positive within 6 months.
- API budget within the client's agreed limit.

### 5.6 Dashboard

| Metric | Formula / source | Pilot target |
|--------|------------------|--------------|
| Accuracy@golden | HR rating, golden set | ≥ 80% |
| Live audit accuracy | 20 dialogs/week | ≥ 75% |
| Harmful errors | "Incorrect" audit | 0 |
| p50 latency | Logs / measurement | ≤ 15 s |
| Automation rate | SQLite | ≥ 60% |
| Escalation rate | SQLite | 15–35% |
| CSAT employee | Survey | ≥ 4.0/5 |
| CSAT HR | Survey | ≥ 3.5/5 |
| Cost per resolution | Finance + SQLite | < 10 min of HR work |
| Test suite | pytest | 100% pass |

## 6. Decision criteria

The decision is made by the pilot owner + the customer based on the final report (section 5.6). Thresholds are given below; a weighted decision is allowed if 80% of the GO criteria are met.

### 6.1 GO — scale up

- `Accuracy@golden` ≥ 80%, live audit ≥ 75%, harmful errors = 0.
- Automation rate ≥ 60%, employee CSAT ≥ 4.0.
- Escalations are handled within SLA in ≥ 90% of cases.
- Economics: cost per resolution in the target range; ROI at 100% of the cohort is positive or neutral given the strategic value of standardization.
- pytest and smoke tests are stable; the content process (knowledge base updates) is established.
- HR confirms readiness to scale to all new hires (or 80%+).

**Actions:** expand from 15% to 100% of the cohort; formalize on-call duties; roadmap (multilingual support, HR portal integration — prioritized by the client).

### 6.2 ITERATE — improve

**Signals:**

- Accuracy 65–79% OR live audit 60–74%.
- Automation 45–59%.
- CSAT 3.2–3.9.
- Escalations > 40% due to knowledge base gaps rather than question complexity.
- No harmful errors; complaints are isolated by department/topic.

**Actions:** another 4–6 weeks of the pilot at the same or 20% traffic; expand the golden set; improve `departments.py`, scenarios, and the knowledge base; tune `CONFIDENCE_THRESHOLD` (not above 0.70 without approval); repeat the gate.

The ITERATE → GO decision is made when the GO thresholds are reached after improvements.

### 6.3 PIVOT — change the approach

**Signals:**

- Accuracy remains < 65% after two ITERATE cycles.
- CSAT < 3.2 with normal speed — a format problem (Telegram is not a good fit).
- HR does not reduce the load: automation < 40% with a complete knowledge base.
- Critical topics are consistently outside RAG's competence (a different channel is needed: a portal widget, FAQ without an LLM, routing to specialists only).

**Pivot options:**

- A narrow FAQ bot without generation (retrieval + templates only).
- A bot for the `access` scenario only or the `procedures` scenario only.
- Hybrid: the bot collects context, and a human answers from the admin chat.
- Move to a corporate messenger / MS Teams.

**Actions:** stop scaling; a 2-week spike of the new format; repeat a mini-pilot at 10% traffic.

### 6.4 STOP — stop the project

**Signals (any one is a blocker):**

- At least one harmful hallucination with consequences for an employee/company.
- `Accuracy@golden` < 55% after ITERATE.
- CSAT < 2.5; mass complaints; HR refuses to maintain the content.
- Cost is 3+ times higher than manual processing without strategic benefit.
- Non-compliance with security/personal data requirements; inability to use the API legally.
- Instability: uptime < 95% without a fix within 2 weeks.

**Actions:** disable the bot for employees; archive logs; post-mortem; return to the previous onboarding process; transfer lessons learned (see section 7).

## 7. Client handover plan

### 7.1 Documents for handover

Technical and operational documentation:

- `README.md` — overview, architecture, launch.
- `docs/setup.md` — installation, `.env`, Google, proxy, admin chat.
- `docs/data_management.md` — synchronization, knowledge base, scenarios, log metrics.
- `docs/pilot.md` — this document (pilot methodology and decisions).
- `.env.example` — configuration template (no secrets).
- Repository with a fixed tag/release (commit hash, date).

Content (owned by the client):

- Current: `prompts/system_prompt.txt`, `scenario_guidance.json`, `knowledge_base/knowledge_base.csv` (and/or links to Google Docs/Sheets).
- `src/departments.py` — department list.
- Golden set of questions and reference answers (HR spreadsheet).

Operational:

- Knowledge base update process (frequency, responsible person, verification).
- Escalation process (SLA, on-call staff, second-level escalation).
- Access matrix: who has API keys, the Google service account, and the server.
- Pilot report: metrics dashboard (section 5.6), GO/ITERATE/PIVOT/STOP decision.

Legal / commercial (under the contract):

- Code license (**MIT**).
- DPA / personal data processing agreement with OpenAI and the hosting provider.

### 7.2 Client team training

Audiences and format (recommended: 3 sessions of 60–90 min + recordings):

1. **HR and content owner**
   - How scenarios and departments work; editing Google Sheets / CSV.
   - Synchronization on bot restart; when to change `CHROMA_COLLECTION`.
   - Reviewing escalations; filling knowledge base gaps.
   - Workshop: 5 knowledge base edits + checking the answer in Telegram.

2. **IT / DevOps**
   - Deployment from `docs/setup.md`; `.env` variables; process monitoring.
   - SOCKS, SQLite backups, log rotation, dependency updates (`pytest`).
   - Recovery after a failure; secure key storage.

3. **Mentors and admin chat on-call staff**
   - What the employee sees; when an escalation arrives.
   - How to answer the employee and mark the case for the knowledge base.
   - What not to do (do not edit code, do not change the confidence threshold without IT/HR).

Materials:

- A short employee memo (1 page) + FAQ "what to ask the bot".
- A 5–10 min video: demo of scenarios (screenshots `images/01–06` from the README).

Team readiness criterion:

- HR independently updates a row in Sheets and restarts the bot with IT.
- The on-call staff member has closed 3 training escalations according to the process.

### 7.3 Post-handover support

Support levels (agree in the contract):

**L1 — Client (HR + IT):**

- Content, typical employee questions, restart, `.env` checks.
- Initial triage of "the bot is not responding" (process, token, network).

**L2 — Integrator / implementation team (first 8–12 weeks after GO):**

- Bugs, prompt improvements, threshold tuning, minor code changes.
- SLA: critical incident (bot down) — 4 business hours; non-critical — 2 days.
- Weekly/sync metric review for the first month, then monthly.

**L3 — Product development (optional):**

- New features: `Department` column in CSV, analytics dashboard, integrations.

Channels:

- A ticketing system or a dedicated Telegram chat "onboarding bot support".
- A known-issues knowledge base for support, updated after each incident.

Updates:

- Release process: changelog, pytest run, staging → prod.
- The client owns the content; the integrator owns the code (or a fork at the client).

Completion of L2 support:

- Handover when: 4 weeks without critical incidents, CSAT stable, and HR performs knowledge base updates without assistance.

## Contacts and owners (fill in before the pilot)

| Role | Name |
|------|------|
| Pilot owner (client) | _______________________________ |
| Technical contact | _______________________________ |
| Knowledge base editor | _______________________________ |
| Admin chat on-call | _______________________________ |
| Pilot dates | from __________ to __________ |
| Cohort size | _____ % (_____ people) |
