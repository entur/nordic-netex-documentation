# Cookbook

> [!WARNING]
> **Trial.** The cookbook is a proposal with three draft recipes. The format and the content are open for review.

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
| How do I say which dates a journey runs, and leave out a public holiday? | [Publish the dates a journey runs](DatedCalendar/Recipe_DatedCalendar.md) | DatedServiceJourney, ServiceJourney, OperatingDay | draft |
| How do I show that a bus replaces a train on part of its route? | [Replace part of a train journey with a bus](PartialReplacement/Recipe_PartialReplacement.md) | DatedServiceJourney, ServiceJourney, JourneyPattern | draft |
| How do I publish a departure so that seats can be reserved on it? | [Sell seats on a departure](SeatSales/Recipe_SeatSales.md) | DatedServiceJourney, ServiceJourney, JourneyPattern | draft |
<!-- generated:recipes:end -->

## How to read a recipe

Every recipe has the same parts:

- **Situation** – What you want to represent, and when the recipe applies.
- **Steps** – What to create, in order, with the XML for each step.
- **Objects in this recipe** – The objects and the references between them.
- **What to avoid** – Valid NeTEx that the recipe deliberately does not use.
- **Reading the data** – How a consumer finds the answers in the result.
- **Complete examples** – Deliveries you can start from. They pass the NeTEx XSD and the profile checks.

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
