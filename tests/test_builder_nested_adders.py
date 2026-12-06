"""A nested adder bought by the builder: a specific Weapon Familiarity is a
weapon kind (HANDGUNS) under its group adder (SMALLARMS), which the template
keeps as sub-adders. The builder checks every child against its parent's
sub-adders and writes what HD writes: the group unselected, the child
selected (6E1 p.94, a Weapon Familiarity of one kind costs 1 point)."""
from __future__ import annotations

import pytest

from kirby_cost.builder import (
    Kind, NestedPick, NotInTemplate, Pick, Purchase, Template, apply, buy, new_build,
)
from kirby_cost.io.build_json import build_from_json
from kirby_cost.io.hdc_loader import HDCLoader
from kirby_cost.io.hdc_writer import write_hdc
from kirby_cost.template.hdt_provider import HDTTemplateProvider


@pytest.fixture(scope="module")
def provider():
    return HDTTemplateProvider()


@pytest.fixture(scope="module")
def heroic(provider):
    return provider.for_template(Template.HEROIC.value)


def _doc(provider):
    return new_build(Template.HEROIC, template_provider=provider, name="Test Shooter",
                     base_points=175, disad_points=0, experience=0)


def _wf(kind_of_weapon):
    return Purchase(Kind.SKILL, "WEAPON_FAMILIARITY", 0, "test wf", None,
                    (NestedPick("SMALLARMS", 0, None, picks=(Pick(kind_of_weapon, 0, None),)),),
                    (), None)


def test_template_keeps_sub_adders(heroic):
    wf = heroic.get_template_data("WEAPON_FAMILIARITY")
    assert "HANDGUNS" in wf.adders["SMALLARMS"].adders
    assert wf.adders["SMALLARMS"].has_sub_adders


def test_buys_wf_handguns(provider, heroic):
    doc = _doc(provider)
    hero = build_from_json(apply(doc, [buy(doc, _wf("HANDGUNS"), template=heroic)]))
    (skill,) = [s for s in hero.skills if s.xmlid == "WEAPON_FAMILIARITY"]
    assert float(skill.real_cost) == 1.0          # one specific weapon kind (6E1 p.94)


def test_unknown_child_refused(provider, heroic):
    doc = _doc(provider)
    with pytest.raises(NotInTemplate, match="BLADES"):
        buy(doc, _wf("BLADES"), template=heroic)


def test_unknown_group_refused(provider, heroic):
    doc = _doc(provider)
    bad = Purchase(Kind.SKILL, "WEAPON_FAMILIARITY", 0, "x", None,
                   (NestedPick("NOSUCHGROUP", 0, None, picks=(Pick("HANDGUNS", 0, None),)),),
                   (), None)
    with pytest.raises(NotInTemplate, match="NOSUCHGROUP"):
        buy(doc, bad, template=heroic)


def test_round_trips_through_hdc(provider, heroic, tmp_path):
    doc = _doc(provider)
    built = apply(doc, [buy(doc, _wf("HANDGUNS"), template=heroic)])
    path = tmp_path / "wf.hdc"
    write_hdc(build_from_json(built), str(path))
    (skill,) = [s for s in HDCLoader().load_file(str(path)).skills
                if s.xmlid == "WEAPON_FAMILIARITY"]
    (group,) = skill.assigned_adders
    assert group.xmlid == "SMALLARMS" and not group.is_selected
    (child,) = group.assigned_adders
    assert child.xmlid == "HANDGUNS" and child.is_selected
    assert float(skill.real_cost) == 1.0


def test_a_group_with_no_children_is_refused():
    """An empty group would write an unselected group with nothing under
    it: a purchase that buys nothing, silently. Refused when made."""
    with pytest.raises(ValueError, match="SMALLARMS"):
        NestedPick("SMALLARMS", 0, None, picks=())


def test_a_child_named_twice_is_refused():
    with pytest.raises(ValueError, match="SMALLARMS.*HANDGUNS"):
        NestedPick("SMALLARMS", 0, None,
                   picks=(Pick("HANDGUNS", 0, None), Pick("HANDGUNS", 0, None)))


def test_two_different_children_are_fine():
    pick = NestedPick("SMALLARMS", 0, None,
                      picks=(Pick("HANDGUNS", 0, None), Pick("RIFLES", 0, None)))
    assert [p.xmlid for p in pick.picks] == ["HANDGUNS", "RIFLES"]
