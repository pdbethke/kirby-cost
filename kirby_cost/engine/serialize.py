"""
SerializationMixin — XML save/restore for GenericObject.

Extracted from GenericObject to separate serialization from object management.
"""

from typing import Optional, List, TYPE_CHECKING
from kirby_cost.engine.xml_attrs import _UNSET, XMLField

if TYPE_CHECKING:
    from kirby_cost.objects.base import GenericObject


class SerializationMixin:
    """XML serialization support for GenericObject.

    Mixed into GenericObject. Relies on attributes/methods from the host.
    """

    def _verbatim_or_format(self, descriptor, value) -> str:
        """The document's own text when the value is unchanged; ours otherwise.

        Formatting is not part of the meaning: "YES"/"Yes", "1.0"/"1" and
        "0"/"0.0" all parse identically, and re-rendering them makes a file
        that differs from HD's everywhere while saying exactly the same thing.
        """
        raw = getattr(self, "_source_attr_values", {}).get(descriptor.attr)
        if raw is not None:
            try:
                if descriptor.parse(raw) == value:
                    return raw
            except (ValueError, TypeError):
                pass
        return descriptor.format(value)

    def reorder_to_source(self, element) -> None:
        """Restore the attribute order the document used.

        A set or a dict keyed by name answers "was this attribute present"
        but not "in what order" — and lxml writes attributes in the order they
        were set, so a schema-ordered element is a gratuitous diff against
        every file HD has produced even when every value is identical. Source
        attributes come back in their original order; anything new is appended.
        """
        order = getattr(self, "_source_attr_order", ())
        if not order:
            return
        current = dict(element.attrib)
        ordered = [(k, current.pop(k)) for k in order if k in current]
        ordered.extend(current.items())
        element.attrib.clear()
        for key, value in ordered:
            element.set(key, value)

    def write_xml_attrs(self, element) -> None:
        """Emit every writable declared attribute this object holds.

        Reads through ``getattr``, so a declared field that is a property runs
        its getter. Prefer the plain field where a property's getter has side
        effects — ``CharAffectingObject.affect_total`` writes to
        ``affects_total`` when it is read, and serializing a character is not
        allowed to change it.
        """
        stated = getattr(self, "_source_attrs", None)
        defaults = type(self).default_values()
        for descriptor in self.xml_schema():
            if not descriptor.write:
                continue
            value = getattr(self, descriptor.field, None)
            if value is None:
                continue
            if (descriptor.omit_if != "__never__"
                    and value == descriptor.omit_if
                    and not (stated and descriptor.attr in stated)):
                # `omit_if` says what HD leaves out when it has nothing to say.
                # It does not get to overrule the document: OPTION_ALIAS="" is
                # something 68 corpus elements state outright, and dropping it
                # rewrites an option that was deliberately cleared back into an
                # option that was never chosen.
                continue
            if stated and descriptor.attr not in stated:
                # The document did not state it. Write it only if this object
                # has since been changed away from its default — otherwise we
                # would be adding attributes HD never wrote.
                default = defaults.get(descriptor.field, _UNSET)
                if default is not _UNSET and value == default:
                    continue
            element.set(descriptor.attr, self._verbatim_or_format(descriptor, value))

    # ------------------------------------------------------------------
    # Build-doc export. The same object, in the other shape.
    #
    # This lived in io/build_json.py as a module-level _obj_to_dict that
    # reached INTO subclasses — isinstance(o, ForceWall), isinstance(o, Sense),
    # isinstance(o, Skill), isinstance(o, Maneuver) — so one function had to
    # know every class that had anything extra to say, and a new subclass was
    # exported wrongly until somebody remembered to add a branch there. The XML
    # side never worked that way: each class contributes its own get_save_xml.
    # Now both directions do, and the exporter owns export in both shapes.
    # ------------------------------------------------------------------

    def _build_dict_core(self) -> dict:
        """The fields every exported object carries, whatever kind it is."""
        d: dict = {"xmlid": self.xmlid}
        if getattr(self, "option_id", None):
            d["option_id"] = self.option_id
        # The player's own words: what the option means here (a Deadly Blow's
        # circumstances, a band's number) and what the template asked them to
        # say (an AVAD's defense). On every kind of object: modifiers dropped
        # the input, adders and purchases the option's words, and a stored
        # character came back with its NND defense unnamed.
        # tests/test_builder_definitions.py
        if getattr(self, "source_option_alias", ""):
            d["option_alias"] = self.source_option_alias
        if getattr(self, "input", ""):
            d["input"] = self.input
        if getattr(self, "levels", 0):
            d["levels"] = self.levels
        # What an Advantage's area is multiplied by (MULTIPLIER): part of its price.
        if getattr(self, "multiplier", 1.0) != 1.0:
            d["multiplier"] = self.multiplier
        base_cost = getattr(self, "_base_cost", 0.0)
        # An explicit BASECOST="0.0" is a statement, and gating on truthiness
        # alone dropped it — the rebuild then fell back to a nonzero template
        # default. Hence the provenance flag, not just the value.
        if base_cost or getattr(self, "_base_cost_from_xml", False):
            d["base_cost"] = base_cost
        if getattr(self, "_level_cost", 0.0):
            d["level_cost"] = self._level_cost
        if getattr(self, "_level_value", 0.0):
            d["level_value"] = self._level_value
        if getattr(self, "min_set", False):
            d["min_cost"] = getattr(self, "_minimum_cost", 0.0)
        if getattr(self, "max_set", False):
            d["max_cost"] = getattr(self, "_max_cost", 0.0)
        return d

    def to_build_dict(self) -> dict:
        """This object as a build-doc node, children included.

        Document concerns — the synthetic id, the parent link, which section it
        belongs to — stay with the document, in io/build_json.py, exactly as
        the CHARACTER envelope stays in io/hdc_writer.py.
        """
        d = self._build_dict_core()
        framework_tag = getattr(self, "_framework_tag", "")
        if framework_tag and framework_tag != self.xmlid:
            d["framework_tag"] = framework_tag
        # Stated whenever the object has one, "" included: HD writes ALIAS on
        # every element, and a stated ALIAS="" left out came back as the
        # class's own alias (a Knowledge Skill's "KS").
        # tests/test_build_doc_is_a_fixed_point.py
        alias = getattr(self, "_alias", None)
        if alias is not None:
            d["alias"] = alias
        # The player's OWN name for the power — the only thing distinguishing
        # two ENERGYBLASTs in a UI, an AI action menu or an exported .hdc.
        if getattr(self, "_name", ""):
            d["name"] = self._name
        # The one place HD stores a user's OWN wording. TEXT is not a cached
        # render of the display string: `setTextOutput` stores null when the
        # text equals what `getColumn2Output()` would generate, and
        # `getSaveXML` writes the attribute only when something is stored
        # (GenericObject.java:1884, :1916). So a TEXT in a document means the
        # user typed over what HD produced — 117 objects across the corpus do.
        #
        # The XML side carried it and this side did not, so the SAME character
        # kept its overrides through an .hdc round trip and lost them through a
        # build-doc one. Notes went with it: they were accepted on input and
        # never emitted, which reads as support and behaves as a delete.
        if getattr(self, "text_output", ""):
            d["text"] = self.text_output
        if getattr(self, "notes", ""):
            d["notes"] = self.notes
        if getattr(self, "ultra", True) is False:
            d["ultra_slot"] = False
        if getattr(self, "add_modifiers_to_base", False):
            d["add_modifiers_to_base"] = True
        # HD's own record of whether a purchase raises the character's
        # characteristic or merely sits on the sheet as a situational ability.
        # It decides whether the purchase contributes to a TEMPORAL
        # characteristic (kirby_cost.model.activation), so a consumer that
        # rebuilds from this doc and does not carry these two flags gets a
        # DIFFERENT CHARACTER: measured on kirby-api, a +2 DCV power marked
        # AFFECTS_TOTAL="No" was counted, and the character came back DCV 12 where the
        # canonical load says 10.
        #
        # Stated on every object that has them, as HD writes them on every
        # element. They used to be emitted only when False, "because True is
        # the class default on both"; it is not for a Power (`Power.__init__`
        # sets affects_primary False), so a power HD marks AFFECTS_PRIMARY="Yes"
        # was rebuilt as one that does not raise the characteristic.
        # tests/test_build_doc_is_a_fixed_point.py
        # Read from the raw attributes, NOT the affect_* properties:
        # `affect_total`'s getter WRITES to affects_total when affects_primary
        # is set, and serialising a character is not allowed to change it.
        for flag in ("affects_primary", "affects_total"):
            value = getattr(self, flag, None)
            if value is not None:
                d[flag] = bool(value)
        # Several of one purchase (HD's QUANTITY) cost 5 points a doubling.
        if getattr(self, "_quantity", 1) != 1:
            d["quantity"] = self._quantity
        # Which pool the power draws END from (6E1 p.205). HD writes
        # USE_END_RESERVE="Yes" only on a power that runs off a Reserve, so
        # it is emitted only when True. It was dropped here while the .hdc
        # writer kept it, so a stored build spent every power's END from
        # the character and never from his Reserve.
        if getattr(self, "_use_end_reserve", False):
            d["use_end_reserve"] = True
        self._emit_build_children(d)
        return d

    def _emit_build_children(self, d: dict) -> None:
        """Modifiers, adders, and the objects an object can contain."""
        mods = [m.to_build_dict()
                for m in getattr(self, "_assigned_modifiers", [])]
        if mods:
            d["modifiers"] = mods
        adders = [a.to_build_dict()
                  for a in getattr(self, "_assigned_adders", [])]
        if adders:
            d["adders"] = adders
        # A CompoundPower's sub-powers are not in the hero's top-level lists,
        # so they are emitted nested or their cost is lost. Each carries its
        # own id: HD writes one on every part, and without it a rebuild gave
        # each part a load-order counter instead, so kirby-combat (which names
        # an attack by its power's id) could not find a chosen part again in a
        # fight rebuilt from the doc. tests/test_build_json_compound_part_ids.py
        sub_powers = [{"id": str(sp.id), **sp.to_build_dict()}
                      for sp in getattr(self, "powers", [])]
        if sub_powers:
            d["sub_powers"] = sub_powers
        rec = getattr(self, "rec", None)
        if rec is not None:
            d["endurance_reserve_rec"] = rec.to_build_dict()

    def get_general_save_xml(self):
        """
        Get XML element for saving this object (general attributes).

        Returns:
            lxml.etree.Element representing this object's saved state
        """
        from lxml import etree

        # The element's tag, in order of authority: the framework tag the
        # loader recorded, then the tag this object was READ from, then the
        # xmlid for a framework, and only then the GENERIC_OBJECT fallback.
        #
        # The source tag matters because HD's tag does not follow from the
        # class: a CompoundPower is <POWER XMLID="COMPOUNDPOWER">. Writing it
        # as <GENERIC_OBJECT> produces a file HD opens without complaint and
        # quietly two powers lighter. Our own loader is more forgiving and
        # reads it back whole, which is precisely why this was invisible.
        _FRAMEWORK_TAGS = {"MULTIPOWER", "VPP", "ELEMENTALCONTROL", "LIST"}
        fw_tag = getattr(self, '_framework_tag', None)
        source_tag = getattr(self, '_source_tag', None)
        if fw_tag:
            tag = fw_tag
        elif source_tag:
            tag = source_tag
        elif self.xmlid in _FRAMEWORK_TAGS:
            tag = self.xmlid
        else:
            tag = "GENERIC_OBJECT"
        element = etree.Element(tag)

        # Likewise the XMLID: the loader rewrites a framework's xmlid from its
        # tag (MULTIPOWER, VPP) for the registry's sake, which discards the
        # GENERIC_OBJECT the file actually carried. Write back what was read.
        element.set("XMLID", getattr(self, '_source_xmlid', '') or self.xmlid or "")
        element.set("ID", str(self._id))
        # Cost parameters are written only when the SOURCE stated them. An
        # HDC carries overrides, not resolved values; echoing a template
        # default back as an attribute turns it into a per-character override.
        # An object built in Python has no source, so everything it holds is
        # its own statement and all of it is written.
        stated = getattr(self, "_source_attrs", None)

        def _from_source(attr: str) -> bool:
            return stated is None or not stated or attr in stated

        # What the DOCUMENT said, when it said anything. base_cost is a
        # computed property on some classes: Linked answers -0.5 for a link it
        # has invalidated, whatever the file states, and HD would indeed
        # re-save it that way (GenericObject.java:1913 writes getBaseCost()).
        # This writer's contract is round-trip fidelity, not re-deriving HD's
        # repairs -- the same reason LINKED_ID keeps the document's value
        # while the display honours the invalidation.
        if getattr(self, "_base_cost_from_xml", False):
            element.set("BASECOST", str(self._base_cost))
        else:
            element.set("BASECOST", str(self.base_cost))
        element.set("LEVELS", str(self._levels))
        if _from_source("LVLCOST"):
            element.set("LVLCOST", str(self._level_cost))
        if _from_source("LVLVAL"):
            element.set("LVLVAL", str(self._level_value))
        if self.min_set and _from_source("MINCOST"):
            element.set("MINCOST", str(self._minimum_cost))
        if self.max_set and _from_source("MAXCOST"):
            element.set("MAXCOST", str(self._max_cost))
        element.set("ALIAS", str(self._alias or ""))

        if self.text_output and self.text_output.strip():
            element.set("TEXT", str(self.text_output))

        # Everything declared in XML_ATTRS — the same inventory the loader
        # reads. POSITION, MULTIPLIER, GRAPHIC, COLOR, SFX, the two display
        # flags, and whatever the subclass adds (ForceField's PDLEVELS).
        # Emitted here rather than restated, so read and write cannot drift.
        if hasattr(self, "write_xml_attrs"):
            self.write_xml_attrs(element)


        if self._use_end_reserve:
            element.set("USE_END_RESERVE", "Yes")


        if self._selected_option:
            option = self._selected_option
            element.set("OPTION", option.xmlid or "")
            element.set("OPTIONID", option.xmlid or "")
            # The template's alias is the full canonical phrasing; the file may
            # carry a shorter one the character actually used. The document's
            # text is what HD wrote and what it will show, so it wins.
            stated = getattr(self, "_source_attr_values", {}).get("OPTION_ALIAS")
            element.set("OPTION_ALIAS",
                        stated if stated is not None else (option.alias or ""))
        elif hasattr(self, 'option_id') and self.option_id:
            element.set("OPTIONID", str(self.option_id))

        notes_elem = etree.SubElement(element, "NOTES")
        notes_elem.text = self.notes or ""


        # Derive effective parent ID from parent_id or _parent object
        effective_parent_id = self.parent_id if self.parent_id and self.parent_id > 0 else 0
        if effective_parent_id == 0 and self._parent is not None and hasattr(self._parent, '_id'):
            effective_parent_id = self._parent._id

        if effective_parent_id > 0:
            element.set("PARENTID", str(effective_parent_id))
            parent_list = self._parent
            if parent_list:
                try:
                    from kirby_cost.objects.frameworks.multipower import Multipower
                    if isinstance(parent_list, Multipower):
                        element.set("ULTRA_SLOT", "Yes" if self.ultra else "No")
                except ImportError:
                    pass
                # Also write ULTRA_SLOT for _FallbackObject multipowers
                if parent_list.xmlid == "MULTIPOWER":
                    element.set("ULTRA_SLOT", "Yes" if self.ultra else "No")

        # An explicit NAME="" is what HD writes for an unnamed object; omitting
        # it is a different document, even though it reads back the same.
        if self._name or "NAME" in getattr(self, "_source_attrs", ()):
            element.set("NAME", self._name or "")

        if self.input and self.input.strip():
            element.set("INPUT", self.input)

        self._get_adder_save_xml(element)
        self._get_modifier_save_xml(element)

        return element

    def _get_adder_save_xml(self, element):
        """Add adder XML to the element."""
        for adder in self.assigned_adders:
            if hasattr(adder, 'save_xml'):
                element.append(adder.save_xml())

    def _get_modifier_save_xml(self, element):
        """Add modifier XML to the element."""
        for modifier in self.assigned_modifiers:
            if hasattr(modifier, 'save_xml'):
                element.append(modifier.save_xml())

    def get_save_xml(self):
        """Get XML element for saving this object. Override in subclasses."""
        return self.get_general_save_xml()

    def save_xml(self):
        """This object's finished element. The one entry point serialization has.

        ``get_save_xml`` is the overridable half and ``reorder_to_source`` must
        run after ALL of it: it restores the attribute order the document used,
        and lxml writes attributes in the order they were set, so an attribute
        added after the reorder lands at the end wherever the document put it.

        The reorder used to sit at the foot of ``get_general_save_xml``, which
        is the middle of the chain — every subclass that adds an attribute in
        its own ``get_save_xml`` does so afterwards. That was invisible for as
        long as no such attribute existed in the middle of a real document's
        order; declaring Detect's ACTIVE produced one immediately, and Ravel's
        Detect came back with ACTIVE and GROUP transposed.
        """
        element = self.get_save_xml()
        if element is not None:
            self.reorder_to_source(element)
        return element