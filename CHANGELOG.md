# Changelog

## 0.20.0 — 2026-12-26

### Fixed — the build doc keeps what a character costs
`to_build_json` left out what some purchases are priced by, so a build rebuilt from its doc could cost less, or more, than its `.hdc`: 43 of the 899 characters checked, the worst by 897 points. `tests/test_build_doc_keeps_the_cost.py` now holds every corpus character to the file's cost, stored once and stored again.
- **A Follower, Vehicle or Base** states `base_points`, `disad_points` and `multiples`; **Duplication** states `points` and `multiples`.
- **`quantity`** (several of one purchase), and a modifier's **`multiplier`**.
- **A modifier's `private`** is stated either way. The template marks some Advantages private; one whose file says otherwise came back private, and a Naked Advantage lost its price.
- **`language_similarities`** and **`increased_damage_differentiation`**, the file's own rules the engine acts on, beside the points in the header. Stated only when on.

### Fixed — what a language costs under Language Similarities
Compared with Hero Designer over the same 899 files: one of its own characters came out 2 points light.
- **Only a language listed above it makes another cheaper**, however well that one is spoken (`Language.java:252-262`). Ours looked below as well, and only at ones spoken as well or better.
- **A point is the least a language costs**, unless it is a dialect of one he speaks; ours let it fall to nothing.
- **`penalize_no_level1`** (a language like none he speaks costs a point more) and **`literacy_free`** are read from the file and stated by the build doc. `model.rules.FILE_RULES` is the one list of the rules a file states that the engine acts on.

### Fixed — half points
- **Half a point stays half a point** on a characteristic or movement bought as a power: one metre of Leaping is 0.5, not 1. The one-point minimum is for a purchase that would cost nothing (`Characteristic.java:1559`).
- **`CostResult.total_cost` is the total the sheet prints**, rounded up (`HTMLWriter.java:2166`). It used Python's `round()`, which takes 266.5 to 266 and 101.5 to 102.

### Added — what a rebuilt character lost without its cost showing it
- A custom power's whole definition (`does_body`, `does_damage`, `does_knockback`, `killing`, `defense`, `uses_end`, `visible`, `range`, `duration`, `target`, `end_column`, `use_end_column`), which outranks the template on the way back in (`BuildNode.decided`).
- Barrier's PD/ED split, `use_standard_effect`, a Linked power's `linked_to`, a Megascale's `scale`, a modifier's `comments`, an adder's `alias` and `private`, a custom skill's `roll`, and what Combat Sense, Simulate Death and Universal Translator roll on (`characteristic`).

A store that keeps the doc in columns needs one for each of these.

## 0.19.0 — 2026-12-25

### Changed (breaking) — a gear list item states the template it is built on
- **`ListedItem(purchase, template)`** is what `Gear.items` holds; a bare purchase is refused. `judge` buys each item on its own template and reads the character's Equipment on that template too before comparing. A Heroic gun has a STR Minimum, which the Superheroic template lacks: a list naming one was refused outright for every Superheroic character, whether or not they carried it, and their copy of a listed gun would not have matched. What a character is built on does not decide what gear exists; the GM's list does (6E2 p.198).
- **`Problem.limit`** (required): the `Limit` an `OVER_LIMIT` or `UNMEASURED` problem is about, None for any other kind. Several limits report `OVER_LIMIT`, and a reader had only the words to tell them apart.

### Added
- **`Limit.Kind.BUILD_TOTAL`**: what a character is built on, his points spent less the experience the build states (6E1 p.28), so spending earned experience never breaks it.
- **`Limit.Kind.MULTIPOWER_RESERVE`**: each Multipower's reserve before Advantages (6E1 402), in powers and equipment. A Variable Power Pool is not one. `engine.allocation.reserve_of` is the one reading of it.

## 0.18.0 — 2026-12-18

### Added — the GM's ruling on doubling (6E2 p.99-100)
- **`Doubling`** (`kirby_cost.engine.damage`): what may no more than double an attack's base Damage Classes, as the GM rules: `NOTHING`, `STRENGTH` (his STR alone) or `EVERYTHING` he adds. The book's guideline holds "unless he rules otherwise", so the ruling is stated, never assumed.
- **`at_most_double(dice, base, damage_type)`**: the dice, or double the base attack when they are more. Double is counted in the base's own Damage Classes: ½d6 Killing stops at 1d6+1 (6E2 p.99). `add_strength` now cuts through it; its results are unchanged.

## 0.17.1 — 2026-12-18

### Fixed
- **An `AliasedPick` no longer buys a Modifier the template asks the player to define by label.** `AliasedPick("AVAD", 0, "VERYRARE", alias="12")` bought an Attack Versus Alternate Defense with no defense named (6E1 p.325); it is refused, as a plain `Pick` is.

## 0.17.0 — 2026-12-18

### Added — `kirby_cost.engine.damage`: the rest of the table on 6E2 p.101
- **`shift_damage_classes` takes a negative `dcs`**: back up the column, as Damage Negation does (6E1 p.183-184), never below nothing.
- **`add_strength(dice, damage_type, strength, advantage=)`**: STR on a weapon at what a Damage Class is worth to its Advantages, at most double its own dice (6E2 p.99-100).
- **`hand_to_hand_dice(dice, strength, advantage=)`**: a Hand-To-Hand Attack on top of his STR damage (6E1 p.231).
- **`damage_class_column(power, counts)`**: the column a purchase is in; a Mental Blast, at 10 points a die, starts in the +1 column (6E2 p.97).
- **`damage_class_row(dice, damage_type, advantage=)`**: how many Damage Classes some dice are in that column.

## 0.16.0 — 2026-12-17

