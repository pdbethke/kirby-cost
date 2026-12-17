"""What a Deadly Blow or a Weaponmaster was bought for (6E1 113, 116).

One rule, read by the builder's Damage Classes limit and by a fight.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from kirby_cost.engine.csl import Reach
from kirby_cost.engine.talents import (
    DEADLY_BLOW, WEAPONMASTER, BoughtFor, bought_for, dc_talent_of, weapon_reach,
)


def _talent(xmlid, name="", option="VERYLIMITED", said=None, levels=1):
    return SimpleNamespace(xmlid=xmlid, name=name, alias="", input=None, option_id=option,
                           source_option_alias=said, levels=levels)


def test_the_two_talents_and_nothing_else():
    assert dc_talent_of(_talent("DEADLYBLOW")) is DEADLY_BLOW
    assert dc_talent_of(_talent("WEAPON_MASTER")) is WEAPONMASTER
    assert dc_talent_of(_talent("DANGER_SENSE")) is None


@pytest.mark.parametrize("talent, expected", [
    (_talent("WEAPON_MASTER", "Weaponmaster: HKA"), BoughtFor.HKA),
    (_talent("WEAPON_MASTER", "Weaponmaster: +1d6 RKA"), BoughtFor.RKA),
    (_talent("WEAPON_MASTER", option="ANYHTH"), BoughtFor.HKA),
    (_talent("WEAPON_MASTER", option="ANYRANGED"), BoughtFor.RKA),
    (_talent("WEAPON_MASTER", "Weaponmaster"), BoughtFor.UNSAID),
    (_talent("WEAPON_MASTER", "HKA and RKA"), BoughtFor.UNSAID),
    (_talent("WEAPON_MASTER", "HKA", said="Normal Damage swords"), BoughtFor.NORMAL_DAMAGE),
    # A Deadly Blow's circumstances are not what it was bought for.
    (_talent("DEADLYBLOW", "Deadly Blow: HKA", said="against normal humans"), BoughtFor.HKA),
    (_talent("DEADLYBLOW", "Deadly Blow: HKA", said="against ranged attackers"), BoughtFor.HKA),
])
def test_what_it_was_bought_for(talent, expected):
    assert bought_for(talent) is expected


@pytest.mark.parametrize("said, label, expected", [
    ("only with swords", "Sword", Reach.YES),
    ("only with swords", "Axe", Reach.UNKNOWN),
    ("only with swords", "Monofilament Sabre", Reach.UNKNOWN),
    ("only with shotguns", "Gun", Reach.UNKNOWN),
    (None, "Sword", Reach.UNKNOWN),
])
def test_a_narrow_weaponmaster_reaches_the_weapons_its_words_name(said, label, expected):
    """Words that do not name it settle nothing: whether a sabre is one of
    "swords" is the player's to say."""
    assert weapon_reach(_talent("WEAPON_MASTER", "HKA", said=said), (label,)) is expected


@pytest.mark.parametrize("option", ["ANYHTH", "ANYRANGED"])
def test_the_widest_weaponmaster_reaches_every_weapon(option):
    assert weapon_reach(_talent("WEAPON_MASTER", option=option), ("Anything",)) is Reach.YES


def test_a_deadly_blow_is_not_limited_by_weapon():
    """6E1 113: it cannot be bought for certain weapons; that is Weaponmaster."""
    assert weapon_reach(_talent("DEADLYBLOW", "HKA", said="from ambush"), ("Axe",)) is Reach.YES
