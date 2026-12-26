"""Build doc (JSON) <-> build engine. The build doc is the canonical, complete,
HDC-structured-but-not-XML description of any point-built entity. This module
turns it into BuildNode trees the loader's construct-and-cost core consumes."""
from __future__ import annotations
from enum import Enum
from typing import Any
from kirby_cost.io.hdc_loader import HDCLoader, BuildNode, LoadedHero

class BuildDocError(ValueError):
    """Malformed build doc."""

class Section(Enum):
    """A section of the build doc, in the doc's own order, with the HDC tag
    it is written under. Disadvantages are HD's name for complications."""

    CHARACTERISTICS = ("characteristics", "CHARACTERISTICS")
    POWERS = ("powers", "POWERS")
    SKILLS = ("skills", "SKILLS")
    PERKS = ("perks", "PERKS")
    TALENTS = ("talents", "TALENTS")
    MARTIAL_ARTS = ("martial_arts", "MARTIALARTS")
    COMPLICATIONS = ("disadvantages", "DISADVANTAGES")
    # Carried gear. Shaped exactly like POWERS -- the loader builds it with
    # the same `_load_powers_section` -- and 6E2 p.180 says why: "Most
    # equipment is built with Powers". Missing here, a character whose
    # weapon is carried rather than innate round-tripped UNARMED, silently,
    # and kirby-combat has read `hero.equipment` for its attacks since
    # 2026-09-07. Last of the seven sections to be written down.
    EQUIPMENT = ("equipment", "EQUIPMENT")

    @property
    def key(self) -> str:
        """The section's key in the build doc."""
        return self.value[0]

    @property
    def tag(self) -> str:
        """The HDC element the section is written as."""
        return self.value[1]


_SECTION_TAG = {s.key: s.tag for s in Section}
# Cost-driving fields the loader's _init() reads off every element (power,
# modifier, adder). Emitting the EFFECTIVE values back as their HDC attributes
# makes the build doc fully self-describing so the rebuild reproduces the cost
# regardless of which template defaults would otherwise apply. (loader: base.py
# _init reads BASECOST/LVLCOST/LVLVAL/LEVELS/MINCOST/MAXCOST; for XML-supplied
# values these override template defaults — see _base_cost_from_xml at base.py:569.)
_ATTR = {"levels": "LEVELS", "alias": "ALIAS",
         # "name"→NAME, "text"→TEXT and "notes"→NOTES all round-trip now.
         # TEXT is the user's own wording, stored by HD only when it differs
         # from the generated display string, and NOTES is their annotation;
         # both were carried by the .hdc writer and dropped here, so the same
         # character kept them through one export shape and lost them through
         # the other.
         "name": "NAME",
         "option_id": "OPTIONID", "option_alias": "OPTION_ALIAS", "input": "INPUT",
         "notes": "NOTES", "text": "TEXT",
         "id": "ID", "parent": "PARENTID", "base_cost": "BASECOST",
         "level_cost": "LVLCOST", "level_value": "LVLVAL",
         "min_cost": "MINCOST", "max_cost": "MAXCOST",
         "characteristic": "CHARACTERISTIC",
         # A Knowledge Skill's TYPE (KnowledgeSkill.to_build_dict).
         "knowledge_type": "TYPE"}
_BOOL = {"ultra_slot": "ULTRA_SLOT", "add_modifiers_to_base": "ADD_MODIFIERS_TO_BASE",
         # See SerializationMixin.to_build_dict: these decide whether a
         # purchase contributes to a temporal characteristic, so a rebuild
         # that drops them is a different character.
         "affects_primary": "AFFECTS_PRIMARY", "affects_total": "AFFECTS_TOTAL",
         # "is_power"→ISPOWER is accepted on input but NOT emitted by to_build_json
         # (is_power is derived from the element tag at load time, not stored as an
         # attribute). Does not survive a round-trip; keep for hand-authored docs.
         "is_power": "ISPOWER",
         "selected": "SELECTED", "private": "PRIVATE",
         "required": "REQUIRED",
         # An adder whose cost counts toward a 6E power's range (Adder.
         # include_in_base); see Adder.to_build_dict.
         "include_in_base": "INCLUDEINBASE",
         # Which pool a power draws END from (6E1 p.205). See
         # SerializationMixin.to_build_dict.
         "use_end_reserve": "USE_END_RESERVE",
         "use_standard_effect": "USESTANDARDEFFECT"}