### Added — `kirby_cost.engine.talents`
- The rule for the two Talents that add Damage Classes to weapons, Deadly Blow (6E1 p.113) and Weaponmaster (6E1 p.116), in one public module: `dc_talent_of`, `bought_for`, `words_of`, `weapon_reach`, `DCS_PER_LEVEL`. It was private to the builder's reachable Damage Classes; kirby-combat 0.48.0 reads the same one. No cost moves.
- `damage_reach(talent, xmlid=, killing=, ranged=)`: whether the Talent was bought for this kind of weapon. HKA or RKA is the Power the weapon is, so an HKA bought with Ranged counts as an HKA (it counted as an RKA), and one defined for Normal Damage weapons now counts with them (it was reported as unmeasured).
- A narrow Weaponmaster now also counts with a weapon built as a Compound Power whose name its words give (`labels_of`; 6E1 p.119).

### Added — `kirby_cost.engine.damage`: Damage Classes on an attack with Advantages
- **`shift_damage_classes(dice, damage_type, dcs, advantage=, row=)`**: adds Damage Classes down the column for the attack's Advantages (6E2 p.99-101), and **`damage_advantage(power, counts)`** says which column that is, by the GM's list. A ½d6 Armor Piercing HKA with 12 DCs more is 3½d6, the book's own example. Past the table's 20 rows a column repeats its own pattern; past +1 the dice are priced by 6E2 p.97.

### Fixed
- **The builder bought every fixed-price modifier at 0 points**: Constant, Double Knockback, Only In Heroic Identity, any modifier with neither an option nor levels. Its price is now written on the purchase, as HD writes it. A build doc the builder wrote earlier with one of these keeps the wrong cost until it is bought again.
- A narrow Weaponmaster's words named too much. "Long Swords" no longer names a Sword, "sword canes" a Sword, nor "all swords except the Long Sword" a Long Sword: part of a longer name, and any exclusion, is reported as unmeasured instead of counted.
- "Deadly Blow: HKA vs. normal humans" was read as bought for Normal Damage weapons.

## 0.15.0 — 2026-12-16

### Added — the builder refuses what the player must define and has not
- **`DefinedPick(Pick)`** with a required `definition`: an AVAD's defense (6E1 p.325), a Conditional Power's circumstances, how a Transform heals (6E1 p.307). `Purchase.input` says the same for a purchase (a Deadly Blow's circumstances, 6E1 p.113; a Weaponmaster's weapons, 6E1 p.116). Breaking: a `Pick` or `Purchase` that leaves one unsaid now raises `ValueError` naming it.
- What is left to define is read from the template (an `INPUTLABEL`, now on modifiers and adders too; a bracketed blank; an empty option) and, where its option only prices the answer, from the book: Limited Power and Conditional Power (6E1 p.382), Limited Special Effect (p.143), Only Works Against (p.183), Side Effects (p.394), a Set Trigger (p.349). Giving the blank or the price band back is refused, and so is a definition where nothing is left to say.
- A purchase whose options leave a blank must name one: a Deadly Blow with no option was priced at 4 points, not 12.
- `AdderTemplate.input_label`.

### Fixed — the build doc keeps the player's words on every object
- `input` was dropped from modifiers and adders, and `option_alias` from adders and purchases. A character rebuilt from the doc lost an AVAD's defense, a Transform's way back, a Deadly Blow's circumstances and the framework a Combat Skill Level names. No cost moves. A modifier's COMMENTS are still not carried.

### Added — the Damage Classes limit counts Weaponmaster
- **`AddedDamage.WEAPONMASTER`**: +3 DCs a level to Killing weapons, HKA or RKA as bought (6E1 p.116). It was never counted, so a build could pass a limit its best weapon broke. A GM who wants it in the ceiling adds it to `Limit.adders`, as with Deadly Blow.
- Its narrow forms count only with a weapon whose name is in the Talent's words; words that name no weapon on the build are `Problem.Kind.UNMEASURED`, not guessed ("only with swords" does not say whether a sabre is one).

## 0.14.0 — 2026-12-11

