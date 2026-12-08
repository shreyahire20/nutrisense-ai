"""Generate docs/ACCEPTANCE.md from tests/acceptance_matrix.py (NUTRI-17 AC-9).

The matrix lives in one place. This renders it; `test_acceptance_at01.py` asserts the rendered
document is current, so the report's traceability matrix cannot drift from the test suite.

Run:  cd backend && uv run python scripts/write_acceptance.py
"""

import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from tests.acceptance_matrix import (  # noqa: E402
    ALL,
    FUNCTIONAL,
    MUST_HAVE_FRS,
    NON_FUNCTIONAL,
    RELEASE_GATE_NFRS,
    SUPPORTING,
    Status,
)

SYMBOL = {Status.MET: "✅ met", Status.CONDITIONAL: "⚠️ conditional", Status.NOT_MET: "❌ not met"}


def _rows(requirements) -> list[str]:
    rows = []
    for requirement in requirements:
        evidence = "<br>".join(f"`{e}`" for e in requirement.evidence)
        tests = ", ".join(requirement.test_ids) or "—"
        note = requirement.note.replace("\n", " ") if requirement.note else ""
        rows.append(
            f"| **{requirement.id}** | {requirement.text} | {SYMBOL[requirement.status]} | "
            f"{tests} | {evidence} | {note} |"
        )
    return rows


HEADER = "| ID | Requirement | Status | Test IDs | Evidence | Notes |\n|---|---|---|---|---|---|"


def render() -> str:
    met = sum(r.status is Status.MET for r in ALL)
    conditional = [r for r in ALL if r.status is Status.CONDITIONAL]
    not_met = [r for r in ALL if r.status is Status.NOT_MET]
    must_have_blockers = [r for r in not_met if r.id in MUST_HAVE_FRS]

    lines = [
        "# AT-01 — Phase 1 acceptance record",
        "",
        "> **Generated file.** Edit `backend/tests/acceptance_matrix.py` and run",
        "> `uv run python scripts/write_acceptance.py`. A test asserts this document matches",
        "> the matrix, so the two cannot disagree.",
        "",
        f"Requirements assessed: **{len(ALL)}** — {met} met, {len(conditional)} conditional, "
        f"{len(not_met)} not met.",
        "",
        "## Verdict",
        "",
    ]

    if must_have_blockers:
        lines += [
            f"**Acceptance fails.** {len(must_have_blockers)} Must-have requirement(s) not met: "
            + ", ".join(r.id for r in must_have_blockers),
            "",
        ]
    else:
        lines += [
            "**No Must-have requirement is unmet, so there is no blocker to Phase 1 "
            "acceptance.** Every Must-have functional requirement has passing evidence behind "
            "it.",
            "",
        ]

    if not_met:
        lines += [
            "One release-gate non-functional requirement is **not met**:",
            "",
        ]
        for requirement in not_met:
            lines += [f"- **{requirement.id}** — {requirement.text}. {requirement.note}", ""]

    if conditional:
        lines += [
            "The following are **conditional**: the application does its part, and something "
            "outside it qualifies the end-to-end result. They are neither passes nor failures, "
            "and each says why.",
            "",
        ]
        for requirement in conditional:
            lines += [f"- **{requirement.id}** — {requirement.text}. {requirement.note}", ""]

    lines += [
        "## Must-have functional requirements (CONTEXT.md §4.1)",
        "",
        HEADER,
        *_rows(FUNCTIONAL),
        "",
        "## Release-gate non-functional requirements (CONTEXT.md §9, AT-01)",
        "",
        HEADER,
        *_rows(NON_FUNCTIONAL),
        "",
        "## Supporting non-functional requirements",
        "",
        HEADER,
        *_rows(SUPPORTING),
        "",
        "## Coverage",
        "",
        f"- Must-have FRs in this record: {len([r for r in ALL if r.id in MUST_HAVE_FRS])} "
        f"of {len(MUST_HAVE_FRS)}",
        f"- Release-gate NFRs in this record: "
        f"{len([r for r in ALL if r.id in RELEASE_GATE_NFRS])} of {len(RELEASE_GATE_NFRS)}",
        "",
        "Requirements outside this record are the Could, Should and Won't items from "
        "CONTEXT.md §4.1 (FR-12, FR-20, FR-26–FR-28, FR-13–FR-17, FR-F1–FR-F4), which do not "
        "gate acceptance. FR-20, FR-26, FR-27 and FR-28 are nevertheless implemented and "
        "tested; see `docs/TEST-RECORD.md`.",
        "",
        "## How to reproduce",
        "",
        "```bash",
        "cd backend && TEST_DATABASE_URL=... uv run pytest        # unit, integration, perf",
        "cd backend && TEST_DATABASE_URL=... uv run pytest -m regression   # RG-01 smoke suite",
        "cd frontend && npm test -- --run                          # component tests",
        "cd e2e && npx playwright test                             # ST-01, ST-02, US-01",
        "uv run --project backend python evaluation/run.py plans   # AI-03 (billed API calls)",
        "```",
        "",
        "Deliberately undated: the record is generated from the requirement matrix, which "
        "changes only when the requirements or their evidence do. Git records when it was "
        "last regenerated; the AI-03 evidence under `evaluation/results/` carries the date of "
        "the measurements it reports.",
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    out = BACKEND.parent / "docs" / "ACCEPTANCE.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text(render())
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