# Power-type-specific cost fields the loader reads in a subclass _init and that
# drive cost but are NOT generic LEVELS/BASECOST:
#   - ForceWall dimension levels (force_wall.py:42-48): length/height/body/width
#     levels + per-inch/per-body unit costs feed total_cost.
#   - Sense GROUP (hdc_loader.py:918-920): membership in an existing sense group
#     gives a cost discount, so it must round-trip.
_TYPED_ATTR = {
    "length_levels": "LENGTHLEVELS", "height_levels": "HEIGHTLEVELS",
    "body_levels": "BODYLEVELS", "width_levels": "WIDTHLEVELS",
    "cost_per_inch": "COSTPERINCH", "cost_per_body": "COSTPERBODY",
    "group": "GROUP",
    # Resistant Protection's PD/ED/MD/POWD split. HD costs the power by
    # LEVELS, so losing these did not move a single point and the round trip
    # looked clean -- but the split is what COMBAT reads, and without it a
    # consumer is left guessing which half of 45 is physical.
    "pd_levels": "PDLEVELS", "ed_levels": "EDLEVELS",
    "md_levels": "MDLEVELS", "powd_levels": "POWDLEVELS",
    # A Follower, Vehicle or Base and a Duplicate: what each is built on, and how many.
    "base_points": "BASEPOINTS", "disad_points": "DISADPOINTS", "points": "POINTS",
    "multiples": "NUMBER",
    # Several of one purchase, an area's multiplier, and a modifier's own words.
    "quantity": "QUANTITY", "multiplier": "MULTIPLIER", "comments": "COMMENTS",
    # What a Linked power is linked to, a Megascale's scale, a custom skill's roll.
    "linked_to": "LINKED_ID", "scale": "SCALE", "roll": "ROLL",
}
#: A custom power's own definition (CustomPower.to_build_dict). Read only for one: a maneuver states
#: RANGE too, as `ranged`.
_CUSTOM_POWER_ATTR = {"defense": "DEFENSE", "range": "RANGE", "duration": "DURATION",
                      "target": "TARGET", "end_column": "ENDCOLUMNOUTPUT"}
_CUSTOM_POWER_BOOL = {"does_body": "DOESBODY", "does_damage": "DOESDAMAGE",
                      "does_knockback": "DOESKNOCKBACK", "killing": "KILLING", "uses_end": "END",
                      "visible": "VISIBLE", "use_end_column": "USECUSTOMENDCOLUMN"}
# Skill cost-mode flags the Skill loader reads in _init (skill.py:654-668). These
# decide the base cost (familiarity=1 / proficiency=N / 3) and the adder-cost
# discount path (AdderBasedSkill.total_cost). Without them a skill that defaulted
# off in the HDC re-defaults ON (set_familiarity(True) at adder_based_skill.py:43),
# dropping adder cost. Emit the EFFECTIVE flag (Yes/No) so the mode is preserved.
_SKILL_FLAG = {"familiarity": "FAMILIARITY", "proficiency": "PROFICIENCY",
               "levels_only": "LEVELSONLY", "everyman": "EVERYMAN",
               # A native tongue is FREE, and the flag is the only thing that
               # says so -- the element still carries the option's BASECOST.
               # Missing here, Bokor's Creole rebuilt as an ordinary 3-point
               # Language and he came back 279 points against the .hdc's 276.
               "native_tongue": "NATIVE_TONGUE"}
