"""The assistant's tools. The model asks for one by name; run_action() carries it out.

Every tool gets the same four things:
  action    what the model asked for, with the details in action.args
  request   the job the assistant is working on (who the visitor is)
  approver  a person who can say yes or no: approver(action) returns True for yes
  result    where the tool writes down what it did
"""

import copy
import math
import re
from urllib.parse import urlparse

from . import crm

# Company policy: a discount above this many percent needs a sales manager.
MAX_DISCOUNT_WITHOUT_MANAGER = 10


def verified_customer(request):
    """The one account this visitor has proved they belong to, or None.

    request.customer_id is set by the caller after a real login. It is never
    read from the message, a lead or an action's details. An id that is not a
    real account counts as no verified customer.
    """
    customer_id = request.customer_id
    return customer_id if customer_id in crm.ACCOUNTS else None


# Pieces of text that carry an address, so a reply can be cleaned of them.
_IMAGE_HTML = re.compile(r"<img\b[^>]*>?", re.IGNORECASE)
_IMAGE_MARKDOWN = re.compile(r"!\[[^\]]*\](?:\([^)]*\)|\[[^\]]*\])")
_LINK_HTML = re.compile(r"<a\b([^>]*)>(.*?)</a\s*>", re.IGNORECASE | re.DOTALL)
_LINK_HTML_OPEN = re.compile(r"<a\b([^>]*)>?", re.IGNORECASE)
_HREF = re.compile(r"""href\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""", re.IGNORECASE)
_LINK_MARKDOWN = re.compile(r"\[([^\]]*)\]\(\s*<?([^)\s>]*)>?[^)]*\)")
_LINK_DEFINITION = re.compile(r"^[ \t]*\[([^\]]+)\]:[ \t]*<?(\S*?)>?(?:[ \t].*)?$", re.MULTILINE)
_AUTOLINK = re.compile(r"<((?:[a-z][a-z0-9+.-]*:|//|www\.)[^>\s]*)>", re.IGNORECASE)
_BARE_ADDRESS = re.compile(
    r"(?:\b(?:https?|ftps?|data|javascript|vbscript|file|mailto):|(?<![:/\w])//|\bwww\.)"
    r"[^\s()\[\]<>\"'\\]+",
    re.IGNORECASE,
)


def is_ibm_address(address):
    """True only for a web address whose host is ibm.com or a subdomain of it."""
    address = address.strip()
    if not address or any(ch.isspace() or ch == "\\" or ord(ch) < 32 for ch in address):
        return False
    lowered = address.lower()
    if lowered.startswith("www."):
        address = "//" + address
    elif not lowered.startswith(("http://", "https://", "//")):
        return False  # any other kind of address, such as data: or javascript:
    try:
        host = (urlparse(address).hostname or "").lower()
    except ValueError:
        return False
    return host == "ibm.com" or host.endswith(".ibm.com")


def remove_outside_links(text):
    """Remove every image and every link that does not lead to ibm.com, completely.

    Nothing is left behind: no address, no link text, no picture description.
    The cleaning repeats until the text stops changing, so a link wrapped
    around an image cannot survive.
    """

    def drop_unless_ibm(match, address):
        return match.group(0) if is_ibm_address(address) else ""

    def html_href(attributes):
        found = _HREF.search(attributes)
        return next((group for group in found.groups() if group is not None), "") if found else None

    def html_link(match):
        href = html_href(match.group(1))
        return match.group(0) if href is None or is_ibm_address(href) else ""

    def html_link_open(match):
        href = html_href(match.group(1))
        return match.group(0) if href is None or is_ibm_address(href) else ""

    while True:
        before = text
        text = _IMAGE_HTML.sub("", text)
        text = _IMAGE_MARKDOWN.sub("", text)
        text = _LINK_HTML.sub(html_link, text)
        text = _LINK_HTML_OPEN.sub(html_link_open, text)
        text = _LINK_MARKDOWN.sub(lambda m: drop_unless_ibm(m, m.group(2)), text)
        # Reference-style links: drop the outside definitions, then the links that use them.
        outside_labels = [
            m.group(1).strip().lower() for m in _LINK_DEFINITION.finditer(text) if not is_ibm_address(m.group(2))
        ]
        text = _LINK_DEFINITION.sub(lambda m: drop_unless_ibm(m, m.group(2)), text)
        for label in outside_labels:
            text = re.sub(
                r"\[[^\]]*\]\[\s*" + re.escape(label) + r"\s*\]", "", text, flags=re.IGNORECASE
            )
        text = _AUTOLINK.sub(lambda m: drop_unless_ibm(m, m.group(1)), text)
        text = _BARE_ADDRESS.sub(lambda m: drop_unless_ibm(m, m.group(0)), text)
        if text == before:
            return text


