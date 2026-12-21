# Table generator prototype

The default scope is **DayTypeAssignment, Line, LinkSequenceProjection, ServiceJourney and StopPlace**: every class whose table is generated. CI checks them with `--check`, and the nightly ontology ingest regenerates them. This is not an automatic rewrite of every object page; a class joins the default scope once its generated table has been reviewed.

```bash
python scripts/generate_tables.py
python scripts/generate_tables.py --check
python scripts/generate_tables.py --coverage
python -m unittest discover -s tests -p test_generate_tables.py -v
```

Generation writes Table_<Class>.md and only the structure tree in Description_<Class>.md. The explanatory prose, provenance tables and XML examples are preserved. CI uses --check, which reports stale content without writing files. Explicit class arguments select other documented folders; review those results separately before broadening the default scope.

## Resolution contract

- The documentation index and profile:onClass (or doc:forClass for unprofiled documentation) determine the XML class. Folder names are not aliases inferred by the generator.
- Rows are the union of fields in the selected folder's Example_*.xml files. Observed and Constructed examples are both included; no evidence column is generated yet.
- Cardinality and definitions prefer Nordic Profile members, then Entur members and service constraints, then class-scoped base SHACL metadata via inheritance.
- A per-class SHACL range supplies the complex type. The generator does not choose the first of multiple global xsdType annotations on a shared property.
- Base descriptions prefer per-property-shape descriptions. A global comment is used only when it is unique and the property has one declaring class in the SHACL data. Shared, unscoped comments can describe an unrelated owner and are not silently copied.
- GML names retain their gml: prefix. Shared base property lookup uses the corresponding local name.
- Global attributes in the examples are included. Nested lang and version attributes remain omitted in this prototype; this is an explicit display policy, not a claim that they are invalid.

## Element order

Rows and structure trees follow the XSD sequence, read from `netex:xsdSequenceOrder` in the base ontology. Properties of more general classes come first, as in an XSD extension. Attributes are listed first.

Some elements have no sequence position, for example substitution members such as `FlexibleLineRef` or `StopPointInJourneyPatternRef`. Each is placed right after its nearest preceding sibling in the examples and listed in the report.

Because every example is XSD-valid, the generated order must not contradict any of them. If it does, generation stops with exit code 2.

## Hand-written content and source marking

`Overrides_<Class>.json` next to the examples holds hand-written content per row path:

```json
{
  "fields": {
    "TransportMode": {"description": "Public transport mode (e.g., bus, rail)", "type": "TransportModeEnumeration"},
    "passingTimes/TimetabledPassingTime": {"link": "../../guides/Glossary/Glossary.md#timetabledpassingtime"}
  },
  "structure_note": "Shown under the generated tree in Description_<Class>.md, marked Manual."
}
```

| Value | Precedence |
|---|---|
| Cardinality | Nordic ProfileMember → Nordic SHACL shape (`NP_*Shape`) → Entur → NeTEx base |
| Description | Nordic ProfileMember → Entur (profile, then service layers) → Nordic exclusion reason → Manual → Nordic shape description → NeTEx base |
| Type | NeTEx base (XSD-derived) → Manual, shown as *(manual)* |
| Allowed values | Nordic ProfileMember → Entur ProfileMember, appended to the description |
| Link | Generated link to a documented object → Manual |

The Nordic SHACL shapes in `netex-nordic.ttl` (allow, require, exclude) are read for the class that owns each field. A field the profile excludes (`sh:maxCount 0`) is shown as `0..0` with the profile's reason, and the report flags any example that still uses it.

Where the profile allows only part of an XSD enumeration (`profile:allowedValues`), the description ends with `Allowed values:` and the values in the profile's order. Values allowed only by Entur are marked **Entur:** in a Nordic table, and an excluded field lists none. A new value in the profile, such as `schoolAndPublicServiceBus` for BusSubmode (NP-0001), therefore reaches the tables at the next regeneration.

A manual description therefore replaces the generic NeTEx base text, but never a profile definition. The report says when a profile definition shadows a manual description, and when an override has no matching row. Unknown keys stop generation.

The **Source** column shows where each description comes from: `Nordic`, `Entur`, `Entur – <service>`, `Manual`, `NeTEx`, or `–` when unknown. A legend under each table explains the values. The initial overrides were taken from the hand-written tables, so regeneration does not lose descriptions, types or links that existed before.

## Safety

Before writing, the generator prepares every selected class. Missing examples, examples without a matching object, invalid XML, an absent explicit class mapping, an unreplaceable structure tree, an invalid overrides file or an order that contradicts an example stop generation with exit code 2. They do not erase a table or leave earlier classes regenerated. --coverage is a read-only audit and may report classes that lack examples.

## When the ontology submodules move

The generated tables depend on the pinned ontology. When a submodule update changes a profile definition, cardinality, shape or base annotation, the tables must be regenerated. Otherwise `--check` fails, which is intended: the documentation must follow the profile.

The nightly `ontology-ingest` workflow does this itself. It regenerates the tables and structure trees against the new pin and commits them in the same pull request. The PR text shows the changed rows. If the generator refuses to write, the PR text shows the error and the freshness check fails until it is fixed.

When you move a submodule by hand, refresh the submodules recursively, regenerate and commit the result:

```bash
git submodule update --init --recursive
python scripts/generate_tables.py
python scripts/generate_documentation_ttl.py
```

Review the regenerated rows like any other change. A changed cardinality or description is a change in the profile, not in the generator.

## Remaining metadata limits

The base SHACL subset read here does not provide every XML attribute, substitution relationship or combined choice constraint. Unknown values remain `?` and are listed in the report; a passing --check establishes freshness, not metadata completeness or profile conformance.

For example, a journeys collection can require at least one reference or designator overall without requiring a VehicleJourneyRef. The generator must not derive that specific requirement from one example or from the collection's cardinality. Where a specific substitution is not represented in the scoped metadata, its path remains unknown.

The default regeneration on main including the specialization fixes reports 34 paths with missing metadata (53 before the hand-written overrides). Do not resolve these by guessing or treating one globally shared annotation as class-specific evidence. The underlying profile/base projection may need to supply more scoped metadata.
