"""The builder's second layer: a purchase named by XMLID, filled from the template.

An AI building an NPC, a base or a piece of equipment (Peter, 2026-11-24)
asks for "Energy Blast, 8 levels, 0 END" and never writes a build doc by
hand: the builder makes the purchase (a curated build-doc object), stating only what the purchase chose (XMLID,
levels, name, option, its adders and modifiers), and the loader fills every
cost from the character's template exactly as it does for an HD-saved file.

Everything named must exist in the template, or the purchase is refused by
name (`NotInTemplate`). Whether a modifier is LEGAL on the power is the
engine's validation layer's question, not this one's.
"""
from __future__ import annotations

import pytest

from kirby_cost.builder import (
    AliasedPick, Kind, NotInTemplate, Pick, Purchase, Section, Template, apply, buy,
    Gear, GearEconomy, ListedItem, judge, new_build,
)
from kirby_cost.io.build_json import build_from_json, to_build_json
from kirby_cost.io.formats import load_build
from kirby_cost.template.hdt_provider import HDTTemplateProvider
from tests.corpus import require_authored_hdc


@pytest.fixture(scope="module")
def template():
    return HDTTemplateProvider()


@pytest.fixture(scope="module")
def ravel():
    return to_build_json(load_build(str(require_authored_hdc("Ravel")), format="hdc"))


def _blast(**over):
    fields = dict(kind=Kind.POWER, xmlid="ENERGYBLAST", levels=8,
                  name="Test Blast", option=None, adders=(), modifiers=(), input="ED")
    fields.update(over)
    return Purchase(**fields)


def _bought(doc, purchase, template):
    edit = buy(doc, purchase, template=template)
    out = apply(doc, [edit])
    hero = build_from_json(out)
    new_id = edit.obj["id"]
    every = (list(hero.powers) + list(hero.skills) + list(hero.perks)
             + list(hero.talents) + list(hero.equipment) + list(hero.complications))
    (obj,) = [o for o in every if str(o.id) == new_id]
    return out, obj


def test_a_power_by_xmlid_costs_what_the_template_says(ravel, template):
    _, blast = _bought(ravel, _blast(), template)
    assert blast.active_cost == 40              # 5 points a die (6E1 p.191)


def test_a_modifier_with_an_option(ravel, template):
    zero_end = _blast(modifiers=(Pick(xmlid="REDUCEDEND", levels=0, option="ZERO"),))
    _, blast = _bought(ravel, zero_end, template)
    assert blast.active_cost == 60              # 0 END is +1/2 (6E1 p.344)


def test_an_adder(ravel, template):
    half = _blast(adders=(Pick(xmlid="PLUSONEHALFDIE", levels=0, option=None),))
    _, blast = _bought(ravel, half, template)
    assert blast.active_cost == 43              # +1/2d6 is 3 points


def test_a_skill(ravel, template):
    out, _ = _bought(ravel, Purchase(kind=Kind.SKILL, xmlid="CONCEALMENT", levels=0,
                                     name="", option=None, adders=(), modifiers=(),
                                     input=None),
                     template)
    assert build_from_json(out).total_points > build_from_json(ravel).total_points


def test_new_ids_are_new(ravel, template):
    one = buy(ravel, _blast(modifiers=(Pick("REDUCEDEND", 0, "ZERO"),)), template=template)
    two = buy(apply(ravel, [one]), _blast(), template=template)
    assert one.obj["id"] != two.obj["id"]
    apply(ravel, [one])                         # no ID collides with the build


def test_an_unknown_power_is_refused(ravel, template):
    with pytest.raises(NotInTemplate, match="NOSUCHPOWER"):
        buy(ravel, _blast(xmlid="NOSUCHPOWER"), template=template)


def test_an_unknown_option_is_refused(ravel, template):
    with pytest.raises(NotInTemplate, match="FREE"):
        buy(ravel, _blast(modifiers=(Pick("REDUCEDEND", 0, "FREE"),)), template=template)


