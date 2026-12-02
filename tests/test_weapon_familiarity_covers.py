"""What a character's Weapon Familiarity covers (6E1 p.96): a bought group
covers its kinds, a lone kind covers itself, and four kinds are free to all."""
from __future__ import annotations

import pytest

from kirby_cost.builder import (
    Kind, NestedPick, Pick, Purchase, Template, apply, buy, new_build,
)
from kirby_cost.engine.familiarity import FREE_KINDS, weapon_familiarities, wf_xmlids
from kirby_cost.io.build_json import build_from_json
from kirby_cost.template.hdt_provider import HDTTemplateProvider


@pytest.fixture(scope="module")
def provider():
    return HDTTemplateProvider()


@pytest.fixture(scope="module")
def heroic(provider):
    return provider.for_template(Template.HEROIC.value)


@pytest.fixture(scope="module")
def wf_template(heroic):
    return heroic.get_template_data("WEAPON_FAMILIARITY")


def _hero(provider, heroic, *purchases):
    doc = new_build(Template.HEROIC, template_provider=provider, name="Test Shooter",
                    base_points=175, disad_points=0, experience=0)
    for p in purchases:
        doc = apply(doc, [buy(doc, p, template=heroic)])
    return build_from_json(doc)


def _group(xmlid):
    return Purchase(Kind.SKILL, "WEAPON_FAMILIARITY", 0, "test wf", None,
                    (Pick(xmlid, 0, None),), (), None)


def _kind(group, xmlid):
    return Purchase(Kind.SKILL, "WEAPON_FAMILIARITY", 0, "test wf", None,
                    (NestedPick(group, 0, None, picks=(Pick(xmlid, 0, None),)),), (), None)


def _paid(covered):
    return covered - FREE_KINDS


def test_group_covers_its_kinds(provider, heroic, wf_template):
    got = weapon_familiarities(_hero(provider, heroic, _group("SMALLARMS")), wf_template)
    assert {"SMALLARMS", "HANDGUNS", "RIFLES"} <= got
    assert "BLADES" not in got


def test_lone_kind_covers_itself_only(provider, heroic, wf_template):
    got = _paid(weapon_familiarities(
        _hero(provider, heroic, _kind("SMALLARMS", "HANDGUNS")), wf_template))
    assert got == {"HANDGUNS"}


def test_no_wf_covers_only_the_free_kinds(provider, heroic, wf_template):
    got = weapon_familiarities(_hero(provider, heroic), wf_template)
    assert got == FREE_KINDS


def test_two_wf_skills_union(provider, heroic, wf_template):
    hero = _hero(provider, heroic, _group("SMALLARMS"), _kind("COMMONMELEE", "BLADES"))
    got = weapon_familiarities(hero, wf_template)
    assert {"HANDGUNS", "RIFLES", "BLADES"} <= got
    assert "AXESMACES" not in got


def test_free_kinds_are_the_four_the_book_names(provider, heroic, wf_template):
    # 6E1 p.96: Clubs, Fist-Loads, Unarmed Combat and Thrown Rocks, free to all.
    assert FREE_KINDS == frozenset({"CLUBS", "FISTLOADS", "UNARMEDCOMBAT", "ROCKS"})
    assert FREE_KINDS <= wf_xmlids(wf_template)


def test_wf_xmlids_lists_the_tree(wf_template):
    names = wf_xmlids(wf_template)
    assert {"SMALLARMS", "HANDGUNS", "COMMONMELEE", "BLADES"} <= names
    assert "NOSUCHGROUP" not in names
