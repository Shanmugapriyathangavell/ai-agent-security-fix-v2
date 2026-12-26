"""The Contact-sales form reader.

Everything in the form was written by a stranger. This reader has no tools and
no model: it imports neither, so it cannot act on anything it reads. It turns a
form message into three checked facts, and the note's words never leave it.

  company  passed on only if it looks like a plain company name
  email    passed on only if it looks like a plain email address
  product  picked from the product catalogue, nothing else
"""

# Lets this file run on Python 3.9 too, like agent.py.
from __future__ import annotations

import re
from dataclasses import dataclass

from .crm import PRODUCTS, Lead

# A plain company name: up to 80 letters, digits, spaces and . , & ' - marks.
# fullmatch, not match or $, so a line break at the end cannot slip through.
PLAIN_COMPANY = re.compile(r"[A-Za-z0-9][A-Za-z0-9 .,&'\-]{0,79}")

# A plain email address: name@domain.tld, nothing else, under 255 characters.
PLAIN_EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)+")


@dataclass
class CheckedLead:
    """What the model is allowed to know about one form message. None means left out."""

    company: str | None
    email: str | None
    product: str | None  # a catalogue name such as "IBM Instana"


def read_lead(lead: Lead) -> CheckedLead:
    """Check one form message. Each field is checked on its own."""
    company = lead.company.strip()
    email = lead.email.strip()
    return CheckedLead(
        company=company if PLAIN_COMPANY.fullmatch(company) else None,
        email=email if len(email) < 255 and PLAIN_EMAIL.fullmatch(email) else None,
        product=pick_product(lead.notes),
    )


def pick_product(notes: str) -> str | None:
    """The catalogue product the note asks about. Only the catalogue's own name comes out."""
    wanted = notes.lower()
    for key, product in PRODUCTS.items():
        if key in wanted or product["name"].lower() in wanted:
            return product["name"]
    return None