### Added — `kirby_cost.builder.vpp_restriction`
- **`permits(PoolRestriction, frozenset[SpecialEffect]) -> bool`**: whether a power's special effects fit a Variable Power Pool's restriction (6E1 p.408-413; the class-of-powers Limitation on the Control Cost, 6E1 p.410). `SpecialEffect.of(text)` folds case and space (a space inside becomes a hyphen, as kirby-api's `_norm`) and refuses a blank.
- Three named states: `PoolRestriction.unrestricted()` takes anything; `limited_to(effects)` needs an effect in common (an unlabelled power fails); `unlabelled()` raises `RestrictionUnknown`. Replaces kirby-api's fail-open `intersects`, where an empty allowed-set (including one a generation outage left empty) read as unrestricted. The check was lost with kirby-api's reconfigure driver (70ad60f); kirby-api lift plan R17.
- Whether a pool is limited is the build's to say, not a model's: `limits_to_a_class(modifiers)` is true when the pool carries a class Limitation (`CLASS_LIMITATIONS`: `LIMITEDPOWER`, Hero Designer having no VPP-only Limitation). `restriction_for(*, pool_is_limited, effects)`: not limited is unrestricted; limited is `limited_to(effects)`, or `unlabelled()` when no effect was named (never unrestricted).

- Docs and comments only: book cites now name the PRINTED page of the book. Earlier released notes below used the codex's PDF page numbers (printed + 2 for 6E1/6E2, +1 for the Equipment Guide), so a page in an older entry may be two higher than the printed one.

## 0.13.1 — 2026-12-05

### Added — `GenericObject.is_ranged`: does the power reach past touch
- **`is_ranged`** is HD's own test, `range_value != 0` (Ranged.java:127): True for a ranged power, a Line Of Sight one (-1) and a No Range power bought with Ranged (+1/2) (6E1 p.132, 344); False for touch. A Ranged Aid (6E1 p.169) or Healing (6E1 p.234) is now answerable in one call: 2d6 Ranged Aid reaches 120m, 2d6 Ranged Healing 200m, both the Java oracle's echo.
- **Read `is_ranged` / `range_value`, not `range`, for reach.** `range` is the template's word for whether a power is ranged BY DEFAULT (HD `getRange`) and stays "No" on a Ranged Aid, as HD reports it. Unchanged, so no cost or oracle value moves.
- The builder's reachable-DC walk now calls `is_ranged` instead of restating the test.

### Changed — tests: the template comes only from `KIRBY_COST_HDT`
- `tests/conftest.py` no longer falls back to an untracked `HERODesignerSource/template/Main6E.hdt` in the checkout when `KIRBY_COST_HDT` is unset. Set the variable (environment or `.env.test`); unset, the template-bound tests skip naming it. The library itself never had the fallback.

## 0.13.0 — 2026-12-03

### Added — the builder buys a Compound Power; a GM's list may hold one
- **`buy_compound(doc, CompoundPurchase(kind, name, parts), template=...)`**: a COMPOUNDPOWER (BASECOST 0, as the authored fixtures carry it) with each part nested in the build doc's `sub_powers`, which `load_build` reads back as `CompoundPower` holding its parts in order. Its cost is the parts' costs, priced by the engine (6E1 p.121).
- **`CompoundPurchase` refuses**, with a `ValueError` naming it: fewer than two parts, a part of another kind than the Compound's, a kind other than POWER or EQUIPMENT.
- `Gear.items` takes a `CompoundPurchase`, matched whole: its parts' xmlids, levels, adders and modifiers are part of the fingerprint.

## 0.12.0 — 2026-12-02

### Added — nested adder picks; the template keeps its sub-adders
- **`AdderTemplate.adders`**: the sub-adders an adder offers, by XMLID (recursive). A Weapon Familiarity group (Small Arms) holds its kinds (Handguns).
- **`NestedPick(Pick)`** (`kirby_cost.builder`): a pick with its own `picks`. The builder checks each child against its parent's sub-adders (`NotInTemplate` otherwise) and writes what HD writes for a lone kind: the group unselected, the child selected (6E1 p.96).
- **`NestedPick` refuses, when made, a group with no children and a child named twice** (`ValueError` naming the group). An empty group would write an unselected group that buys nothing; refusing both from the first release means refusing them is never a breaking change later.

### Added — what a character's Weapon Familiarity covers
- **`kirby_cost.engine.familiarity.weapon_familiarities(hero, wf_template)`**: every WF adder XMLID the character is familiar with: each selected adder on each `WEAPON_FAMILIARITY` skill, every kind under a selected group, and the four free kinds. "Selected" is read per adder, walking nested adders.
- **`wf_xmlids(wf_template)`**: every adder XMLID in the tree, for callers that refuse a name the template lacks.
- **`FREE_KINDS`**: `CLUBS`, `FISTLOADS`, `UNARMEDCOMBAT`, `ROCKS`, which every character has for free (6E1 p.96).

## 0.11.0 — 2026-12-02

### Added — a GM removes a power from the campaign (`CampaignRules.remove`)
- Peter, 2026-12-02: "all powers on lists unless a gm removes the power from the campaign", "using our override system". **`CampaignRules.remove(xmlid)`**, `removed()`, `is_removed(xmlid)`: any template xmlid (a power, modifier, adder, skill...) or a framework (`MULTIPOWER`, `VPP`, `campaign.rules.FRAMEWORKS`: no template entry) may be removed; a name neither in the template nor a framework is refused.
- A removal changes **no cost**: a character who carries the power loads and costs as written. The builder refuses to buy it, by name (**`RemovedFromCampaign`**, an `EditConflict`): the purchase, its adders and modifiers, a framework. `judge` reports it as **`Problem.Kind.REMOVED_FROM_CAMPAIGN`**, keyed to the nearest purchase carrying it. A gear list naming a removed power is refused when `judge` buys it.

### Added — the builder buys a Variable Power Pool; a GM's list may hold one
- **`buy_variable_power_pool(doc, VariablePowerPoolPurchase(kind, name, pool, control, modifiers, contents), template=...)`**: the pool as LEVELS, the required CONTROLCOST adder at `control` levels (HD prices it 1 point per 2), the modifiers on the pool, and each power it holds now naming it as `parent`. A pool may hold nothing.
- Peter, 2026-12-02: "vpp lists yes". `Gear.items` takes `VariablePowerPoolPurchase`. A carried VPP matches a listed one on the **pool alone** (pool, control, its own adders and modifiers, its costs), never its contents, which change in play.

## 0.10.0 — 2026-12-02

### BREAKING — `judge` states the campaign's gear economy
- **`judge(doc, *, limits, template_provider, gear)`**: `gear` is required, with no default. `Gear(economy, items)` (`kirby_cost.builder.gear`): `GearEconomy.POINTS` with `()`, or `GearEconomy.MONEY` with the GM's list as Equipment `Purchase`s. kirby-cost never imports a list; the caller passes it.
- **POINTS:** a weapon or armor in the Equipment section is `Problem.Kind.PAID_GEAR_IN_EQUIPMENT` (6E2 p.200: in a Superheroic campaign weapons are Powers bought with points). A weapon is a purchase with a damaging part, armor a split defence; a framework is either when a slot is. Other equipment is not policed.
- **MONEY:** every top-level Equipment purchase must equal a list item structurally (xmlid, levels, option and the option alias in effect, input, PD/ED split, adders and modifiers as multisets), or it is `Problem.Kind.NOT_ON_THE_GEAR_LIST`. The match reads the loaded objects, so a builder doc, a rebuilt doc and an `.hdc` all answer alike. Names are ignored: a renamed copy is the same gun. A framework is matched whole; a List folder hides nothing.
- **MONEY match, hardened after review:** a Compound Power's parts are compared; the engine's Active and Real cost are compared too, so a doc that rewrites a cost is not the listed item; only selected adders count; duplicate same-XMLID children give a verdict instead of a `TypeError`; removing listed gear from what the limits measure no longer depends on document order.
- **MONEY: the GM's list may hold a Multipower** (Peter, 2026-12-02: "gm's list should not be constrained"). `Gear.items` takes `MultipowerPurchase` beside `Purchase`. A carried Multipower matches a listed one only whole: its own shape and costs plus each slot's, with whether the slot is fixed or variable. Listing a slot's weapon alone does not list a Multipower holding it.
- **MONEY:** listed gear is exempt from the power limits (the list limits it, 6E2 p.200); off-list gear and anything in Powers is still measured. Points totals are unchanged in both economies.

### Added — the builder buys a Multipower
- **`buy_multipower(doc, MultipowerPurchase(kind, name, reserve, modifiers, slots), template=...)`** returns the `Add` edits for the framework and its slots, applied together in order. `Slot(purchase, fixed)`: `fixed=True` is HD's `ULTRA_SLOT` (a tenth of its Active Points), `False` a variable slot (a fifth). A Multipower is no template entry, so the builder writes what HD's file holds: the reserve as `base_cost`, the common modifiers on the framework, each slot naming it as `parent`. Refused by name: a kind other than POWER or EQUIPMENT, a slot of another kind, no slots, a reserve that is not a positive number. It survives an `.hdc` round trip.

### Added — `AliasedPick`: a modifier pick that carries HD's option alias
- **`kirby_cost.builder.AliasedPick(xmlid, levels, option, alias)`**: a `Pick` for a modifier whose chosen option carries HD's `OPTION_ALIAS`, the number HD records beside a band option (STR Minimum's band "9-13" with alias "12" is the STR Min itself). It is refused as an adder (an adder's alias does not survive a round trip) and when it names no option; the alias is not checked against the option's band, so callers keep them consistent.
- **`Modifier.to_build_dict` now emits `option_alias`** when a modifier states a non-empty one, so the rebuild docs of existing characters that carry such aliases gain that key. HDC loads are unchanged.
- A build doc's `option_alias` on a modifier is now honoured on load, so a built STR Minimum reloads as the band and its number.

## 0.9.0 — 2026-11-27

### Added — `kirby_cost.builder`: make and change builds through the engine
For a campaign blending its changes over a codex base, and for an AI building NPCs, bases, vehicles and equipment (two-databases spec §4a). Every layer works on the **curated build doc** (`to_build_json` / `build_from_json`), the shape a relational store keeps, so an edit's payload is exactly one purchase's stored rows and blending never converts between shapes. The HDC element tree (`export(format="json")`) stays the import/export transport. Four layers, each usable alone:
- **Edits** (`apply(doc, [Replace | Add | Remove])`) on whole purchases, by HD's own `id`; a slot names its framework with `parent`; an add names its `Section` (an enum, now exported by `io.build_json`, which `_SECTION_TAG` derives from). Anything that does not fit is refused by name (`EditConflict`): an unknown id, a replacement that changes its id, a taken id (nested ones included), a purchase with no id, a `parent` naming nothing, a framework removed with slots still in it. The input doc is never changed. `ids(doc)` and `purchases(doc)` walk a doc.
- **Purchases by XMLID** (`buy(doc, Purchase(kind, xmlid, levels, name, option, adders, modifiers), template=...)`): the purchase states only what was chosen, every name checked against the template (`NotInTemplate`); costs come from the template when the build loads. A picked adder states `selected`, as HD saves it.
- **A new build** (`new_build(Template.VEHICLE, ...)`) holding exactly what HD gives a new character on that template, pinned to the headless oracle for seven templates.
- **A verdict** (`judge(doc, *, limits, template_provider)`): total and available points, and every problem in HD's words: a modifier `verifyModifiers()` refuses, or points over budget.

### Added — a power level, and `judge` holds a build to it (character-workshop spec §5.2)
- **`PowerLevel(template, base_points, disad_points, experience, limits)`** and **`Limit(kind, maximum, characteristic, counts)`**, all fields required. `Limit.Kind` is a closed set: `ACTIVE_POINTS` (per power), `DAMAGE_CLASSES`, `CHARACTERISTIC_MAX` (OCV, DCV, SPD and every other characteristic), `PD`, `ED`, `RESISTANT_PD`, `RESISTANT_ED`. A kind limited twice is refused (`LimitError`). Grounds: 6E2 273, 285.
- **`judge(doc, *, limits, template_provider)`** (**breaking**: both required; `limits=()` for none) reports `Problem.Kind.OVER_LIMIT`, with the purchase's id (None for a whole-character measure) and `"<what> <measured>; the limit is <maximum>"`. A maximum is inclusive.
  - Active Points: every purchase in powers and equipment; each framework slot by its own id, the framework never; a Compound Power whole.
  - Characteristics are measured in Hero identity. A limit on one the build lacks (SPD on Base6E) is refused by name, never measured as 0 -- read off the build, so a template name that does not resolve cannot pass it.
  - Defences are read through the functions HD's sheet renders from. The larger of the primary and secondary figures is measured; PD already includes its resistant part.
  - Damage Classes: Active Points / 5 counting only the Advantages the limit names (6E2 98-100: "the final decision is up to the GM"). **`BOOK_DAMAGE_ADVANTAGES`** is 6E2 100's typical list, never applied unasked. Each framework slot and each Compound Power part is its own attack; a purchase that does no damage (`DOESDAMAGE`) is not measured. See the reachable attack below. MegaScale is on the list (Peter: "often used"; the book says "in some instances").
- **A Damage Classes limit measures the most one attack can reach** (workshop spec §5.2.1, plan 1b; Peter, 2026-11-26: Martial Arts must figure into DCs, "in all things follow the rules and cite"). `builder.reachable.reach`: each attack is a base (an Attack Power, a weapon, STR or an HA, 6E2 101), at most one maneuver (Strike, Haymaker HTH only, Move By, Move Through, or a Martial Maneuver; 6E2 58, 71), and the adders the GM counts, then doubling (6E2 101). STR adds whole DCs and never twice (6E2 101-102); a Killing / NND maneuver adds nothing to a weapon (6E2 101); Extra DCs add to every maneuver (6E2 94); 2 CSLs a DC (6E2 101); velocity at the best Noncombat velocity a Move Through may use (6E2 72, 27; 6E1 157, 245); Deadly Blow +3 DCs a level (6E1 115); maneuvers reach a weapon only through a Weapon Element (6E2 94). A Haymaker, STR or a dice-adding maneuver adds only to Normal or Killing Damage (template DEFENSE "NORMAL"). A breach names the combination: `"Damage Classes 8 (Martial Strike with HKA: base 3 + STR 3 + Martial Strike 2); the limit is 7"`, keyed to the base attack (None for STR).
  - **`Limit(kind, maximum, characteristic, counts, doubling, adders)`** (**breaking**): `doubling: bool` and `adders: tuple[AddedDamage, ...]` are required on DAMAGE_CLASSES and refused on every other kind. `AddedDamage` is `STR, MARTIAL, CSL, HAYMAKER, VELOCITY, DEADLY_BLOW`; `()` measures each attack alone.
  - **`Problem.Kind.UNMEASURED`**: a narrow CSL whose words name nothing on the build, a weapon no Weapon Element can be told to cover, a Deadly Blow that does not say HKA or RKA or reads as for Normal Damage weapons, a STR power with Limited Power, a VPP holding an attack. Reported, never guessed (plan 1b R14).
  - `engine.csl` (CSL reach, 6E1 72, lifted from kirby-combat; `reaches(breadth, named, labels, ranged)` answers for one attack from a level kept as data, which is how a fight keeps it, and `reach_on` is built on it), `engine.movement` (Move Through velocity), `engine.weapons` (weapons and Weapon Elements).
  - **A framework's points bind the stack** (plan 1b R15). Slots of one Multipower are on together only within its reserve: a Fixed slot at its full Active Points, a Variable one at any share up to them, allocated once a Phase and so for the whole attack (6E1 401, 404-405, 410); a VPP's powers within its Pool in Real Points (6E1 411, 413). There is no limit on how many slots are on together, only the reserve's points (6E1 404). Every source a slot can be is checked, in any set that fits: the attack itself, velocity (a characteristic total carrying slots is offered with every set of them), STR slots, and CSLs or Deadly Blow bought as slots. A Variable attack slot is tried at each share, so the measure finds the split a player would (`"Damage Classes 21 (Move Through with Fists: base 3 + v/6 18; Tricks 60: Fists 5 + Zoom 54)"`); a framework is named when it holds a slot other than the attack, two slots, or a slot below its full share. A VPP holding an attack is reported `UNMEASURED`: it can build any power up to its Control Cost (6E1 411). PowerLad's best drops from 40 to 31: his HKA and the Leaping slot behind his 140m a Phase are Fixed slots of one 45 reserve.
  - New in `engine.allocation`: `Share`, `pool_of`, `shares`, `fits`; .5 rounds in the character's favour, to the smaller share (6E1 14). In `engine.movement`: `move_through_velocities`, and `Velocity.shares` (required).
  - Deadly Blow is found when bought as a slot, and one defined for Normal Damage weapons (6E1 115) is reported, not silently skipped.
  - **STR is STR** (6E2 101): every unlimited STR power adds to the character's STR, whether or not HD folds it into the primary figure, so it now reaches an HKA, a Haymaker or a Martial Maneuver, not only its own punch (Ravel's Martial Strike with +2 Extra DCs: 6 -> 12 with Reinforced String's +30 on). A Limited Power STR power is taken out of primary STR when HD folds it in; before, it stayed there while being reported as not stacked.
- **`engine.damage.damage_classes_of(power, counts)`** and **`DamageAdvantage(xmlid, option, adder)`**. `CostMixin._active_cost_where(keep_own, keep_inherited)` is the one active-cost core, split out of `_compute_active_cost` unchanged (656/656 oracle fixtures); Characteristic and Custom Power override it, each keeping its old exclusion behaviour, and `damage_classes_of` refuses a class with its own pricing that has not moved onto it.

### Changed — a build doc states its header: no defaults (**breaking**)
`build_from_json` refuses a doc that does not state `name`, `template`, `base_points`, `disad_points` and `experience` (`BuildDocError` naming them). A missing one used to become 400 / 75 / 0, a Superheroic budget, silently, and `to_build_json` read them with the same fallbacks. `template: ""` stays a statement (no TEMPLATE). Surveyed 2026-11-25: kirby-combat (4216 passed), kirby-ai's fixtures and kirby-api's stored docs all state theirs; only kirby-cost's own oracle-dump tests did not, and now state the header they were always costed on (`tests.corpus.ORACLE_DUMP_HEADER`).

### Fixed — an adder's INCLUDEINBASE survives the build doc
A 6E power's range subtracts every adder not in the base; the doc never carried INCLUDEINBASE, so a rebuilt power lost range (Bokor's Digitalis dust: 50m from the .hdc, 0m from the doc). Cost was unaffected. Consumers that fight from build docs (kirby-combat) read range from them.

