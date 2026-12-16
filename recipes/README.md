# Cookbook

> [!WARNING]
> **Trial.** The cookbook is a proposal with three draft recipes. The format and the content are open for review. More recipes will follow when the format is settled.

The cookbook starts from a situation in public transport, not from the NeTEx data model. Each recipe answers one question, and shows **one preferred way** to model the answer, also where NeTEx allows several.

| Part | What it gives you | Where |
|------|-------------------|-------|
| NeTEx | The ingredients: objects, attributes and relations | [Objects](../objects/) and [frames](../frames/) |
| The profiles | The limits: which ingredients you can and must use | The tables on each object and frame page |
| Guides | The explanation: why the model is built this way | [Guides](../guides/) |
| **Recipes** | **How to combine the ingredients for one situation** | **This page** |

## Recipes

<!-- generated:recipes:start -->
| Question | Recipe | Main objects | Status |
|----------|--------|--------------|--------|
| How do I publish a journey on specific dates, so that every departure has its own id? | [Publish a journey on specific dates](DatedCalendar/Recipe_DatedCalendar.md) | ServiceJourney, OperatingDay, DatedServiceJourney | draft |
| How do I show that a bus replaces a train on part of its route? | [Replace part of a train journey with a bus](PartialReplacement/Recipe_PartialReplacement.md) | DatedServiceJourney, ServiceJourney, JourneyPattern | draft |
| How do I publish a departure so that seats can be reserved on it? | [Sell seats on a departure](SeatSales/Recipe_SeatSales.md) | ServiceJourney, JourneyPattern, DatedServiceJourney | draft |
<!-- generated:recipes:end -->

## How to read a recipe

Every recipe has the same parts, in the same order. You can follow a recipe without knowing NeTEx.

- **At a glance** – What the recipe applies to, whether it needs extensions to the profile, and what it takes for granted.
- **Situation** – What you want to represent, and when to use this recipe or another one.
- **The result** – What you want to represent, and the objects you end up with. Each object is explained in one line.
- **Steps** – What to create, in order, with the XML for each step.
- **Reading the data** – How a consumer finds the answers in the result.
- **What to avoid** – Valid NeTEx that the recipe deliberately does not use.
- **Complete examples** – Deliveries you can start from. They pass the NeTEx XSD and the profile checks.
- **Technical reference** – For those who want the detail: how the objects are connected, where they are specified, and how the examples are checked.

A recipe is a **draft** as long as it has open points. It becomes **verified** when every modelling choice in it is settled, so that two developers who follow it end up with the same data.

Each step states what it rests on:

| Label | Meaning |
|-------|---------|
| **Profile rule** | A requirement in the Nordic Profile or in an Entur extension. The cardinality is read from the profile, not typed in. |
| **Service rule** | A requirement from one Entur service on top of the profile. |
| **Requirement** | A requirement stated in another source, with a link. |
| **Recommended practice** | Not a rule. The preferred choice where the profile allows several. |

## How a recipe is made

A recipe folder holds two hand-written sources. `recipe.yaml` has the situation, the steps and the consumer view. `Example_*.xml` has the complete deliveries. The page is generated from the two:

```bash
python scripts/generate_recipes.py           # write the pages
python scripts/generate_recipes.py --check   # fail if a page is stale or a check fails
```

The XML in each step is cut from the example with an XPath, so the text and the example cannot drift apart. The generator stops if an example fails a check, if a step cites a profile rule that is not in the profile, or if an XPath matches nothing.
