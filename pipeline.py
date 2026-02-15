"""Main processing pipeline: Fetch → Extract → LLM → Write back → Link → Score."""

import json
from pathlib import Path

import notion_ops as nc
import config
import content_fetcher
import llm_processor
import scoring

CACHE_DIR = Path(__file__).parent / ".cache"
CACHE_DIR.mkdir(exist_ok=True)


def process_entry(page: dict) -> bool:
    """Process a single Knowledge Inbox entry through the full pipeline.

    Returns True if successful, False otherwise.
    """
    page_id = page["id"]
    props = page["properties"]

    # Extract page info — find title property dynamically
    title = ""
    for prop_val in props.values():
        if prop_val.get("type") == "title":
            title = "".join(t.get("plain_text", "") for t in prop_val.get("title", []))
            break
    url = props.get("URL", {}).get("url", "")

    # Source Type may be select or multi_select depending on how DB was created
    st_prop = props.get("Source Type", {})
    if st_prop.get("type") == "select":
        source_type = (st_prop.get("select") or {}).get("name", "Other")
    elif st_prop.get("type") == "multi_select":
        ms = st_prop.get("multi_select", [])
        source_type = ms[0].get("name", "Other") if ms else "Other"
    else:
        source_type = "Other"

    print(f"\n  Processing: {title or url}")

    # Step 1: Fetch content — try auto-fetch first, fall back to Raw Content field
    raw_content = ""

    # Check if user already pasted content into Raw Content field (e.g. from NotebookLM)
    existing_content = "".join(
        t.get("plain_text", "")
        for t in props.get("Raw Content", {}).get("rich_text", [])
    )

    if existing_content and len(existing_content.strip()) >= 50:
        print("    Using existing Raw Content (manually pasted)...")
        raw_content = existing_content
    elif url:
        print("    Auto-fetching content...")
        try:
            raw_content = content_fetcher.fetch_content(url, source_type)
        except Exception as e:
            print(f"    Auto-fetch failed: {e}")
            print("    → Tip: Paste content into 'Raw Content' field in Notion, then re-run.")
            nc.update_knowledge_entry(page_id, {"status": "Error"})
            return False
    else:
        print("    No URL and no Raw Content found.")
        nc.update_knowledge_entry(page_id, {"status": "Error"})
        return False

    if not raw_content or len(raw_content.strip()) < 50:
        print("    Content too short or empty, skipping.")
        print("    → Tip: Paste content into 'Raw Content' field in Notion, then re-run.")
        nc.update_knowledge_entry(page_id, {"status": "Error"})
        return False

    # Step 2: LLM structured extraction (with cache for error recovery)
    cache_file = CACHE_DIR / f"{page_id}.json"
    extracted = None

    # Check cache first — reuse if LLM succeeded before but Notion write failed
    if cache_file.exists():
        try:
            extracted = json.loads(cache_file.read_text())
            print("    Using cached LLM extraction (previous run)...")
        except Exception:
            pass

    if extracted is None:
        print("    Running LLM extraction...")
        try:
            extracted = llm_processor.process_content(raw_content)
            # Cache immediately so we don't lose it if Notion write fails
            cache_file.write_text(json.dumps(extracted, ensure_ascii=False, indent=2))
        except Exception as e:
            print(f"    Error in LLM processing: {e}")
            nc.update_knowledge_entry(page_id, {"status": "Error"})
            return False

    # Step 3: Write structured fields back to Knowledge Inbox
    print("    Writing results to Notion...")
    write_data = {
        "raw_content": raw_content[:2000],
        "executive_summary": extracted.get("executive_summary", ""),
        "core_mechanism": extracted.get("core_mechanism", ""),
        "key_innovations": extracted.get("key_innovations", []),
        "limitations": extracted.get("limitations", []),
        "transferable_concepts": _format_concepts_text(
            extracted.get("transferable_concepts", [])
        ),
        "hypotheses": _format_hypotheses_text(extracted.get("hypotheses", [])),
        "experiment_ideas": extracted.get("experiment_ideas", []),
        "productization_ideas": extracted.get("productization_ideas", []),
        "scientific_novelty": extracted.get("scientific_novelty"),
        "feasibility": extracted.get("feasibility"),
        "commercial_potential": extracted.get("commercial_potential"),
        "domains": extracted.get("domains", []),
        "status": "Distilled",
    }
    nc.update_knowledge_entry(page_id, write_data)

    # Step 4: Concept linking
    print("    Linking concepts...")
    for concept_data in extracted.get("transferable_concepts", []):
        _link_concept(page_id, concept_data)

    # Step 5: Hypothesis creation
    print("    Creating research questions...")
    for hypothesis_data in extracted.get("hypotheses", []):
        _create_hypothesis(page_id, hypothesis_data)

    # Step 6: Project linking — link to existing or create new
    novelty = extracted.get("scientific_novelty", 0)
    domains = extracted.get("domains", [])
    innovation_index = scoring.calculate_innovation_index(
        extracted.get("scientific_novelty", 0),
        extracted.get("feasibility", 0),
        extracted.get("commercial_potential", 0),
    )
    if scoring.should_auto_link(novelty) and domains:
        print("    Auto-linking to projects...")
        linked = _link_to_projects(page_id, domains, title)
        if not linked:
            print("    No matching projects found — creating new project...")
            _create_project_from_entry(
                page_id, title, domains, innovation_index, extracted
            )

    # Step 7: Flag high-scoring entries
    if scoring.is_high_scoring(innovation_index):
        print(f"    ★ HIGH SCORE: Innovation Index = {innovation_index}")
        print(f"    → Flagged for project incubation")

    # Clean up cache on success
    if cache_file.exists():
        cache_file.unlink()

    print(f"    Done! (Innovation Index: {innovation_index})")
    return True


