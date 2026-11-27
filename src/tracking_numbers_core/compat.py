from __future__ import annotations

import re
from re import Pattern


def pcre_to_python_re(regex: str) -> Pattern[str]:
    """Converts a PCRE (Perl) regex to a Python-compatible regex."""
    return re.compile(regex.replace("(?<", "(?P<"))


def parse_regex(raw_regex: str | list[str]) -> Pattern[str]:
    """Parses a single- or multi-line regex, where lines are represented
    as items in a list.
    """
    if isinstance(raw_regex, list):
        raw_regex = "".join(raw_regex)

    return pcre_to_python_re(raw_regex)


def _replace_whitespace_with_horizontal(pattern: str) -> str:
    """Replaces ``\\s`` with horizontal-only whitespace while respecting ``[...]`` character classes."""
    out: list[str] = []
    in_char_class = False
    i = 0
    n = len(pattern)

    while i < n:
        ch = pattern[i]
        if ch == "\\" and i + 1 < n:
            nxt = pattern[i + 1]
            if nxt == "s":
                out.append(" \t" if in_char_class else "[ \t]")
            else:
                out.append(ch)
                out.append(nxt)
            i += 2
            continue

        if ch == "[" and not in_char_class:
            in_char_class = True
            out.append(ch)
            i += 1
            # Handle optional negation '^' and literal ']' at the start of a character class.
            if i < n and pattern[i] == "^":
                out.append(pattern[i])
                i += 1
            if i < n and pattern[i] == "]":
                out.append(pattern[i])
                i += 1
            continue

        if ch == "]" and in_char_class:
            in_char_class = False

        out.append(ch)
        i += 1

    return "".join(out)


def build_search_regex(number_regex: Pattern[str]) -> Pattern[str]:
    """Derives a boundary-anchored search regex from a fullmatch definition regex.

    Courier regexes in tracking_number_data typically include leading/trailing ``\\s*``
    and internal ``\\s*`` spacers. Stripping outer ``\\s*`` (and ``^``/``$`` anchors),
    restricting internal whitespace to horizontal spaces/tabs so matches cannot bridge
    across line breaks, and wrapping with alphanumeric lookaround boundaries allows
    scanning free-form multi-line text safely.
    """
    pattern = number_regex.pattern
    pattern = pattern.removeprefix("^")
    pattern = pattern.removesuffix("$")
    while pattern.startswith(r"\s*"):
        pattern = pattern[3:]
    while pattern.endswith(r"\s*"):
        pattern = pattern[:-3]
    pattern = _replace_whitespace_with_horizontal(pattern)
    return re.compile(rf"(?<![A-Za-z0-9])(?:{pattern})(?![A-Za-z0-9])", re.IGNORECASE)