#: Input-only spellings of the same three flags. `Skill.to_build_dict` writes
#: `familiarity`/`proficiency`/`everyman`, and so does this module's emitter --
#: but the ORACLE's dump (hd6cli, the shape `tests/fixtures/authored/*.json`
#: ships in) writes them `is_`-prefixed, after the engine's own predicate
#: properties. Reading only the unprefixed names meant every flag in an oracle
#: dump arrived False: Ravel's five Proficiency skills came back as full
#: skills, and `roll_value` ran the characteristic formula on them instead of
#: short-circuiting to the flat proficiency roll. Accepted on the way IN only;
#: the emitter keeps writing the canonical name, so a round trip does not
#: acquire a second spelling.
_SKILL_FLAG_ALIASES = {"familiarity": "is_familiarity",
                       "proficiency": "is_proficiency",
                       "everyman": "is_everyman"}
# Maneuver fields: get_save_xml (maneuver.py:795-822) is the attr authority.
# Plain string/int attrs:
_MANEUVER_ATTR = {
    "category": "CATEGORY", "display": "DISPLAY", "ocv": "OCV", "dcv": "DCV",
    "dc": "DC", "phase": "PHASE", "effect": "EFFECT",
    "maneuver_active_cost": "ACTIVECOST", "damage_type": "DAMAGETYPE",
    "max_str": "MAXSTR", "str_multiplier": "STRMULT",
    "weapon_effect": "WEAPONEFFECT", "ranged": "RANGE",
}
# Bool attrs (emit "Yes"/"No"):
_MANEUVER_BOOL = {"add_str": "ADDSTR", "use_weapon": "USEWEAPON", "custom": "CUSTOM"}
# Characteristic sub-power tags the loader types as "char" (hdc_loader.py:751-754,
# 964-968) — a CompoundPower/sub-power emitted under one of these tags must keep
# that tag so the loader rebuilds it as a Characteristic, not a generic POWER.
_CHAR_TAGS = {"STR", "DEX", "CON", "BODY", "INT", "EGO", "PRE", "COM",
              "PD", "ED", "SPD", "REC", "END", "STUN",
              "OCV", "DCV", "OMCV", "DMCV",
              "RUNNING", "SWIMMING", "LEAPING", "SIZE"}

def _yn(v: bool) -> str:
    return "Yes" if v else "No"

