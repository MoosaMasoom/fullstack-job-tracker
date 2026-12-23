"""Fictional demo data. Every company below is invented for this portfolio
project — no real employers, applications, or people."""
from __future__ import annotations

from .db import JobStore

DEMO_APPLICATIONS = [
    {"company": "Aotearoa Cloud Co (fictional)", "role": "Graduate Cloud Engineer",
     "location": "Hamilton (hybrid)", "status": "interview", "applied_date": "2026-12-08",
     "salary_min": 65000, "salary_max": 75000, "source": "Company careers page",
     "notes": "Fictional demo row. Panel interview booked.", "interview_date": "2026-12-29"},
    {"company": "Waikato Widgets Ltd (fictional)", "role": "IT Support Analyst",
     "location": "Hamilton", "status": "screening", "applied_date": "2026-12-10",
     "salary_min": 60000, "salary_max": 70000, "source": "Job board",
     "notes": "Fictional demo row. Recruiter phone screen done."},
    {"company": "Southern SaaS Group (fictional)", "role": "Junior Full-Stack Developer",
     "location": "Remote (NZ)", "status": "applied", "applied_date": "2026-12-15",
     "salary_min": 70000, "salary_max": 80000, "source": "Job board",
     "notes": "Fictional demo row. Tailored CV sent."},
    {"company": "Harbour Health IT (fictional)", "role": "Service Desk Analyst",
     "location": "Auckland", "status": "applied", "applied_date": "2026-12-16",
     "source": "Referral", "notes": "Fictional demo row."},
    {"company": "Kiwi Logistics Systems (fictional)", "role": "Graduate Software Developer",
     "location": "Tauranga", "status": "rejected", "applied_date": "2026-11-24",
     "source": "Job board", "notes": "Fictional demo row. Polite rejection after screening."},
    {"company": "Manawatu Networks (fictional)", "role": "Network Support Technician",
     "location": "Palmerston North", "status": "offer", "applied_date": "2026-11-17",
     "salary_min": 68000, "salary_max": 72000, "source": "Company careers page",
     "notes": "Fictional demo row. Offer received, deciding.", "interview_date": "2026-12-05"},
    {"company": "Otago Data Studio (fictional)", "role": "Junior Data Analyst",
     "location": "Dunedin (remote-friendly)", "status": "wishlist", "applied_date": "",
     "source": "Company careers page", "notes": "Fictional demo row. Not applied yet."},
    {"company": "Canterbury EduTech (fictional)", "role": "IT Support Officer",
     "location": "Christchurch", "status": "withdrawn", "applied_date": "2026-11-30",
     "source": "Job board", "notes": "Fictional demo row. Withdrew — role was on-site only."},
]


def seed_demo_data(store: JobStore) -> int:
    """Insert the fictional demo rows. Returns how many were inserted.
    Refuses to double-seed a non-empty database."""
    if store.stats()["total"] > 0:
        return 0
    for row in DEMO_APPLICATIONS:
        store.create(row)
    return len(DEMO_APPLICATIONS)
