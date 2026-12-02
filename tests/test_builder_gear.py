"""The campaign's gear economy, judged (modern-arsenal spec, "kirby-cost: the
check"; plan 2026-12-02-judge-gear).

Whether gear is paid for with Character Points or with money is a campaign
setting (Peter, 2026-12-01). In a points campaign a weapon or armor is a
Power bought with points (6E2 p.200), so one in the Equipment section is
riding free. In a money campaign every Equipment purchase must be one of
the GM's list, and the list, not the power level, limits it (6E2 p.200).
"""
from __future__ import annotations

import pytest

from kirby_cost.builder import (
    DefensePurchase, Gear, GearEconomy, Kind, Pick, Problem, Purchase, Template,
    apply, buy, judge, new_build,
)
from kirby_cost.template.hdt_provider import HDTTemplateProvider

POINTS = Gear(GearEconomy.POINTS, ())


@pytest.fixture(scope="module")
def provider():
    return HDTTemplateProvider()


@pytest.fixture(scope="module")
def heroic(provider):
    return provider.for_template(Template.HEROIC.value)


def _sword(kind=Kind.EQUIPMENT, name="test sword", adders=(), modifiers=None):
    mods = modifiers if modifiers is not None else (
        Pick("FOCUS", 0, "OAF"), Pick("REALWEAPON", 0, None))
    return Purchase(kind, "HKA", 1, name, None, adders, mods, "PD")


def _vest():
    return DefensePurchase(Kind.EQUIPMENT, "FORCEFIELD", 8, "test vest", None, (),
                           (Pick("FOCUS", 0, "OIF"),), None, 4, 4, 0, 0)


def _goggles():
    return Purchase(Kind.EQUIPMENT, "NIGHTVISION", 0, "test goggles", None, (),
                    (Pick("FOCUS", 0, "OIF"),), None)


def _doc(provider, heroic, *purchases):
    doc = new_build(Template.HEROIC, template_provider=provider, name="Test Gunman",
                    base_points=175, disad_points=0, experience=0)
    for p in purchases:
        doc = apply(doc, [buy(doc, p, template=heroic)])
    return doc


def _equipment_id(doc, name):
    (hd_id,) = [e["id"] for e in doc["equipment"] if e.get("name") == name]
    return hd_id


# ── Gear itself ───────────────────────────────────────────────────────────

def test_judge_requires_gear(provider, heroic):
    with pytest.raises(TypeError):
        judge(_doc(provider, heroic), limits=(), template_provider=provider)


def test_points_with_a_list_is_refused():
    with pytest.raises(ValueError, match="points campaign has no gear list"):
        Gear(GearEconomy.POINTS, (_sword(),))


def test_a_power_is_not_gear():
    with pytest.raises(ValueError, match="HKA"):
        Gear(GearEconomy.MONEY, (_sword(kind=Kind.POWER),))


def test_items_must_be_a_tuple():
    with pytest.raises(ValueError, match="tuple"):
        Gear(GearEconomy.MONEY, [_sword()])


# ── POINTS ────────────────────────────────────────────────────────────────

def test_points_weapon_in_equipment(provider, heroic):
    doc = _doc(provider, heroic, _sword())
    (problem,) = judge(doc, limits=(), template_provider=provider, gear=POINTS).problems
    assert problem.kind is Problem.Kind.PAID_GEAR_IN_EQUIPMENT
    assert problem.hd_id == _equipment_id(doc, "test sword")
    assert "6E2 p.200" in problem.detail


def test_points_armor_in_equipment(provider, heroic):
    doc = _doc(provider, heroic, _vest())
    (problem,) = judge(doc, limits=(), template_provider=provider, gear=POINTS).problems
    assert problem.kind is Problem.Kind.PAID_GEAR_IN_EQUIPMENT
    assert problem.hd_id == _equipment_id(doc, "test vest")


def test_points_weapon_in_powers_is_fine(provider, heroic):
    doc = _doc(provider, heroic, _sword(kind=Kind.POWER))
    assert judge(doc, limits=(), template_provider=provider, gear=POINTS).problems == ()


def test_points_other_equipment_is_fine(provider, heroic):
    doc = _doc(provider, heroic, _goggles())
    assert judge(doc, limits=(), template_provider=provider, gear=POINTS).problems == ()


def test_points_totals_unchanged(provider, heroic):
    bare = judge(_doc(provider, heroic), limits=(), template_provider=provider, gear=POINTS)
    armed = judge(_doc(provider, heroic, _sword()), limits=(), template_provider=provider,
                  gear=POINTS)
    assert (armed.total_points, armed.points_unspent) == (bare.total_points, bare.points_unspent)
