"""What a character's Weapon Familiarity covers (6E1 p.96).

A Weapon Familiarity skill carries adders: a group (Small Arms) or a single
kind (Handguns). A bought group covers every kind under it; a single kind
covers itself. HD writes a lone kind as the group adder unselected with the
child selected, so "selected" is read per adder, walking the nested adders.
"""
from __future__ import annotations

#: 6E1 p.96: every character is familiar with Clubs, Fist-Loads, Unarmed
#: Combat and Thrown Rocks for free. The template prices all four at 0.
FREE_KINDS = frozenset({"CLUBS", "FISTLOADS", "UNARMEDCOMBAT", "ROCKS"})


def wf_xmlids(wf_template) -> frozenset[str]:
    """Every adder XMLID in the Weapon Familiarity template's tree."""
    found: set[str] = set()

    def walk(adders) -> None:
        for xmlid, adder in adders.items():
            found.add(xmlid)
            walk(adder.adders)

    walk(wf_template.adders)
    return frozenset(found)


def _subtree(template_adder) -> set[str]:
    out: set[str] = set()
    for xmlid, child in template_adder.adders.items():
        out.add(xmlid)
        out |= _subtree(child)
    return out


def weapon_familiarities(hero, wf_template) -> frozenset[str]:
    """Every WF adder XMLID the character is familiar with: the free kinds,
    each selected adder on each WEAPON_FAMILIARITY skill, and every sub-adder
    of a selected group (6E1 p.96: a group covers its kinds)."""
    known = wf_xmlids(wf_template)
    covered: set[str] = set(FREE_KINDS & known)

    def walk(adders, template_adders) -> None:
        for adder in adders or []:
            xmlid = (adder.xmlid or "").upper()
            template_adder = template_adders.get(xmlid)
            if getattr(adder, "is_selected", False):
                covered.add(xmlid)
                if template_adder is not None:
                    covered.update(_subtree(template_adder))
            walk(getattr(adder, "assigned_adders", None),
                 template_adder.adders if template_adder is not None else {})

    for skill in getattr(hero, "skills", None) or []:
        if (skill.xmlid or "").upper() == "WEAPON_FAMILIARITY":
            walk(getattr(skill, "assigned_adders", None), wf_template.adders)
    return frozenset(covered)
