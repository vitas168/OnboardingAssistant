# Installation and configuration

## Project goal

**Onboarding Assistant** is a Telegram bot that helps new employees settle into the company: it answers questions about documents, schedules, and work tools, provides step-by-step checklists for the probation period, and routes complex requests to the relevant specialists (the admin chat).

Technically, the bot uses a knowledge base (RAG on ChromaDB), classification into three scenarios (`procedures`, `access`, `general`), and OpenAI for answer generation.

## 1) Preparing the environment

```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

The dependencies include `httpx` and `socksio` (for the optional SOCKS proxy).

## 2) Configuring environment variables

1. Copy `.env.example` to `.env`.
2. Fill in the **required** variables:

| Variable | Purpose |
|----------|---------|
| `OPENAI_API_KEY` | OpenAI key |
| `TELEGRAM_BOT_TOKEN` | bot token from [@BotFather](https://t.me/BotFather) |
| `ADMIN_ALERT_CHAT_ID` | chat/group ID for escalation (the bot must be a member) |

3. Recommended paths (you can keep the defaults):

| Variable | Default |
|----------|---------|
| `SQLITE_DB_PATH` | `./data/support_assistant.db` |
| `CACHE_JSON_PATH` | `./cache/cache.json` |
| `KNOWLEDGE_BASE_CSV_PATH` | `./knowledge_base/knowledge_base.csv` |
| `SYSTEM_PROMPT_PATH` | `./prompts/system_prompt.txt` |
| `SCENARIO_GUIDANCE_PATH` | `./prompts/scenario_guidance.json` |
| `CHROMA_PATH` | `./chroma_db` |
| `CHROMA_COLLECTION` | `client_support_kb` |

4. **Google** (optional, for synchronization on startup):

| Variable | Purpose |
|----------|---------|
| `GOOGLE_SERVICE_ACCOUNT_JSON` | path to the service account JSON key |
| `GOOGLE_DOCS_SYSTEM_PROMPT_DOCUMENT_ID` | ID of the document with the system prompt |
| `GOOGLE_DOCS_SCENARIO_DOCUMENT_ID` | ID of the document with JSON scenarios |
| `GOOGLE_SHEETS_KNOWLEDGE_BASE_SPREADSHEET_ID` | ID of the knowledge base spreadsheet |

5. **Model and logic parameters** (optional):

| Variable | Default | Meaning |
|----------|---------|---------|
| `OPENAI_MODEL` | `gpt-4o-mini` | model for classification and answers |
| `OPENAI_EMBEDDING_MODEL` | `text-embedding-3-small` | embeddings for ChromaDB |
| `CONFIDENCE_THRESHOLD` | `0.65` | escalation threshold to a specialist |
| `DIALOG_HISTORY_LIMIT` | `7` | user/assistant pairs in context (0 = no history) |
| `RAG_TOP_K` | `4` | number of knowledge base fragments in context |

6. **SOCKS proxy** (optional):

```env
SOCKS_PROXY_URL=socks5://127.0.0.1:1080
```

Used for OpenAI, Telegram, and Google API through `httpx` + `socksio`. If the variable is empty, a direct connection is used.

More about data and synchronization: [`data_management.md`](data_management.md).

## 3) Customizing for your company structure

Before running the assistant, adapt it to **your** organization's structure and processes. Minimum checklist:

| Step | What to do | Where |
|------|------------|-------|
| 1 | Define the list of departments for classification | `src/departments.py` |
| 2 | Describe the company, tone, and answer boundaries | system prompt (Google Docs / `prompts/system_prompt.txt`) |
| 3 | Refine answer scenarios for your processes | `prompts/scenario_guidance.json` |
| 4 | Fill the knowledge base: contacts, procedures, checklists **by department** | Google Sheets / `knowledge_base/knowledge_base.csv` |
| 5 | When departments change or the knowledge base is rebuilt, change the Chroma collection name | `.env` → `CHROMA_COLLECTION` |
| 6 | Restart the bot | `python main.py` |

### Departments (`src/departments.py`)

The list of departments is defined in code — during classification, the model selects **exactly one** name from this list (or leaves the field empty if the department is unclear):

```python
COMPANY_DEPARTMENTS: tuple[str, ...] = ("Production", "Marketing", "Finance")
```

**How to change it for your company:**

1. Open `src/departments.py`.
2. Replace the tuple with the actual department names (use the same names as in your HR directory, capitalized).
3. Do not add synonyms to the tuple: the model normalizes case anyway; describe additional spelling variants in the knowledge base.
4. Save the file and **restart** the bot.

Example for another structure:

```python
COMPANY_DEPARTMENTS: tuple[str, ...] = (
    "IT",
    "Sales",
    "HR",
    "Legal",
)
```

The department is used for:

- classifying the question (the `department` field in SQLite logs);
- notifying the admin chat during escalation;
- searching in RAG and logs (see [departments and the knowledge base](data_management.md#departments-and-the-knowledge-base)).

### Department-specific content

For each department, it is recommended to have separate entries in the knowledge base (separate rows in the `Answers` column):

- contact persons (mentor, HR partner, manager);
- department-specific procedures (shift schedules, CRM access, site policies);
- onboarding checklists, if they differ.

The demo file `knowledge_base/knowledge_base.csv` contains a "Department contacts" block — use it as a template.

### System prompt and scenarios

- In the **system prompt**, specify the company name, who the bot is for (new employees), a general list of departments, and where to route legal/HR topics.
- In the **scenarios** (`procedures`, `access`, `general`), add references to your internal systems (portal, ServiceDesk, messenger channel names) as needed.

Detailed guide: the "Customizing for your company structure" section in [`data_management.md`](data_management.md#customizing-for-your-company-structure).

## 4) Preparing Google sources

It is recommended to maintain content in Google; on every **successful** bot startup, the local files are updated automatically.

| Source | Format |
|--------|--------|
| System prompt | arbitrary text in Google Docs |
| Scenarios | JSON in Google Docs: keys `procedures`, `access`, `general` |
| Knowledge base | Google Sheets, sheet `Sheet1`, column `A`, header `Answers` |

If Google is unavailable, the local files from `prompts/` and `knowledge_base/` are used.

## 5) Configuring service account access

1. In [Google Cloud Console](https://console.cloud.google.com/), enable:
   - **Google Docs API**
   - **Google Sheets API**
2. Create a service account and download the JSON key (do not commit it to git).
3. Set the path in `.env`: `GOOGLE_SERVICE_ACCOUNT_JSON=/path/to/key.json`.
4. Open the documents and the spreadsheet → "Share" → add the service account email with the **Viewer** role.

## 6) Checking Google Docs access (optional)

```bash
python scripts/verify_google_docs.py /path/to/key.json YOUR_DOCUMENT_ID
```

On success, the document title and the estimated text length are printed.

## 7) Admin chat for escalation

1. Create a group or channel in Telegram.
2. Add the bot as an administrator (or a member with permission to post).
3. Find the group `chat_id` (for example, via [@userinfobot](https://t.me/userinfobot) or the bot logs) and set `ADMIN_ALERT_CHAT_ID` (for groups this is usually a negative number, for example `-1001234567890`).

Escalation is triggered only when the model's confidence is low, not for regular answers from RAG or the cache.

## 8) Running

```bash
python main.py
```

At startup, the logs show prompt/scenario/knowledge base synchronization, ChromaDB reindexing, and cache clearing. The bot is ready to accept employee questions.

## 9) Tests

```bash
pytest
```
