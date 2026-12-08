# Onboarding Assistant

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![ChromaDB](https://img.shields.io/badge/vector%20db-ChromaDB-5A32A3)
![License](https://img.shields.io/badge/license-MIT-green)
![Tests](https://img.shields.io/badge/tests-42%20passed-success)

## Project goal

Onboarding Assistant is a Telegram bot that helps new employees settle into the company. It answers common questions about documents, schedules, and work tools, provides step-by-step checklists for the probation period, and routes complex requests to the relevant specialists.

## Business problems it solves

- Reduces the routine load on HR and managers caused by repetitive questions.
- Helps new employees reach full productivity faster.
- Standardizes the onboarding process and makes checklist completion easier to track.
- Reduces new-hire anxiety through instant answers and clear instructions.

## Contents

- [Features](#features)
- [Demo](#demo)
- [Architecture](#architecture)
- [Project structure](#project-structure)
- [Installation and configuration](#installation-and-configuration)
- [Running](#running)
- [Data management](docs/data_management.md)
- [Pilot and metrics](docs/pilot.md)
- [Tests](#tests)
- [License](#license)

## Features

A Telegram bot for employee questions during onboarding:

- answers from a knowledge base (**RAG** on ChromaDB; the source is Google Sheets or a local CSV);
- classifies each question into a scenario: `procedures`, `access`, or `general`;
- identifies the department (for example, **Production**, **Marketing**, or **Finance**), sentiment, and topic;
- escalates the request to the admin Telegram chat when confidence is low;
- caches repeated answers (`cache/cache.json`);
- logs dialogs to SQLite;
- syncs the prompt, scenarios, and knowledge base from Google on startup (and writes them to local files);
- can work through a **SOCKS proxy** (`SOCKS_PROXY_URL`, httpx + socksio).

## Demo

![Example 1](images/01.png)

![Example 2](images/02.png)

![Example 3](images/03.png)

![Example 4](images/04.png)

![Example 5](images/05.png)

### Escalating a complex question to the admin chat

![Escalation to the admin chat](images/06.png)

> Screenshots are based on the original demo screenshots with the chat text translated to English. Personal data is redacted (user avatars, chat/user IDs, and personal names).

## Architecture

```mermaid
flowchart LR
    subgraph input [Input]
        TG[Telegram]
    end
    subgraph bot [Bot]
        Cache[Response cache]
        CLS[OpenAI classification]
        RAG[RAG ChromaDB]
        GEN[Answer generation]
    end
    subgraph storage [Storage]
        SQLite[(SQLite)]
        KB[Knowledge base CSV]
    end
    subgraph external [External APIs]
        OpenAI[OpenAI]
        Google[Google Docs / Sheets]
    end
    Admin[Admin chat]

    TG --> Cache
    Cache -->|miss| CLS
    CLS --> RAG
    KB --> RAG
    RAG --> GEN
    Google --> KB
    CLS --> OpenAI
    GEN --> OpenAI
    GEN --> TG
    Cache --> TG
    CLS -->|low confidence| Admin
    TG --> SQLite
```

The Telegram bot handles incoming questions. OpenAI classifies each question and generates an answer based on the scenario and the knowledge base context. Repeated questions are served from the cache. Complex requests are sent to the admin chat. All requests are stored in SQLite.

## Project structure

| Path | Purpose |
|------|---------|
| `main.py` | Telegram bot entry point |
| `src/assistant.py` | assistant logic |
| `src/rag.py` | ChromaDB indexing and search |
| `src/departments.py` | company departments (customize for your org chart) |
| `src/proxy.py` | SOCKS proxy support (httpx + socksio) |
| `src/storage.py` | SQLite logs |
| `src/response_cache.py` | file-based response cache |
| `src/system_prompt_loader.py` | system prompt (Google Docs → file) |
| `src/scenario_guidance_loader.py` | scenarios (Google Docs → JSON) |
| `src/knowledge_base_sync.py` | knowledge base (Google Sheets → CSV) |
| `prompts/` | local prompt and scenarios |
| `knowledge_base/` | local knowledge base |
| `docs/setup.md` | installation and configuration |
| `docs/data_management.md` | data management |
| `docs/pilot.md` | pilot plan, metrics, GO/STOP criteria, and client handover |

## Installation and configuration

Full instructions: [`docs/setup.md`](docs/setup.md). Customizing departments and content for your company: [`docs/data_management.md`](docs/data_management.md#customizing-for-your-company-structure).

Quick start:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # fill in the keys
```

## Running

```bash
python main.py
```

## Tests

```bash
pytest
```

## License

This project is licensed under the **MIT License**. See [LICENSE](LICENSE).

Copyright (c) 2026 Vitaly Shpinyov.
