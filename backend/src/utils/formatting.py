"""Numbers in sentences shown to the user."""


def format_share(p: float) -> str:
    """
    A probability or share as a percentage: whole numbers where they say enough, more digits near
    0% and 100%, so that a small but real chance never reads as "0%" (or a near certainty as "100%").
    """
    pct = p * 100
    edge = min(pct, 100 - pct)
    if edge < 1e-7:
        return f"{pct:.0f}%"
    if edge < 0.01:
        return "less than 0.01%" if pct < 50 else "more than 99.99%"
    digits = 0 if edge >= 1.95 else 1 if edge >= 0.195 else 2
    text = f"{pct:.{digits}f}"
    return f"{text.rstrip('0').rstrip('.') if digits else text}%"