def test_an_unknown_modifier_is_refused(ravel, template):
    with pytest.raises(NotInTemplate, match="NOSUCHMOD"):
        buy(ravel, _blast(modifiers=(Pick("NOSUCHMOD", 0, None),)), template=template)


def test_an_adder_the_power_does_not_have_is_refused(ravel, template):
    with pytest.raises(NotInTemplate, match="TROPICAL"):
        buy(ravel, _blast(adders=(Pick("TROPICAL", 0, None),)), template=template)


def test_equipment_goes_in_the_equipment_section(ravel, template):
    edit = buy(ravel, _blast(kind=Kind.EQUIPMENT), template=template)
    assert edit.section is Section.EQUIPMENT
    out = apply(ravel, [edit])
    assert edit.obj["id"] in {str(o.id) for o in build_from_json(out).equipment}


# ---- A defence names its split (6E1 p.275) ----------------------------------
#
# "A character must specify which types of defense his Resistant Protection
# provides ... when he buys the Resistant Protection" (6E1 p.275). HD costs the
# power by LEVELS, so a purchase with no split cost right and told combat
# nothing about which half was physical. A `DefensePurchase` states it.

def _armor(pd, ed, **over):
    from kirby_cost.builder import DefensePurchase

    fields = dict(kind=Kind.POWER, xmlid="FORCEFIELD", levels=pd + ed,
                  name="Test Armor", option=None, adders=(), modifiers=(), input=None,
                  pd=pd, ed=ed, md=0, powd=0)
    fields.update(over)
    return DefensePurchase(**fields)


def test_resistant_protection_states_its_split_and_costs_by_the_book(ravel, template):
    out, armor = _bought(ravel, _armor(8, 6), template)
    assert armor.active_cost == 21          # 3 CP per 2 points (6E1 p.275)
    (doc_obj,) = [o for o in out["powers"] if o.get("name") == "Test Armor"]
    assert (doc_obj["pd_levels"], doc_obj["ed_levels"]) == (8, 6)


def test_a_defence_bought_without_a_split_is_refused(ravel, template):
    with pytest.raises(ValueError, match="split"):
        buy(ravel, _blast(xmlid="FORCEFIELD", levels=14, name="No Split", input=None),
            template=template)


def test_the_split_must_add_up_to_the_levels(ravel, template):
    with pytest.raises(ValueError, match="add up"):
        buy(ravel, _armor(8, 6, levels=20), template=template)


def test_a_split_on_something_that_is_not_a_defence_is_refused(ravel, template):
    with pytest.raises(ValueError, match="split"):
        buy(ravel, _armor(4, 4, xmlid="ENERGYBLAST", levels=8, input="ED"), template=template)


# ---- An adder's chosen option is priced (6E1 p.426) --------------------------
#
# HD saves each adder with its chosen option's cost from the template. The
# builder wrote the option and not its cost, and the loader takes an adder's
# cost from what the file states, so every option-priced adder the workshop
# bought came out at the adder's bare default: a Common, Total Psychological
# Complication was worth 5 points (found building The Specialist, 2026-11-30).

def _psych(*adders):
    return Purchase(kind=Kind.COMPLICATION, xmlid="PSYCHOLOGICALLIMITATION", levels=0,
                    name="Test Psych", option=None, adders=adders, modifiers=(),
                    input="Never Leaves a Job Unfinished")


def _value(ravel, template, purchase):
    _, obj = _bought(ravel, purchase, template)
    return obj.real_cost


def test_a_psychological_complication_is_worth_what_the_book_says(ravel, template):
    common, total, strong = (Pick(xmlid="SITUATION", levels=0, option="COMMON"),
                             Pick(xmlid="INTENSITY", levels=0, option="TOTAL"),
                             Pick(xmlid="INTENSITY", levels=0, option="STRONG"))
    assert _value(ravel, template, _psych(common, total)) == 20    # coward (6E1 p.426)
    assert _value(ravel, template, _psych(common, strong)) == 15   # in love with X


