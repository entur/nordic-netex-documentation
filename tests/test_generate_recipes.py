"""Tests for scripts/generate_recipes.py: the checks must catch what they claim to catch."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import generate_recipes as gr  # noqa: E402

DELIVERY = """<PublicationDelivery xmlns="http://www.netex.org.uk/netex" version="1">
  <dataObjects>
    <CompositeFrame id="NP:CompositeFrame:1" version="1">
      <codespaces><Codespace id="np"><Xmlns>NP</Xmlns><XmlnsUrl>http://x</XmlnsUrl></Codespace></codespaces>
      <frames><TimetableFrame id="NP:TimetableFrame:1" version="1"><vehicleJourneys>
        {body}
      </vehicleJourneys></TimetableFrame></frames>
    </CompositeFrame>
  </dataObjects>
</PublicationDelivery>"""


def dsj(key, version=1, alteration=None, replaces=None, journey="A", day="D1"):
    alt = f"<ServiceAlteration>{alteration}</ServiceAlteration>" if alteration else ""
    rep = (f'<replacedJourneys><DatedVehicleJourneyRef ref="NP:DatedServiceJourney:{replaces}"/></replacedJourneys>'
           if replaces else "")
    return (f'<DatedServiceJourney id="NP:DatedServiceJourney:{key}" version="{version}">{alt}'
            f'<ServiceJourneyRef ref="NP:ServiceJourney:{journey}"/>{rep}'
            f'<OperatingDayRef ref="NP:OperatingDay:{day}"/></DatedServiceJourney>')


class Examples(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.n = 0

    def example(self, body: str) -> gr.Example:
        self.n += 1
        path = Path(self.tmp.name) / f"Example_{self.n}.xml"
        path.write_text(DELIVERY.format(body=body), encoding="utf-8")
        return gr.parse_example("main", path)

    def problems(self, check: gr.Check) -> str:
        return "\n".join(check.problems)


class IdsAndRefs(Examples):
    def test_id_must_name_its_own_class(self):
        ex = self.example('<ServiceJourney id="NP:Journey:A" version="1"/>')
        self.assertIn("class 'Journey' on element ServiceJourney", self.problems(gr.check_ids(ex)))

    def test_id_codespace_must_be_declared(self):
        ex = self.example('<ServiceJourney id="XX:ServiceJourney:A" version="1"/>')
        self.assertIn("codespace XX is not declared", self.problems(gr.check_ids(ex)))

    def test_dangling_reference_is_reported(self):
        ex = self.example(dsj("1"))
        found = self.problems(gr.check_refs(ex))
        self.assertIn("ServiceJourneyRef NP:ServiceJourney:A: no object with this id", found)

    def test_reference_version_must_match_the_object(self):
        ex = self.example('<ServiceJourney id="NP:ServiceJourney:A" version="2"/>'
                          '<DatedServiceJourney id="NP:DatedServiceJourney:1" version="1">'
                          '<ServiceJourneyRef ref="NP:ServiceJourney:A" version="1"/></DatedServiceJourney>')
        self.assertIn("version 1, the object has 2", self.problems(gr.check_refs(ex)))

    def test_reference_to_undeclared_registry_is_reported(self):
        ex = self.example('<ServiceJourney id="NP:ServiceJourney:A" version="1">'
                          '<OperatorRef ref="XYZ:Operator:1"/></ServiceJourney>')
        self.assertIn("codespace XYZ is not declared", self.problems(gr.check_refs(ex)))


class ProfileRequired(Examples):
    def test_missing_required_reference(self):
        ex = self.example('<DatedServiceJourney id="NP:DatedServiceJourney:1" version="1"/>')
        el = ex.ids["NP:DatedServiceJourney:1"]
        self.assertEqual(len(gr.required_missing(el, "OperatingDayRef/@ref")), 1)
        self.assertEqual(gr.required_missing(el, "@version"), [])

    def test_nested_path_is_only_required_where_the_parent_exists(self):
        ex = self.example('<ServiceJourney id="NP:ServiceJourney:A" version="1"/>')
        el = ex.ids["NP:ServiceJourney:A"]
        self.assertEqual(gr.required_missing(el, "passingTimes/TimetabledPassingTime/@id"), [])
        self.assertEqual(len(gr.required_missing(el, "passingTimes")), 1)


class DatedJourneys(Examples):
    def test_valid_replacement(self):
        ex = self.example(dsj("1", 2, "replaced") + dsj("1_BUS", replaces="1", journey="B"))
        self.assertEqual(gr.check_journeys(ex).problems, [])

    def test_replaced_without_replacement(self):
        ex = self.example(dsj("1", 2, "replaced"))
        self.assertIn("is 'replaced', but no journey references it", self.problems(gr.check_journeys(ex)))

    def test_replacing_a_journey_that_still_runs(self):
        ex = self.example(dsj("1") + dsj("1_BUS", replaces="1", journey="B"))
        self.assertIn("which is 'planned', not 'replaced'", self.problems(gr.check_journeys(ex)))

    def test_status_on_the_wrong_journey(self):
        ex = self.example(dsj("1") + dsj("1_BUS", alteration="replaced", replaces="1", journey="B"))
        self.assertIn("cannot stand in for another journey", self.problems(gr.check_journeys(ex)))

    def test_cancellation_must_not_be_referenced(self):
        ex = self.example(dsj("1", 2, "cancellation") + dsj("1_BUS", replaces="1", journey="B"))
        self.assertIn("is 'cancellation', but is referenced", self.problems(gr.check_journeys(ex)))

    def test_chain(self):
        ex = self.example(dsj("1", 2, "replaced") + dsj("2", replaces="1", journey="B")
                          + dsj("3", replaces="2", journey="C"))
        self.assertIn("(chain)", self.problems(gr.check_journeys(ex)))

    def test_two_dated_journeys_for_one_journey_and_day(self):
        ex = self.example(dsj("1") + dsj("2"))
        self.assertIn("same ServiceJourney and OperatingDay", self.problems(gr.check_journeys(ex)))

    def test_supplement_points_to_a_running_journey(self):
        ex = self.example(dsj("1") + dsj("1_EXTRA", alteration="extraJourney", replaces="1", journey="B"))
        self.assertEqual(gr.check_journeys(ex).problems, [])


class BeforeAndAfter(Examples):
    def test_change_with_version_increase(self):
        changes, check = gr.compare_examples(self.example(dsj("1")), self.example(dsj("1", 2, "replaced")))
        self.assertEqual(check.problems, [])
        self.assertEqual(changes[0].kind, "changed")
        self.assertEqual(changes[0].details, ["`ServiceAlteration`: not set → `replaced`"])

    def test_change_without_version_increase(self):
        _, check = gr.compare_examples(self.example(dsj("1")), self.example(dsj("1", 1, "replaced")))
        self.assertIn("content changed, version went from 1 to 1", self.problems(check))

    def test_version_increase_without_change_is_a_change(self):
        _, check = gr.compare_examples(self.example(dsj("1")), self.example(dsj("1", 3)))
        self.assertIn("version went from 1 to 3", self.problems(check))

    def test_removed_object(self):
        _, check = gr.compare_examples(self.example(dsj("1") + dsj("2", journey="B")), self.example(dsj("1")))
        self.assertIn("NP:DatedServiceJourney:2: in the before example, missing in the after example",
                      self.problems(check))

    def test_comments_and_layout_are_not_changes(self):
        changes, check = gr.compare_examples(self.example(dsj("1")), self.example("<!-- note -->\n  " + dsj("1")))
        self.assertEqual([c.kind for c in changes], ["unchanged"])
        self.assertEqual(check.problems, [])


class Excerpt(Examples):
    def test_excerpt_has_no_namespace_and_keeps_the_leading_comment(self):
        ex = self.example("<!-- why -->" + dsj("1"))
        text = gr.excerpt(ex.root.xpath("//n:DatedServiceJourney", namespaces=gr.N), [], None)
        self.assertTrue(text.startswith("<!-- why -->\n<DatedServiceJourney id="))
        self.assertNotIn("xmlns", text)

    def test_collapse_and_limit(self):
        ex = self.example('<ServiceJourney id="NP:ServiceJourney:A" version="1"><passingTimes>'
                          '<TimetabledPassingTime id="NP:TimetabledPassingTime:1" version="1"/>'
                          '<TimetabledPassingTime id="NP:TimetabledPassingTime:2" version="1"/>'
                          '</passingTimes></ServiceJourney>' + dsj("1") + dsj("2", day="D2"))
        text = gr.excerpt(ex.root.xpath("//n:ServiceJourney", namespaces=gr.N), ["passingTimes"], None)
        self.assertIn("<!-- 2 × TimetabledPassingTime -->", text)
        self.assertNotIn("<TimetabledPassingTime", text)
        text = gr.excerpt(ex.root.xpath("//n:DatedServiceJourney", namespaces=gr.N), [], 1)
        self.assertIn("<!-- … and 1 more DatedServiceJourney -->", text)


class Status(unittest.TestCase):
    def test_draft_may_have_open_points(self):
        gr.check_status({"status": "draft", "open_points": ["Which id pattern?"]}, "recipe.yaml")

    def test_verified_cannot_have_open_points(self):
        with self.assertRaises(gr.RecipeError):
            gr.check_status({"status": "verified", "open_points": ["Which id pattern?"]}, "recipe.yaml")
        gr.check_status({"status": "verified"}, "recipe.yaml")

    def test_unknown_status(self):
        with self.assertRaises(gr.RecipeError):
            gr.check_status({"status": "reviewed"}, "recipe.yaml")


class Recipes(unittest.TestCase):
    """The recipes in the repository pass their checks and cite rules that exist."""

    @classmethod
    def setUpClass(cls):
        cls.ont = gr.tables.load_ontology()

    def test_every_recipe_renders(self):
        folders = gr.recipe_folders()
        self.assertTrue(folders)
        for folder in folders:
            with self.subTest(recipe=folder.name):
                recipe = gr.load_recipe(folder)
                gr.run_checks(recipe, self.ont, None)
                page = gr.render(recipe, self.ont)
                order = [page.index(h) for h in ("| At a glance |", "## Situation", "## The result", "## Steps",
                                                 "## Reading the data", "## Technical reference")]
                self.assertEqual(order, sorted(order))

    def test_profile_check_finds_a_missing_required_element(self):
        recipe = gr.load_recipe(gr.RECIPES_DIR / "DatedCalendar")
        ex = recipe.main
        line = ex.root.find(".//n:Line", gr.N)
        line.remove(line.find("n:PublicCode", gr.N))
        self.assertIn("NP:Line:R10: PublicCode is required", gr.check_profile(ex, self.ont).problems)

    def test_step_cannot_cite_a_rule_that_is_not_in_the_profile(self):
        recipe = gr.load_recipe(gr.RECIPES_DIR / "DatedCalendar")
        step = {"basis": [{"profile": "DatedServiceJourney/NoSuchElement"}]}
        with self.assertRaises(gr.RecipeError):
            gr.basis_lines(recipe, 1, step, self.ont)


if __name__ == "__main__":
    unittest.main()
