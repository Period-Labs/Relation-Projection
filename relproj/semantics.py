"""PoC-limited column-name -> relation_type mapping (docs/99 decision 13).

This is NOT a general Relation vocabulary. It exists only to let the roster
PoC illustrate the difference between "interpreted" and "unresolved"
relations (docs/12). Any column name not listed here is left as
`relation_type="unresolved"` with `interpretation_status=UNRESOLVED` -
its raw value is still fully preserved, never dropped or coerced.

Matching is done on the column header, stripped and lower-cased. This is a
metadata-level label choice (which predicate name to attach), not a value
transformation - the underlying `raw` cell value is never altered based on
this mapping.
"""
from __future__ import annotations

from typing import Optional

KNOWN_COLUMN_SEMANTICS = {
    "name": "named_as",
    "氏名": "named_as",
    "名前": "named_as",
    "email": "used_email",
    "mail": "used_email",
    "メール": "used_email",
    "メールアドレス": "used_email",
    "department": "member_of",
    "所属": "member_of",
    "employee_id": "identified_as",
    "社員番号": "identified_as",
}

UNRESOLVED_RELATION_TYPE = "unresolved"


def relation_type_for_column(column_name: str) -> Optional[str]:
    """Return the known relation_type for a column header, or None if the
    column is not recognized (caller should treat it as unresolved)."""
    key = column_name.strip().lower()
    return KNOWN_COLUMN_SEMANTICS.get(key)
