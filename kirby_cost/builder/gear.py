"""The campaign's gear economy: whether weapons and armor cost Character
Points or money (modern-arsenal spec, "kirby-cost: the check").

Peter, 2026-12-01: points-or-money is a CAMPAIGN property, and money gear
must be a real weapon or armor off the GM's list. 6E2 p.198: in a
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
  structurally, or it is ``NOT_ON_THE_GEAR_LIST``. A Multipower is one
  purchase, equal only with its slots (Peter, 2026-12-02: "gm's list should
  not be constrained", so the list may hold one). A Compound Power (6E1 p.119) is matched whole, its parts
  included. A VPP matches on the
  pool alone (pool, control, its own adders and modifiers): what it holds
  changes in play ("vpp lists yes"). Every power may be listed; a GM who
  does not want one removes it from the campaign (`CampaignRules.remove`,
  Peter 2026-12-02), and a list naming it is then refused when bought.

EACH ITEM IS READ ON ITS OWN TEMPLATE (Peter, 2026-12-25). A Heroic gun
carries a STR Minimum, which the Superheroic template does not have: bought
on a Superheroic character's template the list was refused outright, and his
copy of the gun priced without it never matched. So a `ListedItem` states the
template it is built on, the list buys it there, and the character's Equipment
is read there too before the two are compared. What he is built on does not
decide what gear exists; the GM's list does (6E2 p.198).

NO DEFAULTS: both fields of `Gear` are required, a points campaign states
an empty list, and kirby-cost never imports a list (the caller passes it).
"""
from __future__ import annotations

import copy
from dataclasses import dataclass
from enum import Enum
from typing import Iterator

from kirby_cost.builder.new import Template, new_build
from kirby_cost.builder.purchases import (
    SPLIT_DEFENCES, CompoundPurchase, Kind, MultipowerPurchase, Purchase, VariablePowerPoolPurchase,
)

#: A list item that is a framework.
_FRAMEWORK_ITEMS = (MultipowerPurchase, VariablePowerPoolPurchase, CompoundPurchase)


class GearEconomy(Enum):
    """How a campaign's characters pay for weapons and armor."""

    POINTS = "points"
    MONEY = "money"


@dataclass(frozen=True)
class ListedItem:
    """One thing on the GM's list: an Equipment purchase, a Multipower among
    them if the GM likes, and the template it is built on."""

    purchase: Purchase | MultipowerPurchase | VariablePowerPoolPurchase | CompoundPurchase
    template: Template

    def __post_init__(self) -> None:
        if not isinstance(self.purchase, (Purchase, *_FRAMEWORK_ITEMS)):
            raise ValueError(f"not a Purchase or a framework purchase: {self.purchase!r}")
        if not isinstance(self.template, Template):
            raise ValueError(f"template must be a Template, not {self.template!r}")
        if self.purchase.kind is not Kind.EQUIPMENT:
            what = getattr(self.purchase, "xmlid", type(self.purchase).__name__)
            raise ValueError(
                f"{what} ({self.purchase.name!r}) is a {self.purchase.kind.name} purchase; "
                f"a gear list holds Equipment only")


@dataclass(frozen=True)
class Gear:
    """The campaign's gear economy and, for MONEY, the GM's list."""

    economy: GearEconomy
    items: tuple[ListedItem, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.economy, GearEconomy):
            raise ValueError(f"economy must be a GearEconomy, not {self.economy!r}")
        if not isinstance(self.items, tuple):
            raise ValueError(
                f"items must be a tuple of ListedItem (() for none), "
                f"not {type(self.items).__name__}")
        if self.economy is GearEconomy.POINTS and self.items:
            raise ValueError(
                "a points campaign has no gear list: its weapons and armor are "
                "Powers bought with points (6E2 p.198)")
        for item in self.items:
            if not isinstance(item, ListedItem):
                raise ValueError(
                    f"not a ListedItem (a purchase and the template it is built on): {item!r}")


def _is_folder(obj) -> bool:
    """An HD List: a folder that groups purchases and is none itself. A
    Multipower, VPP or Elemental Control is a `List` subclass too, but it is
    a purchase (a pool of points), so it is not a folder."""
    from kirby_cost.objects.frameworks import (
        is_elemental_control, is_multipower, is_vpp,
    )
    from kirby_cost.objects.list import List

    return isinstance(obj, List) and not (
        is_multipower(obj) or is_vpp(obj) or is_elemental_control(obj))