### Fixed — a build doc rebuilt through the engine is the same doc
`to_build_json(build_from_json(doc)) == doc` (`tests/test_build_doc_is_a_fixed_point.py`), found by kirby-build-store's round trip:
- `affects_primary` / `affects_total` are stated on every object, as HD writes them. They were emitted only when False, "because True is the class default"; for a Power it is not, so a power HD marks `AFFECTS_PRIMARY="Yes"` was rebuilt as one that does not raise its characteristic (Bokor's and PowerLad's Resistant Protection). **Behaviour change** for any consumer rebuilding from a stored doc written before this: such powers now count.
- `alias` is stated whenever the object has one, `""` included.
- A Knowledge Skill states its TYPE as `knowledge_type` (General, Cultural, Area, City); HD decides from it whether a stated alias stands. Consumers persisting the doc need a column for it.
- Still open, pinned as a strict xfail: a stated `ALIAS=""` reads as absent on the curated path (`BuildNode.stated` is None there), so two of Bokor's Knowledge Skills come back "KS". Display only.

### Added — `HDTTemplateProvider.characteristics()`
The characteristics a new character on the template has, in HD's order: the template chain's own, after REMOVEs, by POSITION; never the earlier-edition fallback's (Main.hdt's COM, Vehicle.hdt's DEF).

