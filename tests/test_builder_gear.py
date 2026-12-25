"""The campaign's gear economy, judged (modern-arsenal spec, "kirby-cost: the
check"; plan 2026-12-02-judge-gear).

Whether gear is paid for with Character Points or with money is a campaign
setting (Peter, 2026-12-01). In a points campaign a weapon or armor is a
Power bought with points (6E2 p.198), so one in the Equipment section is
riding free. In a money campaign every Equipment purchase must be one of
the GM's list, and the list, not the power level, limits it (6E2 p.198).
"""
from __future__ import annotations

import pytest

from kirby_cost.builder import (
    AliasedPick, DefensePurchase, Gear, GearEconomy, Kind, Limit, ListedItem, Pick, Problem, Purchase, Template,
    apply, buy, judge, new_build,
)
from kirby_cost.io.build_json import build_from_json, to_build_json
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


def _sword(kind=Kind.EQUIPMENT, name="test sword", adders=(), modifiers=None):
    mods = modifiers if modifiers is not None else (
        Pick("FOCUS", 0, "OAF"), Pick("REALWEAPON", 0, None))
    return Purchase(kind, "HKA", 1, name, None, adders, mods, "PD")


def _vest():
    return DefensePurchase(Kind.EQUIPMENT, "FORCEFIELD", 8, "test vest", None, (),
                           (Pick("FOCUS", 0, "OIF"),), None, 4, 4, 0, 0)


def _on_heroic(purchase):
    return ListedItem(purchase, Template.HEROIC)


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
        Gear(GearEconomy.POINTS, (_on_heroic(_sword()),))


def test_a_power_is_not_gear():
    with pytest.raises(ValueError, match="HKA"):
        _on_heroic(_sword(kind=Kind.POWER))


def test_items_must_be_a_tuple():
    with pytest.raises(ValueError, match="tuple"):
        Gear(GearEconomy.MONEY, [_on_heroic(_sword())])


def test_a_bare_purchase_is_not_a_listed_item():
    """No default template: a purchase alone does not say what it is built on."""
    with pytest.raises(ValueError, match="ListedItem"):
        Gear(GearEconomy.MONEY, (_sword(),))


def test_a_listed_item_states_a_template():
    with pytest.raises(ValueError, match="Template"):
        ListedItem(_sword(), "builtIn.Heroic6E.hdt")


# ── POINTS ────────────────────────────────────────────────────────────────

def test_points_weapon_in_equipment(provider, heroic):
    doc = _doc(provider, heroic, _sword())
    (problem,) = judge(doc, limits=(), template_provider=provider, gear=POINTS).problems
    assert problem.kind is Problem.Kind.PAID_GEAR_IN_EQUIPMENT
    assert problem.hd_id == _equipment_id(doc, "test sword")
    assert "6E2 p.198" in problem.detail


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


# ── MONEY: on the list or not ─────────────────────────────────────────────

def _money(*items):
    """A list of ``items``, each built on the Heroic template."""
    return Gear(GearEconomy.MONEY, tuple(_on_heroic(i) for i in items))


def _gear_problems(doc, provider, gear):
    return judge(doc, limits=(), template_provider=provider, gear=gear).problems


def test_money_listed_item_is_fine(provider, heroic):
    doc = _doc(provider, heroic, _sword(), _vest())
    assert _gear_problems(doc, provider, _money(_sword(), _vest())) == ()


def test_money_renamed_copy_matches(provider, heroic):
    doc = _doc(provider, heroic, _sword(name="Grandad's sword"))
    assert _gear_problems(doc, provider, _money(_sword())) == ()


def test_money_changed_copy_does_not(provider, heroic):
    doc = _doc(provider, heroic, _sword(adders=(Pick("PLUSONEPIP", 0, None),)))
    (problem,) = _gear_problems(doc, provider, _money(_sword()))
    assert problem.kind is Problem.Kind.NOT_ON_THE_GEAR_LIST
    assert problem.hd_id == _equipment_id(doc, "test sword")
    assert "6E2 p.198" in problem.detail