def _top_level_equipment(hero) -> Iterator:
    """Every Equipment purchase a character carries as one thing: not a
    folder, and not a framework's slot (the framework is the thing)."""
    for obj in getattr(hero, "equipment", None) or []:
        if _is_folder(obj):
            continue
        parent = getattr(obj, "parent", None)
        if parent is None or _is_folder(parent):
            yield obj


def _slots(obj, hero) -> list:
    """The Equipment purchases that name ``obj`` as their framework."""
    return [o for o in getattr(hero, "equipment", None) or []
            if getattr(o, "parent", None) is obj]


def _is_weapon_or_armor(obj, hero) -> bool:
    """RULING (spec): a weapon is a purchase with a part that does damage;
    armor is a split defence. A framework is either when a slot is."""
    from kirby_cost.builder.limits import _parts

    slots = _slots(obj, hero)
    if slots:
        return any(_is_weapon_or_armor(slot, hero) for slot in slots)
    if (obj.xmlid or "").upper() in SPLIT_DEFENCES:
        return True
    return any(getattr(part, "does_damage", False) for part in _parts(obj))


def _name(obj) -> str:
    return f"{obj.xmlid} {getattr(obj, 'name', '') or ''!r}".rstrip()


#: What a purchase IS, for the list check (spec: xmlid, levels, adders,
#: modifiers, options). Its name, display alias and notes are not: a
#: renamed copy is still the same gun.
_WHAT = ("xmlid", "levels", "option_id", "option_alias", "input",
         "pd_levels", "ed_levels", "md_levels", "powd_levels")


def _alias_in_effect(obj) -> str | None:
    """The option alias as HD shows and writes it: the one the purchase
    states, else its option's own (`serialize`: the writer fills
    OPTION_ALIAS from the template option when none is stated, so a doc
    without one and HD's file with "OAF" are the same Focus)."""
    stated = getattr(obj, "source_option_alias", "") or ""
    if stated:
        return stated
    option = getattr(obj, "_selected_option", None)
    return option.alias if option is not None else None


def _fields(obj) -> tuple:
    d = obj.to_build_dict()
    # The doc writer omits a level of 0 (`to_build_dict`), so an absent
    # "levels" IS 0 in this format; every other field is compared as written.
    said = {**d, "levels": d.get("levels", 0), "option_alias": _alias_in_effect(obj)}
    return tuple((k, said.get(k)) for k in _WHAT)


def _children(obj) -> tuple[list, list, list]:
    """``obj``'s selected adders, its modifiers and a Compound Power's parts,
    by the attributes its own export reads (`SerializationMixin
    .to_build_dict`, `Modifier.to_build_dict`)."""
    from kirby_cost.objects.modifier import Modifier

    adders = getattr(obj, "_assigned_adders", None) or []
    mods = getattr(obj, "assigned_modifiers" if isinstance(obj, Modifier)
                   else "_assigned_modifiers", None) or []
    parts = getattr(obj, "powers", None) or []
    # A template adder is a choice, counted only when selected.
    return [a for a in adders if a.is_selected], list(mods), list(parts)


def _multiset(shapes) -> tuple:
    # Ordered by repr: two shapes may hold None where the other holds a
    # string (one FOCUS with an option, one without), which `<` refuses.
    return tuple(sorted(shapes, key=repr))


def _shape(obj) -> tuple:
    """``obj``'s structural fingerprint: its own fields, then its adders,
    modifiers and (for a Compound Power) parts as multisets, since HD's
    order is not the builder's. Read off the loaded object, so a purchase
    built here, rebuilt from a doc, or loaded from HD's file answers the
    same way."""
    adders, mods, parts = _children(obj)
    return (_fields(obj), _multiset(_shape(a) for a in adders),
            _multiset(_shape(m) for m in mods), _multiset(_shape(p) for p in parts))


def _fingerprint(obj, hero) -> tuple:
    """A top-level purchase's shape plus its engine-computed costs: a doc
    that rewrites a cost (BASECOST on a modifier, a level cost) is not the
    listed item, whatever its structure. A Multipower's slots are part of
    it, each with whether it is fixed (it prices the slot); a VPP's
    contents are not (they change in play)."""
    from kirby_cost.objects.frameworks import is_vpp

    held = () if is_vpp(obj) else _slots(obj, hero)
    return (_shape(obj), float(obj.active_cost), float(obj.real_cost),
            _multiset((getattr(s, "ultra", None), _fingerprint(s, hero)) for s in held))


def _equipment_on(template: Template, equipment: list, *, template_provider):
    """``equipment`` (a doc's section) loaded in an empty build on ``template``."""
    from kirby_cost.io.build_json import build_from_json

    scratch = new_build(template, template_provider=template_provider, name="gear list",
                        base_points=0, disad_points=0, experience=0)
    return build_from_json({**scratch, "equipment": equipment})


