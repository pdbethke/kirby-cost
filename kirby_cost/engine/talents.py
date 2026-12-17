"""The two Talents that add Damage Classes to a weapon: Deadly Blow (6E1 113)
and Weaponmaster (6E1 116).

Each level adds +3 DCs to Killing Attacks made with weapons, HKAs or RKAs as
the character chose when buying it. They differ in what limits them: a
Weaponmaster by the WEAPON, a Deadly Blow by the CIRCUMSTANCES (a kind of
target, a Surprised one), never by the weapon (6E1 113).

HD stores neither choice as data. HKA or RKA is in the Talent's name, or in
the option for the widest Weaponmaster; the weapons or the circumstances are
free text in the option's alias. The weapons are matched by their whole
names; circumstances are not read at all, since they are about a target this
engine does not have. What the words cannot settle is `Reach.UNKNOWN` or
`BoughtFor.UNSAID`, as with a Combat Skill Level (`engine.csl`): the builder
reports it, a fight does not count it, and nobody guesses.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum

from kirby_cost.engine.csl import Reach

#: 6E1 113, 116: Damage Classes a level.
DCS_PER_LEVEL = 3


@dataclass(frozen=True)
class DCTalent:
    xmlid: str
    called: str
    page: str


DEADLY_BLOW = DCTalent("DEADLYBLOW", "Deadly Blow", "6E1 113")
WEAPONMASTER = DCTalent("WEAPON_MASTER", "Weaponmaster", "6E1 116")
_BY_XMLID = {t.xmlid: t for t in (DEADLY_BLOW, WEAPONMASTER)}

#: The widest Weaponmaster: every HTH, or every Ranged, Killing weapon.
_WIDEST = {"ANYHTH", "ANYRANGED"}


class BoughtFor(Enum):
    HKA = "hka"
    RKA = "rka"
    #: Defined for Normal Damage weapons instead, which 6E1 113 and 116 allow;
    #: which ones is in the words.
    NORMAL_DAMAGE = "normal damage"
    #: The build does not say HKA or RKA, or says both.
    UNSAID = "unsaid"


def dc_talent_of(obj) -> DCTalent | None:
    """Which of the two this purchase is, or None."""
    return _BY_XMLID.get((getattr(obj, "xmlid", "") or "").upper())


def option_of(talent) -> str:
    option = getattr(talent, "_selected_option", None)
    return (getattr(option, "xmlid", None) or getattr(talent, "option_id", None) or "").upper()


def words_of(talent) -> str:
    """The player's definition: its weapons, or its circumstances."""
    return getattr(talent, "source_option_alias", None) or ""


def bought_for(talent) -> BoughtFor:
    # A Weaponmaster's definition names its weapons, so it may say HKA; a
    # Deadly Blow's names its circumstances ("against normal humans"), which
    # say nothing here.
    kind = dc_talent_of(talent)
    text = " ".join(filter(None, (
        talent.name, getattr(talent, "alias", None), getattr(talent, "input", None),
        words_of(talent) if kind is WEAPONMASTER else None))).upper()
    if re.search(r"\bNORMAL\b", text):
        return BoughtFor.NORMAL_DAMAGE
    option = option_of(talent)
    hka = option == "ANYHTH" or bool(re.search(r"\bHKAS?\b|HAND[- ]TO[- ]HAND", text))
    rka = option == "ANYRANGED" or bool(re.search(r"\bRKAS?\b|RANGED", text))
    if hka == rka:
        return BoughtFor.UNSAID
    return BoughtFor.HKA if hka else BoughtFor.RKA


def _names(said: str, labels) -> bool:
    """Whether the words name this weapon, by its whole name, singular or
    with a plain plural: "only with swords" names a Sword, and "only with
    shotguns" does not name a Gun."""
    return any(re.search(rf"\b{re.escape(n)}(?:e?s)?\b", said, re.IGNORECASE)
               for n in ((label or "").strip() for label in labels) if n)


def weapon_reach(talent, labels) -> Reach:
    """Whether the Talent covers a weapon going by ``labels`` (its name, its
    framework's). YES for every weapon for a Deadly Blow and the widest
    Weaponmaster; a narrow Weaponmaster is YES for a weapon its words name
    and UNKNOWN otherwise (is a sabre one of "swords"?)."""
    if dc_talent_of(talent) is DEADLY_BLOW or option_of(talent) in _WIDEST:
        return Reach.YES
    return Reach.YES if _names(words_of(talent), labels) else Reach.UNKNOWN


__all__ = ["DCS_PER_LEVEL", "DEADLY_BLOW", "WEAPONMASTER", "BoughtFor", "DCTalent",
           "bought_for", "dc_talent_of", "option_of", "weapon_reach", "words_of"]
