"""Which gateway serves a Model.

Every Model in the catalogue names its provider. Only OpenRouter exists so far; a local
provider (docs/SPEC.md, section 4.5) would be added here, and nothing else would change.
"""

from __future__ import annotations

from rudcon.llm.catalogue import CatalogueError, ModelSpec
from rudcon.llm.openrouter import OpenRouter, get_openrouter


def gateway(spec: ModelSpec, *, what: str) -> OpenRouter:
    """The gateway for this Model. Raises NoKey, naming `what`, when its key is missing."""
    if spec.provider == "openrouter":
        return get_openrouter(what)
    raise CatalogueError(
        f"{spec.name} names provider {spec.provider!r}, which Rudcon cannot use yet."
    )