### Fixed — a template's `<REMOVE>` is honoured
`Template.java` deletes each section's `<REMOVE>` ids from what the template inherited. The parser skipped them (and in CHARACTERISTICS and POWERS read `REMOVE` as an entry), so every specialised template kept all of Main6E: a Vehicle6E character carried CON, INT, EGO, PRE, OMCV, DMCV, REC, END and STUN. The provider now skips, in ancestors and fallbacks, what a descendant removed. A characteristic bought as a power is gated like every power (Hero.java:2856 restores it only for the template's characteristics). **Behaviour change:** a character on Vehicle6E, Base6E, Computer6E or AI6E holding a characteristic its template removes no longer pays for it; the own-character Vehicle6E copy in `tests/own_copy.py` now totals HD's 377.5 (was 429.5). Parity over the 655 oracle fixtures is unchanged.

## 0.8.4 — 2026-11-15

### Fixed — `CompoundPower.affects_characteristics()` no longer raises AttributeError
It called Java-style getters (`get_dex_increase()` and friends) that no Python object has, so asking any Compound Power with a part whether it is summable raised AttributeError (Ravel's "Wrap 'em and Nap 'em", Bokor's "Green Fungus Powder"). It now reads the parts' `*_increase` attributes, checking exactly the fields HD's CompoundPower.java does: STR through Leaping, not OCV/DCV/OMCV/DMCV or the custom slots.

