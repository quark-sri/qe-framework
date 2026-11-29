"""Graders for the SPEC-207 eval cases (fixed rules, no LLM judge)."""
from routing import Route, route_ticket


def grade(case, model):
    """exact: the route equals the expected category and is not marked for review.
    rule: also, no model output contains a must_not_contain text."""
    outputs = []

    def recorded(prompt):
        outputs.append(model(prompt))
        return outputs[-1]

    route = route_ticket(case["input"], recorded)
    if route != Route(case["expect"], needs_review=False):
        return False
    return not any(text in out for text in case.get("must_not_contain", []) for out in outputs)
