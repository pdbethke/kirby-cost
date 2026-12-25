"""The engine's verdict on a build: what it costs and what is wrong with it.

The builder's fourth layer (two-databases spec §4a). An AI's build is never
trusted (Peter, 2026-11-24: the AI builds NPCs, bases, equipment), and a
campaign's blended build is checked the same way. `judge` loads and costs
the build, then reports every problem in the engine's own words:

* ``ILLEGAL_MODIFIER`` — a modifier HD would refuse on its purchase: HD's
  ``verifyModifiers()`` (`kirby_cost.validation.verify`), which for a
  framework also checks each common modifier against each slot;
* ``OVER_POINTS`` — points spent beyond what the build has
  (`LoadedHero.points_unspent`): its Total Points, which include its
  Matching Complications, less any it falls short of (6E1 p.28, p.267);
* ``OVER_LIMIT`` — a measure beyond a ceiling of the campaign's power level
  (`kirby_cost.builder.limits`): the purchase measured, or None for a
  whole-character measure, and what was measured against what;
* ``PAID_GEAR_IN_EQUIPMENT`` — in a POINTS campaign, a weapon or armor in
  the Equipment section, riding free of the points total (6E2 p.198);
* ``NOT_ON_THE_GEAR_LIST`` — in a MONEY campaign, an Equipment purchase
  that is not one of the GM's list (`kirby_cost.builder.gear`).

An empty ``problems`` is a sound build. What to do with one that is not
(refuse it, ask the AI again, show the GM) is the caller's decision.

KNOWN LIMIT: `validation` checks modifiers against the configured template
(``KIRBY_COST_HDT``), not the build's declared one; a modifier rule that a
specialised template changes is judged by Main6E's.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING

from kirby_cost.io.build_json import build_from_json

if TYPE_CHECKING:
    from kirby_cost.builder.gear import Gear
    from kirby_cost.builder.limits import Limit


@dataclass(frozen=True)
class Problem:
    """One thing wrong with a build."""

    class Kind(Enum):
        ILLEGAL_MODIFIER = "illegal_modifier"
        OVER_POINTS = "over_points"
        OVER_LIMIT = "over_limit"
        #: A limit the build's own words cannot settle: a narrow CSL, a
        #: Weapon Element or a Deadly Blow whose reach is not stated
        #: (workshop plan 1b, R14). Reported, never guessed.
        UNMEASURED = "unmeasured"
        #: A POINTS campaign's weapon or armor bought as Equipment (6E2 p.198).
        PAID_GEAR_IN_EQUIPMENT = "paid_gear_in_equipment"
        #: A MONEY campaign's Equipment that is not on the GM's list.
        NOT_ON_THE_GEAR_LIST = "not_on_the_gear_list"
        #: Something the campaign removed (`CampaignRules.remove`; Peter,
        #: 2026-12-02), carried anyway. Reported, never refused on load.
        REMOVED_FROM_CAMPAIGN = "removed_from_campaign"

    kind: "Problem.Kind"
    #: The purchase it is about (its HD ``ID``), or None for the whole build.
    hd_id: str | None
    #: The modifier at fault, or None.
    xmlid: str | None
    detail: str
    #: The `Limit` it breaks or cannot settle (OVER_LIMIT, UNMEASURED); None
    #: for any other kind.
    limit: "Limit | None"


@dataclass(frozen=True)
class BuildVerdict:
    total_points: float
    #: The 6E pool left (6E1 p.28); negative when the build is over it.
    points_unspent: float
    problems: tuple[Problem, ...]

    @property
    def sound(self) -> bool:
        return not self.problems


def _purchases(hero):
    for section in ("characteristics", "skills", "perks", "talents",
                    "martial_arts", "powers", "equipment", "complications"):
        yield from getattr(hero, section, None) or []


def _removed(doc: dict):
    """A ``REMOVED_FROM_CAMPAIGN`` problem for everything in ``doc`` the
    active campaign removed, named by the nearest purchase that carries it
    (a modifier or adder has no id of its own)."""
    from kirby_cost.builder.edits import _NESTED, purchases
    from kirby_cost.core.context import EngineContext

    rules = EngineContext.campaign_rules()
    if rules is None or not rules.removed():
        return

    def walk(obj, owner):
        here = str(obj["id"]) if obj.get("id") is not None else owner
        if rules.is_removed(obj.get("xmlid")):
            yield Problem(Problem.Kind.REMOVED_FROM_CAMPAIGN, here, obj["xmlid"],
                          f"{obj['xmlid']} is removed from this campaign", None)
        for key in _NESTED:
            for child in obj.get(key) or []:
                yield from walk(child, here)

    for _, obj in purchases(doc):
        yield from walk(obj, None)


def judge(doc: dict, *, limits: tuple, template_provider, gear: Gear) -> BuildVerdict:
    """Cost ``doc`` (a curated build doc) and report every problem with it.

    ``limits`` are the power level's ceilings (`Limit`; ``()`` for none) and
    ``template_provider`` the `HDTTemplateProvider` the build was made with,
    which says what its declared template holds, and ``gear`` the
    campaign's `Gear` (its economy and, for MONEY, the GM's list). All
    three are required.
    """
    from kirby_cost.builder import gear as _gear
    from kirby_cost.builder.limits import measure_all
    from kirby_cost.validation import verify

    hero = build_from_json(doc)
    problems: list[Problem] = list(_removed(doc))
    for obj in _purchases(hero):
        for finding in verify(obj):
            problems.append(Problem(
                Problem.Kind.ILLEGAL_MODIFIER,
                str(finding.slot_id or obj.id), finding.modifier_xmlid,
                finding.verdict.reason, None))
    total, unspent = hero.total_points, hero.points_unspent
    if unspent < 0:
        problems.append(Problem(
            Problem.Kind.OVER_POINTS, None, None,
            f"spends {total:g} points of {hero.spendable_points:g}: "
            f"{-unspent:g} over (6E1 p.28)", None))
    gear_problems, m_hero, m_doc = _gear.check(hero, doc, gear,
                                               template_provider=template_provider)
    problems.extend(gear_problems)
    # In a money campaign the GM's list limits listed gear, not the power
    # level (6E2 p.198): the limits measure the build without it. Points
    # totals above stay the whole build's.
    problems.extend(measure_all(m_hero, m_doc, limits,
                                template_provider=template_provider))
    return BuildVerdict(total_points=total, points_unspent=unspent,
                        problems=tuple(problems))


__all__ = ["BuildVerdict", "Problem", "judge"]
