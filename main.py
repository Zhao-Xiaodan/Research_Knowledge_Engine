"""CLI entry point for the Research Knowledge Engine."""

import argparse
import sys


def main():
    parser = argparse.ArgumentParser(
        description="Research Knowledge Engine — closed-loop research processing"
    )
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # setup command
    subparsers.add_parser("setup", help="Create Notion databases (one-time)")

    # process command
    process_parser = subparsers.add_parser(
        "process", help="Process Knowledge Inbox items"
    )
    process_parser.add_argument(
        "--id", type=str, default=None, help="Process a single page by ID"
    )

    # query command — ask questions about your knowledge base
    query_parser = subparsers.add_parser(
        "query", help="Ask Gemini a question about your knowledge base"
    )
    query_parser.add_argument(
        "question", nargs="?", default=None,
        help="Your question (omit for interactive mode)"
    )
    query_parser.add_argument(
        "--domain", type=str, default=None,
        help="Filter by domain (AI/ML, Biotech, Materials, Energy, Robotics, Neuroscience)"
    )
    query_parser.add_argument(
        "--min-score", type=float, default=None,
        help="Filter by minimum Innovation Index"
    )
    query_parser.add_argument(
        "--status", type=str, default=None,
        help="Filter by Processing Status (Inbox, Distilled, Linked, Error)"
    )
    query_parser.add_argument(
        "-i", "--interactive", action="store_true",
        help="Interactive chat mode (follow-up questions)"
    )

    # export command
    export_parser = subparsers.add_parser(
        "export", help="Export knowledge base to JSON file"
    )
    export_parser.add_argument(
        "--output", type=str, default="knowledge_export.json",
        help="Output file path (default: knowledge_export.json)"
    )
    export_parser.add_argument(
        "--domain", type=str, default=None, help="Filter by domain"
    )
    export_parser.add_argument(
        "--min-score", type=float, default=None, help="Filter by minimum Innovation Index"
    )

    args = parser.parse_args()

    if args.command == "setup":
        from setup_databases import setup
        setup()

    elif args.command == "process":
        from pipeline import run_pipeline
        run_pipeline(page_id=args.id)

    elif args.command == "query":
        from query import query
        filters = _build_filters(args)
        question = args.question or "Give me a comprehensive summary of my entire knowledge base, highlight key themes, connections across entries, and the most promising research directions."
        query(question, filters=filters, interactive=args.interactive or not args.question)

    elif args.command == "export":
        from query import export_to_file
        filters = _build_filters(args)
        export_to_file(args.output, filters=filters)

    else:
        parser.print_help()
        sys.exit(1)


def _build_filters(args) -> dict | None:
    filters = {}
    if getattr(args, "domain", None):
        filters["domain"] = args.domain
    if getattr(args, "min_score", None):
        filters["min_score"] = args.min_score
    if getattr(args, "status", None):
        filters["status"] = args.status
    return filters or None


if __name__ == "__main__":
    main()
