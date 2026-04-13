"""
Integration test — demonstrates the full Zettelkasten workflow.

Run: pip install pyyaml && python -m zettelkasten.test_integration
"""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from .agent import ZettelAgent
from .models import CardStatus, EdgeType, Visibility, ZettelType


def test_full_workflow():
    """Simulate a multi-turn conversation with propose → approve → recall → reflect."""
    root = Path(tempfile.mkdtemp()) / "test_zk"
    print(f"Test zettelkasten at: {root}\n")

    agent = ZettelAgent(root)

    # --- 1. Propose and approve content zettels ---
    print("=== Step 1: Proposing zettels ===\n")

    p1 = agent.propose(
        title="User prefers design-first workflow",
        body="The user approaches software by designing the product experience first, "
             "then directing the agent to implement. Implementation details come after "
             "the 'what and why' are settled.",
        tags=["workflow", "user-preference"],
        source="conversation",
    )
    print(f"Proposed: {p1.zettel.title}")
    print(f"  Links suggested: {len(p1.suggested_links)}")
    z1 = agent.approve_proposal(p1)
    print(f"  Approved as: {z1.id}\n")

    p2 = agent.propose(
        title="User is a non-coder product thinker",
        body="The user doesn't write code themselves but has strong product thinking. "
             "They direct Claude to build features based on product requirements.",
        tags=["user-profile", "user-preference"],
        source="conversation",
    )
    print(f"Proposed: {p2.zettel.title}")
    print(f"  Links suggested: {len(p2.suggested_links)}")
    for s in p2.suggested_links:
        print(f"    → {s.target_title}: {s.context} (confidence: {s.confidence:.0%})")
    z2 = agent.approve_proposal(p2)
    print(f"  Approved as: {z2.id}\n")

    p3 = agent.propose(
        title="Meridian is the current product project",
        body="Meridian is a product being built. It has defined pillars, positioning, "
             "and is in active development.",
        tags=["meridian", "project"],
        source="conversation",
    )
    z3 = agent.approve_proposal(p3)
    print(f"Proposed & approved: {p3.zettel.title} as {z3.id}\n")

    p4 = agent.propose(
        title="API rate limiting uses token bucket algorithm",
        body="The Meridian API uses a token bucket algorithm for rate limiting. "
             "Each user gets 100 requests per minute with burst capacity of 20.",
        tags=["meridian", "api", "rate-limiting"],
        source="conversation",
    )
    z4 = agent.approve_proposal(p4)
    print(f"Proposed & approved: {p4.zettel.title} as {z4.id}\n")

    # --- 2. Create a structure note ---
    print("=== Step 2: Creating structure note ===\n")

    p_struct = agent.propose(
        title="User Working Style",
        body=(
            "## How the user works\n"
            f"- Design-first workflow — see {z1.id}\n"
            f"- Non-coder director — see {z2.id}\n\n"
            "## Key implication\n"
            "The agent should present options at the product level, "
            "not at the code level."
        ),
        tags=["user"],
        zettel_type=ZettelType.STRUCTURE,
    )
    z_struct = agent.approve_proposal(p_struct)
    print(f"Structure note created: {z_struct.title} ({z_struct.id})\n")

    # --- 3. Create a hub note ---
    print("=== Step 3: Creating hub note ===\n")

    p_hub = agent.propose(
        title="Projects Hub",
        body=(
            "Trains of thought on active projects:\n\n"
            f"- → Meridian — starts at {z3.id}"
        ),
        tags=["projects"],
        zettel_type=ZettelType.HUB,
    )
    z_hub = agent.approve_proposal(p_hub)
    print(f"Hub note created: {z_hub.title} ({z_hub.id})\n")

    # --- 4. Create a skill zettel ---
    print("=== Step 4: Creating skill zettel ===\n")

    p_skill = agent.propose(
        title="PDF Generation",
        body="Generate, read, edit, and manipulate PDF files.",
        tags=["pdf", "document"],
        zettel_type=ZettelType.SKILL,
        trigger_patterns=["create pdf", "generate pdf", "export to pdf", ".pdf"],
    )
    z_skill = agent.approve_proposal(p_skill)
    print(f"Skill zettel created: {z_skill.title} ({z_skill.id})\n")

    # --- 5. Add manual links ---
    print("=== Step 5: Adding manual links ===\n")

    agent.add_link(z3.id, z4.id, "Meridian's API uses this rate limiting approach",
                   EdgeType.ENABLES)
    agent.add_link(z1.id, z2.id, "Design-first workflow is enabled by the user's product thinking",
                   EdgeType.SUPPORTS)
    print("  Added link: Meridian → rate limiting (enables)")
    print("  Added link: design-first → non-coder (supports)\n")

    # --- 6. Update index ---
    print("=== Step 6: Updating index ===\n")

    agent.update_index("workflow", z_struct.id, "User working style and preferences")
    agent.update_index("meridian", z3.id, "Current product project")
    agent.update_index("api", z4.id, "API design and rate limiting")
    print("  Index entries added: workflow, meridian, api\n")

    # --- 7. Recall context ---
    print("=== Step 7: Testing recall (dynamic context assembly) ===\n")

    context = agent.recall("how does the user prefer to work?")
    print(context.render())
    print(f"  → {context.total_zettels} zettels, ~{context.token_estimate} tokens\n")

    print("--- Recall for 'meridian api' ---\n")
    context2 = agent.recall("meridian api rate limiting")
    print(context2.render())
    print(f"  → {context2.total_zettels} zettels, ~{context2.token_estimate} tokens\n")

    print("--- Recall for 'pdf' (skill trigger) ---\n")
    context3 = agent.recall("create a pdf report")
    print(context3.render())
    print(f"  → {context3.total_zettels} zettels, ~{context3.token_estimate} tokens\n")

    # --- 8. Graph stats ---
    print("=== Step 8: Graph stats ===\n")
    stats = agent.graph_stats()
    for k, v in stats.items():
        print(f"  {k}: {v}")
    print()

    # --- 9. Connection audit ---
    print("=== Step 9: Connection audit ===\n")
    issues = agent.audit_connections()
    if issues:
        for issue in issues[:5]:
            print(f"  [{issue.issue_type}] {issue.description}")
    else:
        print("  No issues found.")
    print()

    # --- 10. Reflection ---
    print("=== Step 10: Reflection (pattern analysis) ===\n")
    insights = agent.reflect()
    if insights:
        for insight in insights[:3]:
            print(f"  [{insight.insight_type}] {insight.title}")
            print(f"    {insight.proposed_action}")
    else:
        print("  No insights yet (graph is small).")
    print()

    # --- 11. Index summary (starting context for new conversations) ---
    print("=== Step 11: Index summary (conversation starter) ===\n")
    print(agent.get_index_summary())

    # Cleanup
    shutil.rmtree(root, ignore_errors=True)
    print("\n=== All tests passed ===")


