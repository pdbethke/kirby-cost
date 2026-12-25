"""A Compound Power bought by the builder (6E1 p.119: a power built from two
or more powers). It is no template entry (HD builds it in code), so the
builder writes what HD's own file holds: a COMPOUNDPOWER object with its parts
nested inside it (the build doc's ``sub_powers``). A GM's gear list may hold one (Peter, 2026-12-02:
"gm's list should not be constrained"); it matches whole, as a Multipower does.
"""
from __future__ import annotations

import pytest

from kirby_cost.builder import (
    CompoundPurchase, Kind, Pick, Purchase, Template, apply, buy_compound, judge, new_build,
)
from kirby_cost.builder.gear import Gear, GearEconomy, ListedItem
from kirby_cost.io.build_json import build_from_json
from kirby_cost.objects.powers.compound_power import CompoundPower
from kirby_cost.template.hdt_provider import HDTTemplateProvider


@pytest.fixture(scope="module")
def provider():
    return HDTTemplateProvider()


@pytest.fixture(scope="module")
def heroic(provider):
    return provider.for_template(Template.HEROIC.value)


def _hka(kind=Kind.EQUIPMENT):
    return Purchase(kind, "HKA", 1, "test blade", None, (), (), "PD")


def _reach(levels=2, kind=Kind.EQUIPMENT):
    return Purchase(kind, "STRETCHING", levels, "test reach", None, (), (), None)


def _compound(levels=2, kind=Kind.EQUIPMENT, parts=None):
    parts = parts if parts is not None else (_hka(kind), _reach(levels, kind))
    return CompoundPurchase(kind, "test polearm", parts)


def _bought(provider, heroic, compound):
    doc = new_build(Template.HEROIC, template_provider=provider, name="Test Gunman",
                    base_points=175, disad_points=0, experience=0)
    return apply(doc, buy_compound(doc, compound, template=heroic))


def test_compound_round_trips(provider, heroic):
    hero = build_from_json(_bought(provider, heroic, _compound()))
    (top,) = hero.equipment
    assert isinstance(top, CompoundPower)
    assert [p.xmlid for p in top.powers] == ["HKA", "STRETCHING"]
    # Pinned literal, computed once from the engine on the Heroic template
    # (2026-12-03): HKA 1 level = 15, STRETCHING 2 levels = 2, no modifiers.
    # Independent of CompoundPower's own summing.
    assert [float(p.real_cost) for p in top.powers] == [15.0, 2.0]
    assert float(top.real_cost) == 17.0


def test_compound_refuses_one_part():
    with pytest.raises(ValueError, match="two or more"):
        CompoundPurchase(Kind.EQUIPMENT, "lone", (_hka(),))
    with pytest.raises(ValueError, match="two or more"):
        CompoundPurchase(Kind.EQUIPMENT, "none", ())


def test_compound_refuses_mixed_kinds():
    with pytest.raises(ValueError, match="STRETCHING"):
        CompoundPurchase(Kind.EQUIPMENT, "mixed", (_hka(), _reach(kind=Kind.POWER)))


def test_compound_refuses_a_skill_kind():
    with pytest.raises(ValueError, match="POWER or EQUIPMENT"):
        CompoundPurchase(Kind.SKILL, "skilled", (_hka(Kind.SKILL), _reach(kind=Kind.SKILL)))


def test_gear_lists_a_compound_whole(provider, heroic):
    gear = Gear(GearEconomy.MONEY, (ListedItem(_compound(2), Template.HEROIC),))
    doc = _bought(provider, heroic, _compound(2))
    assert judge(doc, limits=(), template_provider=provider, gear=gear).problems == ()
    other = _bought(provider, heroic, _compound(3))
    (problem,) = judge(other, limits=(), template_provider=provider, gear=gear).problems
    assert problem.kind is problem.Kind.NOT_ON_THE_GEAR_LIST


def test_round_trips_through_hdc(provider, heroic, tmp_path):
    """HD's file keeps the Compound and its parts, in order, at the same cost."""
    from kirby_cost.io.hdc_loader import HDCLoader
    from kirby_cost.io.hdc_writer import write_hdc

    hero = build_from_json(_bought(provider, heroic, _compound()))
    path = tmp_path / "polearm.hdc"
    write_hdc(hero, str(path))
    (top,) = HDCLoader().load_file(str(path)).equipment
    assert isinstance(top, CompoundPower)
    assert [p.xmlid for p in top.powers] == ["HKA", "STRETCHING"]
    assert float(top.real_cost) == float(hero.equipment[0].real_cost)
