"""What the player must define, the builder will not buy undefined.

Peter, 2026-12-15: "you always need to define circumstances", as you always
name the defense an Attack Versus Alternate Defense is stopped by (6E1
p.325). The Specialist went out with a Deadly Blow for "[very limited
circumstances]": the template's blank, never filled in.

The template leaves such a blank in three ways (an INPUTLABEL, a bracketed
placeholder, an empty option); for a few Modifiers the BOOK asks and the
template's option only prices the answer. A definition must also outlive the
build doc, or a stored character loses it.
"""
from __future__ import annotations

import pytest

from kirby_cost.builder import (
    AliasedPick, DefinedPick, Kind, MultipowerPurchase, Pick, Purchase, Slot,
    Template, apply, buy, buy_multipower, new_build,
)
from kirby_cost.io.build_json import build_from_json, to_build_json
from kirby_cost.io.formats import load_build
from kirby_cost.io.hdc_writer import hero_to_bytes
from kirby_cost.template.hdt_provider import HDTTemplateProvider


@pytest.fixture(scope="module")
def provider():
    return HDTTemplateProvider()


@pytest.fixture(scope="module")
def heroic(provider):
    return provider.for_template(Template.HEROIC.value)


@pytest.fixture
def empty(provider):
    return new_build(Template.HEROIC, template_provider=provider, name="Nobody",
                     base_points=175, disad_points=0, experience=0)


def _blast(*modifiers):
    return Purchase(Kind.POWER, "ENERGYBLAST", 8, "Bolt", None, (), modifiers, "ED")


def _talent(xmlid, option, said):
    return Purchase(Kind.TALENT, xmlid, 1, "Trick", option, (), (), said)


def _transform(healed_by):
    return Purchase(Kind.POWER, "TRANSFORM", 3, "Hex", "SEVERE", (healed_by,), (),
                    "a man into a statue")


def _mod(empty, template, pick):
    (mod,) = buy(empty, _blast(pick), template=template).obj["modifiers"]
    return mod


# -- the template asks with a label ------------------------------------------

def test_an_avad_names_its_defense(empty, heroic):
    mod = _mod(empty, heroic, DefinedPick("AVAD", 0, "VERYRARE", "Life Support (breathing)"))
    assert mod["input"] == "Life Support (breathing)"
    assert "option_alias" not in mod


def test_an_avad_with_no_defense_is_refused(empty, heroic):
    with pytest.raises(ValueError, match="AVAD.*'Defense'"):
        _mod(empty, heroic, Pick("AVAD", 0, "VERYRARE"))


def test_an_option_alias_does_not_stand_in_for_the_defense(empty, heroic):
    """An AVAD's defense is asked for by label (6E1 p.325); an `AliasedPick`
    says only a band's number, so it left the defense unnamed."""
    with pytest.raises(ValueError, match="AVAD.*DefinedPick"):
        _mod(empty, heroic, AliasedPick("AVAD", 0, "VERYRARE", alias="12"))


def test_a_framework_modifier_is_held_to_the_same_rule(empty, heroic):
    mp = MultipowerPurchase(Kind.POWER, "Tricks", 40, (Pick("UNIFIEDPOWER", 0, None),),
                            (Slot(_blast(), True),))
    with pytest.raises(ValueError, match="UNIFIEDPOWER.*'Powers'"):
        buy_multipower(empty, mp, template=heroic)


def test_an_adder_the_template_labels_is_defined(empty, heroic):
    def gambling(pick):
        return Purchase(Kind.SKILL, "GAMBLING", 0, "Cards", None, (pick,), (), None)
    with pytest.raises(ValueError, match="GAMBLING.*OTHER.*'Type'"):
        buy(empty, gambling(Pick("OTHER", 0, None)), template=heroic)
    edit = buy(empty, gambling(DefinedPick("OTHER", 0, None, "Faro")), template=heroic)
    assert edit.obj["adders"][0]["input"] == "Faro"


# -- the template leaves a bracketed blank ------------------------------------

@pytest.mark.parametrize("xmlid, option", [
    ("DEADLYBLOW", "VERYLIMITED"), ("DEADLYBLOW", "ANY"), ("WEAPON_MASTER", "LIMITED")])
def test_a_talents_blank_is_filled(empty, heroic, xmlid, option):
    obj = buy(empty, _talent(xmlid, option, "from ambush"), template=heroic).obj
    assert (obj["option_id"], obj["option_alias"]) == (option, "from ambush")
    with pytest.raises(ValueError, match=f"{xmlid}.*must define"):
        buy(empty, _talent(xmlid, option, None), template=heroic)


def test_the_words_around_the_blank_are_kept(empty, heroic):
    obj = buy(empty, _talent("STRIKING_APPEARANCE", "GROUP", "gamblers"), template=heroic).obj
    assert obj["option_alias"] == "vs. gamblers"


def test_a_talents_blank_must_be_chosen_before_it_is_filled(empty, heroic):
    """No option is the same omission: nobody said how limited."""
    with pytest.raises(ValueError, match="DEADLYBLOW.*names no option"):
        buy(empty, _talent("DEADLYBLOW", None, None), template=heroic)


def test_an_option_with_no_blank_takes_no_definition(empty, heroic):
    obj = buy(empty, _talent("WEAPON_MASTER", "ANYHTH", None), template=heroic).obj
    assert "option_alias" not in obj
    with pytest.raises(ValueError, match="WEAPON_MASTER.*takes no"):
        buy(empty, _talent("WEAPON_MASTER", "ANYHTH", "knives"), template=heroic)


