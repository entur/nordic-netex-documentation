# 🔀 Deviation Handling with DatedServiceJourney

> [!WARNING]
> **Not part of the official Nordic Profile.** DatedServiceJourney, and the deviation model built on it, is an extension of the published Nordic NeTEx Profile. Rules marked *convention* are established practice, not schema constraints.

## 1. Introduction

The yearly timetable describes what *should* run. On a given day, track work, crew shortages, broken vehicles and events change that. In the Nordic Profile, **DatedServiceJourney** (DSJ) is where these day-specific changes are expressed. It is the dated, versioned instance of a ServiceJourney, and its id is the stable key that sales, passenger information and real-time feeds bind to.

Two small fields carry the whole model: `ServiceAlteration` (what happened to *this* journey) and `replacedJourneys` (which journey *this* one stands in for). Getting either of them on the wrong journey makes consumers show the wrong thing to travellers. This guide makes the rules explicit.

In this guide you will learn:
- What `planned`, `cancellation`, `replaced` and `extraJourney` mean, and which journey carries each value
- Which direction replacement references point, with complete before/after examples
- How to model partial replacement, an altered stretch, and combinations of train and bus
- Which consistency checks to run: missing references, conflicting statuses, several journeys on one date
- How to derive traveller information from the data, and how it connects to sales and real-time

---

## 2. The four ServiceAlteration values

`ServiceAlteration` always describes the journey it sits on. It never describes another journey.

| Value | Meaning for *this* DSJ | Typical companion |
|-------|------------------------|-------------------|
| `planned` (or omitted) | Runs as published. Also used for a new journey that replaces another. | `replacedJourneys` is **required** when it replaces something |
| `cancellation` | Does not run, and **no alternative** is offered | Nothing references it |
| `replaced` | Does not run as planned, and **one or more other DSJs take over** all or part of it | At least one other DSJ references it via `replacedJourneys` (rare exception: see check C3) |
| `extraJourney` | Runs **in addition** to the plan | No references (pure extra), or `replacedJourneys` pointing to the journey it runs in addition to: a `planned` journey it supplements, or a `replaced` journey whose replacement it adds capacity to (see 4g) |

> [!WARNING]
> `replaced` goes on the **original** journey, not on the new one. The new journey is the one travellers should use, so it is `planned` (or omitted).

### State of the original journey

`replaced` and `cancellation` are states of the original. Every transition is a new version of the same DSJ id. Extra journeys and replacements are separate DSJs, not states of the original.

```mermaid
stateDiagram-v2
    direction LR
    [*] --> planned: published (v1)
    planned --> replaced: alternative offered
    planned --> cancellation: no alternative
    replaced --> planned: revert
    cancellation --> planned: revert
    replaced --> cancellation: alternative withdrawn
    cancellation --> replaced: alternative found
```

<details><summary>Text version</summary>

```text
  planned ──alternative offered──▶ replaced
  planned ──no alternative───────▶ cancellation
  replaced / cancellation ──revert──▶ planned
  replaced ──alternative withdrawn──▶ cancellation
  cancellation ──alternative found──▶ replaced
  (every arrow = same DSJ id, version + 1)
```
</details>

In planned data the original often goes straight from `planned` to `replaced`, because the alternative is known when the change is published. When it is not, the journey is first cancelled and set to `replaced` once an alternative has been found. This is the usual sequence in real-time, where the cancellation reaches travellers before the replacement exists. Both paths are valid, so that plan and real-time follow the same flow.

---

## 3. Direction of replacement references

`replacedJourneys/DatedVehicleJourneyRef` sits on the **new** journey and points **back** to the original. The original never points forward to its replacements. Consumers find the replacements by looking up which DSJs reference the original.

```mermaid
flowchart RL
    BUS["DSJ 1234_BUS<br/>bus B101 Oslo S – Lillestrøm<br/>(planned)"] -- replacedJourneys --> ORIG["DSJ 1234<br/>train Oslo S – Hamar<br/>ServiceAlteration = replaced"]
    BUS2["DSJ 1234_BUS2<br/>bus B103 Oslo S – Lillestrøm<br/>(planned)"] -- replacedJourneys --> ORIG
    LLS["DSJ 1234_LLS<br/>train Lillestrøm – Hamar<br/>(planned)"] -- replacedJourneys --> ORIG
```

<details><summary>Text version</summary>

