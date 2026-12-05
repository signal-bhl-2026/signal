"""Text normalization helpers for accent- and case-insensitive Polish search."""
import unicodedata

# Polish 'ł' / 'Ł' does not decompose under Unicode NFKD, so map it explicitly.
_POLISH_TRANSLATION = str.maketrans({'ł': 'l', 'Ł': 'l'})

# Common English exonyms mapped to their normalized Polish city names.
CITY_SEARCH_ALIASES = {
    'warsaw': 'warszawa',
    'cracow': 'krakow',
}


def normalize_text(value: str) -> str:
    """Return a lowercase, ASCII-folded version of `value` for search matching."""
    if not value:
        return ''
    text = value.strip().translate(_POLISH_TRANSLATION)
    decomposed = unicodedata.normalize('NFKD', text)
    stripped = ''.join(ch for ch in decomposed if unicodedata.category(ch) != 'Mn')
    return stripped.lower()