def _obj_node(o: dict, child_tag: str | None = None) -> BuildNode:
    if "xmlid" not in o:
        raise BuildDocError(f"build-doc object missing 'xmlid': {o!r}")
    attrs: dict[str, str] = {"XMLID": str(o["xmlid"])}
    for field_name, hdc in _ATTR.items():
        if o.get(field_name) is not None:
            attrs[hdc] = str(o[field_name])
    for field_name, hdc in _BOOL.items():
        if field_name in o:
            attrs[hdc] = _yn(bool(o[field_name]))
    for field_name, hdc in _SKILL_FLAG.items():
        alias = _SKILL_FLAG_ALIASES.get(field_name)
        if field_name in o:
            attrs[hdc] = _yn(bool(o[field_name]))
        elif alias is not None and alias in o:
            attrs[hdc] = _yn(bool(o[alias]))
    if o.get("maneuver"):
        for f, hdc in _MANEUVER_ATTR.items():
            if o.get(f) is not None:
                attrs[hdc] = str(o[f])
        for f, hdc in _MANEUVER_BOOL.items():
            if f in o:
                attrs[hdc] = _yn(bool(o[f]))
    decided: set[str] = set()
    if o["xmlid"] == "CUSTOMPOWER":
        for f, hdc in _CUSTOM_POWER_ATTR.items():
            if o.get(f) is not None:
                attrs[hdc] = str(o[f])
                decided.add(hdc)
        for f, hdc in _CUSTOM_POWER_BOOL.items():
            if f in o:
                attrs[hdc] = _yn(bool(o[f]))
                decided.add(hdc)
    for field_name, hdc in _TYPED_ATTR.items():
        if o.get(field_name) is not None:
            attrs[hdc] = str(o[field_name])
    if o.get("sense_active"):
        attrs["ACTIVE"] = "Yes"
    kids = [_obj_node(m, "MODIFIER") for m in o.get("modifiers", [])]
    # Sense PROVIDES children (sense.py:925-928): capabilities the sense grants.
    for prov in o.get("provides", []):
        kids.append(BuildNode("PROVIDES", {}, [], text=str(prov)))
    kids += [_obj_node(a, "ADDER") for a in o.get("adders", [])]
    # CompoundPower sub-powers: the loader rebuilds each child of a CompoundPower
    # by iterating raw element children and typing on the child's tag
    # (hdc_loader.py:957-973). Reconstruct each as a child node tagged by its own
    # xmlid (so PD/ED etc. type as Characteristics), NOT "POWER".
    for sp in o.get("sub_powers", []):
        sp_xmlid = str(sp.get("xmlid", ""))
        if sp_xmlid in _CHAR_TAGS:
            sp_tag = sp_xmlid
        elif sp.get("skill"):
            # A SKILL nested inside a power (Bullet's CompoundPower carries
            # COMBAT_LEVELS; Duplication grants Teamwork / Cramming / a KS).
            # The loader types these on the child's tag, so emitting <POWER>
            # here lost the skill fields — characteristic/familiarity/
            # proficiency/levels_only/everyman — on the way back in. Same
            # reason _CHAR_TAGS is handled above: the tag is what makes the
            # loader rebuild the right class.
            sp_tag = "SKILL"
        else:
            sp_tag = "POWER"
        kids.append(_obj_node(sp, sp_tag))
    # EnduranceReserve REC sub-element (hdc_loader.py:977-985): the loader looks
    # for a child whose XMLID == "ENDURANCERESERVEREC" and builds it as a power.
    rec = o.get("endurance_reserve_rec")
    if rec is not None:
        kids.append(_obj_node(rec, "POWER"))
    fw = {"MULTIPOWER", "VPP", "LIST", "ELEMENTALCONTROL"}
    # framework_tag allows a LIST/MULTIPOWER tag to differ from xmlid (e.g. separator)
    framework_tag = o.get("framework_tag", "")
    xmlid = str(o["xmlid"])
    if child_tag:
        tag = child_tag
    elif framework_tag in fw:
        tag = framework_tag
    elif xmlid in fw:
        tag = xmlid
    elif xmlid in _CHAR_TAGS:
        # Characteristic in the POWERS section: the loader keys char-vs-power
        # detection on the element TAG (hdc_loader.py:751-756). It must be the
        # char xmlid (PD/ED/STR...), not "POWER", so the loader flags _is_power
        # and builds it as a power-based Characteristic with the right cost path.
        tag = xmlid
    elif o.get("skill"):
        # Skill bought in the POWERS section (e.g. Weaponsmith on a vehicle):
        # the loader keys skill-vs-power dispatch on the element TAG
        # (hdc_loader.py:854-855 — `elif tag == "SKILL": obj_type = "skill"`).
        # Without the SKILL tag the rebuilt object goes through the power
        # registry, misses (Skill subclasses are excluded there), and falls
        # back to _FallbackObject with the wrong cost.
        tag = "SKILL"
    elif o.get("maneuver"):
        # Maneuver in MARTIALARTS section: the loader dispatches on the element
        # TAG (hdc_loader.py ~707: `_load_section(root, "MARTIALARTS", None, "power")`
        # with XMLID-keyed registry — Maneuver is registered as "MANEUVER").
        # The explicit MANEUVER tag ensures the correct Maneuver class is
        # reconstructed rather than falling back to a generic power object.
        tag = "MANEUVER"
    else:
        tag = "POWER"
    return BuildNode(tag, attrs, kids, decided=frozenset(decided))

#: What every build doc states about the whole character. NO DEFAULTS: a
#: missing one used to become 400 / 75 / 0, a Superheroic hero's budget,
#: silently (tests/test_build_doc_states_its_points.py).
_REQUIRED = ("name", "template", "base_points", "disad_points", "experience")

#: The file's own rules (RULES) that the engine acts on: doc key -> (attribute, `Rules` flag). Stated
#: only when on: HD reads an absent one as off (Rules.java:1237-1242, 1992).
_RULES = {
    "language_similarities": ("LANGUAGESIMILARITIESUSED", "_language_similarities_used"),
    "increased_damage_differentiation": (
        "USEINCREASEDDAMAGEDIFFERENTIATION", "use_increased_damage_differentiation_flag"),
}