def test_money_option_alias_counts(provider, heroic):
    def strmin(alias):
        return _sword(modifiers=(Pick("FOCUS", 0, "OAF"),
                                 AliasedPick("STRMINIMUM", 0, "9-13", alias=alias)))
    doc = _doc(provider, heroic, strmin("12"))
    (problem,) = _gear_problems(doc, provider, _money(strmin("11")))
    assert problem.kind is Problem.Kind.NOT_ON_THE_GEAR_LIST


def test_money_modifier_order_does_not_matter(provider, heroic):
    listed = _sword()
    doc = _doc(provider, heroic, _sword(modifiers=tuple(reversed(listed.modifiers))))
    assert _gear_problems(doc, provider, _money(listed)) == ()


def test_money_round_trips_through_hdc(provider, heroic, tmp_path):
    """Review Focus 1: a real character arrives as HD's file."""
    doc = _doc(provider, heroic, _sword(), _vest())
    path = tmp_path / "gunman.hdc"
    write_hdc(build_from_json(doc), path)
    reloaded = to_build_json(HDCLoader().load_file(str(path)))
    assert _gear_problems(reloaded, provider, _money(_sword(), _vest())) == ()


def _off_list_gun():
    return Purchase(Kind.EQUIPMENT, "RKA", 1, "test pistol", None, (),
                    (Pick("FOCUS", 0, "OAF"), Pick("REALWEAPON", 0, None)), "PD")


def test_money_item_in_a_list_folder_is_checked(provider, heroic):
    """Review Focus 3: a List folder groups gear; it hides nothing."""
    doc = _doc(provider, heroic, _off_list_gun())
    folder = {"id": "900", "xmlid": "LIST", "name": "Kit", "alias": "Kit"}
    doc = {**doc, "equipment": [folder, *({**e, "parent": "900"} for e in doc["equipment"])]}
    (problem,) = _gear_problems(doc, provider, _money(_sword()))
    assert problem.kind is Problem.Kind.NOT_ON_THE_GEAR_LIST
    assert problem.hd_id != "900"


def test_money_framework_is_one_purchase(provider, heroic):
    doc = _doc(provider, heroic, _sword())
    mp = {"id": "901", "xmlid": "MULTIPOWER", "base_cost": 15.0, "min_cost": 1.0,
          "max_cost": 9999.0, "alias": "Multipower", "name": "Arms"}
    doc = {**doc, "equipment": [mp, *({**e, "parent": "901"} for e in doc["equipment"])]}
    (problem,) = _gear_problems(doc, provider, _money(_sword()))
    assert (problem.kind, problem.hd_id) == (Problem.Kind.NOT_ON_THE_GEAR_LIST, "901")


def test_money_powers_are_not_policed(provider, heroic):
    doc = _doc(provider, heroic, _sword(kind=Kind.POWER))
    assert _gear_problems(doc, provider, _money()) == ()


def test_money_empty_list(provider, heroic):
    doc = _doc(provider, heroic, _goggles())
    (problem,) = _gear_problems(doc, provider, _money())
    assert problem.kind is Problem.Kind.NOT_ON_THE_GEAR_LIST


def test_points_framework_of_weapons_in_equipment(provider, heroic):
    """A Multipower of weapons in Equipment is paid gear too, reported once."""
    doc = _doc(provider, heroic, _sword())
    mp = {"id": "901", "xmlid": "MULTIPOWER", "base_cost": 15.0, "min_cost": 1.0,
          "max_cost": 9999.0, "alias": "Multipower", "name": "Arms"}
    doc = {**doc, "equipment": [mp, *({**e, "parent": "901"} for e in doc["equipment"])]}
    (problem,) = judge(doc, limits=(), template_provider=provider, gear=POINTS).problems
    assert (problem.kind, problem.hd_id) == (Problem.Kind.PAID_GEAR_IN_EQUIPMENT, "901")


# ── MONEY: the list limits listed gear, not the power level ───────────────

def _rifle(kind=Kind.EQUIPMENT, name="test rifle"):
    """RKA 2d6: 6 Damage Classes (6E2 p.97)."""
    return Purchase(kind, "RKA", 2, name, None, (),
                    (Pick("FOCUS", 0, "OAF"), Pick("REALWEAPON", 0, None)), "PD")