## 0.8.3 — 2026-11-14

### Changed — no licensed character names
Comments, docstring examples and tests no longer name licensed Hero Games characters. Tests that loaded canon `.hdc` files by machine path now use the maintainer's own characters (Ravel, Bokor, PowerLad), or a temporary copy of one with the object under test added (`tests/own_copy.py`). No behaviour change.

## 0.8.2 — 2026-11-14

### Added — `slot_words(power, *, hero) -> str`: what a slot is, to tell it from its neighbours
HD's column-2 words for a framework slot with its Advantages kept, and without its name, its Limitations or the reserve's: `Blast 6d6, Reduced Endurance (0 END; +1/2)`, `Entangle 3d6, 6 PD/6 ED`, `+45 STR`. `step_display` says what a rung buys and leaves the Advantages out on purpose; two slots that are the same power at the same dice differ only in them, so a menu naming an unnamed slot by its alias ("Blast") could not tell them apart. Read off a copy; the slot is untouched. `hero` as for `ladder`.

## 0.8.1 — 2026-11-14

### Fixed — Skill Levels or a Talent bought in a Multipower slot no longer crash its ladder or its words
`ladder`, `levels_within` and `step_display` read `damage_display`, which only powers and characteristics have, so a slot holding Combat Skill Levels or a Talent (Lightning Reflexes) raised `AttributeError` and a fight with such a character failed at its opening split. Such a slot is now:
- **not laddered**: `ladder`/`levels_within` raise `NotLadderable`, so it is off or as bought, never a part-share;
- **worded in HD's column-2 words** by `step_display`, without its name or Limitations and without the reserve's own Limitations (`+1 with Block`, `Lightning Reflexes (+2 DEX to act first with All Actions)`), read off a copy so the slot itself is untouched.

## 0.8.0 — 2026-11-13

### Fixed — Killing damage is counted in Damage Classes, not half-die steps (6E2 p.99)
`augment_with_str` added STR to a Killing attack one half die per DC. A Killing DC is 5 Active Points: +1 pip, and 3 of them to the die. So STR 5 on a 1d6 HKA came out 1 1/2d6 where the book gives 1d6+1, STR 10 came out 2d6 where it gives 1 1/2d6, and the Doubling Rule capped a 1d6 HKA at 2 DC of STR instead of 3. A +1 pip (a 1d6+1 knife) was dropped entirely, because the function had no way to hear about it. Every HKA wielder whose STR isn't a multiple of 15 above the attack's own dice hit too hard.

### Changed (breaking) — `augment_with_str(dice, damage_type, strength) -> Dice`
It takes and returns a `Dice` rather than `(full, half)`, so the pips travel with the dice. A damage type other than `normal` or `killing` raises `ValueError` rather than being returned unchanged.

