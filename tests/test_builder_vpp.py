"""A Variable Power Pool bought by the builder (Peter, 2026-12-02: "vpp
lists yes"). Like a Multipower it is no template entry, so the builder
writes what HD's file holds: the pool as LEVELS, and the Control Cost as
the required CONTROLCOST adder's levels (HD prices it 1 point per 2). Its
contents are powers naming it as ``parent``; they change in play.
"""
from __future__ import annotations

import pytest

from kirby_cost.builder import (
    Gear, GearEconomy, Kind, Pick, Purchase, RemovedFromCampaign, Template,
    VariablePowerPoolPurchase, apply, buy_variable_power_pool, judge, new_build,
)
from kirby_cost.campaign import CampaignRules, use_campaign_rules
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


def _rifle(kind=Kind.EQUIPMENT):
    return Purchase(kind, "RKA", 2, "test rifle", None, (), (), "PD")


def _vpp(kind=Kind.EQUIPMENT, pool=30, control=30, modifiers=(), contents=None):
    return VariablePowerPoolPurchase(kind, "test kit", pool, control, modifiers,
                                     contents if contents is not None else (_rifle(kind),))


def _bought(provider, heroic, vpp):
    doc = new_build(Template.HEROIC, template_provider=provider, name="Test Gadgeteer",
                    base_points=175, disad_points=0, experience=0)
    return apply(doc, buy_variable_power_pool(doc, vpp, template=heroic))


def _pool(hero, section="equipment"):
    from kirby_cost.objects.frameworks import is_vpp
    (v,) = [o for o in getattr(hero, section) if is_vpp(o)]
    return v


def test_pool_and_contents_are_bought(provider, heroic):
    doc = _bought(provider, heroic, _vpp())
    pool, gun = doc["equipment"]
    assert (pool["xmlid"], pool["levels"], pool["name"]) == ("VPP", 30, "test kit")
    assert [(a["xmlid"], a["levels"]) for a in pool["adders"]] == [("CONTROLCOST", 30)]
    assert gun["parent"] == pool["id"]


def test_costs_pool_plus_control(provider, heroic):
    """Pool 30 + Control Cost 30/2: 45, and its contents cost nothing more."""
    hero = build_from_json(_bought(provider, heroic, _vpp()))
    pool = _pool(hero)
    assert float(pool.real_cost) == 45.0
    assert [float(o.real_cost) for o in hero.equipment if o.parent is pool] == [0.0]


def test_empty_pool_is_fine(provider, heroic):
    doc = _bought(provider, heroic, _vpp(contents=()))
    assert [o["xmlid"] for o in doc["equipment"]] == ["VPP"]


def test_modifiers_go_on_the_pool(provider, heroic):
    doc = _bought(provider, heroic, _vpp(modifiers=(Pick("OIHID", 0, None),)))
    assert [m["xmlid"] for m in doc["equipment"][0]["modifiers"]] == ["OIHID"]


def test_content_of_another_kind_is_refused():
    with pytest.raises(ValueError, match="POWER"):
        _vpp(contents=(_rifle(Kind.POWER),))


def test_a_skill_pool_is_refused():
    with pytest.raises(ValueError, match="POWER or EQUIPMENT"):
        VariablePowerPoolPurchase(Kind.SKILL, "x", 30, 30, (), ())


def test_pool_and_control_must_be_positive():
    with pytest.raises(ValueError, match="pool"):
        _vpp(pool=0)
    with pytest.raises(ValueError, match="control"):
        _vpp(control=0)


def test_removed_vpp_is_refused(provider, heroic):
    rules = CampaignRules(provider)
    rules.remove("VPP")
    with use_campaign_rules(rules):
        with pytest.raises(RemovedFromCampaign, match="VPP"):
            _bought(provider, heroic, _vpp())


def test_judged_build_is_sound(provider, heroic):
    doc = _bought(provider, heroic, _vpp(kind=Kind.POWER))
    assert judge(doc, limits=(), template_provider=provider, gear=POINTS).problems == ()


def test_round_trips_through_hdc(provider, heroic, tmp_path):
    hero = build_from_json(_bought(provider, heroic, _vpp()))
    path = tmp_path / "gadgeteer.hdc"
    write_hdc(hero, str(path))
    again = HDCLoader().load_file(str(path))
    assert float(_pool(again).real_cost) == float(_pool(hero).real_cost)
    assert [o.name for o in again.equipment if o.parent is _pool(again)] == ["test rifle"]
