"""Verifies AC-1, AC-2 of specs/NUTRI-17.md (NFR-13): the migration history is one unambiguous
line that reaches the current models.

`test_schema.py` already proves `alembic upgrade head` builds the schema and `alembic check`
finds no drift. What it does not check is the shape of the history itself — and a branched
history is exactly the failure that only shows up when a deployment runs `upgrade head` and
Alembic asks which head.
"""

from pathlib import Path

import pytest
from alembic.script import ScriptDirectory

BACKEND = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def scripts() -> ScriptDirectory:
    from alembic.config import Config

    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "alembic"))
    return ScriptDirectory.from_config(cfg)


def test_the_history_has_exactly_one_head(scripts):
    """AC-2, NFR-13: two heads make `alembic upgrade head` ambiguous and a deployment a
    coin flip. This is the check that catches a bad merge before it reaches a server."""
    heads = scripts.get_heads()
    assert len(heads) == 1, f"expected one head, found {heads}"


def test_the_history_is_linear(scripts):
    """Every revision has at most one parent, so the schema has one past, not several."""
    branched = [
        revision.revision
        for revision in scripts.walk_revisions()
        if isinstance(revision.down_revision, tuple) and len(revision.down_revision) > 1
    ]
    assert branched == [], f"merge revisions found: {branched}"


def test_every_revision_is_reachable_from_the_base(scripts):
    """A revision nobody points at is a migration that will never run."""
    walked = {revision.revision for revision in scripts.walk_revisions()}
    on_disk = {
        revision.revision
        for revision in scripts.get_revisions(scripts.get_heads())
        for revision in scripts.iterate_revisions(revision.revision, "base")
    }
    assert walked == on_disk, walked.symmetric_difference(on_disk)


def test_every_revision_has_a_docstring_naming_its_work_package(scripts):
    """NFR-13: the history is documentation. A migration should say what it was for."""
    undocumented = []
    for revision in scripts.walk_revisions():
        source = Path(revision.path).read_text()
        if not revision.doc or revision.doc.strip() in ("", "empty message"):
            undocumented.append(revision.revision)
        elif "NUTRI-" not in source and "WP" not in source:
            undocumented.append(revision.revision)
    assert undocumented == [], undocumented


def test_every_revision_can_be_downgraded(scripts):
    """A migration with no `downgrade` is a one-way door; rolling a bad deploy back then means
    restoring a backup. See docs/DEPLOYMENT.md, roll back."""
    one_way = []
    for revision in scripts.walk_revisions():
        source = Path(revision.path).read_text()
        body = source[source.index("def downgrade") :] if "def downgrade" in source else ""
        if not body or body.strip().endswith("pass"):
            one_way.append(revision.revision)
    assert one_way == [], one_way
