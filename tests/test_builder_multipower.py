"""A Multipower bought by the builder: the framework and its slots, named by
XMLID like any purchase (two-databases spec §4a). Needed so a GM's gear list
can hold one (Peter, 2026-12-02: "gm's list should not be constrained").

A Multipower is not a template entry (HD builds it in code), so the builder
states what HD's own file states for one: the reserve as its BASECOST, its
common modifiers, and each slot naming it as ``parent`` with ULTRA_SLOT
(fixed) or not (variable).
"""
from __future__ import annotations

import pytest

from kirby_cost.builder import (
    Kind, MultipowerPurchase, Pick, Purchase, Slot, Template, apply, buy_multipower, judge,
    new_build,
)
from kirby_cost.builder.gear import Gear, GearEconomy
from kirby_cost.io.build_json import build_from_json
from kirby_cost.io.hdc_loader import HDCLoader
from kirby_cost.io.hdc_writer import write_hdc
from kirby_cost.template.hdt_provider import HDTTemplateProvider

POINTS = Gear(GearEconomy.POINTS, ())


@pytest.fixture(scope="module")
def provider():
    return HDTTemplateProvider()


@pytest.fixture(scope="module")
def heroic(provider):
    return provider.for_template(Template.HEROIC.value)


def _blast(levels, name, kind=Kind.POWER):
    return Purchase(kind, "ENERGYBLAST", levels, name, None, (), (), "ED")


def _mp(kind=Kind.POWER, reserve=30, slots=None, modifiers=()):
    slots = slots if slots is not None else (
        Slot(_blast(6, "wide", kind), fixed=True), Slot(_blast(6, "narrow", kind), fixed=False))
    return MultipowerPurchase(kind, "test pool", reserve, modifiers, slots)


def _doc(provider):
    return new_build(Template.HEROIC, template_provider=provider, name="Test Caster",
                     base_points=175, disad_points=0, experience=0)


def _bought(provider, heroic, mp):
    doc = _doc(provider)
    return apply(doc, buy_multipower(doc, mp, template=heroic))


def _framework(hero, section="powers"):
    from kirby_cost.objects.frameworks import is_multipower
    (fw,) = [o for o in getattr(hero, section) if is_multipower(o)]
    return fw


def test_framework_and_slots_are_bought(provider, heroic):
    doc = _bought(provider, heroic, _mp())
    fw, *slots = doc["powers"]
    assert (fw["xmlid"], fw["base_cost"], fw["name"]) == ("MULTIPOWER", 30.0, "test pool")
    assert [s["parent"] for s in slots] == [fw["id"], fw["id"]]
    assert [s["ultra_slot"] for s in slots] == [True, False]


def test_slots_cost_as_hd_prices_them(provider, heroic):
    """30 reserve; a 30-AP fixed slot pays 30/10, a variable one 30/5."""
    hero = build_from_json(_bought(provider, heroic, _mp()))
    fw = _framework(hero)
    slots = sorted((o for o in hero.powers if o.parent is fw), key=lambda o: o.name)
    assert float(fw.real_cost) == 30.0
    assert [(s.name, float(s.real_cost)) for s in slots] == [("narrow", 6.0), ("wide", 3.0)]


def test_common_modifiers_go_on_the_framework(provider, heroic):
    doc = _bought(provider, heroic, _mp(modifiers=(Pick("FOCUS", 0, "OAF"),)))
    assert [m["xmlid"] for m in doc["powers"][0]["modifiers"]] == ["FOCUS"]


def test_bought_in_equipment(provider, heroic):
    doc = _bought(provider, heroic, _mp(kind=Kind.EQUIPMENT))
    assert [o["xmlid"] for o in doc["equipment"]] == ["MULTIPOWER", "ENERGYBLAST", "ENERGYBLAST"]
    assert "powers" not in doc or not doc["powers"]


def test_a_slot_of_another_kind_is_refused(provider, heroic):
    with pytest.raises(ValueError, match="slot"):
        _mp(kind=Kind.EQUIPMENT, slots=(Slot(_blast(6, "x", Kind.POWER), fixed=True),))


def test_a_skill_framework_is_refused():
    with pytest.raises(ValueError, match="POWER or EQUIPMENT"):
        MultipowerPurchase(Kind.SKILL, "x", 30, (), ())


def test_no_slots_is_refused():
    with pytest.raises(ValueError, match="slot"):
        MultipowerPurchase(Kind.POWER, "x", 30, (), ())


def test_reserve_must_be_positive():
    with pytest.raises(ValueError, match="reserve"):
        _mp(reserve=0)


def test_slots_must_be_a_tuple():
    with pytest.raises(ValueError, match="tuple"):
        MultipowerPurchase(Kind.POWER, "x", 30, (), [Slot(_blast(6, "x"), fixed=True)])


def test_judged_build_is_sound(provider, heroic):
    verdict = judge(_bought(provider, heroic, _mp()), limits=(),
                    template_provider=provider, gear=POINTS)
    assert verdict.problems == ()


def test_round_trips_through_hdc(provider, heroic, tmp_path):
    """HD's file keeps the reserve, each slot's framework and fixed/variable."""
    hero = build_from_json(_bought(provider, heroic, _mp()))
    path = tmp_path / "caster.hdc"
    write_hdc(hero, str(path))
    again = HDCLoader().load_file(str(path))

    def seen(h):
        fw = _framework(h)
        return (float(fw.real_cost), sorted(
            (o.name, o.ultra, float(o.real_cost)) for o in h.powers if o.parent is fw))

    assert seen(again) == seen(hero)