```text
  DSJ 1234_BUS (planned) ──replacedJourneys──▶ DSJ 1234 (replaced)
  DSJ 1234_BUS2 (planned) ─replacedJourneys──▶ DSJ 1234 (replaced)
  DSJ 1234_LLS (planned) ──replacedJourneys──▶ DSJ 1234 (replaced)
```
</details>

Rules:
- A journey that replaces another **always** carries `replacedJourneys` pointing back to it. Without the back-reference there is no replacement in the data, only an unrelated new journey.
- A DSJ is a **journey**, not a vehicle. If the vehicle on a replacement changes (another bus serves the same trip), update that same DSJ with a new version. Do not create a new replacement.
- References always point to the **root original**. If a genuinely new journey takes over, it also points to the original, never to an intermediate replacement (no chains).
- Keep the original and its replacements on the same **OperatingDay** as a rule of thumb. A different OperatingDay is allowed, but it adds complexity, for example around daylight saving time changes.
- The original keeps its **id**. Only its `version` increases. Tickets sold against the id remain valid references.
- Once published within the sales window, the original is **never removed** from the data. Every deviation is expressed by changing it, never by leaving it out (see C11).

### Before and after

The full examples describe the same Saturday on a fictional line R10, Oslo S – Lillestrøm – Eidsvoll – Hamar.

- **Before:** [Example_DeviationHandling_Before.xml](Example_DeviationHandling_Before.xml) has three trains, all `planned`, version 1.
- **After:** [Example_DeviationHandling_After.xml](Example_DeviationHandling_After.xml) adds track work between Oslo S and Lillestrøm, one cancellation and one supplementary bus.

| Train | Before | After | What changed in the data |
|-------|--------|-------|--------------------------|
| 1234 | `planned` v1 | `replaced` v2 | Plus three new DSJs referencing it: two parallel buses Oslo S – Lillestrøm (via Strømmen) and a shortened train Lillestrøm – Hamar. Strømmen is added to the original (JourneyPattern and ServiceJourney v2, see 4d). |
| 1236 | `planned` v1 | `cancellation` v2 | Nothing references it |
| 1238 | `planned` v1 | `planned` v1 (unchanged) | Plus a new `extraJourney` bus referencing it as a supplement |

```xml
<!-- BEFORE -->
<DatedServiceJourney id="NP:DatedServiceJourney:1234_2026-11-14" version="1">
  <ServiceJourneyRef ref="NP:ServiceJourney:R10_1234"/>
  <OperatingDayRef ref="NP:OperatingDay:2026-11-14"/>
</DatedServiceJourney>

<!-- AFTER: same id, new version, status on the original -->
<DatedServiceJourney id="NP:DatedServiceJourney:1234_2026-11-14" version="2">
  <ServiceAlteration>replaced</ServiceAlteration>
  <ServiceJourneyRef ref="NP:ServiceJourney:R10_1234"/>
  <OperatingDayRef ref="NP:OperatingDay:2026-11-14"/>
</DatedServiceJourney>

<!-- AFTER: new journey points back to the original -->
<DatedServiceJourney id="NP:DatedServiceJourney:1234_BUS_2026-11-14" version="1">
  <ServiceJourneyRef ref="NP:ServiceJourney:R10_1234_BUS"/>
  <replacedJourneys>
    <DatedVehicleJourneyRef ref="NP:DatedServiceJourney:1234_2026-11-14"/>
  </replacedJourneys>
  <OperatingDayRef ref="NP:OperatingDay:2026-11-14"/>
</DatedServiceJourney>
```

---

## 4. Scenarios

### 4a. Full replacement

A bus runs the whole stretch instead of the train. Set the original to `replaced`. Create one DSJ for the bus with `replacedJourneys` pointing to the original. The bus has its own ServiceJourney with `TransportMode=bus` and `BusSubmode=railReplacementBus`, its own stops (often different quays or stop places), and its own times.

The bus stays on the **same Line** as the train. It is the same line being operated, and the same products apply. Only the trip is run by a vehicle that cannot use the track, so the mode is set on the ServiceJourney, not on the Line.

### 4b. Partial replacement and altered stretch

Only part of the stretch is closed. The original is still set to `replaced`, because it does not run *as planned*. The original keeps its ServiceJourney with **all** its stops, because it is the basis for sales (see section 6). Each stretch is then covered by its own new DSJ:

