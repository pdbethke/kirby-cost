"""A GM removes a power from the campaign, through the campaign's rules.

Peter, 2026-12-02: "all powers on lists unless a gm removes the power from
the campaign", "using our override system". Every power may be bought and
may go on a GM's gear list; what a GM does not want, the GM removes, and
the campaign's `CampaignRules` say so.

A removal never changes a cost. A character who already carries a removed
power still loads and costs as written (Peter's characters as written); the
builder refuses to BUY one, and `judge` reports one.
"""
from __future__ import annotations

import pytest

from kirby_cost.builder import (
    Gear, GearEconomy, Kind, ListedItem, MultipowerPurchase, Pick, Problem, Purchase, Slot, Template, apply,
    buy, buy_multipower, judge, new_build,
)
from kirby_cost.builder.purchases import RemovedFromCampaign
from kirby_cost.campaign import CampaignRules, use_campaign_rules
from kirby_cost.template.hdt_provider import HDTTemplateProvider

POINTS = Gear(GearEconomy.POINTS, ())


@pytest.fixture(scope="module")
def provider():
    return HDTTemplateProvider()


@pytest.fixture(scope="module")
def heroic(provider):
    return provider.for_template(Template.HEROIC.value)


def _rules(provider, *xmlids):
    rules = CampaignRules(provider)
    for x in xmlids:
        rules.remove(x)
    return rules


def _blast(kind=Kind.POWER, modifiers=()):
    return Purchase(kind, "ENERGYBLAST", 6, "test blast", None, (), modifiers, "ED")


def _doc(provider):
    return new_build(Template.HEROIC, template_provider=provider, name="Test Caster",
                     base_points=175, disad_points=0, experience=0)


# ── the rules ─────────────────────────────────────────────────────────────

def test_removed_is_listed(provider):
    rules = _rules(provider, "ENERGYBLAST", "VPP")
    assert rules.removed() == frozenset({"ENERGYBLAST", "VPP"})
    assert rules.is_removed("ENERGYBLAST") and not rules.is_removed("RKA")


def test_a_name_the_template_never_heard_of_is_refused(provider):
    with pytest.raises(ValueError, match="ENERGYBLAZT"):
        _rules(provider, "ENERGYBLAST".replace("ST", "ZT"))


def test_frameworks_can_be_removed(provider):
    """A Multipower and a VPP are no template entries (HD builds them in
    code), and a GM may still remove either."""
    assert _rules(provider, "MULTIPOWER", "VPP").removed() == frozenset({"MULTIPOWER", "VPP"})


def test_a_removal_is_a_change(provider):
    assert bool(_rules(provider, "ENERGYBLAST"))


def test_a_removal_changes_no_cost(provider, heroic):
    doc = _doc(provider)
    doc = apply(doc, [buy(doc, _blast(), template=heroic)])
    before = judge(doc, limits=(), template_provider=provider, gear=POINTS)
    with use_campaign_rules(_rules(provider, "ENERGYBLAST")):
        after = judge(doc, limits=(), template_provider=provider, gear=POINTS)
    assert after.total_points == before.total_points


# ── the builder refuses ───────────────────────────────────────────────────

def test_buying_a_removed_power_is_refused(provider, heroic):
    doc = _doc(provider)
    with use_campaign_rules(_rules(provider, "ENERGYBLAST")):
        with pytest.raises(RemovedFromCampaign, match="ENERGYBLAST"):
            buy(doc, _blast(), template=heroic)


def test_a_removed_modifier_is_refused(provider, heroic):
    doc = _doc(provider)
    with use_campaign_rules(_rules(provider, "FOCUS")):
        with pytest.raises(RemovedFromCampaign, match="FOCUS"):
            buy(doc, _blast(modifiers=(Pick("FOCUS", 0, "OAF"),)), template=heroic)


def test_a_removed_framework_is_refused(provider, heroic):
    doc = _doc(provider)
    mp = MultipowerPurchase(Kind.POWER, "test pool", 30, (), (Slot(_blast(), fixed=True),))
    with use_campaign_rules(_rules(provider, "MULTIPOWER")):
        with pytest.raises(RemovedFromCampaign, match="MULTIPOWER"):
            buy_multipower(doc, mp, template=heroic)


def test_a_gear_list_naming_a_removed_power_is_refused(provider, heroic):
    doc = _doc(provider)
    rifle = Purchase(Kind.EQUIPMENT, "RKA", 2, "test rifle", None, (),
                     (Pick("FOCUS", 0, "OAF"),), "PD")
    with use_campaign_rules(_rules(provider, "RKA")):
        with pytest.raises(RemovedFromCampaign, match="RKA"):
            judge(doc, limits=(), template_provider=provider,
                  gear=Gear(GearEconomy.MONEY, (ListedItem(rifle, Template.HEROIC),)))


# ── judge reports ─────────────────────────────────────────────────────────

def test_a_carried_removed_power_is_reported(provider, heroic):
    doc = _doc(provider)
    doc = apply(doc, [buy(doc, _blast(), template=heroic)])
    (blast_id,) = [o["id"] for o in doc["powers"] if o["xmlid"] == "ENERGYBLAST"]
    with use_campaign_rules(_rules(provider, "ENERGYBLAST")):
        (problem,) = judge(doc, limits=(), template_provider=provider, gear=POINTS).problems
    assert (problem.kind, problem.hd_id, problem.xmlid) == (
        Problem.Kind.REMOVED_FROM_CAMPAIGN, blast_id, "ENERGYBLAST")


def test_a_carried_removed_modifier_names_its_purchase(provider, heroic):
    doc = _doc(provider)
    doc = apply(doc, [buy(doc, _blast(modifiers=(Pick("FOCUS", 0, "OAF"),)), template=heroic)])
    (blast_id,) = [o["id"] for o in doc["powers"]]
    with use_campaign_rules(_rules(provider, "FOCUS")):
        (problem,) = judge(doc, limits=(), template_provider=provider, gear=POINTS).problems
    assert (problem.kind, problem.hd_id, problem.xmlid) == (
        Problem.Kind.REMOVED_FROM_CAMPAIGN, blast_id, "FOCUS")


def test_a_carried_removed_framework_is_reported_once(provider, heroic):
    doc = _doc(provider)
    mp = MultipowerPurchase(Kind.POWER, "test pool", 30, (), (Slot(_blast(), fixed=True),))
    doc = apply(doc, buy_multipower(doc, mp, template=heroic))
    fw_id = doc["powers"][0]["id"]
    with use_campaign_rules(_rules(provider, "MULTIPOWER")):
        (problem,) = judge(doc, limits=(), template_provider=provider, gear=POINTS).problems
    assert (problem.kind, problem.hd_id, problem.xmlid) == (
        Problem.Kind.REMOVED_FROM_CAMPAIGN, fw_id, "MULTIPOWER")


def test_no_rules_no_report(provider, heroic):
    doc = _doc(provider)
    doc = apply(doc, [buy(doc, _blast(), template=heroic)])
    assert judge(doc, limits=(), template_provider=provider, gear=POINTS).problems == ()
