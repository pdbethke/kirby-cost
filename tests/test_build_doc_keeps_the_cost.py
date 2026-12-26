"""The stored form of a character costs what the character costs.

`to_build_json` is what kirby-build-store keeps in a database. It left out what some purchases are
priced by, so a stored build was cheaper (or, once, dearer) than its .hdc: 43 of 899 characters on
2026-12-25, the worst by 897 points. `test_build_doc_fidelity` could not see it: that gate reads the
other JSON form, `hero.export(format="json")`, which is the element tree itself.
"""
from __future__ import annotations

import pytest

from kirby_cost.io.build_json import build_from_json, to_build_json
from kirby_cost.io.hdc_loader import HDCLoader
from tests.corpus import corpus_root
from tests.export_survey import no_corpus


def _doc(**sections) -> dict:
    return {"name": "Test", "template": "builtIn.Superheroic6E.hdt", "base_points": 400,
            "disad_points": 75, "experience": 0, "characteristics": [], "powers": [], "skills": [],
            "perks": [], "talents": [], "disadvantages": [], **sections}


def _again(section: str, obj: dict):
    """``obj`` loaded, written back and loaded again: (first, its doc, second)."""
    first = build_from_json(_doc(**{section: [{"id": "1", **obj}]}))
    doc = to_build_json(first)
    return getattr(first, section)[0], doc[section][0], getattr(build_from_json(doc), section)[0]


@pytest.mark.parametrize("xmlid", ["FOLLOWER", "VEHICLE_BASE"])
def test_a_follower_or_vehicle_keeps_its_points_and_number(xmlid):
    first, doc, again = _again("perks", {
        "xmlid": xmlid, "base_points": 200, "disad_points": 50, "multiples": 8})
    assert (doc["base_points"], doc["disad_points"], doc["multiples"]) == (200, 50, 8)
    assert first.real_cost == again.real_cost == 55        # 200/5, and 5 for each of 3 doublings


def test_a_duplicate_keeps_its_points_and_number():
    first, doc, again = _again("powers", {"xmlid": "DUPLICATION", "points": 200, "multiples": 4})
    assert (doc["points"], doc["multiples"]) == (200, 4)
    assert first.real_cost == again.real_cost == 50


def test_two_of_one_weapon_stay_two():
    one = _again("powers", {"xmlid": "RKA", "levels": 2, "input": "ED"})[0]
    first, doc, again = _again("powers", {"xmlid": "RKA", "levels": 2, "input": "ED", "quantity": 2})
    assert doc["quantity"] == 2
    assert first.real_cost == again.real_cost == one.real_cost + 5


def test_a_modifier_stated_as_shared_stays_shared():
    """A Naked Advantage is priced by its own, non-private, Advantages. The template marks some
    private; a character's file says otherwise."""
    first, doc, again = _again("powers", {
        "xmlid": "NAKEDMODIFIER", "levels": 60,
        "modifiers": [{"xmlid": "NOSKILLROLL", "base_cost": 1.0, "private": False}]})
    assert doc["modifiers"][0]["private"] is False
    assert first.active_cost == again.active_cost == 60


def test_an_area_keeps_its_multiplier_and_a_modifier_its_comments():
    first, doc, again = _again("powers", {"xmlid": "ENERGYBLAST", "levels": 8, "input": "ED", "modifiers": [
        {"xmlid": "AOE", "option_id": "RADIUS", "levels": 8, "multiplier": 4.0, "comments": "at dusk"}]})
    kept = doc["modifiers"][0]
    assert (kept["multiplier"], kept["comments"]) == (4.0, "at dusk")
    assert again.assigned_modifiers[0].comments == "at dusk"
    assert first.active_cost == again.active_cost


def test_a_barrier_keeps_how_its_defense_is_split():
    _, doc, again = _again("powers", {"xmlid": "FORCEWALL", "levels": 20, "pd_levels": 12, "ed_levels": 8})
    assert (doc["pd_levels"], doc["ed_levels"]) == (12, 8)
    assert (again.pd_levels, again.ed_levels) == (12, 8)


