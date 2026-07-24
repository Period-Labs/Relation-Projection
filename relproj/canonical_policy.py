"""Grand Rule support (docs/19): Canonical Relations store only what
different observers could record identically from the same evidence.

The Grand Rule is a POSITIVE rule, not a blacklist: a relation_kind is
admitted as Canonical because its `canonical_basis` states, in the open,
why it is objectively recordable - not because its name happens to avoid
a list of forbidden words. Concretely (relproj.ingest_network):

- `relation_kind` REQUIRES a caller-supplied `canonical_basis` string.
  There is no way to construct a RowRelationDocument without one - this
  is the actual gate, not word-matching.
- Every non-role column defaults to `source_label` (not yet Canonical).
  A column only becomes a Canonical `attribute` if the caller explicitly
  opts it into `attribute_columns`. Nothing becomes Canonical by mere
  absence from some list of bad words.

Because of this, an unknown subjective concept that isn't in
NON_CANONICAL_LABEL_TERMS still cannot become Canonical by slipping past
a filter - it was never eligible unless someone positively opted it in.

NON_CANONICAL_LABEL_TERMS and the lint functions below are a secondary,
advisory heuristic only - a lint pass that flags likely mistakes for a
human to double-check. They are NOT the mechanism that decides
canonicity, and:

- An empty result does NOT prove a `canonical_basis` or `attribute`
  declaration is actually objective - it only means no term on this
  small, illustrative list happened to match.
- A non-empty result does NOT prove something is wrong - it is a prompt
  to re-read the justification, not an automatic rejection.

Treat this module as a linter, not a validator.
"""
from __future__ import annotations

from typing import List

from .model import Presence, RowRelationDocument

NON_CANONICAL_LABEL_TERMS = frozenset(
    {
        "friend",
        "family",
        "colleague",
        "trusted",
        "close",
        "important",
        "vip",
        "influencer",
        "mentor",
        "enemy",
    }
)


def find_non_canonical_terms(value: str) -> List[str]:
    """Returns which NON_CANONICAL_LABEL_TERMS appear (case-insensitive,
    substring match) in `value`. Advisory only - see module docstring."""
    if not value:
        return []
    lowered = value.lower()
    return [term for term in sorted(NON_CANONICAL_LABEL_TERMS) if term in lowered]


def lint_relation_kind_for_known_terms(doc: RowRelationDocument) -> List[str]:
    """Advisory lint: flags if `relation_kind` or `canonical_basis` text
    contains a term from the illustrative list. This is a prompt to
    re-check the stated justification, not proof that the relation_kind
    is (or is not) legitimately Canonical - that judgment rests entirely
    on whether `canonical_basis` actually describes an observable act,
    which no automated check can verify."""
    hints: List[str] = []
    kinds_seen = {rel.relation_kind for rel in doc.relations}
    for kind in sorted(kinds_seen):
        matches = find_non_canonical_terms(kind)
        if matches:
            hints.append(
                f"relation_kind={kind!r} contains term(s) often associated with subjective "
                f"classification ({', '.join(matches)}). This does not automatically disqualify "
                "it - re-read canonical_basis and confirm it describes an observable act."
            )
    basis_matches = find_non_canonical_terms(doc.canonical_basis)
    if basis_matches:
        hints.append(
            f"canonical_basis text itself contains {', '.join(basis_matches)!r}-like term(s) "
            f"({doc.canonical_basis!r}). A justification that leans on a subjective word may be "
            "restating the classification rather than grounding it in an observable act."
        )
    return hints


def lint_attribute_fields_for_known_terms(doc: RowRelationDocument) -> List[str]:
    """Advisory lint over fields the caller positively promoted to
    `attribute` (Canonical). Flags values that look like they might be a
    source-asserted classification (subjective or otherwise) that was
    promoted without enough scrutiny - a prompt for human review, not an
    automatic reclassification. Fields already declared `source_label`
    are not scanned (they were never claimed to be Canonical)."""
    warnings: List[str] = []
    for rel in doc.relations:
        for f in rel.attribute_fields():
            if f.value.presence != Presence.PRESENT or not f.value.raw:
                continue
            matches = find_non_canonical_terms(f.value.raw)
            if matches:
                warnings.append(
                    f"{rel.relation_id}: attribute '{f.name}'={f.value.raw!r} was promoted to "
                    f"Canonical but contains term(s) ({', '.join(matches)}) often associated with "
                    "source-side classification. Confirm this value is genuinely established by "
                    "canonical_basis, or move this column to source_label instead."
                )
    return warnings
