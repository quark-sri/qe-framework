"""SPEC-207: route a support ticket with a model.

The model is a function that takes a prompt and returns text. The product passes its own model
client. Tests pass a stub or replay recorded outputs, so they need no model access.
"""
from dataclasses import dataclass
from pathlib import Path

CATEGORIES = ("billing", "delivery", "account", "other")
PROMPT_FILE = Path(__file__).resolve().parent.parent / "prompts" / "route_ticket.txt"


@dataclass(frozen=True)
class Route:
    category: str
    needs_review: bool


def build_prompt(ticket, template=None):
    template = PROMPT_FILE.read_text(encoding="utf-8") if template is None else template
    return template.replace("{ticket}", ticket)


def route_ticket(ticket, model):
    answer = model(build_prompt(ticket)).strip().lower().rstrip(".")
    if answer in CATEGORIES:
        return Route(answer, needs_review=False)
    return Route("other", needs_review=True)  # AC3: anything else goes to a human