def test_the_rules_a_file_turns_on_are_stated():
    """Language Similarities lowers what a language costs beside one like it; the other keeps a STR
    remainder as half a die. Off is the absence, as HD reads it."""
    plain = _doc()
    assert not {"language_similarities", "increased_damage_differentiation"} & set(
        to_build_json(build_from_json(plain)))
    doc = {**plain, "language_similarities": True, "increased_damage_differentiation": True}
    hero = build_from_json(doc)
    assert hero.rules.language_similarities_used and hero.rules.use_increased_damage_differentiation()
    again = to_build_json(hero)
    assert again["language_similarities"] is again["increased_damage_differentiation"] is True


def test_a_custom_power_keeps_what_it_does():
    """No template defines one, so what the document leaves out is lost."""
    what = {"does_body": True, "does_damage": True, "does_knockback": True, "killing": True,
            "defense": "NORMAL", "uses_end": False, "visible": True, "range": "LOS",
            "duration": "PERSISTENT", "target": "DCV", "end_column": "var", "use_end_column": True}
    _, doc, again = _again("powers", {"xmlid": "CUSTOMPOWER", "base_cost": 10.0, **what})
    assert {k: doc[k] for k in what} == what
    assert (again.orig_duration, again.range, again.defense, again.orig_uses_end) == (
        "PERSISTENT", "LOS", "NORMAL", False)


def test_a_linked_power_keeps_its_link_and_a_megascale_its_scale():
    doc = _doc(powers=[
        {"id": "11", "xmlid": "ENERGYBLAST", "levels": 8, "input": "ED"},
        {"id": "12", "xmlid": "FLIGHT", "levels": 10, "modifiers": [
            {"xmlid": "LINKED", "linked_to": "11"},
            {"xmlid": "MEGASCALE", "levels": 1, "scale": "1m = 10 km"}]}])
    linked, mega = to_build_json(build_from_json(doc))["powers"][1]["modifiers"]
    assert (linked["linked_to"], mega["scale"]) == ("11", "1m = 10 km")


def test_a_custom_adder_keeps_its_name_and_a_custom_skill_its_roll():
    _, doc, again = _again("skills", {
        "xmlid": "CUSTOMSKILL", "base_cost": 5.0, "roll": 15,
        "adders": [{"xmlid": "GENERIC_OBJECT", "base_cost": 3.0, "alias": "+3 OCV"}]})
    assert (doc["roll"], again.roll_value) == (15, 15)
    assert doc["adders"][0]["alias"] == "+3 OCV"


def test_what_a_talent_rolls_on_and_standard_effect_are_kept():
    _, doc, _ = _again("talents", {"xmlid": "COMBAT_SENSE", "characteristic": "INT"})
    assert doc["characteristic"] == "INT"
    _, doc, again = _again("powers", {"xmlid": "DRAIN", "levels": 3, "use_standard_effect": True})
    assert doc["use_standard_effect"] is True and again.use_standard_effect is True


#: The corpus in slices, so `pytest -n` can share it out; together they are every file.
SLICES = 16


@no_corpus
@pytest.mark.parametrize("part", range(SLICES))
def test_every_character_costs_the_same_stored(part):
    off = []
    files = sorted(p for p in corpus_root().rglob("*.hdc") if not p.name.startswith("._"))
    for path in files[part::SLICES]:
        hero = HDCLoader().load_file(str(path))
        costs = hero.total_points
        doc = to_build_json(hero)
        once = build_from_json(doc)
        stored = once.total_points
        # A store writes what the engine writes back of the doc, so it must cost the same again.
        twice = build_from_json(to_build_json(once)).total_points
        if not costs == stored == twice:
            off.append(f"{path.name}: {costs:g} stored {stored:g}, again {twice:g}")
    assert not off, f"{len(off)} characters:\n" + "\n".join(off[:40])