def _listed_shapes(purchases, template: Template, *, template_provider) -> set[tuple]:
    """The list's ``purchases`` built on ``template``, bought into a scratch
    build and loaded by the same loader as the build being judged."""
    from kirby_cost.builder.edits import apply
    from kirby_cost.builder.purchases import (
        buy, buy_compound, buy_multipower, buy_variable_power_pool,
    )

    chain = template_provider.for_template(template.value)
    scratch = new_build(template, template_provider=template_provider, name="gear list",
                        base_points=0, disad_points=0, experience=0)
    for item in purchases:
        if isinstance(item, MultipowerPurchase):
            edits = buy_multipower(scratch, item, template=chain)
        elif isinstance(item, CompoundPurchase):
            edits = buy_compound(scratch, item, template=chain)
        elif isinstance(item, VariablePowerPoolPurchase):
            edits = buy_variable_power_pool(scratch, item, template=chain)
        else:
            edits = [buy(scratch, item, template=chain)]
        scratch = apply(scratch, edits)
    listed_hero = _equipment_on(template, scratch["equipment"],
                                template_provider=template_provider)
    return {_fingerprint(obj, listed_hero) for obj in _top_level_equipment(listed_hero)}


def listed(hero, doc: dict, gear: Gear, *, template_provider) -> tuple[set[str], list]:
    """The ids of ``hero``'s top-level Equipment that is on ``gear``'s list,
    and a ``NOT_ON_THE_GEAR_LIST`` problem for each one that is not. The
    Equipment of ``doc`` is compared with each item on the item's template."""
    from kirby_cost.builder.verdict import Problem

    by_template: dict[Template, list] = {}
    for item in gear.items:
        by_template.setdefault(item.template, []).append(item.purchase)
    on: set[str] = set()
    for template, purchases in by_template.items():
        shapes = _listed_shapes(purchases, template, template_provider=template_provider)
        carried = _equipment_on(template, copy.deepcopy(doc["equipment"]),
                                template_provider=template_provider)
        on |= {str(obj.id) for obj in _top_level_equipment(carried)
               if _fingerprint(obj, carried) in shapes}
    off = []
    for obj in _top_level_equipment(hero):
        if str(obj.id) not in on:
            off.append(Problem(
                Problem.Kind.NOT_ON_THE_GEAR_LIST, str(obj.id), None,
                f"{_name(obj)} is not on the campaign's gear list; in a money "
                f"campaign the GM's list says what gear there is (6E2 p.198)", None))
    return on, off


def without(doc: dict, hd_ids: set[str]) -> dict:
    """A copy of ``doc`` with those Equipment purchases (and any slot or
    child of one) taken out: what the power limits measure in a money
    campaign, whose listed gear the GM's list limits instead (6E2 p.198;
    Peter, 2026-12-01)."""
    gone = {str(i) for i in hd_ids}
    while True:   # until no entry's parent is gone: order-independent
        more = {str(e["id"]) for e in doc["equipment"]
                if str(e.get("parent")) in gone} - gone
        if not more:
            break
        gone |= more
    kept = [copy.deepcopy(e) for e in doc["equipment"] if str(e["id"]) not in gone]
    return {**copy.deepcopy(doc), "equipment": kept}


def check(hero, doc: dict, gear: Gear, *, template_provider) -> tuple[list, object, dict]:
    """The gear problems on ``hero`` (loaded from ``doc``) under ``gear``,
    and the hero and doc the power limits measure: the build as it is under
    POINTS; under MONEY, the build without its listed gear (the GM's list
    limits that, 6E2 p.198)."""
    from kirby_cost.builder.verdict import Problem
    from kirby_cost.io.build_json import build_from_json

    if not isinstance(gear, Gear):
        raise ValueError(f"gear must be a Gear, not {gear!r}")
    if gear.economy is GearEconomy.POINTS:
        return [Problem(
            Problem.Kind.PAID_GEAR_IN_EQUIPMENT, str(obj.id), None,
            f"{_name(obj)} is a weapon or armor in Equipment; in a points campaign "
            f"it is a Power bought with points (6E2 p.198)", None)
            for obj in _top_level_equipment(hero) if _is_weapon_or_armor(obj, hero)
        ], hero, doc
    on, off = listed(hero, doc, gear, template_provider=template_provider)
    if not on:
        return off, hero, doc
    rest = without(doc, on)
    return off, build_from_json(rest), rest


__all__ = ["Gear", "GearEconomy", "ListedItem", "check", "listed", "without"]
