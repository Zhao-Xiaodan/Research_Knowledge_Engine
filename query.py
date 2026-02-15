"""Query your knowledge base using Gemini — ask questions, get summaries, explore connections."""

import json

import gemini_client
import notion_ops as nc


def _format_knowledge_context(export: dict) -> str:
    """Format exported data into a readable context string for the LLM."""
    parts = []

    # Knowledge Inbox
    if export["knowledge_inbox"]:
        parts.append("=" * 60)
        parts.append("KNOWLEDGE INBOX (Processed Research Entries)")
        parts.append("=" * 60)
        for i, entry in enumerate(export["knowledge_inbox"], 1):
            parts.append(f"\n--- Entry {i}: {entry.get('Name', 'Untitled')} ---")
            for key in [
                "URL", "Domain", "Processing Status",
                "Executive Summary", "Core Mechanism", "Key Innovations",
                "Limitations", "Transferable Concepts", "Hypotheses",
                "Experiment Ideas", "Productization Ideas",
                "Scientific Novelty", "Feasibility", "Commercial Potential",
                "Innovation Index",
            ]:
                if key in entry and entry[key]:
                    val = entry[key]
                    if isinstance(val, list):
                        val = ", ".join(str(v) for v in val)
                    parts.append(f"  {key}: {val}")

    # Concepts
    if export["concepts"]:
        parts.append("\n" + "=" * 60)
        parts.append("CONCEPTS DATABASE")
        parts.append("=" * 60)
        for c in export["concepts"]:
            name = c.get("Name") or c.get("Concept Name", "?")
            defn = c.get("Definition", "")
            domain = c.get("Domain", [])
            if isinstance(domain, list):
                domain = ", ".join(domain)
            parts.append(f"  • {name}: {defn} [{domain}]")

    # Research Questions
    if export["research_questions"]:
        parts.append("\n" + "=" * 60)
        parts.append("RESEARCH QUESTIONS & HYPOTHESES")
        parts.append("=" * 60)
        for rq in export["research_questions"]:
            title = rq.get("Name") or rq.get("Question Title", "?")
            hyp = rq.get("Hypothesis", "")
            approach = rq.get("Experimental Approach", "")
            score = rq.get("Priority Score", "")
            parts.append(f"  • {title}")
            if hyp:
                parts.append(f"    Hypothesis: {hyp}")
            if approach:
                parts.append(f"    Approach: {approach}")
            if score:
                parts.append(f"    Priority: {score}")

    # Projects
    if export["projects"]:
        parts.append("\n" + "=" * 60)
        parts.append("PROJECTS")
        parts.append("=" * 60)
        for p in export["projects"]:
            name = p.get("Name", "?")
            score = p.get("Innovation Score", "")
            parts.append(f"  • {name} (Innovation Score: {score})")

    return "\n".join(parts)


def _count_entries(export: dict) -> dict:
    return {
        "knowledge": len(export["knowledge_inbox"]),
        "concepts": len(export["concepts"]),
        "research_questions": len(export["research_questions"]),
        "projects": len(export["projects"]),
    }


SYSTEM_PROMPT = """You are a research knowledge assistant. You have access to the user's complete research knowledge base exported from Notion, containing:
- Knowledge Inbox: processed research entries with structured analysis
- Concepts DB: extracted transferable concepts across domains
- Research Questions: hypotheses and experiment ideas
- Projects: active research/engineering projects

Answer the user's question based on this knowledge base. Be specific, reference actual entries by name, and draw connections across entries when relevant. If the data doesn't contain enough info to answer, say so clearly."""


def query(question: str, filters: dict | None = None, interactive: bool = False):
    """Query the knowledge base with a question.

    Args:
        question: The question to ask
        filters: Optional filters (domain, min_score, status)
        interactive: If True, enter interactive chat mode
    """
    print("Exporting knowledge base from Notion...")
    export = nc.export_all_databases(filters)
    counts = _count_entries(export)
    context = _format_knowledge_context(export)

    filter_desc = ""
    if filters:
        filter_parts = []
        if filters.get("domain"):
            filter_parts.append(f"domain={filters['domain']}")
        if filters.get("min_score"):
            filter_parts.append(f"min_score={filters['min_score']}")
        if filters.get("status"):
            filter_parts.append(f"status={filters['status']}")
        filter_desc = f" (filters: {', '.join(filter_parts)})" if filter_parts else ""

    print(f"Loaded: {counts['knowledge']} entries, {counts['concepts']} concepts, "
          f"{counts['research_questions']} questions, {counts['projects']} projects{filter_desc}")

    if not any(counts.values()):
        print("No data found with the given filters.")
        return

    # Build full prompt with context + question
    full_prompt = f"""{SYSTEM_PROMPT}

Here is the user's research knowledge base:

{context}

User question: {question}"""

    response_text = gemini_client.generate(
        contents=full_prompt,
        temperature=0.3,
    )
    print(f"\n{response_text}")

    # Interactive mode
    if interactive:
        history = [full_prompt, response_text]
        while True:
            try:
                follow_up = input("\nYou (type 'exit' to quit): ").strip()
            except (KeyboardInterrupt, EOFError):
                print("\nExiting.")
                break
            if follow_up.lower() in ("exit", "quit", "q"):
                break

            # Build conversation with history
            conversation = history[0]  # original context
            for i in range(1, len(history), 2):
                if i < len(history):
                    conversation += f"\n\nAssistant: {history[i]}"
                if i + 1 < len(history):
                    conversation += f"\n\nUser: {history[i+1]}"
            conversation += f"\n\nUser: {follow_up}\n\nAssistant:"

            response_text = gemini_client.generate(
                contents=conversation,
                temperature=0.3,
            )
            print(f"\n{response_text}")
            history.extend([follow_up, response_text])


def export_to_file(filepath: str = "knowledge_export.json", filters: dict | None = None):
    """Export the entire knowledge base to a JSON file."""
    export = nc.export_all_databases(filters)
    counts = _count_entries(export)

    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(export, f, ensure_ascii=False, indent=2)

    print(f"Exported to {filepath}:")
    print(f"  {counts['knowledge']} knowledge entries")
    print(f"  {counts['concepts']} concepts")
    print(f"  {counts['research_questions']} research questions")
    print(f"  {counts['projects']} projects")