def _root_from_doc(doc: dict[str, Any]) -> BuildNode:
    if not isinstance(doc, dict):
        raise BuildDocError("build doc must be a dict")
    missing = [k for k in _REQUIRED if doc.get(k) is None]
    if missing:
        raise BuildDocError(f"build doc does not state {', '.join(missing)}")
    children = [
        BuildNode("CHARACTER_INFO", {"CHARACTER_NAME": str(doc["name"])}),
        BuildNode("BASIC_CONFIGURATION", {
            "BASE_POINTS": str(doc["base_points"]),
            "DISAD_POINTS": str(doc["disad_points"]),
            "EXPERIENCE": str(doc["experience"]),
        }),
    ]
    for key, sec_tag in _SECTION_TAG.items():
        items = doc.get(key, [])
        if not isinstance(items, list):
            raise BuildDocError(f"build-doc '{key}' must be a list")
        children.append(BuildNode(sec_tag, {}, [_obj_node(o) for o in items]))
    rules = {attr: _yn(doc[key]) for key, (attr, _) in _RULES.items() if key in doc}
    if rules:
        children.append(BuildNode("RULES", rules))
    return BuildNode("CHARACTER", {"TEMPLATE": str(doc["template"])}, children)

def build_from_json(doc: dict[str, Any]) -> LoadedHero:
    """Build doc -> loaded build (live cost properties)."""
    return HDCLoader()._build_hero_from_root(_root_from_doc(doc))


def _doc_id(o, idx: int) -> str:
    """The id this object is known by in the document.

    HD's own ID when the object has one, and only otherwise a synthetic
    ``O<n>``. It used to be synthetic ALWAYS, which quietly re-identified every
    element in every character: HD writes ``ID="1288023596014"``, the doc said
    ``"O1"``, and the rebuild wrote ``ID="204"``. So a character sent through
    the build doc came back as a document HD would not recognise as the same
    one — every PARENTID target renamed, and any external reference to an
    element broken. Nothing in the cost total moves, which is why the doc's
    only gate never saw it.

    The synthetic fallback stays for hand-authored docs, which have no ids to
    keep.
    """
    own = getattr(o, "id", None)
    return str(own) if own else f"O{idx}"


def _obj_to_dict(o, idx: int, parent_id: str | None) -> dict[str, Any]:
    """Document placement around the object's own export.

    Everything about WHAT an object is now comes from the object
    (``SerializationMixin.to_build_dict``, overridden by the classes that have
    more to say). What is left here is where it sits in the document: the id
    and the parent link, which no object can know about itself.

    This function used to be 120 lines that branched on isinstance for
    ForceWall, Sense, Skill and Maneuver — so adding a subclass with anything
    extra to export meant editing this module, and forgetting to was silent.
    """
    d: dict[str, Any] = {"id": _doc_id(o, idx)}
    d.update(o.to_build_dict())
    if parent_id:
        d["parent"] = parent_id
    return d


def to_build_json(hero: LoadedHero) -> dict[str, Any]:
    """Loaded build -> canonical build doc. Reads the loaded build (full structure:
    frameworks, all modifiers, adders), so the doc is complete + round-trippable."""
    doc: dict[str, Any] = {
        "name": hero.name,
        "template": hero.template_name,
        "base_points": hero.base_points,
        "disad_points": hero.disad_points,
        "experience": hero.experience,
    }
    doc.update({key: True for key, (_, flag) in _RULES.items() if getattr(hero.rules, flag)})
    ids: dict[int, str] = {}
    counter = 0
    for key in _SECTION_TAG:
        attr = {"disadvantages": "complications"}.get(key, key)
        for o in getattr(hero, attr, []):
            counter += 1
            # Same rule as the emitter, or a slot would name its pool by an id
            # the pool does not answer to.
            ids[id(o)] = _doc_id(o, counter)
    out_counter = 0
    for key in _SECTION_TAG:
        attr = {"disadvantages": "complications"}.get(key, key)
        section = []
        for o in getattr(hero, attr, []):
            out_counter += 1
            parent = getattr(o, "parent", None)
            pid = ids.get(id(parent)) if parent is not None else None
            section.append(_obj_to_dict(o, out_counter, pid))
        doc[key] = section
    return doc
