"""One-time setup: create all 4 Notion databases with proper schemas and relations.

Uses raw Notion API because the Python SDK silently drops properties during creation.
Strategy: create minimal database, then PATCH to add properties incrementally.
"""

import requests

import config

BASE = "https://api.notion.com/v1"
VERSION = "2022-06-28"


def _headers():
    return {
        "Authorization": f"Bearer {config.NOTION_API_KEY}",
        "Content-Type": "application/json",
        "Notion-Version": VERSION,
    }


def _create_db(parent_id: str, title: str, initial_properties: dict) -> str:
    """Create a database with minimal properties, return its ID."""
    body = {
        "parent": {"type": "page_id", "page_id": parent_id},
        "title": [{"type": "text", "text": {"content": title}}],
        "properties": initial_properties,
    }
    resp = requests.post(f"{BASE}/databases", headers=_headers(), json=body)
    resp.raise_for_status()
    db = resp.json()
    return db["id"]


def _add_properties(db_id: str, properties: dict):
    """Add properties to an existing database via PATCH, one at a time to avoid silent drops."""
    for prop_name, prop_config in properties.items():
        body = {"properties": {prop_name: prop_config}}
        resp = requests.patch(f"{BASE}/databases/{db_id}", headers=_headers(), json=body)
        if resp.status_code != 200:
            print(f"    Warning: Failed to add '{prop_name}': {resp.json().get('message', resp.text)}")
        else:
            print(f"    Added: {prop_name}")


def _verify_db(db_id: str, label: str):
    """Print the actual properties of a database."""
    resp = requests.get(f"{BASE}/databases/{db_id}", headers=_headers())
    props = resp.json()["properties"]
    print(f"  {label}: {len(props)} properties created")


def setup():
    """Run the full database setup."""
    parent_id = config.NOTION_PARENT_PAGE_ID
    if not parent_id:
        print("Error: NOTION_PARENT_PAGE_ID not set in .env")
        return

    print("Creating Notion databases...\n")

    # === 1. Knowledge Inbox ===
    print("1/4 Knowledge Inbox...")
    knowledge_db_id = _create_db(parent_id, "Knowledge Inbox", {
        "Title": {"title": {}},
        "URL": {"url": {}},
    })
    _add_properties(knowledge_db_id, {
        "Source Type": {
            "select": {
                "options": [
                    {"name": "YouTube", "color": "red"},
                    {"name": "Paper", "color": "blue"},
                    {"name": "Blog", "color": "green"},
                    {"name": "Patent", "color": "purple"},
                    {"name": "Other", "color": "gray"},
                ]
            }
        },
        "Domain": {
            "multi_select": {
                "options": [
                    {"name": "AI/ML", "color": "blue"},
                    {"name": "Biotech", "color": "green"},
                    {"name": "Materials", "color": "orange"},
                    {"name": "Energy", "color": "yellow"},
                    {"name": "Robotics", "color": "red"},
                    {"name": "Neuroscience", "color": "purple"},
                ]
            }
        },
        "Raw Content": {"rich_text": {}},
        "Executive Summary": {"rich_text": {}},
        "Core Mechanism": {"rich_text": {}},
        "Key Innovations": {"rich_text": {}},
        "Limitations": {"rich_text": {}},
        "Transferable Concepts": {"rich_text": {}},
        "Hypotheses": {"rich_text": {}},
        "Experiment Ideas": {"rich_text": {}},
        "Productization Ideas": {"rich_text": {}},
        "Scientific Novelty": {"number": {"format": "number"}},
        "Feasibility": {"number": {"format": "number"}},
        "Commercial Potential": {"number": {"format": "number"}},
        "Processing Status": {
            "select": {
                "options": [
                    {"name": "Inbox", "color": "gray"},
                    {"name": "Distilled", "color": "green"},
                    {"name": "Linked", "color": "blue"},
                    {"name": "Error", "color": "red"},
                ]
            }
        },
        "Innovation Index": {
            "formula": {
                "expression": 'round((prop("Scientific Novelty") * 0.4 + prop("Feasibility") * 0.3 + prop("Commercial Potential") * 0.3) * 100) / 100'
            }
        },
    })
    _verify_db(knowledge_db_id, "Knowledge Inbox")

    # === 2. Concepts DB ===
    print("\n2/4 Concepts DB...")
    concepts_db_id = _create_db(parent_id, "Concepts DB", {
        "Concept Name": {"title": {}},
    })
    _add_properties(concepts_db_id, {
        "Definition": {"rich_text": {}},
        "Domain": {
            "multi_select": {
                "options": [
                    {"name": "AI/ML", "color": "blue"},
                    {"name": "Biotech", "color": "green"},
                    {"name": "Materials", "color": "orange"},
                    {"name": "Energy", "color": "yellow"},
                    {"name": "Robotics", "color": "red"},
                    {"name": "Neuroscience", "color": "purple"},
                ]
            }
        },
        "Related Knowledge": {
            "relation": {
                "database_id": knowledge_db_id,
                "type": "dual_property",
                "dual_property": {},
            }
        },
        "Importance Score": {"number": {"format": "number"}},
    })
    _verify_db(concepts_db_id, "Concepts DB")

    # === 3. Research Questions DB ===
    print("\n3/4 Research Questions DB...")
    research_db_id = _create_db(parent_id, "Research Questions DB", {
        "Question Title": {"title": {}},
    })
    _add_properties(research_db_id, {
        "Hypothesis": {"rich_text": {}},
        "Experimental Approach": {"rich_text": {}},
        "Required Resources": {"rich_text": {}},
        "Associated Knowledge": {
            "relation": {
                "database_id": knowledge_db_id,
                "type": "dual_property",
                "dual_property": {},
            }
        },
        "Priority Score": {"number": {"format": "number"}},
        "RQ Status": {
            "select": {
                "options": [
                    {"name": "Proposed", "color": "gray"},
                    {"name": "In Progress", "color": "blue"},
                    {"name": "Validated", "color": "green"},
                    {"name": "Rejected", "color": "red"},
                ]
            }
        },
    })
    _verify_db(research_db_id, "Research Questions DB")

    # === 4. Projects DB ===
    print("\n4/4 Projects DB...")
    projects_db_id = _create_db(parent_id, "Projects DB", {
        "Name": {"title": {}},
    })
    _add_properties(projects_db_id, {
        "Related Knowledge": {
            "relation": {
                "database_id": knowledge_db_id,
                "type": "dual_property",
                "dual_property": {},
            }
        },
        "Core Concepts": {
            "relation": {
                "database_id": concepts_db_id,
                "type": "dual_property",
                "dual_property": {},
            }
        },
        "Active Hypotheses": {
            "relation": {
                "database_id": research_db_id,
                "type": "dual_property",
                "dual_property": {},
            }
        },
        "Innovation Score": {"number": {"format": "number"}},
    })
    _verify_db(projects_db_id, "Projects DB")

    # Save IDs
    db_ids = {
        "knowledge_inbox": knowledge_db_id,
        "concepts": concepts_db_id,
        "research_questions": research_db_id,
        "projects": projects_db_id,
    }
    config.save_db_ids(db_ids)
    print(f"\nDatabase IDs saved to {config.DB_IDS_FILE}")
    print("Setup complete!")
    return db_ids


if __name__ == "__main__":
    setup()
