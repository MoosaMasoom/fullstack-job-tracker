"""SQLite data layer for job applications (Python standard library only).

All SQL is parameterised. This module is deliberately framework-free so the
domain logic can be unit-tested without starting an HTTP server — the same
separation a FastAPI service would get from routers / services / models.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

STATUSES = ("wishlist", "applied", "screening", "interview", "offer", "rejected", "withdrawn")
# Statuses that mean the employer responded in some way.
RESPONDED_STATUSES = ("screening", "interview", "offer", "rejected")
# Statuses counted as "submitted" for the response-rate denominator.
SUBMITTED_STATUSES = ("applied", "screening", "interview", "offer", "rejected")

EDITABLE_FIELDS = (
    "company", "role", "location", "status", "applied_date",
    "salary_min", "salary_max", "source", "url", "notes",
    "contact", "interview_date",
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS applications (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    company        TEXT    NOT NULL,
    role           TEXT    NOT NULL,
    location       TEXT    NOT NULL DEFAULT '',
    status         TEXT    NOT NULL DEFAULT 'applied'
                   CHECK (status IN ('wishlist','applied','screening','interview','offer','rejected','withdrawn')),
    applied_date   TEXT    NOT NULL DEFAULT '',
    salary_min     INTEGER,
    salary_max     INTEGER,
    source         TEXT    NOT NULL DEFAULT '',
    url            TEXT    NOT NULL DEFAULT '',
    notes          TEXT    NOT NULL DEFAULT '',
    contact        TEXT    NOT NULL DEFAULT '',
    interview_date TEXT    NOT NULL DEFAULT '',
    created_at     TEXT    NOT NULL,
    updated_at     TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_applications_status  ON applications(status);
CREATE INDEX IF NOT EXISTS idx_applications_company ON applications(company);
"""