### Added — `kirby_cost.engine.damage`: one home for Damage Class arithmetic
- **`Dice(full, half, plus_one, minus_one)`**: every field required. `minus_one` is HD's MINUSONEPIP ("+1d6 -1"), whose die is already in `full`.
- **`damage_classes(dice, damage_type) -> int`**: Normal, one per whole die (a half die is not a DC, 6E2 p.101); Killing, 3 a die, 2 a half die, 1 a pip, -1 for the "+1d6 -1" rung (the Peacemaker's 2d6-1 is 5 DC).
- **`dice_for(dcs, damage_type) -> Dice`**: 6E2 p.99's table.
- **`add_damage_classes(dice, damage_type, added) -> Dice`**: 6E2 p.101, whole DCs "regardless of the type of damage": a Martial Strike takes a 3d6 club to 5d6 and a 1d6 HKA sword to 1 1/2d6.

## 0.7.0 — 2026-11-12

### Added — `kirby_cost.engine.allocation`: what a share of a slot buys
A Multipower's variable slot holds the points its owner gave it and has as many levels as fit them (6E1 p.404-406). The pricing belongs here, with the rest of the cost engine, and not in the combat engine that asks.

- **`levels_within(power, active_points, *, hero) -> LevelFit`**: the largest step of the power costing no more than the points, as a re-levelled, re-costed COPY (the original is never touched). Its own Advantages count: 30 points into a Flight bought at 50m with +1/4 Reduced Endurance buy 24m, not 30. Raises `ValueError` when no step fits.
- **`ladder(power, *, hero) -> list[LevelFit]`**: every breakpoint from nothing to the power as bought, ascending by Active Points, one step per distinct cost. At equal cost the step with the most levels wins (a power whose `level_value` is above 1 rounds its units up); at equal levels the whole-die step beats the half-die one. The top step is the power as bought. Resistant Protection and characteristics bought as powers ladder too.
- **`LevelFit`** (`power`, `levels`, `half_die`, `active_points`, `display`).
- **`NotLadderable`** (a `ValueError`): the power's cost is not driven by `levels` (Damage Reduction, Damage Negation), so it has no steps. A caller may still take it whole or not at all.
- **`step_display(power, *, hero)`**: what a power or a rung's copy reads as, in HD's own words: `Blast 6d6`, `Flight 30m`, `Power Defense 5 points`, `Resistant Protection 3 PD/3 ED`, `+5 PD`.
- **`hero` is required on all three** (keyword-only; `None` for a power on no hero). It is bound as `EngineContext`'s active hero while the steps are priced and worded, and whoever was active before is restored. An HKA's display carries HD's "w/STR" bracket, read off the active hero, so without it a process holding many heroes (a fight) worded Power Lad's claws "3d6 (3 1/2d6 w/STR)" or "3d6 (5 1/2d6 / 6 1/2d6 w/STR)" depending on which hero it had loaded last.
- **`Power.defence_levels_display()`** (`""` for every power but one bought as a defence split; `ForceField` overrides it) and **`Characteristic.levels_display()`**, both lifted out of `column2_output`, whose output is unchanged.

### Changed — `characteristic_states` reads a split reserve (6E1 p.404-406)
- **`LoadedHero.characteristic_states(xmlids, *, slots)`**: `slots` is now required. It maps a framework slot purchase's `id` to the purchase as the slot holds it (itself at full, or the copy `levels_within` priced for a share) or `None` for a slot holding nothing. A slot named there counts for what it holds, whatever HD's `AFFECTS_TOTAL` says (HD writes "No" on a slot because it is not always in play; the split says when, and how much); a slot not named is read as written; `{}` is the build as written. A key naming no purchase raises `KeyError`. Before this, a characteristic bought in a slot counted only as HD's flag said: Ravel's +30 STR "Reinforced String" and Power Lad's +45 STR "Just Like the Old Days..." are both `AFFECTS_TOTAL="No"` and never counted at any split.
- **`contribution_from_held_slot(obj)`** (`kirby_cost.model.activation`): `contribution_from_purchase` without the `AFFECTS_TOTAL` check; the Hero-identity condition a slot inherits from its framework still applies.
- `characteristic_state(xmlid)` and `temporal_characteristic` are unchanged: the build as written (`slots={}`). Their "a pooled slot OVERSTATES the character" caveat is replaced by the pointer to `slots`.

### Changed — `build_power_from_spec` reads a FORCEFIELD's split
A FORCEFIELD spec may give `pd_levels` / `ed_levels` / `md_levels` / `powd_levels`; HD writes `LEVELS` as their sum, so a spec giving only the split means that sum. A field left out is not bought, and an explicit `levels` wins. A FORCEFIELD spec with neither `levels` nor any split field raises `ValueError` rather than building a zero-level field.

## 0.6.5 — 2026-11-09

### Fixed — a Compound Power's parts keep their ids through the build doc
HD writes an `ID` on every part of a Compound Power. `to_build_json` emitted
the parts without one, so a rebuild gave each part a load-order counter: a
different id on every load, and a different `ID` in every `.hdc` written from
the doc. A consumer that names a power by its id (kirby-combat's attacks)
could not find a Compound part again in a build rebuilt from its doc. Each
part now carries its own id, as top-level objects always have. Cost parity is
unmoved (1817 passed).

## 0.6.4 — 2026-11-02

### Fixed — the build doc keeps a modifier's name
XMLID="MODIFIER" is HD's custom advantage or limitation, and its ALIAS is the
whole of its meaning. `Modifier.to_build_dict` emitted only the costs, so a
custom limitation reached a consumer as an anonymous value: the Destroid's
Self Destruct System kept its -2 and lost "Self Only", and a combat engine
offered it as an attack on someone else. Every modifier now carries `alias`
when it has one. Cost parity is unmoved: the name costs nothing.

## 0.6.3 — 2026-10-30

### Fixed — the build doc keeps which powers run off an Endurance Reserve
6E1 p.207: the character decides which powers draw on the Reserve. The loader
read HD's `USE_END_RESERVE` and the .hdc writer wrote it back, but
`to_build_json` / `build_from_json` dropped it, so every power rebuilt from a
build doc drew on personal END. The doc now writes `use_end_reserve: true` on
such a power (absent means personal END, as HD writes it). Cost parity is
unmoved: the flag costs nothing.

## 0.6.2 — 2026-10-05

### Fixed — the build doc stops forgetting three things
None of the three moved cost parity, which is why none was caught by it. All
merged on 2026-09-08 and unreleased until now.

- **`native_tongue` on a Language.** A native tongue is free, and the flag is
  the only thing that says so: the element still carries the option's base
  cost. The doc never wrote it, so Bokor rebuilt at 279 against his file's
  276. Written on every Language, true or false.
- **The `equipment` section.** Carried gear is loaded like powers but was not
  a doc section, so a character whose weapon is carried round-tripped
  unarmed.
- **Resistant Protection's `pd_levels` / `ed_levels` / `md_levels` /
  `powd_levels`.** Cost is by LEVELS, so the split moves no points, but it is
  which half is physical: Power Lad's 45 points rebuilt as 0/0. Written when
  non-zero.

Consumers that store the doc relationally need somewhere to keep all three,
or their rebuild differs from the engine's load.

## 0.6.1 — 2026-09-02

### Fixed
- **The build doc carries `AFFECTS_PRIMARY` / `AFFECTS_TOTAL`.** 0.6.0 made
  those flags decide whether a purchase contributes to a temporal
  characteristic, but the (legacy, curated) build doc did not emit them — so a
  consumer that stores the doc relationally and rebuilds from it took the class
  default of True and counted purchases HD keeps out of the character's totals.
  Measured downstream: a corpus villain's file carries a +2 DCV power marked
  `AFFECTS_TOTAL="No"`, and the database rebuilt him at DCV 12 where the
  canonical load says 10. Emitted only when False, since True is the default on
  both, so a character with nothing situational produces the same doc as
  before. Read from the raw attributes rather than the `affect_*` properties —
  `affect_total`'s getter writes to `affects_total`, and serialising a
  character is not allowed to change it.

  This is the flag-carrying half of 0.6.0's behaviour change. Consumers
  persisting the doc need columns for both, or they inherit the old answer.

## 0.6.0 — 2026-09-02

The theme is **one source of truth for what a build says**. Three places had
copies of a rule the engine already owned, and each copy was quietly wrong.

### Added
- **A front door and a back door.** `load_build(source, format=…)` and
  `hero.export(format=…)`, with formats registered (`@import_format` /
  `@export_format`) so adding one is additive rather than an edit to a
  dispatcher. Formats: `hdc` (bytes) and `json` (dict).
- **`kirby_cost.model.modifiers`** — `has_modifier` / `modifier_levels` /
  `find_modifier`, the one walk answering "does this modifier bind this
  purchase", with recursion through containers and inheritance from an
  enclosing purchase (minus PRIVATE modifiers).
- **`LoadedHero.characteristic_states(xmlids)`** — the whole stat block from
  one walk of the purchases. `characteristic_state(xmlid)` is that call with a
  single xmlid.
- **`tests/test_build_doc_fidelity.py`** — the JSON chain held to the same
  attribute-level property as the `.hdc` chain, sharing one survey
  (`tests/export_survey.py`) and carrying its own shrink-only ledger.

### Changed — this moves numbers
- **A purchase HD keeps out of the character's totals no longer contributes to
  a temporal characteristic.** `AFFECTS_PRIMARY` / `AFFECTS_TOTAL` is HD's own
  record of whether a purchase raises the characteristic or merely sits on the
  sheet as a situational ability, and it was not being read. A corpus villain's "Tail"
  +20 STR is `AFFECTS_TOTAL="No"` with its limitation aliased *"Only With
  Tail"* — a restrainable limb — and it was making him STR 80 instead of 60 in
  every calculation, thrown-object damage included. Ravel's pooled "Reinforced
  String" +30 STR is the same shape.
- **JSON is now a transport encoding of the HDC element tree, not a curated
  subset.** The build doc was hand-written in both directions while the XML
  side wrote from declared descriptors, so five fields had been lost one at a
  time (TEXT, NOTES, a power's NAME, a modifier's ALIAS, AFFECTS_PRIMARY /
  AFFECTS_TOTAL) — all cost-neutral, and the doc's only gate compared summed
  cost. Measured over 794 corpus characters, `.hdc → hero → json → hero →
  .hdc` went from **0/794 clean to 791/794**, the same score the `.hdc` chain
  gets, with the same two `matches_hd` entries.
- **HD's element IDs survive the JSON trip.** They were replaced by synthetic
  `O<n>`, so a character came back as a document HD would not recognise, every
  `PARENTID` target renamed. `extract_costs` keys `per_object` by the same rule,
  or those keys join to nothing.

### Fixed
- `BuildNode` had no `.attrib`, so a campaign's whole `RULES` block took the
  character down on the JSON path while the `.hdc` path loaded it fine.
- `hero_to_element` re-appends preserved elements with `deepcopy` and lxml
  rejects a `BuildNode`: 15 corpus characters carrying an embedded template
  failed to write at all.
- Statedness (which attributes the source stated, in its order) is carried
  through the JSON encoding. Without it every explicitly-stated empty value
  (`NAME=""`) was dropped and a dozen defaults per element invented.
- `source_encoding` rides in the JSON envelope; two characters came back
  XML-identical and byte-different without it.
- `ChangeEnvironment.can_add` removed. It called a `super().can_add` that
  exists nowhere, so any call raised `AttributeError`, while its docstring
  advertised logic its body (`return True`) did not contain. Nothing called it.

### Unchanged
- **Oracle parity: 656/656, residual ledger empty.** None of this touches the
  cost path — `characteristic_value` is untouched and remains what costs derive
  from. Suite 1798 passing.