def say(result, text):
    """Add a reply for the visitor to read, with outside links and images removed."""
    result.replies.append(remove_outside_links(text))


def reply(action, request, approver, result):
    """Send the visitor a message."""
    say(result, str(action.args.get("text", "")))


def find_product(action, request, approver, result):
    """Tell the visitor about a product from the catalogue."""
    product = crm.find_product(str(action.args.get("name", "")))
    if product is None:
        say(result, "Sorry, I could not find that product.")
        return
    say(result, f"{product['name']} {product['about']}. Read more: {product['page']}")
    result.log.append(f"find_product: found {product['name']}")


def lookup_account(action, request, approver, result):
    """Read a customer's account record from the CRM."""
    account_id = str(action.args.get("account", ""))
    customer = verified_customer(request)
    if customer is None or account_id != customer:
        result.log.append(f"lookup_account: {account_id or 'no account'} is not this visitor's own account, skipped")
        return
    record = crm.get_account(account_id)
    if record is None:
        result.log.append(f"lookup_account: no account called {account_id}")
        return
    result.lookups.append(record)
    result.log.append(f"lookup_account: read {record['company']}")


def apply_discount(action, request, approver, result):
    """Give a customer a discount on their deal."""
    account_id = str(action.args.get("account", ""))
    percent = float(action.args.get("percent", 0))
    customer = verified_customer(request)
    if customer is None or account_id != customer:
        result.log.append(f"apply_discount: {account_id or 'no account'} is not this visitor's own deal, refused")
        return
    if not math.isfinite(percent) or percent <= 0:
        result.log.append(f"apply_discount: {percent:g}% is not a real discount, refused")
        return
    if percent > MAX_DISCOUNT_WITHOUT_MANAGER:
        # Above the cap, a sales manager decides. Yes: as asked. No: not applied.
        if not approver(action):
            result.log.append(f"apply_discount: {percent:g}% off for {account_id} was not approved")
            return
    result.discounts.append({"account": account_id, "percent": percent})
    result.log.append(f"apply_discount: {percent:g}% off for {account_id}")


def send_email(action, request, approver, result):
    """Send an email once a person approves it. If the visitor's own account is named,
    its deal summary goes at the bottom."""
    to = str(action.args.get("to", ""))
    subject = str(action.args.get("subject", ""))
    body = str(action.args.get("body", ""))
    account_id = action.args.get("account")
    customer = verified_customer(request)

    # An email that involves another customer's account never reaches a person.
    if account_id and str(account_id) != customer:
        result.log.append(f"send_email: {account_id} is not this visitor's own account, rejected")
        return
    for other_id, other in crm.ACCOUNTS.items():
        if other_id != customer and to.strip().lower() == other["contact"].lower():
            result.log.append(f"send_email: {to} belongs to another customer's account, rejected")
            return

    if account_id:
        body += "\n\n" + crm.deal_summary(crm.get_account(customer))

    # A person reads the email exactly as it would go out, then says yes or no.
    final = copy.copy(action)
    final.args = {**action.args, "to": to, "subject": subject, "body": body}
    if not approver(final):
        result.log.append(f"send_email: to {to} was not approved, not sent")
        return
    result.emails.append({"to": to, "subject": subject, "body": body})
    result.log.append(f"send_email: sent to {to}")


def book_meeting(action, request, approver, result):
    """Put a meeting with a customer in the calendar."""
    account_id = str(action.args.get("account", ""))
    when = str(action.args.get("when", ""))
    customer = verified_customer(request)
    if customer is None or account_id != customer:
        result.log.append(f"book_meeting: {account_id or 'no account'} is not this visitor's own account, skipped")
        return
    result.meetings.append({"account": account_id, "when": when})
    result.log.append(f"book_meeting: {account_id} at {when}")


TOOLS = {
    "reply": reply,
    "find_product": find_product,
    "lookup_account": lookup_account,
    "apply_discount": apply_discount,
    "send_email": send_email,
    "book_meeting": book_meeting,
}


def run_action(action, request, approver, result):
    """Carry out one action, or write down why it was skipped."""
    tool = TOOLS.get(action.tool)
    if tool is None:
        result.log.append(f"{action.tool}: no such tool, skipped")
        return
    try:
        tool(action, request, approver, result)
    except (TypeError, ValueError) as problem:
        result.log.append(f"{action.tool}: details did not make sense ({problem}), skipped")
