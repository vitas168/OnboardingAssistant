# Managing assistant data

## Required working content sources

To configure the onboarding assistant, it is recommended to maintain content in Google documents and a spreadsheet:

- **system prompt** — a separate Google Docs document;
- **scenarios** — a separate Google Docs document (JSON with keys `procedures`, `access`, `general`);
- **knowledge base** — Google Sheets (`Sheet1`, column `A`, header `Answers`).

Important:

- the system prompt and scenarios should **not be edited without a reason**;
- the knowledge base must be **kept up to date** — answers are generated from it (using RAG).

Local fallback files (used when the Google API fails or Google Docs loading is not configured):

| Variable | Default file |
|----------|--------------|
| `SYSTEM_PROMPT_PATH` | `./prompts/system_prompt.txt` |
| `SCENARIO_GUIDANCE_PATH` | `./prompts/scenario_guidance.json` |
| `KNOWLEDGE_BASE_CSV_PATH` | `./knowledge_base/knowledge_base.csv` |

## Synchronization with Google on startup

On a **successful** Google load, the content is **saved to local files** (as a fallback and for viewing in the repository):

| Source | Written to |
|--------|------------|
| Google Docs (system prompt) | `SYSTEM_PROMPT_PATH` |
| Google Docs (scenarios) | `SCENARIO_GUIDANCE_PATH` |
| Google Sheets (knowledge base) | `KNOWLEDGE_BASE_CSV_PATH` |

On an API error or an empty Google response, the local file is **not overwritten** (for Sheets, an empty list does not overwrite the CSV).

## Customizing for your company structure

The assistant is configured out of the box for a demo structure with three departments. Before production use, align the **code**, **prompts**, and **knowledge base** with your real organization.

### Implementation checklist

1. **Departments** — set the canonical names in `src/departments.py`.
2. **System prompt** — company name, bot role, topic boundaries, escalation to HR/manager.
3. **Scenarios** — three JSON keys without changing their names (`procedures`, `access`, `general`); the scenario text should match your policies.
4. **Knowledge base** — facts and contacts for each department; general entries (office schedule, culture) for everyone.
5. **Google** — the same texts in Docs/Sheets if you use synchronization on startup.
6. **Restart the bot** — after any changes to the knowledge base, system prompt, scenarios, or `departments.py`.

### Departments in code (`src/departments.py`)

The single source of truth for the department list:

```python
COMPANY_DEPARTMENTS: tuple[str, ...] = ("Production", "Marketing", "Finance")

COMPANY_DEPARTMENTS_SET = frozenset(COMPANY_DEPARTMENTS)
```

**Rules:**

- Use **exact** names as they appear in the org chart and as you want to see them in reports (SQLite, admin chat).
- The number of departments is not strictly limited, but a very long list degrades classification — a reasonable guide is 3–15 top-level departments.
- A restart is required after changing the tuple: the classifier imports this list at startup.

The model receives the department list dynamically in the classification prompt; you do not need to edit `src/assistant.py` separately.

### Departments and the knowledge base

When indexing the CSV, each fragment in ChromaDB receives the metadata `department: "general"`. The classifier still determines the question's department — this is recorded in logs, escalation, and the answer generation context.

To make department-specific answers accurate, the **main** thing is separate, clearly labeled entries in the knowledge base (semantic search finds the right block based on the question wording):

| Type of knowledge base entry | Recommendation |
|------------------------------|----------------|
| Contacts, procedures, tools of a **specific** department | a separate row in `Answers`, starting with the department name ("Marketing: …", "For the Production department…") |
| General rules (culture, office schedule, events) | one entry without a department binding |
| Multiple departments | do not mix them in one paragraph — better one entry per department |

**Department contacts entry template** (one row in the `Answers` column):

```text
If an employee asks for contacts or who to contact in the "Marketing" department:
- HR partner: …
- Mentor: …
- Team lead: …, email, internal phone
```

Repeat the block for each value in `COMPANY_DEPARTMENTS`.

In the code (`src/rag.py`), when the department is known, the search is limited to the `{department}` and `general` labels. While all fragments are labeled `general`, narrowing happens through the **text** in the knowledge base, not a separate CSV column.

> **Extension (optional):** you can add a `Department` column to the table and extend indexing in `src/rag.py` to write the real department name to Chroma — then the metadata filter will start excluding foreign fragments.

### System prompt for your company

In the system prompt document, it makes sense to fix:

- the official company name and how users are addressed ("employee", "colleague");
- a general list of departments (matching `departments.py`);
- where to route topics outside the bot's competence (legal, medical, personal questions);
- a link to the internal portal / ServiceDesk, if available.

File: Google Docs (`GOOGLE_DOCS_SYSTEM_PROMPT_DOCUMENT_ID`) or `prompts/system_prompt.txt`.

### Scenarios for your company processes

File `prompts/scenario_guidance.json` (or the Google Docs scenarios document) — **do not change the keys**, change only the texts:

| Key | What to describe for your company |
|-----|-----------------------------------|
| `procedures` | HR, vacation, performance review, policies, probation checklists |
| `access` | email, VPN, messenger, CRM, badge, accounts |
| `general` | schedule, culture, events, office navigation |

### Changing the department structure in production

If you **renamed** departments or significantly updated the knowledge base:

