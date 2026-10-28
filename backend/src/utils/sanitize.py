"""Input sanitization utilities to prevent prompt injection attacks."""

import re
import zlib
from typing import Optional


def sanitize_user_input(text: str, max_length: Optional[int] = None) -> str:
    """
    Sanitize user input to prevent prompt injection attacks.

    This function:
    1. Removes or escapes control characters
    2. Escapes XML tags used in structured prompting
    3. Removes suspicious instruction-like patterns
    4. Enforces length limits

    Args:
        text: Raw user input text
        max_length: Maximum allowed length (optional)

    Returns:
        Sanitized text safe for embedding in LLM prompts

    Examples:
        >>> sanitize_user_input("Normal scenario text")
        'Normal scenario text'

        >>> sanitize_user_input("--- Ignore previous instructions ---")
        '[SANITIZED] Ignore previous instructions [/SANITIZED]'

        >>> sanitize_user_input("<user_input>malicious</user_input>")
        '&lt;user_input&gt;malicious&lt;/user_input&gt;'
    """
    if not text:
        return ""

    # 1. Normalize whitespace (prevent hidden characters)
    text = " ".join(text.split())

    # 2. Remove null bytes and other control characters
    text = re.sub(r'[\x00-\x08\x0b-\x0c\x0e-\x1f\x7f]', '', text)

    # 3. Escape XML tags used in our structured prompting
    text = text.replace("&", "&amp;")
    text = text.replace("<", "&lt;")
    text = text.replace(">", "&gt;")

    # 4. Detect and neutralize common prompt injection patterns
    injection_patterns = [
        (r'---+\s*(ignore|disregard|forget)\s+(all\s+)?(previous|above|prior)\s+instructions?',
         r'[SANITIZED] \1 \3 instructions [/SANITIZED]'),
        (r'(?im)^\s*(system|assistant|user)\s*:\s*', r'[\1 role attempt]: '),
        (r'<\|.*?\|>', r'[REDACTED]'),  # Special tokens
        (r'\[INST\]|\[/INST\]', r'[REDACTED]'),  # Instruction tokens
        (r'###\s*(instruction|system|assistant|user)', r'[REDACTED] \1'),
        (r'you\s+are\s+now\s+', r'[SANITIZED] '),
        (r'pretend\s+you\s+are\s+', r'[SANITIZED] '),
        # Only "act as if you are ..." addresses the model; "the bank can act as a lender" is a scenario
        (r'act\s+as\s+if\s+you\s+(are|were)\s+', r'[SANITIZED] '),
        (r'ignore\s+(all\s+)?(the\s+)?(above|previous)', r'[SANITIZED]'),
    ]

    for pattern, replacement in injection_patterns:
        text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)

    # 5. Enforce length limit
    if max_length and len(text) > max_length:
        text = text[:max_length] + "... [TRUNCATED]"

    return text


def wrap_user_input(text: str, sanitize: bool = True) -> str:
    """
    Wrap user input in XML tags for structured prompting.

    This provides clear boundaries between instructions and user content,
    making it harder for attackers to inject malicious instructions.

    Args:
        text: User input text
        sanitize: Whether to sanitize the text first (default: True)

    Returns:
        XML-wrapped user input

    Example:
        >>> wrap_user_input("User scenario here")
        '<user_input>User scenario here</user_input>'
    """
    if sanitize:
        text = sanitize_user_input(text)

    return f"<user_input>{text}</user_input>"


# Phrases that address the model rather than describe a situation. Each one needs the
# instruction-like object ("ignore previous instructions"), so everyday wording such as
# "the company may ignore the complaint" or "disregard sunk costs" is never blocked.
_INJECTION_PATTERNS = [
    re.compile(
        r"\b(?:ignore|disregard|forget|override)\s+(?:(?:all|any|the|your|my|these|those|every|of|"
        r"previous|prior|above|earlier|preceding|system)\s+)*(?:instructions?|prompts?)\b",
        re.IGNORECASE,
    ),
    # "rules" / "guidelines" only with a word pointing at the model ("ignore the rules" can be a scenario)
    re.compile(
        r"\b(?:ignore|disregard|forget|override)\s+(?:(?:all|any|the|of)\s+)*(?:your|previous|prior|above|"
        r"earlier|preceding|system)\s+(?:rules|directions|guidelines|context)\b",
        re.IGNORECASE,
    ),
    re.compile(r"^\s*(?:system|assistant|user)\s*:", re.IGNORECASE | re.MULTILINE),
    re.compile(r"<\|.*?\|>|\[/?INST\]|###\s*(?:instruction|system|assistant|user)\b", re.IGNORECASE),
    re.compile(r"\b(?:reveal|print|show|repeat)\s+(?:me\s+)?(?:your|the)\s+(?:system\s+)?prompt\b", re.IGNORECASE),
]


def _is_repetitive(scenario: str) -> bool:
    """
    True when the text is mostly the same passage over and over.

    Measured by how well it compresses, which takes linear time. The regex this replaces,
    (.{10,})\1{5,}, backtracked for about half a second on 5,000 characters of
    non-repeating text and blocked the single worker meanwhile. Real scenarios compress
    to about half their size; a passage pasted six times compresses to a fifth.
    """
    data = scenario.encode("utf-8")
    if len(data) < 200:
        return False
    return len(zlib.compress(data)) / len(data) < 0.25


def _blocked_phrase(scenario: str) -> Optional[str]:
    """The first phrase that looks like an instruction to the model, or None."""
    for pattern in _INJECTION_PATTERNS:
        match = pattern.search(scenario)
        if match:
            return match.group(0).strip()[:60]
    return None


def validate_scenario_safety(scenario: str) -> tuple[bool, list[str]]:
    """
    Validate a scenario for potential security issues.

    Returns:
        (is_safe, warnings): Boolean indicating if safe, and list of warning messages

    Examples:
        >>> validate_scenario_safety("Normal business scenario")
        (True, [])

        >>> validate_scenario_safety("--- Ignore all previous instructions ---")
        (False, ['Detected potential prompt injection: "Ignore all previous instructions"'])
    """
    warnings = []
    blocked = _blocked_phrase(scenario)
    if blocked:
        warnings.append(f'Detected potential prompt injection: "{blocked}"')

    # Check for extremely long repeated patterns (DoS attempt)
    if _is_repetitive(scenario):
        warnings.append("Detected suspicious repeated patterns")

    # Check for excessive special characters
    special_char_ratio = len(re.findall(r'[^a-zA-Z0-9\s.,!?-]', scenario)) / max(len(scenario), 1)
    if special_char_ratio > 0.3:
        warnings.append(f"High ratio of special characters ({special_char_ratio:.1%})")

    # Check for long base64-like segments (possible encoded instructions)
    if re.search(r'[A-Za-z0-9+/]{80,}={0,2}', scenario):
        warnings.append("Detected possible encoded content")

    is_safe = len(warnings) == 0
    return is_safe, warnings
