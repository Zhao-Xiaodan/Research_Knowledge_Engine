"""Notion API wrapper for CRUD operations on the 4 databases."""

import requests

import config

NOTION_BASE = "https://api.notion.com/v1"
NOTION_VERSION = "2022-06-28"


def _headers() -> dict:
    return {
        "Authorization": f"Bearer {config.NOTION_API_KEY}",
        "Content-Type": "application/json",
        "Notion-Version": NOTION_VERSION,
    }


def _post(endpoint: str, body: dict) -> dict:
    resp = requests.post(f"{NOTION_BASE}/{endpoint}", headers=_headers(), json=body)
    resp.raise_for_status()
    return resp.json()


def _patch(endpoint: str, body: dict) -> dict:
    resp = requests.patch(f"{NOTION_BASE}/{endpoint}", headers=_headers(), json=body)
    if resp.status_code != 200:
        print(f"    API Error: {resp.json().get('message', resp.text)}")
    resp.raise_for_status()
    return resp.json()


def _get(endpoint: str) -> dict:
    resp = requests.get(f"{NOTION_BASE}/{endpoint}", headers=_headers())
    resp.raise_for_status()
    return resp.json()


def _get_db_ids() -> dict:
    db_ids = config.load_db_ids()
    if not db_ids:
        raise RuntimeError(
            "Database IDs not found. Run 'python main.py setup' first."
        )
    return db_ids


def _rich_text(text: str) -> list:
    """Build a Notion rich_text array, truncating to 2000 chars (API limit)."""
    if not text:
        return []
    return [{"type": "text", "text": {"content": text[:1990]}}]


# --- Knowledge Inbox ---

def get_inbox_items(status: str = "Inbox") -> list:
    """Query Knowledge Inbox for items with the given status."""
    db_ids = _get_db_ids()
    body = {
        "filter": {
            "and": [
                {"property": "Processing Status", "select": {"equals": status}},
                {"or": [
                    {"property": "URL", "url": {"is_not_empty": True}},
                    {"property": "Raw Content", "rich_text": {"is_not_empty": True}},
                ]},
            ]
        }
    }
    results = _post(f"databases/{db_ids['knowledge_inbox']}/query", body)
    return results.get("results", [])


def get_page(page_id: str) -> dict:
    """Get a single page by ID."""
    return _get(f"pages/{page_id}")


def update_knowledge_entry(page_id: str, data: dict):
    """Write structured fields back to a Knowledge Inbox entry."""
    properties = {}

    text_fields = {
        "executive_summary": "Executive Summary",
        "core_mechanism": "Core Mechanism",
        "key_innovations": "Key Innovations",
        "limitations": "Limitations",
        "transferable_concepts": "Transferable Concepts",
        "hypotheses": "Hypotheses",
        "experiment_ideas": "Experiment Ideas",
        "productization_ideas": "Productization Ideas",
        "raw_content": "Raw Content",
    }

    for key, prop_name in text_fields.items():
        if key in data and data[key]:
            value = data[key]
            if isinstance(value, list):
                value = "\n".join(f"• {item}" for item in value)
            properties[prop_name] = {"rich_text": _rich_text(str(value))}

    number_fields = {
        "scientific_novelty": "Scientific Novelty",
        "feasibility": "Feasibility",
        "commercial_potential": "Commercial Potential",
    }

    for key, prop_name in number_fields.items():
        if key in data and data[key] is not None:
            properties[prop_name] = {"number": float(data[key])}

    VALID_DOMAINS = {"AI/ML", "Biotech", "Materials", "Energy", "Robotics", "Neuroscience"}
    if "domains" in data and data["domains"]:
        domains = data["domains"]
        if isinstance(domains, str):
            domains = [domains]
        domains = [d for d in domains if d in VALID_DOMAINS]
        if domains:
            properties["Domain"] = {
                "multi_select": [{"name": d} for d in domains]
            }

    if "status" in data:
        properties["Processing Status"] = {"select": {"name": data["status"]}}

    _patch(f"pages/{page_id}", {"properties": properties})


# --- Concepts DB ---

def find_concept(name: str) -> dict | None:
    """Search Concepts DB for a concept by name."""
    db_ids = _get_db_ids()
    body = {
        "filter": {
            "property": "Name",
            "title": {"equals": name},
        }
    }
    results = _post(f"databases/{db_ids['concepts']}/query", body)
    items = results.get("results", [])
    return items[0] if items else None


def create_concept(data: dict) -> str:
    """Create a new concept entry. Returns the page ID."""
    db_ids = _get_db_ids()

    properties = {
        "Name": {"title": [{"text": {"content": data["name"]}}]},
    }

    if data.get("definition"):
        properties["Definition"] = {"rich_text": _rich_text(data["definition"])}

    if data.get("domains"):
        domains = data["domains"] if isinstance(data["domains"], list) else [data["domains"]]
        properties["Domain"] = {"multi_select": [{"name": d} for d in domains]}

    if data.get("importance_score"):
        properties["Importance Score"] = {"number": float(data["importance_score"])}

    page = _post("pages", {
        "parent": {"database_id": db_ids["concepts"]},
        "properties": properties,
    })
    return page["id"]


def add_relation(page_id: str, property_name: str, target_ids: list[str]):
    """Add relation entries to a page property."""
    relation = [{"id": tid} for tid in target_ids]
    _patch(f"pages/{page_id}", {
        "properties": {property_name: {"relation": relation}},
    })