DC3 = Limit(Limit.Kind.DAMAGE_CLASSES, 3, None, (), False, ())


def _kinds(doc, provider, gear, limits=(DC3,)):
    return {(p.kind, p.hd_id)
            for p in judge(doc, limits=limits, template_provider=provider, gear=gear).problems}


def test_money_listed_gun_is_exempt(provider, heroic):
    doc = _doc(provider, heroic, _rifle())
    assert _kinds(doc, provider, _money(_rifle())) == set()


def test_money_offlist_gun_reports_both(provider, heroic):
    doc = _doc(provider, heroic, _rifle())
    gun = _equipment_id(doc, "test rifle")
    assert _kinds(doc, provider, _money(_sword())) == {
        (Problem.Kind.NOT_ON_THE_GEAR_LIST, gun), (Problem.Kind.OVER_LIMIT, gun)}


def test_money_same_gun_in_powers_is_limited(provider, heroic):
    doc = _doc(provider, heroic, _rifle(kind=Kind.POWER))
    (kind,) = {k for k, _ in _kinds(doc, provider, _money(_rifle()))}
    assert kind is Problem.Kind.OVER_LIMIT


def test_points_equipment_gun_is_still_limited(provider, heroic):
    doc = _doc(provider, heroic, _rifle())
    gun = _equipment_id(doc, "test rifle")
    assert _kinds(doc, provider, POINTS) == {
        (Problem.Kind.PAID_GEAR_IN_EQUIPMENT, gun), (Problem.Kind.OVER_LIMIT, gun)}


def test_exemption_leaves_totals_alone(provider, heroic):
    doc = _doc(provider, heroic, _rifle(), _rifle(kind=Kind.POWER, name="built-in rifle"))
    limited = judge(doc, limits=(DC3,), template_provider=provider, gear=_money(_rifle()))
    free = judge(doc, limits=(), template_provider=provider, gear=_money(_rifle()))
    assert (limited.total_points, limited.points_unspent) == (free.total_points,
                                                               free.points_unspent)


# ── Final-review findings (2026-12-02) ────────────────────────────────────

def test_money_compound_parts_count(provider, heroic):
    """A Compound Power is its parts: an empty compound on the list is not a
    compound holding a cannon (review finding 1)."""
    empty = Purchase(Kind.EQUIPMENT, "COMPOUNDPOWER", 0, "test kit", None, (), (), None)
    doc = _doc(provider, heroic, empty)
    (cannon,) = _doc(provider, heroic, _rifle())["equipment"]
    part = {k: v for k, v in cannon.items() if k not in ("id", "parent")}
    doc["equipment"][0]["sub_powers"] = [{"id": "9001", **part}]
    kinds = _kinds(doc, provider, _money(empty))
    assert (Problem.Kind.NOT_ON_THE_GEAR_LIST, doc["equipment"][0]["id"]) in kinds
    assert any(k is Problem.Kind.OVER_LIMIT for k, _ in kinds)


def test_money_cost_override_does_not_match(provider, heroic):
    """A listed sword whose doc rewrites a modifier's cost is not that sword
    (review finding 2)."""
    doc = _doc(provider, heroic, _sword())
    for mod in doc["equipment"][0]["modifiers"]:
        if mod["xmlid"] == "REALWEAPON":
            mod["base_cost"] = -2.0
    (problem,) = _gear_problems(doc, provider, _money(_sword()))
    assert problem.kind is Problem.Kind.NOT_ON_THE_GEAR_LIST


def test_money_duplicate_children_give_a_verdict(provider, heroic):
    """Two modifiers of one XMLID, only one with an option, are compared, not
    crashed on (review finding 3)."""
    doc = _doc(provider, heroic, _sword())
    doc["equipment"][0]["modifiers"].append({"xmlid": "FOCUS", "levels": 0})
    (problem,) = _gear_problems(doc, provider, _money(_sword()))
    assert problem.kind is Problem.Kind.NOT_ON_THE_GEAR_LIST