def test_memory_card_lifecycle():
    """Test the Memory Card negotiation system end-to-end."""
    root = Path(tempfile.mkdtemp()) / "test_zk_cards"
    print(f"Test zettelkasten (card tests) at: {root}\n")

    agent = ZettelAgent(root)

    # --- 1. Full lifecycle: open -> revise -> commit ---
    print("=== Card Test 1: Open -> Revise -> Commit ===\n")

    card = agent.open_card(
        title="Enterprise buyers care about audit trails",
        body="Enterprise buyers in regulated industries consistently rank audit trail "
             "capability as a top-3 purchase criterion.",
        tags=["enterprise", "buyer-insight"],
        trigger="user",
        trigger_reason="user_request",
    )
    assert card.status == CardStatus.OPEN
    assert card.card_number == 1
    print(f"Card opened: #{card.card_number}")
    print(agent.render_card())

    # Revise the title
    agent.revise_card("title", "Enterprise buyers prioritize audit trails over feature count")
    print("\nAfter title revision:")
    print(agent.render_card())

    # Revise the body
    agent.revise_card(
        "body",
        "Enterprise buyers in regulated industries (finance, healthcare) consistently "
        "rank audit trail capability as a top-3 purchase criterion. This was validated "
        "across 5 client conversations in Q1 2026.",
        rationale="Added specificity about industries and evidence source",
    )
    assert card.revision_count == 2
    print(f"\nRevision count: {card.revision_count}")

    # Commit
    zettel = agent.commit_card()
    assert zettel.title == "Enterprise buyers prioritize audit trails over feature count"
    assert zettel.is_approved
    assert not agent.has_active_card
    print(f'\nCommitted: "{zettel.title}" (ID: {zettel.id}) -> {len(zettel.links)} links')

    # Verify it's in the store
    loaded = agent.get_zettel(zettel.id)
    assert loaded is not None
    assert loaded.title == zettel.title
    print("  Verified: zettel found in store\n")

    # --- 2. Discard: open -> discard ---
    print("=== Card Test 2: Open -> Discard ===\n")

    card2 = agent.open_card(
        title="Temporary thought about pricing",
        body="Maybe we should try a usage-based model instead of per-seat.",
        tags=["pricing"],
        trigger="agent",
        trigger_reason="insight_detected",
    )
    assert card2.card_number == 2
    print(f"Card opened: #{card2.card_number}")

    agent.discard_card()
    assert not agent.has_active_card
    print("Card discarded. Nothing saved.")

    # Verify nothing was persisted
    zettels = agent.list_zettels()
    assert len(zettels) == 1  # Only the one from test 1
    print("  Verified: no new zettel in store\n")

    # --- 3. Reframe: open -> reframe -> commit ---
    print("=== Card Test 3: Open -> Reframe -> Commit ===\n")

    card3 = agent.open_card(
        title="Users want local-first architecture",
        body="Users expressed preference for keeping data on their machines.",
        tags=["architecture", "user-preference"],
        trigger="user",
        trigger_reason="user_request",
    )
    print(f"Card opened: #{card3.card_number}")

    # Reframe the entire card
    agent.reframe_card(
        new_title="Enterprise PMs demand data sovereignty",
        new_body="Enterprise product managers in regulated sectors require that all "
                 "agent-generated knowledge stays on their infrastructure. This isn't "
                 "a preference — it's a procurement requirement.",
        new_tags=["enterprise", "data-sovereignty", "procurement"],
        rationale="User asked to frame around enterprise procurement, not general preference",
    )
    print("\nAfter reframe:")
    print(agent.render_card())

    zettel3 = agent.commit_card()
    assert zettel3.title == "Enterprise PMs demand data sovereignty"
    print(f'Committed: "{zettel3.title}" (ID: {zettel3.id})\n')

    # --- 4. One-at-a-time enforcement ---
    print("=== Card Test 4: One-at-a-time ===\n")

    agent.open_card(
        title="Test card",
        body="Testing one-at-a-time constraint.",
        trigger="user",
        trigger_reason="test",
    )

    error_caught = False
    try:
        agent.open_card(
            title="Second card",
            body="This should fail.",
            trigger="user",
            trigger_reason="test",
        )
    except ValueError as e:
        error_caught = True
        print(f"  Correctly raised ValueError: {e}")

    assert error_caught
    agent.discard_card()
    print("  Constraint enforced correctly\n")

    # --- 5. Trigger detection ---
    print("=== Card Test 5: Trigger Detection ===\n")

    from .triggers import TriggerDetector

    detector = agent.triggers

    assert detector.is_user_trigger("save this for later")
    assert detector.is_user_trigger("Note this down")
    assert detector.is_user_trigger("remember this insight")
    assert detector.is_user_trigger("/card")
    assert not detector.is_user_trigger("let's discuss the architecture")
    assert not detector.is_user_trigger("what should we do next?")
    print("  User trigger detection: all assertions passed")

    signals = agent.check_triggers("We decided to use local-first architecture.", 10)
    checkpoint_found = any(s.trigger_type == "checkpoint" for s in signals)
    insight_found = any(s.trigger_type == "insight" for s in signals)
    assert checkpoint_found  # message_count=10 is a multiple of 5
    print(f"  Trigger signals at message 10: {len(signals)} found")
    print(f"    Checkpoint: {checkpoint_found}, Insight: {insight_found}")

    # --- 6. Session stats ---
    print("\n=== Card Test 6: Session Stats ===\n")

    stats = agent.negotiation.session_stats
    print(f"  Total opened: {stats['total_opened']}")
    print(f"  Committed:    {stats['committed']}")
    print(f"  Discarded:    {stats['discarded']}")
    print(f"  Active:       {stats['active']}")
    assert stats["total_opened"] == 5
    assert stats["committed"] == 2
    assert stats["discarded"] == 2
    assert not stats["active"]

    # Cleanup
    shutil.rmtree(root, ignore_errors=True)
    print("\n=== All card tests passed ===")


if __name__ == "__main__":
    test_full_workflow()
    print("\n" + "=" * 60 + "\n")
    test_memory_card_lifecycle()
