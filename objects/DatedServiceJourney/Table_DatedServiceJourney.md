# Table: DatedServiceJourney

## Structure Overview

```text
DatedServiceJourney
 ├─ @id (1..1)
 ├─ @version (1..1)
 ├─ ServiceJourneyRef/@ref (1..1)
 ├─ OperatingDayRef/@ref (1..1)
 ├─ BlockRef/@ref (0..1)
 ├─ ServiceAlteration (0..1)
 └─ replacedJourneys (0..1)
    └─ DatedVehicleJourneyRef/@ref (0..n)
```

| Element | Type | NP | Description | Path |
|--------|------|----|-------------|------|
| @id | xsd:NMTOKEN | 1..1 | Unique identifier for the dated journey instance. | DatedServiceJourney/@id |
| @version | xsd:integer | 1..1 | Version number of the object. | DatedServiceJourney/@version |
| [ServiceJourney](../ServiceJourney/Table_ServiceJourney.md)/@ref | ServiceJourneyRef | 1..1 | Reference to the underlying ServiceJourney template. | ServiceJourneyRef/@ref |
| [OperatingDay](../OperatingDay/Table_OperatingDay.md)/@ref | OperatingDayRef | 1..1 | Reference to the OperatingDay anchoring the date of operation. | OperatingDayRef/@ref |
| [TrainBlock](../TrainBlock/Table_TrainBlock.md)/@ref | BlockRef | 0..1 | Reference to an operational Block/TrainBlock. | BlockRef/@ref |
| ServiceAlteration | ServiceAlterationEnumeration | 0..1 | Status of this dated journey on its OperatingDay. It always describes the journey it is set on. Allowed values: `planned` · `cancellation` · `replaced` · `extraJourney`. Omitted implies `planned`. `replaced`: the journey does not run as planned, and the journeys that take over point to it with `replacedJourneys`. `extraJourney`: the journey runs in addition to the plan. | ServiceAlteration |
| replacedJourneys | replacedJourneys | 0..1 | Set on a journey that replaces or supplements other DatedServiceJourneys on the same OperatingDay. A planned journey points to journeys with `ServiceAlteration` `replaced`. An `extraJourney` runs in addition to the journeys it points to: a `planned` journey it supplements (for example a bus for a train with reduced capacity), or a `replaced` journey it adds capacity to. A journey with `cancellation` is not referenced. | replacedJourneys |
| DatedVehicleJourneyRef/@ref | DatedVehicleJourneyRef | 0..n | Reference to a DatedServiceJourney that this journey replaces (the referenced journey has `replaced`) or, from an `extraJourney`, supplements (the referenced journey is `planned` or `replaced`). | replacedJourneys/DatedVehicleJourneyRef/@ref |