| Stretch | New DSJ | Mode | ServiceJourney |
|---------|---------|------|----------------|
| Oslo S – Lillestrøm | `1234_BUS`, `1234_BUS2` | bus (`railReplacementBus`) | New, bus stops and times (one per bus, see 4c) |
| Lillestrøm – Hamar | `1234_LLS` | rail | New, shortened JourneyPattern |

All new DSJs reference the same original. Together they should cover every stop of the original. A gap means some travellers have no journey (see check C7).

The shortened train keeps the commercial train number (`PublicCode` 1234). The bus gets its own human-readable identifier (`PublicCode` B101). The link to the train comes from `replacedJourneys`, not from a shared number. Keep commercial and operational train numbers apart: the commercial number belongs in `PublicCode` on the ServiceJourney, the operational number on TrainBlockPart. See [Rolling Stock](../RollingStock/RollingStock_Guide.md).

> [!NOTE]
> **Open point.** Planners find it easier to look up everything under the commercial train number, including the replacement buses. A separate bus identifier is cleaner for travellers and fits the requirement (TAP TSI) that `PublicCode` carries the commercial train number. The trade-off is not settled yet.

For modelling the transfer between the bus and the shortened train, see the [Interchange guide](../Interchange/Interchange_Guide.md).

> [!NOTE]
> **Alternative for minor changes.** For a small change that keeps one vehicle and one mode (for example a skipped stop or a different quay), you can keep the DSJ id and point it to a new ServiceJourney. The DSJ `version` **must** then increase by one. The version increase is the signal that something changed. Consumers compare the fields of the two versions (ServiceJourneyRef, and through it stops and times) to find out what. This keeps the sales key stable. Use the `replaced` pattern whenever the stretch is split across vehicles or modes.

### 4c. Several buses for one train

A train carries far more people than a bus, so one train is often replaced by several buses. Sometimes the buses run different stretches. Sometimes they share the same planned route and times, and are only there for capacity.

Give **every bus its own DSJ**, with its own ServiceJourney and its own identifier (`PublicCode` B101, B103), even when stops and times are identical. Each one references the original train.

Downstream, each bus has its own real-time feed (position, delay, occupancy). That information needs an identifier to attach to. Send the buses as separate journeys in the planned data. Do not leave it to the real-time service to split or aggregate one planned journey across several vehicles.

### 4d. Extra stop on a replacement

A replacement sometimes stops at a place the original never serves. In the example, the buses stop at Strømmen between Oslo S and Lillestrøm, where train 1234 does not stop.

If the new stop is a separate node in the price calculation, it **must be added to the route of the original, cancelled journey**. The original is the basis for sales. Without Strømmen on train 1234, there is nothing to sell a ticket to or from Strømmen against.

Make the change on the original:
1. Insert the stop in the original's JourneyPattern, in the right order, and increase the JourneyPattern version.
2. Increase the ServiceJourney version, update `JourneyPatternRef` to the new JourneyPattern version, and add a TimetabledPassingTime for the new stop.

Each of these changes is reason enough for a new version on its own. Together the versions make the change traceable.

The passing time at the new stop must pass the same checks as any normal train departure, for example increasing times and plausible travel times between stops. There is no requirement today to mark the stop as one that only exists because of the deviation.

```xml
<!-- JourneyPattern of the original: version 1 -> 2, Strømmen inserted as order 2 -->
<JourneyPattern id="NP:JourneyPattern:R10_1234" version="2">
  <pointsInSequence>
    <StopPointInJourneyPattern id="NP:StopPointInJourneyPattern:R10_1234_OSL" version="1" order="1">
      <ScheduledStopPointRef ref="NP:ScheduledStopPoint:OSL"/>
    </StopPointInJourneyPattern>
    <StopPointInJourneyPattern id="NP:StopPointInJourneyPattern:R10_1234_STR" version="1" order="2">
      <ScheduledStopPointRef ref="NP:ScheduledStopPoint:STR"/>
    </StopPointInJourneyPattern>
    <!-- Lillestrøm, Eidsvoll and Hamar follow as order 3-5 -->
  </pointsInSequence>
</JourneyPattern>

<!-- ServiceJourney of the original: version 1 -> 2, new JourneyPattern version, new passing time -->
<ServiceJourney id="NP:ServiceJourney:R10_1234" version="2">
  <JourneyPatternRef ref="NP:JourneyPattern:R10_1234" version="2"/>
  <PublicCode>1234</PublicCode>
  <passingTimes>
    <!-- ... Oslo S 08:02 ... -->
    <TimetabledPassingTime id="NP:TimetabledPassingTime:1234_STR" version="1">
      <StopPointInJourneyPatternRef ref="NP:StopPointInJourneyPattern:R10_1234_STR"/>
      <ArrivalTime>08:07:00</ArrivalTime>
      <DepartureTime>08:08:00</DepartureTime>
    </TimetabledPassingTime>
    <!-- ... Lillestrøm, Eidsvoll, Hamar ... -->
  </passingTimes>
</ServiceJourney>
```

