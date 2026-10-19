"""Small text helpers."""


def like_pattern(term: str) -> str:
    """Wrap a search term for SQL LIKE as a substring match, escaping `%`, `_` and `\\`
    so users can't smuggle in wildcards. Use with `.ilike(pattern, escape="\\\\")`."""
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"