def test_a_required_adder_left_out_is_refused(ravel, template):
    with pytest.raises(ValueError, match="INTENSITY"):
        buy(ravel, _psych(Pick(xmlid="SITUATION", levels=0, option="COMMON")), template=template)


# ---- What the template asks the purchase to say (INPUTLABEL) ----------------
#
# HD asks for an input wherever the template names one: an attack's "Vs.",
# a Hunted's name, a Psychological Complication's limitation. For an attack
# it is the PD/ED choice combat resolves against; the builder wrote none, and
# combat guessed ED for every Ranged Killing Attack (2026-11-30). The builder
# also wrote no ALIAS, so the sheet's text lost its words ("Killing Attack -
# Ranged", "Resistant Protection").

def _rka(input_):
    return Purchase(kind=Kind.POWER, xmlid="RKA", levels=2, name="Test Pistol", option=None,
                    adders=(), modifiers=(), input=input_)


def test_an_attack_must_say_what_stops_it(ravel, template):
    with pytest.raises(ValueError, match="Vs."):
        buy(ravel, _rka(None), template=template)
    with pytest.raises(ValueError, match="PD or ED"):
        buy(ravel, _rka("bullets"), template=template)


def test_an_attack_keeps_what_it_said_and_the_template_s_name(ravel, template):
    out, _ = _bought(ravel, _rka("PD"), template)
    (row,) = [o for o in out["powers"] if o.get("name") == "Test Pistol"]
    assert row["input"] == "PD"
    assert row["alias"] == "Killing Attack - Ranged"


def test_a_complication_names_its_limitation(ravel, template):
    common, total = (Pick(xmlid="SITUATION", levels=0, option="COMMON"),
                     Pick(xmlid="INTENSITY", levels=0, option="TOTAL"))
    with pytest.raises(ValueError, match="Limitation"):
        buy(ravel, Purchase(kind=Kind.COMPLICATION, xmlid="PSYCHOLOGICALLIMITATION", levels=0,
                            name="", option=None, adders=(common, total), modifiers=(),
                            input=None), template=template)


def test_nothing_is_said_where_the_template_asks_for_nothing(ravel, template):
    with pytest.raises(ValueError, match="takes no input"):
        buy(ravel, _blast(xmlid="REGENERATION", levels=1, option="1TURN", input="fast",
                          name="Test Regen"),
            template=template)


# A new character is built from the 6E template only. The provider also
# loads the earlier-edition template beside it, so it can READ characters
# that still carry its objects (ARMOR, DAMAGERESISTANCE...), and the builder
# bought from it too: The Specialist's "Two-Weapon Fighting (Ranged)" and
# "Rapid Attack (Ranged)" are earlier-edition skills, priced at 0 Active
# Points under 6E (2026-11-30). 6E has Two-Weapon Fighting and Rapid Attack,
# each covering HTH or Ranged.

def _skill(xmlid, name):
    return Purchase(kind=Kind.SKILL, xmlid=xmlid, levels=0, name=name, option=None,
                    adders=(), modifiers=(), input=None)


def test_a_skill_only_an_earlier_edition_defines_is_refused(ravel, template):
    for xmlid in ("TWO_WEAPON_FIGHTING_RANGED", "RAPID_ATTACK_RANGED"):
        with pytest.raises(NotInTemplate, match="earlier edition"):
            buy(ravel, _skill(xmlid, "Test"), template=template)


def test_the_6e_skill_is_bought_at_its_6e_price(ravel, template):
    _, twf = _bought(ravel, _skill("TWO_WEAPON_FIGHTING_HTH", "Test TWF"), template)
    assert twf.active_cost == 10


# HD writes every element's BASECOST, and the loader takes a purchase's
# base price from the element. The builder wrote none, so anything priced by
# its base came out short: an Agility Skill at its base roll cost 1 point
# (Acrobatics 14- on The Specialist), and Danger Sense lost its 15 base and
# kept only its adders (HD's own save of a Danger Sense states BASECOST 15
# with its adders' costs beside it).

