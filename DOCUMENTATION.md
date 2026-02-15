# Research Knowledge Engine

A closed-loop research knowledge system that transforms URLs, papers, videos, and pasted content into structured, interconnected knowledge in Notion — powered by Gemini AI (free tier).

```
Input (URL / Pasted Content)
  → Content Fetching (YouTube, arXiv, web)
    → Gemini AI Structured Extraction
      → Notion Database Storage
        → Concept Linking
          → Hypothesis Generation
            → Smart Project Linking / Creation
              → Innovation Scoring
                → Query & Chat with your Knowledge Base
```

**Stack:** Python 3.12+ | Gemini API (free tier) | Notion API | CLI

---

## Project Structure

```
Research_Knowledge_Engine/
├── .env                  # API keys (git-ignored)
├── .env.example          # Template for API keys
├── .notion_db_ids.json   # Auto-generated database IDs (git-ignored)
├── requirements.txt      # Python dependencies
├── main.py               # CLI entry point (4 commands)
├── config.py             # Load env vars, constants, model config
├── setup_databases.py    # One-time: create 4 Notion databases
├── gemini_client.py      # Shared Gemini API client with auto-fallback
├── notion_ops.py         # Notion API wrapper (CRUD, relations, export)
├── llm_processor.py      # Gemini structured extraction
├── content_fetcher.py    # YouTube transcript + paper + web fetching
├── pipeline.py           # Main processing pipeline
├── scoring.py            # Innovation Index calculation
└── query.py              # Query/chat with your knowledge base
```

---

## CLI Commands

```bash
# One-time: create all 4 Notion databases
python main.py setup

# Process all Inbox items
python main.py process

# Process a single entry by page ID
python main.py process --id <notion-page-id>

# Ask a question about your knowledge base
python main.py query "What are the most promising research directions?"

# Ask with domain filter
python main.py query "What are the key innovations?" --domain "AI/ML"

# Ask with minimum Innovation Index filter
python main.py query "Which entries should become projects?" --min-score 8

# Interactive chat mode (follow-up questions)
python main.py query -i

# Auto-summary + interactive mode (no question = default summary)
python main.py query

# Export entire knowledge base to JSON
python main.py export
python main.py export --output my_research.json --domain "AI/ML"
```

### Which commands use Gemini API?

| Command | Uses Gemini? | What for |
|---|---|---|
| `setup` | No | Notion API only |
| `process` | **Yes** | LLM extraction + project matching + project name generation |
| `query` | **Yes** | Answering questions about your knowledge base |
| `export` | No | Notion API only (raw JSON export) |

---

## File-by-File Explanation

### `config.py` — Configuration

Loads API keys from `.env` and manages database ID cache.

| Variable | Source | Purpose |
|---|---|---|
| `GEMINI_API_KEY` | `.env` | Authenticates Gemini API calls (free tier) |
| `NOTION_API_KEY` | `.env` | Authenticates Notion API calls |
| `NOTION_PARENT_PAGE_ID` | `.env` | Notion page where databases are created |
| `LLM_MODEL` | hardcoded | `gemini-2.5-flash` — primary model |
| `LLM_FALLBACK_MODELS` | hardcoded | `gemini-2.5-flash-lite`, `gemini-2.0-flash-lite`, `gemini-2.0-flash` |
| `DB_IDS_FILE` | hardcoded | `.notion_db_ids.json` |

---

### `gemini_client.py` — Shared Gemini Client with Auto-Fallback

Provides a single `generate()` function used by all modules. Automatically handles rate limits by falling back through multiple Gemini models.

**Fallback chain:** `gemini-2.5-flash` → `gemini-2.5-flash-lite` → `gemini-2.0-flash-lite` → `gemini-2.0-flash`

Each model has a separate daily quota on the free tier (~20 requests/day each), giving ~80 total requests/day. If all models are exhausted, waits 60 seconds and retries.

---

### `setup_databases.py` — Notion Database Creator

Creates 4 databases via the Notion API using a two-step approach:
1. Create database with minimal properties (title + URL)
2. PATCH to add remaining properties one by one (avoids Notion silently dropping properties)

