"""The reconstruction's contribution to the published document, version 3 (FR-021, FR-022).

Two things only: the identity component that names this engine, and the `reconstructed` block.
Contract: `specs/008-match-reconstruction/contracts/reconstruction-document.md`.

**The identity** is `aoe2stats-reconstruction@<__version__>+rules:sha256:<hex>`, where `<hex>`
is the SHA-256 of the bytes of the packaged `rules.toml`. A change to the package version or to
any byte of the registry moves it, and with it the identity digest, so the staleness test
recomputes and the old document stays at its own key (006 FR-042). `__version__` is embedded
verbatim.

**The block** holds the proven states (engine 1, FR-043), under their datum's id. With none it is
empty but still present, because the engine ran and found nothing to value (rule 14).
"""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from importlib import resources
from typing import Any

from aoe2stats_reconstruction import __version__
from aoe2stats_reconstruction.state import ProvenState

__all__ = ["PACKAGE_NAME", "SCHEMA_VERSION", "reconstructed_block", "reconstruction_engine"]

PACKAGE_NAME = "aoe2stats-reconstruction"

#: The document version this package contributes to (006 shipped 2).
SCHEMA_VERSION = 3


def rules_digest() -> str:
    """SHA-256 hex of the packaged rules registry's bytes."""
    data = resources.files("aoe2stats_reconstruction").joinpath("rules.toml").read_bytes()
    return hashlib.sha256(data).hexdigest()


def reconstruction_engine() -> str:
    """The identity's `reconstruction_engine` component for the installed package."""
    return f"{PACKAGE_NAME}@{__version__}+rules:sha256:{rules_digest()}"


def reconstructed_block(proven: Sequence[ProvenState] = ()) -> dict[str, Any]:
    """The document's `reconstructed` block. A datum with no instance has no key."""
    if not proven:
        return {}
    return {"reconstruction.proven_state": [state.model_dump(mode="json") for state in proven]}