#### When the template is shared

A ServiceJourney is often shared by DSJs on several dates. If the extra stop applies on some of those dates but not others, the plan must be **split**:
- Keep the existing ServiceJourney, without the stop, for the dates that are not affected.
- Create a new ServiceJourney, with the stop, for the affected dates.
- On each affected date, the DSJ references the new ServiceJourney. A new reference is a change, so the DSJ version increases by one.

This is the same logic as any other change: different stops mean different ServiceJourneys, and a DSJ that changes its reference gets a new version. The same applies to a JourneyPattern shared by several journeys.

> [!WARNING]
> Never add the stop to a shared ServiceJourney or JourneyPattern without splitting. The stop would then also appear on every other date and journey that uses the template.

### 4e. Cancellation without alternative

Set `ServiceAlteration=cancellation` and increase the version. No other DSJ may reference it. If something does replace it, use `replaced` instead. If an alternative is found after the cancellation has been published, change the original to `replaced` with a new version, in the same delivery as the replacement (see the state diagram in section 2).

### 4f. Extra journey

A journey that is not in the plan, for example for an event. Use `ServiceAlteration=extraJourney` and no `replacedJourneys`.

An extra journey always has its **own ServiceJourney**. It almost always has departure times, identifiers or stops that differ from the planned journeys, so it cannot reuse their template.

```xml
<DatedServiceJourney id="NP:DatedServiceJourney:1290_2026-11-14" version="1">
  <ServiceAlteration>extraJourney</ServiceAlteration>
  <ServiceJourneyRef ref="NP:ServiceJourney:R10_1290"/>
  <OperatingDayRef ref="NP:OperatingDay:2026-11-14"/>
</DatedServiceJourney>
```

### 4g. Supplement (reduced capacity)

Reduced capacity (fewer carriages) is **not** a deviation in this sense. The journey still runs, so it stays `planned`.

When the train cannot carry everyone, add a supplementary bus. It is an `extraJourney` with `replacedJourneys` pointing to the train.

An extra journey can also add capacity to a replacement. It then points to the `replaced` original, next to the planned journeys that replace it. For example, during a night closure between Oslo S and Lysaker, extra shuttle buses run between the two stations in addition to the buses and trains that replace the train.

> [!NOTE]
> **Convention.** `extraJourney` combined with `replacedJourneys` means *runs in addition to*, not *replaces*. The status of the referenced journey says in addition to what: `planned` is a supplement to a journey that runs, `replaced` is extra capacity in its replacement. In NeTEx 2.0 the generic link (`DatedServiceJourneyRef`) was replaced by `replacedJourneys`, so a supplement no longer has a neutral way to point to the journey it supports. Reusing `replacedJourneys` is semantically unfortunate, but it is the only link available. Consumers must read the pair together.

### 4h. Revert

The track work is postponed. Set the original back to `planned` with a new version, and leave the replacements out of the next delivery. Together, the version increase on the original and the missing replacements are enough for consumers to detect the revert.

| Version | Original 1234 | Bus 1234_BUS |
|---------|---------------|--------------|
| 1 | `planned` | not yet created |
| 2 | `replaced` | v1 `planned`, references 1234 |
| 3 | `planned` | no longer delivered |

You may also keep a replacement in the delivery with `ServiceAlteration=cancellation` and a new version. That is useful when tickets have been sold against the replacement itself, but it is not required.

---

## 5. Consistency checks

Run these checks on the full set of DSJs in the dataset, not on one delivery file alone. A reference can point to a DSJ on another OperatingDay (see C2), so do not limit the lookup to a single day.

Severity levels: **Error** must be fixed before publishing. **Warning** should be fixed, but the data can be published. **Info** needs a manual check.

