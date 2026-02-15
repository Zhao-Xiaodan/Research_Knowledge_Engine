# Research Knowledge Engine

Turn papers, YouTube videos, blogs, and any text into a structured, interconnected knowledge graph in Notion — powered by Gemini AI (free tier).

```
URL / Pasted Text → AI Extraction → Notion Knowledge Graph → Query & Chat
```

## What It Does

Drop a URL or paste content into your Notion inbox. The engine:

1. **Fetches** content (YouTube transcripts, arXiv abstracts, web pages)
2. **Extracts** structured knowledge via Gemini AI — summary, mechanisms, innovations, limitations, scores
3. **Creates concepts** in a linked Concepts database
4. **Generates hypotheses** with experimental approaches
5. **Links to projects** intelligently, or creates new ones
6. **Scores** everything with an Innovation Index formula
7. **Lets you query** your entire knowledge base with natural language

## Screenshots

### Knowledge Inbox — Structured entries with AI-generated fields and scores
![Knowledge Inbox](assets/knowledge-inbox.png)

### Processed Entry — Full structured extraction from a single paper
![Entry Detail](assets/entry-detail.png)

### Concepts DB — Transferable concepts extracted and linked across entries
![Concepts DB](assets/concepts-db.png)

### Research Questions — AI-generated hypotheses with experimental approaches
![Research Questions](assets/research-questions.png)

### Projects — Auto-created and linked from high-scoring entries
![Projects DB](assets/projects-db.png)

### Processing Pipeline — Terminal output showing the full pipeline
![Terminal Process](assets/terminal-process.png)

### Query — Ask natural language questions about your knowledge base
![Terminal Query](assets/terminal-query.png)

## Quick Start

```bash
# 1. Configure
cp .env.example .env
# Add your keys: GEMINI_API_KEY, NOTION_API_KEY, NOTION_PARENT_PAGE_ID

# 2. Install
pip install -r requirements.txt

# 3. Create Notion databases
python main.py setup

# 4. Add entries in Notion (set Processing Status = "Inbox")

# 5. Process
python main.py process

# 6. Query your knowledge
python main.py query "What are the most promising research directions?"
python main.py query -i  # interactive chat
```

## Commands

| Command | What it does |
|---|---|
| `python main.py setup` | Create 4 Notion databases (one-time) |
| `python main.py process` | Process all Inbox items through the AI pipeline |
| `python main.py query "question"` | Ask questions about your knowledge base |
| `python main.py query -i` | Interactive chat with follow-up questions |
| `python main.py query --domain "AI/ML"` | Query with filters |
| `python main.py export` | Export everything to JSON |

## How It Works

```
                    ┌─────────────────┐
                    │ Knowledge Inbox │ ← You add URLs / paste content
                    └────────┬────────┘
                             │
                    ┌────────▼────────┐
                    │  Content Fetch  │ ← YouTube, arXiv, web scraping
                    └────────┬────────┘
                             │
                    ┌────────▼────────┐
                    │   Gemini AI     │ ← Structured extraction (free)
                    └────────┬────────┘
                             │
              ┌──────────────┼──────────────┐
              │              │              │
     ┌────────▼───┐  ┌──────▼──────┐  ┌───▼────────┐
     │ Concepts   │  │  Research   │  │  Projects  │
     │    DB      │  │ Questions   │  │    DB      │
     └────────────┘  └─────────────┘  └────────────┘
              │              │              │
              └──────────────┼──────────────┘
                             │
                    ┌────────▼────────┐
                    │  Query & Chat   │ ← Ask anything about your knowledge
                    └─────────────────┘
```

## Three Ways to Add Content

| Method | When to use |
|---|---|
| **URL** | Papers (arXiv), blogs, YouTube with captions |
| **Paste into Raw Content** | YouTube without captions (use NotebookLM), ChatGPT conversations, any text |
| **Both** | Raw Content takes priority over auto-fetch |

## Cost

**$0.** Uses Gemini API free tier (~80 requests/day across 4 fallback models). All other APIs (Notion, Semantic Scholar, YouTube) are free too.

## Requirements

- Python 3.11+
- [Gemini API key](https://aistudio.google.com/apikey) (free)
- [Notion integration](https://www.notion.so/my-integrations) (free)

## Full Documentation

See [DOCUMENTATION.md](DOCUMENTATION.md) for detailed file-by-file explanation, database schemas, architecture decisions, and troubleshooting.
