# DatedServiceJourney – Lifecycle

This page describes how a DatedServiceJourney (DSJ) is created, evolves, and is validated in relation to its base ServiceJourney and OperatingDay. It also outlines how reinforcement, replacement and cancellation are handled, the versioning rules, and required reference integrity checks.

## 1. Creation
A DSJ is created by combining:
- ServiceJourneyRef → the planned ServiceJourney to be run
- OperatingDayRef → the specific calendar date the journey is executed on
- Optionally BlockRef → the operational block the journey is assigned to

Creation rules:
- DSJ.id MUST be unique in the codespace and SHOULD follow the profile’s naming convention (e.g. NP:DatedServiceJourney:<key>). 
- OperatingDayRef MUST point to an OperatingDay that matches the calendar date the DSJ is executed on.
- ServiceJourneyRef MUST point to a valid ServiceJourney defining the path and timing baseline.
- BlockRef, when used, MUST point to an existing Block for the same date and operational context.

## 2. Change handling (reinforcement, replacement, cancellation)
Change types are expressed on the DSJ level and apply only to that dated instance. ServiceAlteration always describes the DSJ it is set on:
- Reinforcement (extra journey): an additional DSJ on the same OperatingDay to increase capacity. Set ServiceAlteration=extraJourney on the extra DSJ.
- Replacement: one or more new DSJs take over from a DSJ that does not run as planned on that date. Set ServiceAlteration=replaced on the DSJ that is replaced. Each replacing DSJ references it with replacedJourneys, and is planned (ServiceAlteration left out) or extraJourney.
- Cancellation: the DSJ is not operated on that date. Mark the DSJ as cancelled.

Encoding on DSJ (see [Table_DatedServiceJourney.md](Table_DatedServiceJourney.md)):
- ServiceAlteration: one of [planned, extraJourney, replaced, cancellation]; omitted implies planned
- replacedJourneys/DatedVehicleJourneyRef (on the replacing DSJ): reference to the replaced DSJ, which has ServiceAlteration=replaced

Effects:
- Reinforcement: both original and extra DSJ may coexist; passenger information should distinguish them (e.g. vehicle/Block assignment, notices).
- Replacement: the replaced DSJ does not run as planned and must not be published as running; the replacing DSJs become the passenger-facing service for that date. Do not also set the replaced DSJ to cancellation: a DSJ has one ServiceAlteration, and replaced already says that it does not run.
- Cancellation: the cancelled DSJ must not be dispatched or published as running.

## 3. Versioning rules
- DSJ.version is independent of the underlying ServiceJourney.version. A DSJ version MUST increase only when the DSJ’s own state or assignments for that date change (e.g. ServiceAlteration, BlockRef assignment, notices).
- Changing OperatingDayRef or ServiceJourneyRef effectively makes a different DSJ; such structural changes SHOULD be made by superseding with a new DSJ id.
- For replacement: increment the replaced DSJ's version and set ServiceAlteration=replaced. Each replacing DSJ is a separate DSJ with its own id; it carries replacedJourneys, not ServiceAlteration=replaced.
- For cancellation: increment DSJ.version and set ServiceAlteration=cancellation.

## 4. Reference integrity checks
A DSJ MUST pass the following checks:
- OperatingDayRef: MUST resolve to an existing OperatingDay with date equal to the DSJ’s operating date.
- ServiceJourneyRef: MUST resolve to an existing ServiceJourney. The ServiceJourney SHOULD be compatible with the calendar/line context of the DSJ.
- BlockRef (optional): when present, MUST resolve to an existing Block that is valid on the same OperatingDay; if multiple DSJs share a Block, the operational sequence MUST be coherent (no overlapping vehicle occupancy).
- replacedJourneys/DatedVehicleJourneyRef (on the replacing DSJ): MUST resolve to an existing DSJ on the same OperatingDay, and that DSJ has ServiceAlteration=replaced.

## 5. State diagram (simplified)
The states are the values of ServiceAlteration on one DSJ.
```
           +----------------+
           |    PLANNED     |
           +----------------+
              |          |
  replacement |          | cancellation
              v          v
  +----------------+  +----------------+
  |    REPLACED    |  |   CANCELLED    |
  +----------------+  +----------------+
          ^
          |
  replacedJourneys on each new, replacing DSJ (PLANNED or EXTRA JOURNEY)
```
Notes:
- REPLACED: the DSJ does not run as planned. One or more new DSJs take over, and each points to it via replacedJourneys. The REPLACED DSJ is not also set to CANCELLED.
- EXTRA JOURNEY (ServiceAlteration=extraJourney) is a separate DSJ added next to the planned ones, not a state a planned DSJ moves into.

## 6. Short before/after example (illustrative fragment)
The following snippet shows only the DSJ element to convey the idea; full NeTEx documents in this repository provide complete, schema-valid examples. Codespace used: NP.

Before (planned):
```xml
<!-- Illustrative fragment: DSJ planned on 2026-03-10 -->
<DatedServiceJourney id="NP:DatedServiceJourney:DSJ_1001" version="1">
  <!-- implied default: ServiceAlteration=planned -->
  <!-- optional when known -->
  <BlockRef ref="NP:Block:BL_42"/>
  <ServiceJourneyRef ref="NP:ServiceJourney:SJ_5001"/>
  <OperatingDayRef ref="NP:OperatingDay:2026-03-10"/>
</DatedServiceJourney>
```

After (cancelled for the same date):
```xml
<!-- Illustrative fragment: DSJ cancelled on 2026-03-10 -->
<DatedServiceJourney id="NP:DatedServiceJourney:DSJ_1001" version="2">
  <ServiceAlteration>cancellation</ServiceAlteration>
  <BlockRef ref="NP:Block:BL_42"/>
  <ServiceJourneyRef ref="NP:ServiceJourney:SJ_5001"/>
  <OperatingDayRef ref="NP:OperatingDay:2026-03-10"/>
</DatedServiceJourney>
```

For a replacement, set the original DSJ to replaced, and create a new replacing DSJ that references it:
```xml
<!-- Illustrative fragment: DSJ_1001 is replaced on 2026-03-10 -->
<DatedServiceJourney id="NP:DatedServiceJourney:DSJ_1001" version="2">
  <ServiceAlteration>replaced</ServiceAlteration>
  <BlockRef ref="NP:Block:BL_42"/>
  <ServiceJourneyRef ref="NP:ServiceJourney:SJ_5001"/>
  <OperatingDayRef ref="NP:OperatingDay:2026-03-10"/>
</DatedServiceJourney>

<!-- The replacing DSJ: planned (ServiceAlteration left out), with its own ServiceJourney -->
<DatedServiceJourney id="NP:DatedServiceJourney:DSJ_1002" version="1">
  <ServiceJourneyRef ref="NP:ServiceJourney:SJ_5002"/>
  <replacedJourneys>
    <DatedVehicleJourneyRef ref="NP:DatedServiceJourney:DSJ_1001"/>
  </replacedJourneys>
  <OperatingDayRef ref="NP:OperatingDay:2026-03-10"/>
</DatedServiceJourney>
```

See the object’s XML examples in this folder for complete, schema-valid documents (including frames, codespaces and calendars).