| # | Check | Rule | Severity |
|---|-------|------|----------|
| C1 | Dangling reference | Every `replacedJourneys/DatedVehicleJourneyRef` resolves to an existing DSJ | Error |
| C2 | Same day | A replacing DSJ and the DSJ it references have the same OperatingDay. Allowed to differ, but check times carefully across daylight saving changes. | Warning |
| C3 | Replaced without replacement | A DSJ with `replaced` is referenced by at least one other DSJ. If not, consumers can only treat it as a cancellation. Rare exception: the journey is replaced by ordinary scheduled service outside the submitter's data responsibility. A [Notice](../../objects/Notice/Table_Notice.md) assigned to the DSJ, telling travellers about the alternative, is then **mandatory**. | Error unless a Notice is assigned |
| C4 | Reference to a running journey | A DSJ that is `planned` is only referenced by `extraJourney` DSJs (supplements). A `planned` replacing journey must point to a `replaced` original. An `extraJourney` may point to a `planned` or a `replaced` journey. | Error |
| C5 | Reference to a cancelled journey | A DSJ with `cancellation` is not referenced. If something replaces it, it should be `replaced`, also when the cancellation was published first. | Error |
| C6 | Chains and self-references | A referenced original does not itself carry `replacedJourneys`. A DSJ does not reference itself. Point to the root original. | Error |
| C7 | Coverage | The replacing DSJs together serve every stop of the original. Replacement buses often use other quays or a nearby stop place, so check this manually for now. | Info |
| C8 | Cancelled replacement | If every replacement of a `replaced` original is cancelled, the original should be `planned` again (revert) or `cancellation` | Warning |
| C9 | Duplicate dated instance | At most one DSJ per ServiceJourney and OperatingDay. This includes extra journeys, which have their own ServiceJourney. | Warning |
| C10 | Version | Any change to a DSJ (`ServiceAlteration`, `ServiceJourneyRef`, `replacedJourneys`, `BlockRef`) comes with a version one higher than the last delivered version | Warning |
| C11 | Removed original | An original DSJ (one without `replacedJourneys`) that has been published within the sales window is never removed from later deliveries. Change it with `ServiceAlteration` and a new version instead. Tickets may have been sold against it, so the number of sales on the journey is a useful cross-check. | Error |

> [!NOTE]
> C7 could be automated if stop places that serve the same station were grouped, for example with GroupOfStopPlaces and a [PurposeOfGrouping](../../objects/PurposeOfGrouping/Table_PurposeOfGrouping.md) for replacement transport. That grouping does not exist in the data today.

```mermaid
flowchart TD
    A{Has replacedJourneys?} -- no --> B{ServiceAlteration}
    A -- yes --> C{Own ServiceAlteration}
    C -- planned / omitted --> D[Replacing journey:<br/>target must be 'replaced']
    C -- extraJourney --> E["In addition to:<br/>target 'planned' = supplement<br/>or 'replaced' = extra capacity"]
    C -- cancellation / replaced --> F[Conflict: a journey that does not run<br/>cannot stand in for another]
    B -- replaced --> G[Must be referenced by ≥ 1 DSJ]
    B -- cancellation --> H[Must not be referenced]
    B -- planned / extraJourney --> I[OK]
```

---

## 6. Information to travellers

Deviation data reaches travellers through several channels: journey planners, departure boards, ticket sales, notifications to ticket holders, and real-time feeds. In every channel the traveller needs answers to three questions: *Does my journey run? If not, what do I take instead? What is different about it?*

### Deriving the information from the data

The table shows what the traveller should learn in each situation, and which fields the information comes from. The example wording is illustrative, not required text.

| Situation | What the traveller should learn | How to derive it from the data |
|-----------|---------------------------------|--------------------------------|
| Full replacement | Train 1234 does not run. Take bus B101, 07:35 from the bus terminal. | The original has `ServiceAlteration=replaced`. Its replacements are all DSJs whose `replacedJourneys` contains the original's id. Time, stop and identifier come from each replacement's ServiceJourney. |
| Partial replacement | Train 1234 does not run as planned. Oslo S – Lillestrøm by bus, Lillestrøm – Hamar by train. | The same lookup. Compare the stops of the original with the stops of the replacements. Stops that are only covered by a replacement with `TransportMode=bus` are not served by train. |
| Several buses | Buses B101 and B103 both replace train 1234, each with its own departure and real-time status. | One DSJ per bus, each referencing the original. Real-time data is attached per DSJ id. |
| Cancellation | Train 1236 does not run, and there is no alternative. | `ServiceAlteration=cancellation`, and no DSJ references it. |
| Extra journey | An extra departure runs today. | `ServiceAlteration=extraJourney` without `replacedJourneys`. |
| Supplement | Train 1238 runs, and an extra bus is available. | The original is `planned`. A DSJ with `extraJourney` and `replacedJourneys` points to it. |
| Extra capacity in a replacement | Train 1234 does not run. Besides bus B101, extra buses run Oslo S – Lillestrøm. | The original is `replaced`. The extra buses are DSJs with `extraJourney` and `replacedJourneys` pointing to it, next to the planned replacements. |
| Revert | Train 1234 runs as planned again. | The original is back to `planned` with a higher version, and its replacements are no longer delivered. |
| Minor change | Train 1234 does not stop at Eidsvoll today. | The DSJ version has increased. Compare the ServiceJourney of the new version with the previous one. |