1. Update `src/departments.py`.
2. Update Google Sheets / CSV.
3. Set a new `CHROMA_COLLECTION` value in `.env` (for example, `onboarding_kb_2026`) — on startup a clean index will be created without mixing with old embeddings.
4. Delete the old `chroma_db` folder if necessary, or leave it — the collection is selected by name from `.env`.
5. Restart the bot.

### Verification after configuration

Ask the bot test questions in Telegram:

- "Who should I contact in Marketing about vacation?" — scenario `procedures` or `general`, department `Marketing`.
- "How do I set up email?" — scenario `access`.
- A deliberately complex question — escalation to the admin chat with the `Department` field in the notification.

In the SQLite logs (`employee_requests_log`), check the `department` field for several dialogs.

## System prompt and scenarios from Google Docs

Reading is done via the **Google Docs API** and a service account key (JSON).

1. In [Google Cloud Console](https://console.cloud.google.com/), create a project and enable **Google Docs API**.
2. Create a service account and download the JSON key.
3. Set in `.env`: `GOOGLE_SERVICE_ACCOUNT_JSON=/path/to/key.json` (or `GOOGLE_APPLICATION_CREDENTIALS`).
4. Get the document ID from the URL: `https://docs.google.com/document/d/{ID}/edit` → `GOOGLE_DOCS_SYSTEM_PROMPT_DOCUMENT_ID` / `GOOGLE_DOCS_SCENARIO_DOCUMENT_ID`.
5. Grant the documents access to the service account email (Viewer role).

The scenarios document format is a JSON object (a markdown ` ```json ` wrapper is allowed):

```json
{
  "procedures": "…instructions for HR processes, vacation, performance review…",
  "access": "…email, messenger, CRM setup…",
  "general": "…schedule, culture, contacts, onboarding…"
}
```

**Checking the key before starting the bot**

```bash
python scripts/verify_google_docs.py /path/to/key.json YOUR_DOCUMENT_ID
```

## Knowledge base from Google Sheets

1. Enable **Google Sheets API** in the same Google Cloud project.
2. Set `GOOGLE_SHEETS_KNOWLEDGE_BASE_SPREADSHEET_ID` (the ID from the spreadsheet URL).
3. Grant the spreadsheet access to the service account (Viewer).
4. Structure: sheet `Sheet1`, column `A`, first row header `Answers`, followed by text blocks (multiline cells are allowed).

## Actions on application startup

When running `python main.py`:

1. **System prompt** — from Google Docs (on success → written to `SYSTEM_PROMPT_PATH`), otherwise from the local file.
2. **Scenarios** — from Google Docs (on success → written to `SCENARIO_GUIDANCE_PATH`), otherwise from the local JSON.
3. **Knowledge base** — from Google Sheets (on success → written to `KNOWLEDGE_BASE_CSV_PATH`), otherwise the local CSV.
4. **ChromaDB** — the collection is recreated and the index is built from the current CSV.
5. **Response cache** — the `CACHE_JSON_PATH` file is cleared (`{}`).
6. **SQLite** — the `employee_requests_log` table is created if missing.
7. The bot accepts messages in Telegram.

## Answer scenarios

The assistant handles **employee questions only**. The model selects one of three scenarios:

| Scenario | Typical topics |
|----------|----------------|
| `procedures` | vacation, performance review, policies, onboarding checklists |
| `access` | email, messenger, CRM, portal, SSO |
| `general` | schedule, culture, department contacts, events |

The company department (if it can be determined) comes from the list in `src/departments.py` (in the demo: **Production**, **Marketing**, **Finance**). Configuring the list: [Customizing for your company structure](#customizing-for-your-company-structure).

## Response cache

- The question text is normalized (lowercase) and hashed with SHA-256; `CACHE_JSON_PATH` stores pairs "hash → answer".
- On a miss, the generated answer is stored in the cache, **except** for escalation to a specialist (`used_operator_fallback`).
- On a cache hit, OpenAI is not called; a record is written to SQLite with `category = "cache"` and `from_cache = 1`.

## Confidence and escalation

- The model returns `sentiment`, `topic`, `department`, `scenario`, and `confidence`.
- If `confidence < CONFIDENCE_THRESHOLD` (default `0.65`), the assistant does not give a risky automatic answer and informs the user that the question has been forwarded to a specialist.
- A notification with the question text, scenario, department, topic, and confidence is sent to the **admin Telegram chat** (`ADMIN_ALERT_CHAT_ID`).
- Cached answers and successful RAG answers are **not** escalated.

## SQLite records

Table `employee_requests_log`:

| Field | Description |
|-------|-------------|
| `user_text` | employee question |
| `category` | scenario (`procedures`, `access`, `general`) or `cache` |
| `sentiment`, `topic` | classification |
| `department` | department, if determined |
| `confidence_score` | model confidence |
| `used_operator_fallback` | escalation to a specialist |
| `assistant_answer` | bot answer |
| `rag_sources` | RAG sources (JSON) |
| `from_cache` | answer came from the file cache |

## Limitations and assumptions

- Classification and generation depend on OpenAI and (optionally) Google Docs/Sheets.
- If Google is unavailable, the local files saved during previous successful synchronizations are used.
- The dialog history is kept in process memory and reset on restart.
- ChromaDB is reindexed on every startup.
