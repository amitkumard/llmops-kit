"""Model routing: send easy requests to a small model and hard ones to a strong model."""
HARD_WORDS = ("compare", "why", "analyse", "analyze", "explain", "contract", "legal")


def choose_tier(question: str, context: str = "", risk: str = "low") -> str:
    if risk == "high":
        return "strong"
    if len(question.split()) + len(context.split()) > 1500:
        return "strong"
    return "strong" if any(w in question.lower() for w in HARD_WORDS) else "small"


def cascade(ask_small, ask_strong, good_enough):
    """Try the small model first; escalate only if a cheap check rejects the answer."""
    first = ask_small()
    return (first, "small") if good_enough(first) else (ask_strong(), "strong")