def test_a_blank_in_the_modifiers_own_name_is_filled(empty, heroic):
    mod = _mod(empty, heroic, DefinedPick("CANNOTBEUSEDWITH", 0, None, "Multiple Attack"))
    assert mod["alias"] == "Cannot Be Used With Multiple Attack"
    with pytest.raises(ValueError, match="CANNOTBEUSEDWITH.*must define"):
        _mod(empty, heroic, Pick("CANNOTBEUSEDWITH", 0, None))


def test_a_number_range_in_brackets_is_not_a_blank(empty, heroic):
    """Crew-Served's "[3-4] people" says what it means."""
    assert _mod(empty, heroic, Pick("CREWSERVED", 0, "3-4"))["option_id"] == "3-4"


# -- the template's option is empty -------------------------------------------

def test_a_transform_says_how_it_heals(empty, heroic):
    """6E1 p.307: the way back is defined when the Power is bought."""
    edit = buy(empty, _transform(DefinedPick("HEALEDBY", 0, "METHOD", "a kiss")),
               template=heroic)
    assert edit.obj["adders"][0]["option_alias"] == "a kiss"
    with pytest.raises(ValueError, match="TRANSFORM.*HEALEDBY.*must define"):
        buy(empty, _transform(Pick("HEALEDBY", 0, "METHOD")), template=heroic)


# -- the book asks and the option only prices it ------------------------------

@pytest.mark.parametrize("xmlid, option", [
    ("LIMITEDPOWER", "2"), ("CONDITIONALPOWER", "COMMON"), ("TRIGGER", "SET"),
    ("SIDEEFFECTS", "MAJOR"), ("ONLYAGAINSTLIMITEDTYPE", "RARE"),
    ("LIMITEDSPECIALEFFECT", "COMMON")])
def test_a_priced_circumstance_is_stated(empty, heroic, xmlid, option):
    mod = _mod(empty, heroic, DefinedPick(xmlid, 0, option, "on Sundays"))
    assert (mod["option_id"], mod["option_alias"]) == (option, "on Sundays")
    with pytest.raises(ValueError, match=f"{xmlid}.*must define.*6E1 p"):
        _mod(empty, heroic, Pick(xmlid, 0, option))


@pytest.mark.parametrize("xmlid, option", [
    ("LIMITEDPOWER", "NOPUSH"), ("CONDITIONALPOWER", "DARKNESS"), ("TRIGGER", "VARIABLE")])
def test_an_option_that_already_says_it_needs_nothing_more(empty, heroic, xmlid, option):
    assert "option_alias" not in _mod(empty, heroic, Pick(xmlid, 0, option))


# -- what does not count as a definition --------------------------------------

@pytest.mark.parametrize("said", ["", "   ", "[very limited circumstances]",
                                  "Very limited circumstances"])
def test_the_blank_itself_defines_nothing(empty, heroic, said):
    with pytest.raises(ValueError, match="DEADLYBLOW.*must define"):
        buy(empty, _talent("DEADLYBLOW", "VERYLIMITED", said), template=heroic)


def test_the_price_band_itself_defines_nothing(empty, heroic):
    band = "Power does not work in Common Circumstances"
    with pytest.raises(ValueError, match="CONDITIONALPOWER.*must define"):
        _mod(empty, heroic, DefinedPick("CONDITIONALPOWER", 0, "COMMON", band))


def test_a_definition_nobody_asked_for_is_refused(empty, heroic):
    with pytest.raises(ValueError, match="REDUCEDEND.*takes no"):
        _mod(empty, heroic, DefinedPick("REDUCEDEND", 0, "ZERO", "always"))


def test_a_band_alias_is_not_a_definition(empty, heroic):
    """`AliasedPick` writes the same attribute unchecked."""
    with pytest.raises(ValueError, match="LIMITEDPOWER.*DefinedPick"):
        _mod(empty, heroic, AliasedPick("LIMITEDPOWER", 0, "2", alias="12"))


# -- a definition survives ----------------------------------------------------

@pytest.fixture
def defined(empty, heroic):
    doc = empty
    for purchase in (
            _blast(DefinedPick("AVAD", 0, "VERYRARE", "Life Support (breathing)")),
            _transform(DefinedPick("HEALEDBY", 0, "METHOD", "a kiss")),
            _talent("DEADLYBLOW", "VERYLIMITED", "from ambush"),
            Purchase(Kind.SKILL, "GAMBLING", 0, "Cards", None,
                     (DefinedPick("OTHER", 0, None, "Faro"),), (), None)):
        doc = apply(doc, [buy(doc, purchase, template=heroic)])
    return doc


def _said(hero):
    blast, hex_ = hero.powers
    (blow,), (cards,) = hero.talents, hero.skills
    return (blast.assigned_modifiers[0].input,
            hex_.assigned_adders[0].source_option_alias,
            blow.source_option_alias, cards.assigned_adders[0].input)


SAID = ("Life Support (breathing)", "a kiss", "from ambush", "Faro")


def test_definitions_survive_the_build_doc(defined):
    hero = build_from_json(defined)
    assert _said(hero) == SAID
    assert _said(build_from_json(to_build_json(hero))) == SAID


def test_definitions_survive_the_hdc(defined, tmp_path):
    path = tmp_path / "nobody.hdc"
    path.write_bytes(hero_to_bytes(build_from_json(defined)))
    assert _said(load_build(str(path), format="hdc")) == SAID


def test_defining_costs_nothing(empty, heroic):
    doc = apply(empty, [buy(empty, _talent("DEADLYBLOW", "VERYLIMITED", "from ambush"),
                            template=heroic)])
    assert build_from_json(doc).talents[0].real_cost == 12      # 6E1 p.113