def test_a_characteristic_skill_pays_its_base(ravel, template):
    _, acro = _bought(ravel, Purchase(kind=Kind.SKILL, xmlid="ACROBATICS", levels=0,
                                      name="Test Acrobatics", option=None, adders=(),
                                      modifiers=(), input=None), template)
    assert acro.active_cost == template.get_template_data("ACROBATICS", "skills").base_cost == 3


def test_a_talent_pays_its_base_and_its_adders(ravel, template):
    danger = Purchase(kind=Kind.TALENT, xmlid="DANGER_SENSE", levels=0, name="Test Danger Sense",
                      option=None, modifiers=(), input=None,
                      adders=(Pick("SENSITIVITY", 0, "ANY_DANGER"),
                              Pick("AREA", 0, "IMMEDIATE_VICINITY")))
    _, sense = _bought(ravel, danger, template)
    assert sense.active_cost == 15 + 10 + 5


def test_str_minimum_carries_its_number(template):
    """HD records a weapon's STR Minimum as the band option plus its number as
    the option's alias (6E2 p.199); a reload must give both back."""
    # STRMINIMUM is defined by the Heroic template, not Main6E: buy against
    # the chain the build's own template names.
    chain = template.for_template(Template.HEROIC.value)
    doc = new_build(Template.HEROIC, template_provider=template, name="Armed",
                    base_points=75, disad_points=0, experience=0)
    sword = Purchase(Kind.EQUIPMENT, "HKA", 1, "Test Sword", None, (),
                     (Pick("FOCUS", 0, "OAF"), AliasedPick("STRMINIMUM", 0, "9-13", alias="12")),
                     "PD")
    edit = buy(doc, sword, template=chain)
    out = apply(doc, [edit])
    for rebuilt in (out, to_build_json(build_from_json(out))):
        (hka,) = [o for o in build_from_json(rebuilt).equipment
                  if str(o.id) == edit.obj["id"]]
        (strmin,) = [m for m in hka.all_assigned_modifiers if m.xmlid == "STRMINIMUM"]
        assert strmin.selected_option.xmlid == "9-13"
        assert strmin.selected_option.alias == "12"
    # A money campaign whose list holds this sword (6E2 p.198).
    assert judge(out, limits=(), template_provider=template,
                 gear=Gear(GearEconomy.MONEY, (ListedItem(sword, Template.HEROIC),))).problems == ()


def test_an_alias_with_no_option_is_refused(ravel, template):
    chain = template.for_template(Template.HEROIC.value)
    doc = new_build(Template.HEROIC, template_provider=template, name="Armed",
                    base_points=75, disad_points=0, experience=0)
    sword = Purchase(Kind.EQUIPMENT, "HKA", 1, "Test Sword", None, (),
                     (AliasedPick("STRMINIMUM", 0, None, alias="12"),), "PD")
    with pytest.raises(ValueError, match="STRMINIMUM.*alias.*no option"):
        buy(doc, sword, template=chain)


def test_an_aliased_adder_is_refused(ravel, template):
    """A band's number is a modifier's; what an adder leaves to say is a DefinedPick."""
    bad = _blast(adders=(AliasedPick("PLUSONEHALFDIE", 0, None, alias="1"),))
    with pytest.raises(ValueError, match="ENERGYBLAST.*PLUSONEHALFDIE.*alias"):
        buy(ravel, bad, template=template)


@pytest.mark.parametrize("xmlid, value", [
    ("DOUBLEKB", 0.5), ("CONTINUOUS", 0.5), ("OIHID", -0.25),
])
def test_a_modifier_with_one_price_costs_it(ravel, template, xmlid, value):
    """No option and no levels: its one price is the template's BASECOST,
    which HD writes on every modifier it saves."""
    _, blast = _bought(ravel, _blast(modifiers=(Pick(xmlid, 0, None),)), template)
    assert blast.assigned_modifiers[0].total_value == value