> [!WARNING]
> A replaced journey is cancelled **as a whole**, even if only part of the stretch is closed. The original keeps **all** its stops, including those on the replaced stretch. The original is the basis for sales, so a ticket Oslo S – Hamar on train 1234 must still match it. Mark the stops that are not served by train instead of removing them from the original.

### Ticket holders

Tickets are sold against the DSJ id. A version increase on a DSJ with sold tickets triggers a **check** of whether the change is relevant to each ticket holder. A new passing time at a stop outside the traveller's own stretch may not matter to them, while a cancellation always does. Only relevant changes lead to a notification. The replacements, found through `replacedJourneys`, are the candidates for rebooking. A revert is a change too, and goes through the same check. This guide does not cover the sales process itself, but the model is designed so that sales can follow every change.

### Real-time

Planned data is the foundation for real-time. Real-time messages, for example SIRI ET, refer to the DSJ id of the journey they update. That explains several of the modelling choices in this guide:
- The original keeps its id, so a real-time cancellation lands on the same journey that was sold.
- Every bus has its own DSJ, so each vehicle can report its own position, delay and occupancy.
- Replacements are sent in the planned data, so the real-time service only updates journeys and does not have to create or merge them.

A SIRI SX situation can explain the reason for the deviation and link the affected journeys. Plan and real-time must agree. A journey that is `replaced` or `cancellation` in the plan must not appear as running in real-time.

### Recommendations

- ✅ Never hide a `replaced` journey without a pointer to its replacement. A traveller searching by train number must find the bus.
- ✅ Show replacement buses with their own departure time and stop. These often differ from the train's (07:35 from the bus terminal, not 08:02 from platform 4).
- ✅ Use [Notice](../../objects/Notice/Table_Notice.md) for the reason and practical text. See [Passenger Information](../PassengerInformation/PassengerInformation_Guide.md).
- ❌ Do not present a supplement (`extraJourney` + `replacedJourneys` pointing to a `planned` journey) as a replacement. The train still runs.

---

## 7. Related resources

### Guides
- [How to Build a Timetable](../HowToBuildATimetable/HowToBuildATimetable_Guide.md) – From Line to DatedServiceJourney
- [Calendar](../Calendar/Calendar_Guide.md) – OperatingDay versus DayType
- [Interchange](../Interchange/Interchange_Guide.md) – Transfers between replacement bus and train
- [Passenger Information](../PassengerInformation/PassengerInformation_Guide.md) – Notices and displays
- [Rolling Stock](../RollingStock/RollingStock_Guide.md) – Commercial and operational train numbers

### Objects & frames
- [DatedServiceJourney](../../objects/DatedServiceJourney/Table_DatedServiceJourney.md) – Element-level specification
- [ServiceJourney](../../objects/ServiceJourney/Table_ServiceJourney.md) – The reusable template
- [JourneyPattern](../../objects/JourneyPattern/Table_JourneyPattern.md) – The stop sequence, extended when an extra stop is added
- [OperatingDay](../../objects/OperatingDay/Table_OperatingDay.md) – The calendar date a DSJ belongs to
- [Line](../../objects/Line/Table_Line.md) – The line a replacement stays on; its TransportMode is the general mode of the line
- [Notice](../../objects/Notice/Table_Notice.md) – Text for travellers, mandatory in the exception to C3
- [TimetableFrame](../../frames/TimetableFrame/Table_TimetableFrame.md) – Carries ServiceJourney and DatedServiceJourney

### External
- [NeTEx](https://github.com/NeTEx-CEN/NeTEx) – The CEN standard and XSD
- [SIRI](https://github.com/SIRI-CEN/SIRI) – The CEN standard for real-time information, which builds on the planned data