class ValidationError(ValueError):
    """Raised when caller-supplied application data is invalid (-> HTTP 400)."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def validate(payload: dict, *, partial: bool = False) -> dict:
    """Validate and clean an application payload. Returns only editable fields."""
    if not isinstance(payload, dict):
        raise ValidationError("request body must be a JSON object")
    unknown = set(payload) - set(EDITABLE_FIELDS)
    if unknown:
        raise ValidationError(f"unknown field(s): {', '.join(sorted(unknown))}")
    cleaned: dict = {}
    for field in EDITABLE_FIELDS:
        if field not in payload:
            continue
        value = payload[field]
        if field in ("salary_min", "salary_max"):
            if value in (None, ""):
                cleaned[field] = None
            elif isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValidationError(f"{field} must be a non-negative integer or null")
            else:
                cleaned[field] = value
        elif field == "status":
            if value not in STATUSES:
                raise ValidationError(f"status must be one of: {', '.join(STATUSES)}")
            cleaned[field] = value
        else:
            if not isinstance(value, str):
                raise ValidationError(f"{field} must be a string")
            cleaned[field] = value.strip()
    if not partial:
        for required in ("company", "role"):
            if not cleaned.get(required):
                raise ValidationError(f"{required} is required")
    else:
        for required in ("company", "role"):
            if required in cleaned and not cleaned[required]:
                raise ValidationError(f"{required} must not be empty")
    lo, hi = cleaned.get("salary_min"), cleaned.get("salary_max")
    if lo is not None and hi is not None and lo > hi:
        raise ValidationError("salary_min must not exceed salary_max")
    for date_field in ("applied_date", "interview_date"):
        value = cleaned.get(date_field, "")
        if value:
            try:
                datetime.strptime(value, "%Y-%m-%d")
            except ValueError:
                raise ValidationError(f"{date_field} must be YYYY-MM-DD") from None
    return cleaned


class JobStore:
    """CRUD + search + dashboard stats over a SQLite database file (or :memory:)."""

    def __init__(self, db_path: str | Path = "jobs.sqlite3"):
        self.db_path = str(db_path)
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(SCHEMA)
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    # -- CRUD -------------------------------------------------------------
    def create(self, payload: dict) -> dict:
        data = validate(payload)
        now = _now()
        columns = list(data) + ["created_at", "updated_at"]
        placeholders = ", ".join("?" for _ in columns)
        cur = self._conn.execute(
            f"INSERT INTO applications ({', '.join(columns)}) VALUES ({placeholders})",
            [data.get(c) for c in data] + [now, now],
        )
        self._conn.commit()
        return self.get(cur.lastrowid)

    def get(self, app_id: int) -> dict | None:
        row = self._conn.execute(
            "SELECT * FROM applications WHERE id = ?", (app_id,)
        ).fetchone()
        return dict(row) if row else None

    def update(self, app_id: int, payload: dict) -> dict | None:
        if self.get(app_id) is None:
            return None
        data = validate(payload, partial=True)
        if not data:
            raise ValidationError("no fields to update")
        # Cross-check salary range against stored values when only one side changes.
        merged = {**self.get(app_id), **data}
        validate({k: merged[k] for k in EDITABLE_FIELDS if merged.get(k) not in (None, "") or k in ("salary_min", "salary_max")})
        assignments = ", ".join(f"{k} = ?" for k in data)
        self._conn.execute(
            f"UPDATE applications SET {assignments}, updated_at = ? WHERE id = ?",
            [*data.values(), _now(), app_id],
        )
        self._conn.commit()
        return self.get(app_id)

    def delete(self, app_id: int) -> bool:
        cur = self._conn.execute("DELETE FROM applications WHERE id = ?", (app_id,))
        self._conn.commit()
        return cur.rowcount > 0

    # -- Search / filter ----------------------------------------------------
    def list(self, *, q: str = "", status: str = "", company: str = "") -> list[dict]:
        """List applications, newest applied first.

        q:       free-text match on company, role, location, notes (case-insensitive)
        status:  exact status filter (must be a valid status)
        company: substring match on company (case-insensitive)
        """
        clauses, params = [], []
        if status:
            if status not in STATUSES:
                raise ValidationError(f"status must be one of: {', '.join(STATUSES)}")
            clauses.append("status = ?")
            params.append(status)
        if company:
            clauses.append("LOWER(company) LIKE ?")
            params.append(f"%{company.lower()}%")
        if q:
            clauses.append(
                "(LOWER(company) LIKE ? OR LOWER(role) LIKE ? "
                "OR LOWER(location) LIKE ? OR LOWER(notes) LIKE ?)"
            )
            needle = f"%{q.lower()}%"
            params.extend([needle] * 4)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        rows = self._conn.execute(
            f"SELECT * FROM applications {where} "
            "ORDER BY (applied_date = '') ASC, applied_date DESC, id DESC",
            params,
        ).fetchall()
        return [dict(r) for r in rows]

    # -- Dashboard stats ------------------------------------------------------
    def stats(self) -> dict:
        """Dashboard numbers.

        response_rate = applications the employer responded to
        (screening/interview/offer/rejected) / applications submitted
        (everything except wishlist/withdrawn). 0.0 when nothing submitted.
        interviews = applications at interview/offer stage or with an
        interview_date recorded.
        """
        counts = {s: 0 for s in STATUSES}
        for row in self._conn.execute(
            "SELECT status, COUNT(*) AS n FROM applications GROUP BY status"
        ):
            counts[row["status"]] = row["n"]
        total = sum(counts.values())
        submitted = sum(counts[s] for s in SUBMITTED_STATUSES)
        responded = sum(counts[s] for s in RESPONDED_STATUSES)
        interviews = self._conn.execute(
            "SELECT COUNT(*) AS n FROM applications "
            "WHERE status IN ('interview', 'offer') OR interview_date != ''"
        ).fetchone()["n"]
        return {
            "total": total,
            "by_status": counts,
            "submitted": submitted,
            "responded": responded,
            "response_rate": round(responded / submitted, 4) if submitted else 0.0,
            "interviews": interviews,
            "offers": counts["offer"],
        }
