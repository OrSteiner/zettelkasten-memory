"""
CLI for inspecting and managing the Zettelkasten.

Provides commands for listing zettels, viewing graph stats,
finding orphans, visualizing clusters, and managing views.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .agent import ZettelAgent
from .models import ZettelStatus, ZettelType


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Zettelkasten LLM Memory System CLI"
    )
    parser.add_argument(
        "--root", type=str, default="./zettelkasten",
        help="Root directory of the zettelkasten (default: ./zettelkasten)"
    )

    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # --- stats ---
    subparsers.add_parser("stats", help="Show graph statistics")

    # --- list ---
    list_parser = subparsers.add_parser("list", help="List zettels")
    list_parser.add_argument("--type", choices=[t.value for t in ZettelType], default=None)
    list_parser.add_argument("--status", choices=[s.value for s in ZettelStatus], default=None)

    # --- show ---
    show_parser = subparsers.add_parser("show", help="Show a specific zettel")
    show_parser.add_argument("zettel_id", help="Zettel ID to display")

    # --- search ---
    search_parser = subparsers.add_parser("search", help="Full-text search")
    search_parser.add_argument("query", help="Search query")

    # --- orphans ---
    subparsers.add_parser("orphans", help="Find unconnected zettels")

    # --- audit ---
    subparsers.add_parser("audit", help="Run connection audit")

    # --- index ---
    subparsers.add_parser("index", help="Show the sparse register")

    # --- views ---
    views_parser = subparsers.add_parser("views", help="List or execute views")
    views_parser.add_argument("view_name", nargs="?", help="View to execute")

    # --- reflect ---
    subparsers.add_parser("reflect", help="Run reflection analysis")

    # --- prune ---
    subparsers.add_parser("prune", help="Analyze for duplicates and stale content")

    # --- recall ---
    recall_parser = subparsers.add_parser("recall", help="Test context assembly")
    recall_parser.add_argument("query", help="Query to recall context for")

    # --- rebuild ---
    subparsers.add_parser("rebuild", help="Rebuild graph from zettel files")

    # --- card ---
    card_parser = subparsers.add_parser("card", help="Memory Card operations")
    card_sub = card_parser.add_subparsers(dest="card_command", help="Card subcommand")

    card_open = card_sub.add_parser("open", help="Open a new memory card")
    card_open.add_argument("title", help="Proposed zettel title")
    card_open.add_argument("body", help="Proposed zettel body")
    card_open.add_argument("--tags", type=str, default="", help="Comma-separated tags")

    card_sub.add_parser("show", help="Render the active card")

    card_revise = card_sub.add_parser("revise", help="Revise the active card")
    card_revise.add_argument("field", choices=["title", "body", "tags"], help="Field to revise")
    card_revise.add_argument("value", help="New value")

    card_sub.add_parser("commit", help="Commit the active card")
    card_sub.add_parser("discard", help="Discard the active card")
    card_sub.add_parser("history", help="Show card session history")

    args = parser.parse_args(argv)

    if not args.command:
        parser.print_help()
        return

    agent = ZettelAgent(args.root)
    _run_command(agent, args)


def _run_command(agent: ZettelAgent, args: argparse.Namespace) -> None:
    if args.command == "stats":
        _cmd_stats(agent)
    elif args.command == "list":
        _cmd_list(agent, args)
    elif args.command == "show":
        _cmd_show(agent, args)
    elif args.command == "search":
        _cmd_search(agent, args)
    elif args.command == "orphans":
        _cmd_orphans(agent)
    elif args.command == "audit":
        _cmd_audit(agent)
    elif args.command == "index":
        _cmd_index(agent)
    elif args.command == "views":
        _cmd_views(agent, args)
    elif args.command == "reflect":
        _cmd_reflect(agent)
    elif args.command == "prune":
        _cmd_prune(agent)
    elif args.command == "recall":
        _cmd_recall(agent, args)
    elif args.command == "rebuild":
        _cmd_rebuild(agent)
    elif args.command == "card":
        _cmd_card(agent, args)


def _cmd_card(agent: ZettelAgent, args: argparse.Namespace) -> None:
    if not args.card_command:
        print("Usage: card {open|show|revise|commit|discard|history}")
        return

    if args.card_command == "open":
        tags = [t.strip() for t in args.tags.split(",") if t.strip()] if args.tags else None
        try:
            agent.open_card(
                title=args.title, body=args.body, tags=tags,
                trigger="user", trigger_reason="cli",
            )
            print(agent.render_card())
        except ValueError as e:
            print(f"Error: {e}")

    elif args.card_command == "show":
        print(agent.render_card())

    elif args.card_command == "revise":
        try:
            agent.revise_card(field=args.field, new_value=args.value, rationale="CLI revision")
            print(agent.render_card())
        except ValueError as e:
            print(f"Error: {e}")

    elif args.card_command == "commit":
        try:
            zettel = agent.commit_card()
            print(f'Saved: "{zettel.title}" (ID: {zettel.id}) -> {len(zettel.links)} links')
        except ValueError as e:
            print(f"Error: {e}")

    elif args.card_command == "discard":
        try:
            agent.discard_card()
            print("Card dismissed. Nothing saved.")
        except ValueError as e:
            print(f"Error: {e}")

    elif args.card_command == "history":
        stats = agent.negotiation.session_stats
        print(f"Cards opened: {stats['total_opened']}")
        print(f"  Committed: {stats['committed']}")
        print(f"  Discarded: {stats['discarded']}")
        print(f"  Active: {stats['active']}")


def _cmd_stats(agent: ZettelAgent) -> None:
    stats = agent.graph_stats()
    print("=== Zettelkasten Stats ===")
    print(f"  Total zettels:  {stats['total_nodes']}")
    print(f"  Total edges:    {stats['total_edges']}")
    print(f"  Orphans:        {stats['orphans']}")
    print(f"  Clusters:       {stats['clusters']}")
    print(f"  Avg edges/node: {stats['avg_edges_per_node']:.1f}")
    print("\n  Node types:")
    for ntype, count in stats["node_types"].items():
        print(f"    {ntype}: {count}")
    print("\n  Edge types:")
    for etype, count in stats["edge_types"].items():
        print(f"    {etype}: {count}")


def _cmd_list(agent: ZettelAgent, args: argparse.Namespace) -> None:
    zettel_type = ZettelType(args.type) if args.type else None
    status = ZettelStatus(args.status) if args.status else None
    zettels = agent.list_zettels(zettel_type, status)

    if not zettels:
        print("No zettels found.")
        return

    print(f"Found {len(zettels)} zettels:\n")
    for z in zettels:
        tags = f" [{', '.join(z.tags)}]" if z.tags else ""
        status_str = f" ({z.status.value})" if z.status != ZettelStatus.APPROVED else ""
        print(f"  {z.id}  {z.type.value:10s}  {z.title}{tags}{status_str}")


def _cmd_show(agent: ZettelAgent, args: argparse.Namespace) -> None:
    zettel = agent.get_zettel(args.zettel_id)
    if not zettel:
        print(f"Zettel '{args.zettel_id}' not found.")
        return

    print(f"=== {zettel.title} ===")
    print(f"  ID:         {zettel.id}")
    print(f"  Type:       {zettel.type.value}")
    print(f"  Status:     {zettel.status.value}")
    print(f"  Tags:       {', '.join(zettel.tags) if zettel.tags else 'none'}")
    print(f"  Created:    {zettel.created.strftime('%Y-%m-%d %H:%M')}")
    print(f"  Source:     {zettel.source}")
    print(f"  Visibility: {zettel.visibility.value}")
    print(f"\n{zettel.body}")
    if zettel.links:
        print(f"\n  Links ({len(zettel.links)}):")
        for link in zettel.links:
            print(f"    → {link.target} [{link.edge_type.value}, {link.strength.value}]")
            print(f"      {link.context}")


def _cmd_search(agent: ZettelAgent, args: argparse.Namespace) -> None:
    results = agent.search(args.query)
    if not results:
        print(f"No results for '{args.query}'.")
        return

    print(f"Found {len(results)} results for '{args.query}':\n")
    for z in results:
        snippet = z.body[:100].replace("\n", " ")
        print(f"  {z.id}  {z.title}")
        print(f"           {snippet}...")
        print()


def _cmd_orphans(agent: ZettelAgent) -> None:
    orphans = agent.connection.find_orphans()
    if not orphans:
        print("No orphans found — all zettels are connected.")
        return

    print(f"Found {len(orphans)} orphaned zettels:\n")
    for z in orphans:
        print(f"  {z.id}  {z.title}")


def _cmd_audit(agent: ZettelAgent) -> None:
    issues = agent.audit_connections()
    if not issues:
        print("No connection issues found.")
        return

    print(f"Found {len(issues)} issues:\n")
    for issue in issues:
        print(f"  [{issue.issue_type}] {issue.description}")
        print(f"    Suggestion: {issue.suggestion}")
        print()


def _cmd_index(agent: ZettelAgent) -> None:
    print(agent.get_index_summary())


def _cmd_views(agent: ZettelAgent, args: argparse.Namespace) -> None:
    from .views import ViewEngine

    view_engine = ViewEngine(agent.store, agent.graph_engine)

    if not args.view_name:
        views = view_engine.list_views()
        print("Available views:\n")
        for name, view in views.items():
            print(f"  {name:25s} {view.description}")
        return

    result = view_engine.execute_view(args.view_name)
    print(view_engine.render_view(result))


def _cmd_reflect(agent: ZettelAgent) -> None:
    insights = agent.reflect()
    if not insights:
        print("No insights discovered.")
        return

    print(f"Discovered {len(insights)} insights:\n")
    for insight in insights:
        print(f"  [{insight.insight_type}] {insight.title}")
        print(f"    {insight.description}")
        print(f"    Action: {insight.proposed_action}")
        print(f"    Confidence: {insight.confidence:.0%}")
        print()


def _cmd_prune(agent: ZettelAgent) -> None:
    proposals = agent.analyze_pruning()
    if not proposals:
        print("No pruning needed — zettelkasten is clean.")
        return

    print(f"Found {len(proposals)} pruning proposals:\n")
    for p in proposals:
        print(f"  [{p.action}] {p.description}")
        print()


def _cmd_recall(agent: ZettelAgent, args: argparse.Namespace) -> None:
    context = agent.recall(args.query)
    rendered = context.render()
    if not rendered:
        print(f"No relevant context found for '{args.query}'.")
        return

    print(rendered)
    print(f"\n--- {context.total_zettels} zettels, ~{context.token_estimate} tokens ---")


def _cmd_rebuild(agent: ZettelAgent) -> None:
    graph = agent.store.rebuild_graph_from_zettels()
    agent.store.save_graph(graph)
    agent.graph_engine.reload(graph)
    stats = agent.graph_stats()
    print(f"Graph rebuilt: {stats['total_nodes']} nodes, {stats['total_edges']} edges")


if __name__ == "__main__":
    main()