def test_money_unselected_adder_is_not_counted(provider, heroic):
    """A template adder is a choice, counted only when selected (review
    finding 4): an unselected one does not make a different sword."""
    doc = _doc(provider, heroic, _sword(adders=(Pick("PLUSONEPIP", 0, None),)))
    (adder,) = doc["equipment"][0]["adders"]
    adder["selected"] = False
    assert _gear_problems(doc, provider, _money(_sword())) == ()


def test_without_removes_a_grandchild_listed_before_its_parent():
    """Review finding 5: removal does not depend on document order."""
    from kirby_cost.builder.gear import without

    doc = {"equipment": [{"id": "3", "parent": "2"}, {"id": "2", "parent": "1"},
                         {"id": "1"}, {"id": "4"}]}
    assert without(doc, {"1"})["equipment"] == [{"id": "4"}]


# ── MONEY: a framework on the list (Peter, 2026-12-02: "gm's list should
#    not be constrained") ──────────────────────────────────────────────────

from kirby_cost.builder import MultipowerPurchase, Slot, buy_multipower  # noqa: E402


def _arms(sword_fixed=True, rifle=None):
    return MultipowerPurchase(Kind.EQUIPMENT, "test arms", 30, (), (
        Slot(_sword(), fixed=sword_fixed), Slot(rifle or _rifle(), fixed=True)))


def _with_arms(provider, heroic, arms):
    doc = _doc(provider, heroic)
    return apply(doc, buy_multipower(doc, arms, template=heroic))


def test_gear_holds_a_multipower():
    assert _money(_arms()).items == (ListedItem(_arms(), Template.HEROIC),)


def test_a_power_multipower_is_not_gear():
    mp = MultipowerPurchase(Kind.POWER, "x", 30, (), (Slot(_sword(kind=Kind.POWER), fixed=True),))
    with pytest.raises(ValueError, match="POWER"):
        _on_heroic(mp)


def test_money_listed_multipower_is_fine(provider, heroic):
    doc = _with_arms(provider, heroic, _arms())
    assert _gear_problems(doc, provider, _money(_arms())) == ()


def test_money_listed_multipower_is_exempt(provider, heroic):
    doc = _with_arms(provider, heroic, _arms())
    assert _kinds(doc, provider, _money(_arms())) == set()


def test_money_multipower_with_another_slot_is_not_listed(provider, heroic):
    big = Purchase(Kind.EQUIPMENT, "RKA", 3, "test rifle", None, (),
                   (Pick("FOCUS", 0, "OAF"), Pick("REALWEAPON", 0, None)), "PD")
    doc = _with_arms(provider, heroic, _arms(rifle=big))
    (problem,) = _gear_problems(doc, provider, _money(_arms()))
    assert problem.kind is Problem.Kind.NOT_ON_THE_GEAR_LIST
    assert problem.hd_id == doc["equipment"][0]["id"]


def test_money_variable_slot_is_not_the_fixed_one(provider, heroic):
    doc = _with_arms(provider, heroic, _arms(sword_fixed=False))
    (problem,) = _gear_problems(doc, provider, _money(_arms()))
    assert problem.kind is Problem.Kind.NOT_ON_THE_GEAR_LIST


def test_money_multipower_round_trips_through_hdc(provider, heroic, tmp_path):
    doc = _with_arms(provider, heroic, _arms())
    path = tmp_path / "armed.hdc"
    write_hdc(build_from_json(doc), path)
    reloaded = to_build_json(HDCLoader().load_file(str(path)))
    assert _gear_problems(reloaded, provider, _money(_arms())) == ()


def test_money_listed_slot_alone_does_not_list_the_multipower(provider, heroic):
    doc = _with_arms(provider, heroic, _arms())
    (problem,) = _gear_problems(doc, provider, _money(_sword(), _rifle()))
    assert problem.hd_id == doc["equipment"][0]["id"]


# ── MONEY: a VPP on the list (Peter, 2026-12-02: "vpp lists yes"). Its
#    contents change in play, so it matches on the pool alone. ───────────

from kirby_cost.builder import VariablePowerPoolPurchase, buy_variable_power_pool  # noqa: E402


def _kit(pool=30, contents=None):
    return VariablePowerPoolPurchase(Kind.EQUIPMENT, "test kit", pool, 30, (),
                                     contents if contents is not None else (_rifle(),))


