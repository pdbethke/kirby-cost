"""The builder's fourth layer: the engine's verdict on a build.

An AI's build is never trusted (Peter, 2026-11-24: the AI builds NPCs,
bases, equipment). `judge` costs the build and reports every problem in the
engine's own words: a modifier HD would refuse on its power (HD's
verifyModifiers(), `validation.verify`), and points spent beyond what the
build has (the 6E pool: 6E1 p.28, Total Points include the Matching
Complications). An empty list of problems is a
sound build; the caller decides what to do with one that is not.
"""
from __future__ import annotations

import pytest

from kirby_cost.builder import (
    Kind, Pick, Problem, Purchase, Template, apply, buy, judge, new_build,
    Gear, GearEconomy,
)
from kirby_cost.template.hdt_provider import HDTTemplateProvider

#: What each purchase says where the template asks (its INPUTLABEL): an
#: attack's defence, a Transform's change, a Drain's target.
_SAYS = {"RKA": "PD", "HKA": "PD", "ENERGYBLAST": "ED", "TRANSFORM": "a man into a statue",
         "DRAIN": "STR", "FAST_DRAW": "Small Arms", "EGOATTACK": "Human"}



#: None of these builds carry gear: a points campaign's empty list.
POINTS = Gear(GearEconomy.POINTS, ())


@pytest.fixture(scope="module")
def provider():
    return HDTTemplateProvider()


def _empty(provider, base_points=400, disad_points=0):
    return new_build(Template.SUPERHEROIC, template_provider=provider,
                     name="Test NPC", base_points=base_points, disad_points=disad_points,
                     experience=0)


def _with(doc, provider, *purchases):
    for p in purchases:
        doc = apply(doc, [buy(doc, p, template=provider)])
    return doc


def _power(xmlid, levels, *mods):
    return Purchase(Kind.POWER, xmlid, levels, "", None, (), tuple(mods), _SAYS.get(xmlid))


def test_a_sound_build_has_no_problems(provider):
    doc = _with(_empty(provider), provider, _power("ENERGYBLAST", 8))
    verdict = judge(doc, limits=(), template_provider=provider, gear=POINTS)
    assert verdict.problems == ()
    assert verdict.total_points == 40
    assert verdict.points_unspent == 360


def test_a_modifier_hd_refuses_is_a_problem_in_hds_words(provider):
    doc = _with(_empty(provider), provider,
                _power("FLIGHT", 4, Pick("AOE", 0, None)))
    (problem,) = judge(doc, limits=(), template_provider=provider, gear=POINTS).problems
    assert problem.kind is Problem.Kind.ILLEGAL_MODIFIER
    assert problem.xmlid == "AOE"
    assert "targeted on others" in problem.detail
    (flight,) = doc["powers"]
    assert problem.hd_id == flight["id"]


def test_spending_more_than_the_build_has_is_a_problem(provider):
    doc = _with(_empty(provider, base_points=20), provider,
                _power("ENERGYBLAST", 8))
    (problem,) = judge(doc, limits=(), template_provider=provider, gear=POINTS).problems
    assert problem.kind is Problem.Kind.OVER_POINTS
    assert "20" in problem.detail and "40" in problem.detail


# 6E1 p.28 (and p.267: "400 Total Points, including 75 points' worth of
# Matching Complications"): the build's points already INCLUDE its
# Complications. Taking them adds nothing; falling short of the Matching
# amount takes away 1 for 1. The judge read Hero Designer's own figure,
# which adds Complications on top, so a "250-point" build with 75 points
# of Complications was judged sound at 320 (The Specialist, 2026-11-30).

def _psych():
    return Purchase(Kind.COMPLICATION, "PSYCHOLOGICALLIMITATION", 0, "", None,
                    (Pick("SITUATION", 0, "COMMON"), Pick("INTENSITY", 0, "TOTAL")),
                    (), "Never leaves a job unfinished")


def test_complications_do_not_add_to_the_points(provider):
    doc = _with(_empty(provider, base_points=30, disad_points=20), provider,
                _psych(), _power("ENERGYBLAST", 8))
    verdict = judge(doc, limits=(), template_provider=provider, gear=POINTS)
    (problem,) = verdict.problems
    assert problem.kind is Problem.Kind.OVER_POINTS
    assert verdict.points_unspent == -10            # 30 - 40
    assert "10 over" in problem.detail


def test_falling_short_of_the_matching_complications_costs_points(provider):
    doc = _with(_empty(provider, base_points=50, disad_points=20), provider,
                _power("ENERGYBLAST", 8))
    verdict = judge(doc, limits=(), template_provider=provider, gear=POINTS)
    (problem,) = verdict.problems
    assert problem.kind is Problem.Kind.OVER_POINTS
    assert verdict.points_unspent == -10            # 50 - 20 short - 40
