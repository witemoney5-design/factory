"""Source connectors. Each exposes search-style functions returning normalised hit dicts and raising base.Unavailable on failure.

Hit shape: {source, title, url, date, snippet, kind, licence}. `kind` is the verification class of the source
(primary / secondary / tertiary) as the SCHEMA defines it; connectors only propose it, a reviewer confirms.
"""
from . import base, stubs  # noqa: F401

NAMES = ("wikidata", "loc", "chronicling_america", "internet_archive", "nasa_images", "crossref", "wikipedia")