def _format_concepts_text(concepts: list) -> str:
    """Format concept list for storage in rich_text field."""
    lines = []
    for c in concepts:
        name = c.get("name", "Unknown")
        definition = c.get("definition", "")
        lines.append(f"{name}: {definition}")
    return "\n".join(lines)


def _format_hypotheses_text(hypotheses: list) -> str:
    """Format hypotheses list for storage in rich_text field."""
    lines = []
    for h in hypotheses:
        title = h.get("title", "Untitled")
        hyp = h.get("hypothesis", "")
        lines.append(f"{title} — {hyp}")
    return "\n".join(lines)


def _link_concept(knowledge_page_id: str, concept_data: dict):
    """Find or create a concept and link it to the knowledge entry."""
    name = concept_data.get("name", "").strip()
    if not name:
        return

    existing = nc.find_concept(name)
    if existing:
        concept_id = existing["id"]
    else:
        concept_id = nc.create_concept({
            "name": name,
            "definition": concept_data.get("definition", ""),
            "domains": concept_data.get("domains", []),
            "importance_score": 5,
        })

    # Link concept → knowledge entry
    try:
        nc.add_relation(concept_id, "Related Knowledge", [knowledge_page_id])
    except Exception as e:
        print(f"      Warning: Could not link concept '{name}': {e}")


def _create_hypothesis(knowledge_page_id: str, hypothesis_data: dict):
    """Create a research question and link it to the knowledge entry."""
    title = hypothesis_data.get("title", "").strip()
    if not title:
        return

    try:
        nc.create_research_question({
            "title": title,
            "hypothesis": hypothesis_data.get("hypothesis", ""),
            "experimental_approach": hypothesis_data.get("experimental_approach", ""),
            "required_resources": hypothesis_data.get("required_resources", ""),
            "priority_score": hypothesis_data.get("priority_score"),
            "knowledge_page_id": knowledge_page_id,
        })
    except Exception as e:
        print(f"      Warning: Could not create hypothesis '{title}': {e}")


def _link_to_projects(knowledge_page_id: str, domains: list, title: str) -> bool:
    """Auto-link knowledge entry to matching projects. Returns True if any linked."""
    all_projects = nc.find_projects_by_domain("")  # gets all projects
    if not all_projects:
        return False

    # Use LLM to find relevant projects
    project_names = []
    project_map = {}
    for p in all_projects:
        name = "".join(
            t.get("plain_text", "") for t in p["properties"].get("Name", {}).get("title", [])
        )
        if name:
            project_names.append(name)
            project_map[name.lower()] = p["id"]

    if not project_names:
        return False

    # Ask Gemini which projects are relevant
    import gemini_client
    prompt = f"""Given this research entry:
Title: {title}
Domains: {', '.join(domains)}

And these existing projects:
{chr(10).join(f'- {n}' for n in project_names)}

Which projects are STRONGLY and DIRECTLY relevant to this research? Return ONLY a JSON array of matching project names, e.g. ["Project A", "Project B"]. If none are truly relevant, return [].
Rules: Only match if the research directly builds on, extends, or shares core methodology with the project. Shared broad domain (e.g. both use "AI") is NOT enough. There must be a specific technical overlap."""

    try:
        response_text = gemini_client.generate(
            contents=prompt, temperature=0.1, response_mime_type="application/json",
        )
        import json
        matched_names = json.loads(response_text)
    except Exception:
        matched_names = []

    linked = False
    for name in matched_names:
        pid = project_map.get(name.lower())
        if pid:
            try:
                nc.link_to_project(pid, knowledge_page_id)
                print(f"      Linked to project: {name}")
                linked = True
            except Exception as e:
                print(f"      Warning: Could not link to project '{name}': {e}")

    return linked


def _create_project_from_entry(
    knowledge_page_id: str, title: str, domains: list,
    innovation_index: float, extracted: dict
):
    """Create a new project inspired by this knowledge entry."""
    import gemini_client
    import json

    prompt = f"""Based on this research entry, suggest a short project name (3-6 words) for a new research/engineering project inspired by it.

Title: {title}
Summary: {extracted.get('executive_summary', '')}
Domains: {', '.join(domains)}
Key Innovations: {', '.join(extracted.get('key_innovations', [])[:3])}

Return ONLY a JSON object: {{"name": "Project Name Here"}}
The name should be actionable and specific (e.g. "Attention-Based Image Segmentation" not "AI Research")."""

    try:
        response_text = gemini_client.generate(
            contents=prompt, temperature=0.3, response_mime_type="application/json",
        )
        result = json.loads(response_text)
        project_name = result.get("name", title)
    except Exception:
        project_name = f"{title} — Exploration"

    try:
        project_id = nc.create_project({
            "name": project_name,
            "innovation_score": innovation_index,
            "knowledge_page_id": knowledge_page_id,
        })
        print(f"      Created new project: {project_name}")
    except Exception as e:
        print(f"      Warning: Could not create project: {e}")


def run_pipeline(page_id: str | None = None):
    """Run the processing pipeline.

    Args:
        page_id: If provided, process only this entry. Otherwise, process all Inbox items.
    """
    if page_id:
        print(f"Processing single entry: {page_id}")
        page = nc.get_page(page_id)
        success = process_entry(page)
        if success:
            print("\nEntry processed successfully.")
        else:
            print("\nEntry processing failed.")
        return

    # Process all Inbox items
    items = nc.get_inbox_items()
    if not items:
        print("No items in Inbox to process.")
        return

    print(f"Found {len(items)} items to process.")
    success_count = 0
    for item in items:
        if process_entry(item):
            success_count += 1

    print(f"\nPipeline complete: {success_count}/{len(items)} processed successfully.")