# --- Research Questions DB ---

def create_research_question(data: dict) -> str:
    """Create a new research question entry. Returns the page ID."""
    db_ids = _get_db_ids()

    properties = {
        "Name": {
            "title": [{"text": {"content": data["title"][:2000]}}]
        },
        "RQ Status": {"select": {"name": "Proposed"}},
    }

    if data.get("hypothesis"):
        properties["Hypothesis"] = {"rich_text": _rich_text(data["hypothesis"])}

    if data.get("experimental_approach"):
        properties["Experimental Approach"] = {
            "rich_text": _rich_text(data["experimental_approach"])
        }

    if data.get("required_resources"):
        properties["Required Resources"] = {
            "rich_text": _rich_text(data["required_resources"])
        }

    if data.get("priority_score"):
        properties["Priority Score"] = {"number": float(data["priority_score"])}

    if data.get("knowledge_page_id"):
        properties["Associated Knowledge"] = {
            "relation": [{"id": data["knowledge_page_id"]}]
        }

    page = _post("pages", {
        "parent": {"database_id": db_ids["research_questions"]},
        "properties": properties,
    })
    return page["id"]


# --- Projects DB ---

def find_projects_by_domain(domain: str) -> list:
    """Find all projects."""
    db_ids = _get_db_ids()
    results = _post(f"databases/{db_ids['projects']}/query", {})
    return results.get("results", [])


def create_project(data: dict) -> str:
    """Create a new project. Returns the page ID."""
    db_ids = _get_db_ids()

    properties = {
        "Name": {"title": [{"text": {"content": data["name"]}}]},
    }

    if data.get("innovation_score"):
        properties["Innovation Score"] = {"number": float(data["innovation_score"])}

    if data.get("knowledge_page_id"):
        properties["Related Knowledge"] = {
            "relation": [{"id": data["knowledge_page_id"]}]
        }

    page = _post("pages", {
        "parent": {"database_id": db_ids["projects"]},
        "properties": properties,
    })
    return page["id"]


def link_to_project(project_id: str, knowledge_page_id: str):
    """Add a knowledge entry to a project's Related Knowledge relation."""
    page = _get(f"pages/{project_id}")
    existing = page["properties"].get("Related Knowledge", {}).get("relation", [])
    relation = existing + [{"id": knowledge_page_id}]

    _patch(f"pages/{project_id}", {
        "properties": {"Related Knowledge": {"relation": relation}},
    })


# --- Export / Query ---

def _extract_page_text(props: dict) -> dict:
    """Extract all readable text from a Notion page's properties."""
    result = {}
    for name, prop in props.items():
        ptype = prop.get("type", "")
        if ptype == "title":
            result[name] = "".join(t.get("plain_text", "") for t in prop.get("title", []))
        elif ptype == "rich_text":
            result[name] = "".join(t.get("plain_text", "") for t in prop.get("rich_text", []))
        elif ptype == "number":
            val = prop.get("number")
            if val is not None:
                result[name] = val
        elif ptype == "select":
            sel = prop.get("select")
            if sel:
                result[name] = sel.get("name", "")
        elif ptype == "multi_select":
            result[name] = [s.get("name", "") for s in prop.get("multi_select", [])]
        elif ptype == "url":
            if prop.get("url"):
                result[name] = prop["url"]
        elif ptype == "formula":
            f = prop.get("formula", {})
            if f.get("type") == "number" and f.get("number") is not None:
                result[name] = f["number"]
        elif ptype == "status":
            s = prop.get("status")
            if s:
                result[name] = s.get("name", "")
    return result


def export_all_databases(filters: dict | None = None) -> dict:
    """Export all 4 databases as structured text.

    filters can include:
      - domain: str — filter Knowledge Inbox by domain
      - min_score: float — minimum Innovation Index
      - status: str — filter by Processing Status
    """
    db_ids = _get_db_ids()
    filters = filters or {}

    export = {
        "knowledge_inbox": [],
        "concepts": [],
        "research_questions": [],
        "projects": [],
    }

    # Knowledge Inbox — with optional filters
    ki_filter_conditions = []
    if filters.get("domain"):
        ki_filter_conditions.append({
            "property": "Domain",
            "multi_select": {"contains": filters["domain"]},
        })
    if filters.get("status"):
        ki_filter_conditions.append({
            "property": "Processing Status",
            "select": {"equals": filters["status"]},
        })
    if filters.get("min_score"):
        ki_filter_conditions.append({
            "property": "Innovation Index",
            "formula": {"number": {"greater_than_or_equal_to": filters["min_score"]}},
        })

    ki_body = {}
    if ki_filter_conditions:
        if len(ki_filter_conditions) == 1:
            ki_body["filter"] = ki_filter_conditions[0]
        else:
            ki_body["filter"] = {"and": ki_filter_conditions}

    ki_results = _post(f"databases/{db_ids['knowledge_inbox']}/query", ki_body)
    for page in ki_results.get("results", []):
        export["knowledge_inbox"].append(_extract_page_text(page["properties"]))

    # Other databases — export all
    for db_key in ["concepts", "research_questions", "projects"]:
        results = _post(f"databases/{db_ids[db_key]}/query", {})
        for page in results.get("results", []):
            export[db_key].append(_extract_page_text(page["properties"]))

    return export
