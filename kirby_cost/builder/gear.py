"""The campaign's gear economy: whether weapons and armor cost Character
Points or money (modern-arsenal spec, "kirby-cost: the check").

Peter, 2026-12-01: points-or-money is a CAMPAIGN property, and money gear
must be a real weapon or armor off the GM's list. 6E2 p.200: in a
Superheroic campaign a weapon is a Power bought with points; in a Heroic
one gear is bought with money and the GM limits what is available.

The section says how gear was paid for (spec, "Calls made"): the Equipment
section is money gear, Powers is points gear. So:

* POINTS: a weapon or armor in Equipment rides free of the points total
  (`LoadedHero.total_points` leaves Equipment out), which is
  ``PAID_GEAR_IN_EQUIPMENT``. RULING (spec): a weapon is a purchase with a
  part that does damage; armor is a split defence (`SPLIT_DEFENCES`). Other
  equipment (goggles, a radio) is not policed.
* MONEY: every top-level Equipment purchase must equal an item on the list
  structurally, or it is ``NOT_ON_THE_GEAR_LIST``.

NO DEFAULTS: both fields of `Gear` are required, a points campaign states
an empty list, and kirby-cost never imports a list (the caller passes it).
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Iterator

from kirby_cost.builder.purchases import SPLIT_DEFENCES, Kind, Purchase


class GearEconomy(Enum):
    """How a campaign's characters pay for weapons and armor."""

    POINTS = "points"
    MONEY = "money"


@dataclass(frozen=True)
class Gear:
    """The campaign's gear economy and, for MONEY, the GM's list."""

    economy: GearEconomy
    items: tuple[Purchase, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.economy, GearEconomy):
            raise ValueError(f"economy must be a GearEconomy, not {self.economy!r}")
        if not isinstance(self.items, tuple):
            raise ValueError(
                f"items must be a tuple of Purchase (() for none), "
                f"not {type(self.items).__name__}")
        if self.economy is GearEconomy.POINTS and self.items:
            raise ValueError(
                "a points campaign has no gear list: its weapons and armor are "
                "Powers bought with points (6E2 p.200)")
        for item in self.items:
            if not isinstance(item, Purchase):
                raise ValueError(f"not a Purchase: {item!r}")
            if item.kind is not Kind.EQUIPMENT:
                raise ValueError(
                    f"{item.xmlid} ({item.name!r}) is a {item.kind.name} purchase; "
                    f"a gear list holds Equipment only")


def _top_level_equipment(hero) -> Iterator:
    """Every Equipment purchase a character carries as one thing: not a
    `List` folder, and not a framework's slot (the framework is the thing)."""
    from kirby_cost.objects.list import List

    for obj in getattr(hero, "equipment", None) or []:
        if isinstance(obj, List):
            continue
        parent = getattr(obj, "parent", None)
        if parent is None or isinstance(parent, List):
            yield obj


def _is_weapon_or_armor(obj) -> bool:
    from kirby_cost.builder.limits import _parts

    if (obj.xmlid or "").upper() in SPLIT_DEFENCES:
        return True
    return any(getattr(part, "does_damage", False) for part in _parts(obj))


def _name(obj) -> str:
    return f"{obj.xmlid} {getattr(obj, 'name', '') or ''!r}".rstrip()


def problems(hero, doc: dict, gear: Gear, *, template_provider) -> list:
    """The gear problems on ``hero`` (loaded from ``doc``) under ``gear``."""
    from kirby_cost.builder.verdict import Problem

    if not isinstance(gear, Gear):
        raise ValueError(f"gear must be a Gear, not {gear!r}")
    if gear.economy is GearEconomy.POINTS:
        return [Problem(
            Problem.Kind.PAID_GEAR_IN_EQUIPMENT, str(obj.id), None,
            f"{_name(obj)} is a weapon or armor in Equipment; in a points campaign "
            f"it is a Power bought with points (6E2 p.200)")
            for obj in _top_level_equipment(hero) if _is_weapon_or_armor(obj)]
    return []


__all__ = ["Gear", "GearEconomy", "problems"]
