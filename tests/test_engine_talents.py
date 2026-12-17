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
    (_talent("DEADLYBLOW", "Deadly Blow: HKA vs. normal humans"), BoughtFor.HKA),
    (_talent("DEADLYBLOW", "Deadly Blow: Normal Damage"), BoughtFor.NORMAL_DAMAGE),
    (_talent("DEADLYBLOW", "Deadly Blow: normal weapons"), BoughtFor.NORMAL_DAMAGE),
])
def test_what_it_was_bought_for(talent, expected):
    assert bought_for(talent) is expected


@pytest.mark.parametrize("said, label, expected", [
    ("only with swords", "Sword", Reach.YES),
    ("only with swords", "Axe", Reach.UNKNOWN),
    ("only with swords", "Monofilament Sabre", Reach.UNKNOWN),
    ("only with shotguns", "Gun", Reach.UNKNOWN),
    (None, "Sword", Reach.UNKNOWN),
    # Part of a longer name, or an exclusion, settles nothing.
    ("only with Long Swords", "Sword", Reach.UNKNOWN),
    ("only with Long Swords", "Long Sword", Reach.YES),
    ("sword canes", "Sword", Reach.UNKNOWN),
    ("all swords except the Long Sword", "Long Sword", Reach.UNKNOWN),
    ("any blade but not swords", "Sword", Reach.UNKNOWN),
    ("anything other than swords", "Sword", Reach.UNKNOWN),
    ("swords and axes", "Axe", Reach.YES),
    ("his sword, his knife", "Sword", Reach.YES),
    ("HKA swords", "Sword", Reach.YES),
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


@pytest.mark.parametrize("talent, weapon, expected", [
    # HKA or RKA is which Power the weapon is (6E1 113), thrown or not.
    (_talent("DEADLYBLOW", "HKA"), ("HKA", True, True), Reach.YES),
    (_talent("DEADLYBLOW", "RKA"), ("HKA", True, True), Reach.NO),
    (_talent("DEADLYBLOW", "RKA"), ("RKA", True, False), Reach.YES),
    (_talent("DEADLYBLOW", "HKA"), ("ENERGYBLAST", False, True), Reach.NO),
    (_talent("DEADLYBLOW", "Deadly Blow"), ("HKA", True, False), Reach.UNKNOWN),
    # Defined for Normal Damage weapons instead (6E1 113, 116).
    (_talent("DEADLYBLOW", "Normal Damage"), ("HANDTOHANDATTACK", False, False), Reach.YES),
    (_talent("DEADLYBLOW", "Normal Damage"), ("ENERGYBLAST", False, True), Reach.YES),
    (_talent("DEADLYBLOW", "Normal Damage"), ("HKA", True, False), Reach.NO),
    (_talent("DEADLYBLOW", "Ranged Normal Damage"), ("HANDTOHANDATTACK", False, False), Reach.NO),
    (_talent("WEAPON_MASTER", "Normal Damage", option="ANYHTH"), ("ENERGYBLAST", False, True),
     Reach.NO),
])
def test_which_kind_of_weapon_it_adds_to(talent, weapon, expected):
    from kirby_cost.engine.talents import damage_reach

    xmlid, killing, ranged = weapon
    assert damage_reach(talent, xmlid=xmlid, killing=killing, ranged=ranged) is expected


def test_a_weapon_goes_by_its_own_name_and_what_it_is_part_of():
    """A weapon with several parts is one Compound Power (6E1 119), whose name
    is the weapon's; a framework's name counts too. A folder's does not."""
    from kirby_cost.engine.talents import labels_of
    from kirby_cost.objects.frameworks.multipower import Multipower
    from kirby_cost.objects.list import List
    from kirby_cost.objects.powers.compound_power import CompoundPower

    pool, sword, folder = Multipower(), CompoundPower(), List()
    pool.name, sword.name, folder.name = "Sword Tricks", "Sword", "Bow"
    sword.parent, pool.parent = pool, folder
    blade = SimpleNamespace(name="Blade", main_power=sword, parent=None)
    assert labels_of(blade) == ("Blade", "Sword", "Sword Tricks")