**Important Notion quirks discovered during development:**
- Notion auto-creates a `status` type property called "Status" on every database — this conflicts with custom select properties named "Status"
- Our workaround: use `Processing Status` (select) for the pipeline, ignore the auto-created `Status` (status type)
- Similarly, Research Questions uses `RQ Status` instead of `Status`
- Title properties always become "Name" regardless of what you specify in the API

---

### `notion_ops.py` — Notion API Wrapper

Uses raw HTTP requests (not the `notion-client` Python SDK) because SDK v2.7 removed `databases.query`.

**Key functions:**

| Function | Purpose |
|---|---|
| `get_inbox_items(status)` | Query items with given Processing Status AND (URL or Raw Content not empty) |
| `get_page(page_id)` | Retrieve a single page |
| `update_knowledge_entry(page_id, data)` | Write all structured fields back, with domain validation |
| `find_concept(name)` | Search Concepts DB by exact name |
| `create_concept(data)` | Create concept entry |
| `add_relation(page_id, property, target_ids)` | Link entries via relations |
| `create_research_question(data)` | Create hypothesis entry |
| `create_project(data)` | Create new project entry |
| `find_projects_by_domain(domain)` | Get all projects |
| `link_to_project(project_id, knowledge_page_id)` | Add knowledge to project's relations |
| `export_all_databases(filters)` | Export all 4 databases with optional filters |

**Domain validation:** Only allows predefined domains (AI/ML, Biotech, Materials, Energy, Robotics, Neuroscience). "Other" or invalid domains from LLM output are filtered out before writing to Notion.

**Rich text truncation:** All text fields truncated to 1990 characters (Notion API limit is 2000, with safety margin for multi-byte characters).

---

### `content_fetcher.py` — Content Acquisition

Three fetching strategies, auto-routed by URL pattern:

| Strategy | Trigger | Method |
|---|---|---|
| `fetch_youtube(url)` | youtube.com, youtu.be URLs | `youtube-transcript-api` — downloads existing captions |
| `fetch_paper(url)` | arxiv.org, doi.org URLs | Semantic Scholar API (title + abstract + TL;DR) |
| `fetch_generic(url)` | Everything else | BeautifulSoup web scraping (max 10,000 chars) |

**YouTube limitation:** Only works if the video has captions enabled. For videos without captions, paste content manually into the "Raw Content" field in Notion (e.g., from Google NotebookLM).

**Manual content support:** The pipeline checks the "Raw Content" field first. If it contains text (>= 50 chars), it uses that instead of auto-fetching. This supports 3 input modes:
1. **URL only** — auto-fetches content
2. **URL + Raw Content** — uses pasted content (takes priority)
3. **Raw Content only, no URL** — works too

---

### `llm_processor.py` — Gemini Structured Extraction

Sends content to Gemini with a detailed system prompt requesting JSON output. Uses `response_mime_type="application/json"` to enforce structured output.

**Extracted fields:**
- Executive summary, core mechanism, key innovations, limitations
- Transferable concepts (with names, definitions, domains)
- Research hypotheses (with experimental approaches, resources, priority scores)
- Experiment and productization ideas
- Three scores: Scientific Novelty, Feasibility, Commercial Potential (1-10)
- Domain classification (strict — only assigns domain if content is primarily about that field)

**Validation:** Checks all required fields exist and scores are within 1-10 range.

---

### `pipeline.py` — Main Processing Pipeline

Processes each Knowledge Inbox entry through 8 steps:

```
Step 1: CONTENT ACQUISITION
  ├─ Check Raw Content field first (manual paste takes priority)
  ├─ If empty + URL exists → auto-fetch from URL
  └─ If no URL and no Raw Content → skip with error

Step 2: LLM EXTRACTION
  └─ Send content to Gemini → get structured JSON

Step 3: WRITE BACK TO NOTION
  └─ Update Knowledge Inbox entry with all fields
  └─ Set Processing Status → "Distilled"

Step 4: CONCEPT LINKING
  └─ For each transferable concept:
     ├─ Search Concepts DB for existing match
     ├─ If not found → create new concept
     └─ Create relation to knowledge entry

Step 5: HYPOTHESIS CREATION
  └─ For each hypothesis:
     ├─ Create entry in Research Questions DB
     └─ Link back to source knowledge entry

Step 6: SMART PROJECT LINKING (if novelty >= 7)
  └─ Ask Gemini: "Which existing projects are DIRECTLY relevant?"
  └─ Only match on specific technical overlap (not broad domain)
  └─ If matches found → link to those projects

Step 7: AUTO PROJECT CREATION (if no matches in Step 6)
  └─ Ask Gemini to suggest a project name (3-6 words, specific)
  └─ Create new project in Projects DB
  └─ Link knowledge entry to new project

Step 8: SCORING & FLAGGING
  └─ Calculate Innovation Index
  └─ If > 7.5 → flag for project incubation
```