def _with_kit(provider, heroic, kit):
    doc = _doc(provider, heroic)
    return apply(doc, buy_variable_power_pool(doc, kit, template=heroic))


def test_money_listed_vpp_is_fine(provider, heroic):
    doc = _with_kit(provider, heroic, _kit())
    assert _kinds(doc, provider, _money(_kit())) == set()


def test_money_vpp_matches_whatever_it_holds(provider, heroic):
    doc = _with_kit(provider, heroic, _kit(contents=(_sword(),)))
    assert _gear_problems(doc, provider, _money(_kit())) == ()


def test_money_bigger_pool_is_not_listed(provider, heroic):
    doc = _with_kit(provider, heroic, _kit(pool=40))
    (problem,) = _gear_problems(doc, provider, _money(_kit()))
    assert problem.kind is Problem.Kind.NOT_ON_THE_GEAR_LIST


def test_money_vpp_round_trips_through_hdc(provider, heroic, tmp_path):
    doc = _with_kit(provider, heroic, _kit())
    path = tmp_path / "kit.hdc"
    write_hdc(build_from_json(doc), path)
    reloaded = to_build_json(HDCLoader().load_file(str(path)))
    assert _gear_problems(reloaded, provider, _money(_kit())) == ()


# ── MONEY: an item is read on its own template, whatever the character's
#    (Peter, 2026-12-25: a superheroic character may carry a Heroic gun) ──

def _gun(strength="5"):
    """A pistol with a STR Minimum, which only the Heroic template has."""
    return Purchase(Kind.EQUIPMENT, "RKA", 1, "test pistol", None, (),
                    (Pick("FOCUS", 0, "OAF"), Pick("REALWEAPON", 0, None),
                     AliasedPick("STRMINIMUM", 0, "4-8", strength)), "PD")


def _superhero(provider, heroic, *purchases):
    """A Superheroic build carrying ``purchases``, each bought on the Heroic template."""
    doc = new_build(Template.SUPERHEROIC, template_provider=provider, name="Test Hero",
                    base_points=400, disad_points=0, experience=0)
    return {**doc, "equipment": _doc(provider, heroic, *purchases)["equipment"]}


def test_a_heroic_gun_on_the_list_refuses_no_superhero(provider, heroic):
    """The defect: a list naming a Heroic item could not be bought on a Superheroic build's
    template, so a character who never touched the gun was refused."""
    assert _gear_problems(_superhero(provider, heroic), provider, _money(_gun())) == ()


def test_a_superhero_carries_a_listed_heroic_gun(provider, heroic):
    doc = _superhero(provider, heroic, _gun())
    assert _gear_problems(doc, provider, _money(_gun())) == ()


def test_a_superheros_gun_that_is_not_the_listed_one_is_named(provider, heroic):
    doc = _superhero(provider, heroic, _gun(strength="8"))
    kinds = {p.kind for p in _gear_problems(doc, provider, _money(_gun()))}
    assert Problem.Kind.NOT_ON_THE_GEAR_LIST in kinds


def test_a_list_may_hold_items_of_two_templates(provider, heroic):
    """The same list serves both: a Heroic gun and a Superheroic item."""
    gear = Gear(GearEconomy.MONEY, (_on_heroic(_gun()),
                                    ListedItem(_goggles(), Template.SUPERHEROIC)))
    assert _gear_problems(_superhero(provider, heroic, _gun(), _goggles()), provider, gear) == ()


def test_the_limits_leave_a_listed_heroic_gun_out_of_a_superheros_measure(provider, heroic):
    """The list limits gear, not the power level (6E2 p.198), across templates too."""
    doc = _superhero(provider, heroic, _gun())
    cap = Limit(Limit.Kind.ACTIVE_POINTS, 10, characteristic=None, counts=None, doubling=None,
                adders=None)
    on = judge(doc, limits=(cap,), template_provider=provider, gear=_money(_gun())).problems
    off = judge(doc, limits=(cap,), template_provider=provider, gear=_money()).problems
    assert [p for p in on if p.kind is Problem.Kind.OVER_LIMIT] == []
    assert [p for p in off if p.kind is Problem.Kind.OVER_LIMIT] != []
