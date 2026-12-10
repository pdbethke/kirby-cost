"""A Variable Power Pool's special-effect restriction: may a power go into it?

A VPP's points may be spent on any power the pool's definition allows
(the framework, 6E1 p.408-413). One kind of Limitation on the pool's Control
Cost narrows the powers it can create to a class, usually the special effect
that defines the pool (6E1 p.410, the Limitations table for Variable Power
Pools: from a slightly limited class to a very limited one). This module is
that check, on special effects alone: whether a proposed power's effects fit
the pool's. The Limitation's value is costed elsewhere (the engine); this
decides only membership.

Lost in kirby-api 70ad60f: its ``power_categories.intersects`` read an empty
allowed-set as unrestricted, so a pool whose labels failed to load (a
generation outage) could conjure anything. Here the three states are named
(lift plan R17):

* ``UNRESTRICTED``: any power, labelled or not.
* ``LIMITED``: a power whose effects overlap the pool's; an unlabelled power
  (no effects) cannot show it belongs, so it fails.
* ``UNLABELLED``: the restriction could not be read. Asking it raises
  `RestrictionUnknown`; nothing reads it as either of the others. Cost: such
  a pool cannot be reconfigured until it is labelled.

Objects, not strings: a special effect is a `SpecialEffect`, folded once, at
the edge (lower case, stripped, a space inside made a hyphen), so "Fire Heat "
and "fire-heat" are one effect.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

__all__ = ["PoolRestriction", "RestrictionState", "RestrictionUnknown", "SpecialEffect",
           "permits"]


def _fold(text: str) -> str:
    """Lower case, no surrounding space, and each run of space inside one hyphen
    (kirby-api's ``_norm``: "  Fire Heat  " is "fire-heat")."""
    return "-".join(text.lower().split())


@dataclass(frozen=True)
class SpecialEffect:
    """One special effect (a category slug such as ``fire``). Build it with
    `of`, which folds case and space and refuses a blank."""
    value: str

    def __post_init__(self) -> None:
        if not isinstance(self.value, str):
            raise TypeError(f"a special effect is text, not {self.value!r}")
        if not self.value or self.value != _fold(self.value):
            raise ValueError(f"a special effect is non-blank, lower case, stripped and "
                             f"hyphenated: use SpecialEffect.of({self.value!r})")

    @classmethod
    def of(cls, text: str) -> SpecialEffect:
        if not isinstance(text, str):
            raise TypeError(f"a special effect is text, not {text!r}")
        folded = _fold(text)
        if not folded:
            raise ValueError("a special effect cannot be blank")
        return cls(folded)

    def __str__(self) -> str:
        return self.value


class RestrictionState(Enum):
    UNRESTRICTED = "unrestricted"
    LIMITED = "limited"
    UNLABELLED = "unlabelled"


class RestrictionUnknown(LookupError):
    """The pool's restriction could not be read: label the pool before asking."""


def _effects(effects: frozenset[SpecialEffect]) -> frozenset[SpecialEffect]:
    if not isinstance(effects, frozenset):
        raise TypeError(f"effects are a frozenset of SpecialEffect, not {type(effects).__name__}")
    for e in effects:
        if not isinstance(e, SpecialEffect):
            raise TypeError(f"effects are SpecialEffect values, not {e!r}")
    return effects


@dataclass(frozen=True)
class PoolRestriction:
    """What a pool may hold. Build it with `unrestricted`, `limited_to` or
    `unlabelled`; only a LIMITED pool names effects, and it names at least one."""
    state: RestrictionState
    effects: frozenset[SpecialEffect]

    def __post_init__(self) -> None:
        if not isinstance(self.state, RestrictionState):
            raise TypeError(f"state is a RestrictionState, not {self.state!r}")
        _effects(self.effects)
        if self.state is RestrictionState.LIMITED and not self.effects:
            raise ValueError("a limited pool names at least one special effect")
        if self.state is not RestrictionState.LIMITED and self.effects:
            raise ValueError(f"an {self.state.value} pool names no special effects")

    @classmethod
    def unrestricted(cls) -> PoolRestriction:
        return cls(RestrictionState.UNRESTRICTED, frozenset())

    @classmethod
    def limited_to(cls, effects: frozenset[SpecialEffect]) -> PoolRestriction:
        return cls(RestrictionState.LIMITED, _effects(effects))

    @classmethod
    def unlabelled(cls) -> PoolRestriction:
        return cls(RestrictionState.UNLABELLED, frozenset())


def permits(restriction: PoolRestriction, proposed: frozenset[SpecialEffect]) -> bool:
    """Whether a power with the special effects ``proposed`` may go into a pool
    restricted by ``restriction``. An unrestricted pool takes anything; a
    limited one needs an effect in common (so an unlabelled power fails it); an
    unlabelled pool raises `RestrictionUnknown`."""
    if not isinstance(restriction, PoolRestriction):
        raise TypeError(f"restriction is a PoolRestriction, not {restriction!r}")
    _effects(proposed)
    if restriction.state is RestrictionState.UNLABELLED:
        raise RestrictionUnknown("the pool's special-effect restriction could not be read; "
                                 "label it before reconfiguring")
    if restriction.state is RestrictionState.UNRESTRICTED:
        return True
    return bool(restriction.effects & proposed)