---

### `scoring.py` — Innovation Index

- `calculate_innovation_index(novelty, feasibility, commercial)` → `(N × 0.4) + (F × 0.3) + (C × 0.3)`
- `is_high_scoring(index)` → True if > 7.5
- `should_auto_link(novelty)` → True if >= 7.0

Also computed in Notion via formula field for in-app sorting/filtering.

---

### `query.py` — Knowledge Base Query & Chat

Exports all 4 Notion databases, formats them into readable context, and sends to Gemini with the user's question.

**Features:**
- Single question mode: `python main.py query "your question"`
- Interactive chat mode: `python main.py query -i` (follow-up questions)
- Filters: `--domain`, `--min-score`, `--status`
- Export to JSON: `python main.py export`

**Filters (applied to Knowledge Inbox only):**

| Filter | Example | Effect |
|---|---|---|
| `--domain` | `--domain "AI/ML"` | Only entries tagged with this domain |
| `--min-score` | `--min-score 8` | Only entries with Innovation Index >= 8 |
| `--status` | `--status Distilled` | Only entries with this Processing Status |

Concepts, Research Questions, and Projects databases are always exported in full (they're typically small).

---

## The 4 Notion Databases

### Knowledge Inbox

| Property | Type | Notes |
|---|---|---|
| Name | Title | Auto-named "Name" by Notion API |
| Source Type | Select | YouTube / Paper / Blog / Patent / Other |
| URL | URL | Optional if Raw Content is provided |
| Domain | Multi-select | AI/ML, Biotech, Materials, Energy, Robotics, Neuroscience |
| Raw Content | Rich text | Auto-filled or manually pasted |
| Executive Summary | Rich text | LLM-generated |
| Core Mechanism | Rich text | LLM-generated |
| Key Innovations | Rich text | LLM-generated |
| Limitations | Rich text | LLM-generated |
| Transferable Concepts | Rich text | LLM-generated |
| Hypotheses | Rich text | LLM-generated |
| Experiment Ideas | Rich text | LLM-generated |
| Productization Ideas | Rich text | LLM-generated |
| Scientific Novelty | Number (1-10) | LLM-scored |
| Feasibility | Number (1-10) | LLM-scored |
| Commercial Potential | Number (1-10) | LLM-scored |
| Processing Status | Select | Inbox / Distilled / Linked / Error |
| Status | Status (auto) | Ignore — auto-created by Notion |
| Innovation Index | Formula | `(Novelty × 0.4) + (Feasibility × 0.3) + (Commercial × 0.3)` |

### Concepts DB

| Property | Type | Notes |
|---|---|---|
| Name | Title | Concept name |
| Definition | Rich text | What this concept means |
| Domain | Multi-select | Which domains it applies to |
| Related Knowledge | Relation | → Knowledge Inbox (bidirectional) |
| Importance Score | Number | Default 5 |

### Research Questions DB

| Property | Type | Notes |
|---|---|---|
| Name | Title | The research question |
| Hypothesis | Rich text | "If X then Y because Z" |
| Experimental Approach | Rich text | How to test it |
| Required Resources | Rich text | What you need |
| Associated Knowledge | Relation | → Knowledge Inbox (bidirectional) |
| Priority Score | Number (1-10) | LLM-assigned |
| RQ Status | Select | Proposed / In Progress / Validated / Rejected |

### Projects DB

| Property | Type | Notes |
|---|---|---|
| Name | Title | Project name |
| Related Knowledge | Relation | → Knowledge Inbox (bidirectional) |
| Core Concepts | Relation | → Concepts DB (bidirectional) |
| Active Hypotheses | Relation | → Research Questions DB (bidirectional) |
| Innovation Score | Number | Auto-set from linked entry |

---

## Setup Guide

### 1. Clone and configure

```bash
cp .env.example .env
# Edit .env with your keys:
#   GEMINI_API_KEY=your-gemini-key
#   NOTION_API_KEY=your-notion-integration-token
#   NOTION_PARENT_PAGE_ID=your-notion-page-id
```

**Get your keys:**
- **Gemini API Key**: https://aistudio.google.com/apikey (free, no card needed)
- **Notion Integration**: https://www.notion.so/my-integrations → create integration
- **Notion Page ID**: Create a blank page, share it with your integration, copy the 32-char hex ID from the URL

### 2. Install dependencies

```bash
pip install -r requirements.txt
pip install google-genai
```

### 3. Create databases

```bash
python main.py setup
```

### 4. Add entries

Open Knowledge Inbox in Notion → "+ New" → fill in:
- **Name**: descriptive title
- **Source Type**: Paper / YouTube / Blog / etc.
- **URL**: source link (optional if pasting content directly)
- **Processing Status**: set to **"Inbox"**
- **Raw Content** (optional): paste content directly for videos without captions

### 5. Process

```bash
python main.py process
```

### 6. Query

```bash
python main.py query "What patterns emerge across my research?"
python main.py query -i  # interactive chat
```

---

## Content Input Methods

| Method | How | When to use |
|---|---|---|
| URL auto-fetch | Set URL + Processing Status = Inbox | Papers (arXiv), blogs, YouTube with captions |
| Manual paste | Paste into Raw Content field + Processing Status = Inbox | YouTube without captions, ChatGPT conversations, any text |
| URL + manual paste | Set both URL and Raw Content | Raw Content takes priority over auto-fetch |

**For YouTube without captions:**
1. Open the video in Google NotebookLM (https://notebooklm.google.com)
2. Copy the transcript/summary
3. Paste into the "Raw Content" field in Notion
4. Set Processing Status = "Inbox"
5. Run `python main.py process`

---

## Cost

**$0 for the Gemini free tier.** Daily limits per model (~20 requests each):

| Model | Role | Daily limit |
|---|---|---|
| gemini-2.5-flash | Primary | ~20 |
| gemini-2.5-flash-lite | Fallback 1 | ~20 |
| gemini-2.0-flash-lite | Fallback 2 | ~20 |
| gemini-2.0-flash | Fallback 3 | ~20 |

Total: ~80 requests/day. Each `process` call uses 1-3 requests per entry. Each `query` uses 1 request per question.

All other APIs (Notion, Semantic Scholar, YouTube transcript) are free.

---

## Troubleshooting

| Problem | Solution |
|---|---|
| `Database IDs not found` | Run `python main.py setup` first |
| `NOTION_PARENT_PAGE_ID not set` | Add the page ID to `.env` |
| `Could not find page` | Share the Notion page with your integration |
| YouTube transcript not found | Paste content into Raw Content field instead |
| `429 RESOURCE_EXHAUSTED` | Daily Gemini quota reached. Wait or auto-fallback will try other models |
| `rich_text content.length > 2000` | Should be auto-handled; if persists, content has edge-case encoding |
| `No items in Inbox to process` | Ensure Processing Status = "Inbox" (not the auto "Status" field) |
| Wrong domain assigned | LLM prompt now requires primary focus match; manually correct in Notion if needed |
| `json.JSONDecodeError` | LLM returned non-JSON; pipeline sets Processing Status = Error, retry later |

---

## Architecture Decisions

| Decision | Rationale |
|---|---|
| Gemini over Claude | Free tier with generous limits; Claude requires paid credits |
| Raw HTTP over notion-client SDK | SDK v2.7 removed `databases.query`; raw requests are more reliable |
| Properties added via PATCH | Notion silently drops properties during bulk creation |
| "Processing Status" not "Status" | Notion auto-creates a `status` type "Status" property that conflicts |
| Domain validation in code | Prevents LLM from creating invalid multi-select options in Notion |
| Fallback model chain | Maximizes free-tier usage across 4 models (~80 requests/day) |
| Smart project linking via LLM | Simple domain matching was too broad; LLM checks for real technical overlap |
| Auto project creation | Keeps Projects DB growing organically as new research areas emerge |
