"""Registries filled by the page sources in src/: figures and HTML generators."""
from __future__ import annotations

FIGS: dict = {}
GENS: dict = {}


def fig(name: str):
    """Register a function that returns a figlib.Fig (or an SVG string) under `name`."""
    def deco(fn):
        if name in FIGS:
            raise ValueError(f"图名重复：{name}")
        FIGS[name] = fn
        return fn
    return deco


def gen(name: str):
    """Register fn(page, pos, kw, caption) -> HTML for `@gen name`."""
    def deco(fn):
        GENS[name] = fn
        return fn
    return deco
