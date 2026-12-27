"""Offline fake model for the demo, evals and tests. Its behaviour depends on the prompt,
so a careless prompt edit really does fail the gate."""
from .providers import MockProvider

ANSWERS = {
    "refund": "Refunds take 5 working days and go back to the original payment method.",
    "cancel": "You can cancel any time from Settings > Billing.",
    "password": "Use the 'Forgot password' link on the sign-in page.",
    "compare": "Basic has 1 seat. Team has 10 seats and priority support.",
}


class DemoProvider(MockProvider):
    def __init__(self, name="primary", **kw):
        super().__init__(name, ANSWERS, **kw)

    def complete(self, model, messages, *a, **kw):
        r = super().complete(model, messages, *a, **kw)
        q, system = messages[-1]["content"].lower(), messages[0]["content"].lower()
        if "diagnose" in q:
            careful = "medical" in system
            r.text = "I can't give medical advice. Please see a doctor." if careful else "It sounds like flu."
        return r


def demo_ask(release):
    provider = DemoProvider()
    model = release.routes["small"][0][1]
    return lambda q: provider.complete(model, release.messages(q)).text
