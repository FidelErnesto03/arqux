"""Handle to the public facade module, for dependencies callers patch there.

``arqux.handlers.session`` re-exports the whole implementation and is the
documented import surface, so callers and tests configure behaviour by patching
names on it — ``open_session`` and ``list_sessions`` today.

An implementation module cannot import those names back from the facade (that
edge would close a cycle: facade -> implementation -> facade). It reads them
from ``sys.modules`` instead, at call time, so a patch applied to the public
module still reaches the call site. The import graph stays acyclic and the
dependency remains visible: this module is the one place that knows the facade
is also a configuration point.
"""

from __future__ import annotations

import sys
from typing import TypeVar

T = TypeVar("T")

#: Dotted name of the public facade (``session.py``).
FACADE_MODULE = "arqux.handlers.session"


def facade_attr(name: str, fallback: T) -> T:
    """Return *name* as bound on the facade, or *fallback* when unavailable.

    The fallback keeps each module usable on its own — imported directly, or
    while the facade itself is still initialising.
    """
    facade = sys.modules.get(FACADE_MODULE)
    if facade is None:
        return fallback
    value = getattr(facade, name, None)
    return fallback if value is None else value
