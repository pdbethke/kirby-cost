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

Whether a pool is limited at all is a fact of the build, not something to ask
a model: `limits_to_a_class` reads it from the pool's own modifiers. The
template has no Limitation reserved for Variable Power Pools (its VPP-only
modifiers are Advantages: Half/Zero-Phase change, No Skill Roll), so Hero
Designer records the class limitation of 6E1 p.410 as the general Limited
Power Limitation (XMLID ``LIMITEDPOWER``) on the pool, its alias naming the
class. `restriction_for` then joins the two answers: an unlimited pool is
unrestricted whatever its labels say; a limited one is limited to its labels,
or UNLABELLED when it has none (never unrestricted).

Objects, not strings: a special effect is a `SpecialEffect`, folded once, at
the edge (lower case, stripped, a space inside made a hyphen), so "Fire Heat "
and "fire-heat" are one effect.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from enum import Enum
from typing import Protocol

__all__ = ["CLASS_LIMITATIONS", "PoolRestriction", "RestrictionState", "RestrictionUnknown",
           "SpecialEffect", "limits_to_a_class", "permits", "restriction_for"]

#: The XMLIDs of a Limitation that, on a pool, narrows it to a class of powers
#: (6E1 p.410). Hero Designer has no VPP-only one; the general Limited Power
#: Limitation carries it.
CLASS_LIMITATIONS = frozenset({"LIMITEDPOWER"})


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


class HasXmlid(Protocol):
    """A modifier: a loaded one, a build-doc row, a stored row. Only its XMLID is read."""
    xmlid: str


def limits_to_a_class(modifiers: Iterable[HasXmlid]) -> bool:
    """Whether a pool whose modifiers are ``modifiers`` carries a Limitation
    narrowing it to a class of powers (6E1 p.410; `CLASS_LIMITATIONS`)."""
    found = False
    for modifier in modifiers:
        xmlid = getattr(modifier, "xmlid", None)
        if not isinstance(xmlid, str):
            raise TypeError(f"a modifier carries its XMLID, not {modifier!r}")
        found = found or xmlid.upper() in CLASS_LIMITATIONS
    return found


def restriction_for(*, pool_is_limited: bool,
                    effects: frozenset[SpecialEffect]) -> PoolRestriction:
    """A pool's restriction from what the build says (``pool_is_limited``,
    `limits_to_a_class`) and the special effects its class was read as. Not
    limited: unrestricted, whatever the effects. Limited: limited to the
    effects, or UNLABELLED when there are none (a class nobody could name is
    not "any power")."""
    if not isinstance(pool_is_limited, bool):
        raise TypeError(f"pool_is_limited is a bool, not {pool_is_limited!r}")
    _effects(effects)
    if not pool_is_limited:
        return PoolRestriction.unrestricted()
    if not effects:
        return PoolRestriction.unlabelled()
    return PoolRestriction.limited_to(effects)
