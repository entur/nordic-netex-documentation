"""Regression checks for the example-driven table generator (no network or XSD downloads)."""
import contextlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from rdflib import BNode, Graph, Literal, Namespace, RDF, RDFS
from rdflib.namespace import OWL, SH, XSD
from scripts import generate_tables as g


class GeneratorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def example(self, folder, body):
        folder.mkdir(parents=True, exist_ok=True)
        p = folder / 'Example_Test.xml'
        p.write_text('<PublicationDelivery xmlns="http://www.netex.org.uk/netex" xmlns:gml="http://www.opengis.net/gml/3.2">' + body + '</PublicationDelivery>', encoding='utf-8')
        return p

    def shape(self, graph, cls, path, rng=None, mn=None, mx=None, description=None):
        shape, prop = BNode(), BNode()
        graph.add((shape, SH.targetClass, cls))
        graph.add((shape, SH.property, prop))
        graph.add((prop, SH.path, path))
        if rng is not None:
            graph.add((prop, SH['class'], rng))
        if mn is not None:
            graph.add((prop, SH.minCount, Literal(mn)))
        if mx is not None:
            graph.add((prop, SH.maxCount, Literal(mx)))
        if description is not None:
            graph.add((prop, SH.description, Literal(description)))
        return prop

    def sequence(self, graph, cls, prop, order):
        r = BNode()
        graph.add((cls, RDFS.subClassOf, r))
        graph.add((r, RDF.type, OWL.Restriction))
        graph.add((r, OWL.onProperty, prop))
        graph.add((r, g.NETEX.xsdSequenceOrder, Literal(order)))

    def run_main(self, docs, args, ont=None):
        output = io.StringIO()
        with patch.object(g, 'REPO_ROOT', self.root), patch.object(g, 'documented_classes', return_value=docs), patch.object(g, 'load_ontology', return_value=ont or g.Ontology(base=Graph())), patch('sys.argv', ['generate_tables.py', *args]), contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            code = g.main()
        return code, output.getvalue()

    def test_shared_annotations_cannot_override_class_range(self):
        graph = Graph()
        self.shape(graph, g.NETEX.Block, g.NETEX.journeys, g.NETEX.journeyRefs_RelStructure, mx=1)
        self.shape(graph, g.NETEX.OtherOwner, g.NETEX.journeys, g.NETEX.otherRefs_RelStructure, mx=1)
        graph.add((g.NETEX.journeys, g.NETEX.xsdType, Literal('WrongGlobalType')))
        graph.add((g.NETEX.journeys, RDFS.comment, Literal('Comment about the other owner')))
        shapes = g.scoped_base_shapes(graph)
        info = shapes[g.NETEX.Block]['journeys']
        self.assertEqual('journeyRefs_RelStructure', info.type)
        self.assertIsNone(info.comment)
        self.assertEqual('otherRefs_RelStructure', shapes[g.NETEX.OtherOwner]['journeys'].type)

    def test_local_description_is_authoritative_for_shared_property(self):
        graph = Graph()
        self.shape(graph, g.NETEX.Block, g.NETEX.journeys, g.NETEX.journeyRefs_RelStructure, description='Journeys belonging to this block')
        self.shape(graph, g.NETEX.OtherOwner, g.NETEX.journeys, g.NETEX.otherRefs_RelStructure)
        graph.add((g.NETEX.journeys, RDFS.comment, Literal('Unrelated global text')))
        self.assertEqual('Journeys belonging to this block', g.scoped_base_shapes(graph)[g.NETEX.Block]['journeys'].comment)

    def test_choice_member_is_optional_not_the_collection_requirement(self):
        graph = Graph()
        self.shape(graph, g.NETEX.Block, g.NETEX.journeys, g.NETEX.JourneyCollection, mx=1)
        self.shape(graph, g.NETEX.JourneyCollection, g.NETEX.journeyRef, g.NETEX.Journey)
        self.shape(graph, g.NETEX.JourneyCollection, g.NETEX.journeyDesignator, g.NETEX.JourneyDesignatorStructure)
        graph.add((g.NETEX.journeyRef, g.NETEX.isReference, Literal(True)))
        graph.add((g.NETEX.journeyRef, g.NETEX.xsdType, Literal('JourneyRefStructure')))
        ont = g.Ontology(base=graph, base_shapes=g.scoped_base_shapes(graph))
        self.assertEqual('0..n', g.resolve('Block', 'entur', 'journeys/JourneyRef/@ref', ont)[0])
        # No XML substitution mapping is present: do not infer a requirement
        # for VehicleJourneyRef from the observed example or a generic JourneyRef.
        self.assertEqual('?', g.resolve('Block', 'entur', 'journeys/VehicleJourneyRef/@ref', ont)[0])

    def test_inherited_metadata_keeps_the_declaring_class_context(self):
        graph = Graph()
        graph.add((g.NETEX.TrainBlock, RDFS.subClassOf, g.NETEX.TrainBlock_VersionStructure))
        graph.add((g.NETEX.TrainBlock_VersionStructure, RDFS.subClassOf, g.NETEX.Block_VersionStructure))
        self.shape(graph, g.NETEX.Block_VersionStructure, g.NETEX.journeys, g.NETEX.journeyRefs_RelStructure, mx=1)
        ont = g.Ontology(base=graph, base_shapes=g.scoped_base_shapes(graph))
        self.assertEqual(g.NETEX.journeyRefs_RelStructure, g.base_lookup(ont, 'TrainBlock', ['journeys']).range)

    def test_profile_mapping_controls_xml_type_even_when_folder_differs(self):
        folder = self.root / 'objects' / 'FriendlyName'
        self.example(folder, '<ServiceJourneyInterchange id="NP:ServiceJourneyInterchange:1" version="1"><Guaranteed>true</Guaranteed></ServiceJourneyInterchange>')
        index = self.root / 'index.ttl'
        index.write_text('@prefix doc: <https://netex-cen.eu/doc#> . <https://netex-cen.eu/nordic#FriendlyName> doc:table "objects/FriendlyName/Table_FriendlyName.md" .', encoding='utf-8')
        profile = self.root / 'profile'
        profile.mkdir()
        (profile / 'profile.ttl').write_text('@prefix profile: <https://netex-cen.eu/profile#> . <https://netex-cen.eu/nordic#FriendlyName> profile:onClass <https://netex-cen.eu/ontology#ServiceJourneyInterchange> .', encoding='utf-8')
        with patch.object(g, 'REPO_ROOT', self.root), patch.object(g, 'DOC_TTL', index), patch.object(g, 'NORDIC_DIR', profile), patch.object(g, 'ENTUR_DIR', self.root / 'absent'):
            docs = g.documented_classes()
        self.assertEqual('ServiceJourneyInterchange', docs['FriendlyName'].target)
        self.assertIn('Guaranteed', g.collect('FriendlyName', docs).nodes)

    def test_missing_explicit_mapping_is_an_error_not_a_folder_guess(self):
        index = self.root / 'index.ttl'
        index.write_text('@prefix doc: <https://netex-cen.eu/doc#> . <urn:unknown> doc:table "objects/Friendly/Table_Friendly.md" .', encoding='utf-8')
        with patch.object(g, 'REPO_ROOT', self.root), patch.object(g, 'DOC_TTL', index), patch.object(g, 'NORDIC_DIR', self.root / 'absent'), patch.object(g, 'ENTUR_DIR', self.root / 'absent'):
            with self.assertRaisesRegex(ValueError, 'explicit'):
                g.documented_classes()

    def test_gml_prefix_is_retained(self):
        folder = self.root / 'geometry'
        self.example(folder, '<LinkSequenceProjection id="NP:LinkSequenceProjection:1"><gml:LineString srsName="EPSG:4326"><gml:posList>1 2 3 4</gml:posList></gml:LineString></LinkSequenceProjection>')
        rows = g.collect('Geometry', {'Geometry': g.Documentation('nordic', folder, 'LinkSequenceProjection')})
        self.assertIn('gml:LineString/@srsName', rows.nodes)
        self.assertIn('gml:LineString/gml:posList', rows.nodes)

    def test_preflight_prevents_partial_writes_for_empty_or_mismatched_examples(self):
        good = self.root / 'good'
        self.example(good, '<Good id="NP:Good:1"><Name>Good</Name></Good>')
        good_table = good / 'Table_Good.md'
        good_table.write_text('original good table', encoding='utf-8')
        bad = self.root / 'bad'
        bad.mkdir()
        bad_table = bad / 'Table_Bad.md'
        bad_table.write_text('original bad table', encoding='utf-8')
        docs = {'Good': g.Documentation('nordic', good, 'Good'), 'Bad': g.Documentation('nordic', bad, 'Bad')}
        for mismatched in [False, True]:
            with self.subTest(mismatched=mismatched):
                if mismatched:
                    self.example(bad, '<Different id="NP:Different:1"/>')
                code, output = self.run_main(docs, ['Good', 'Bad'])
                self.assertEqual(2, code)
                self.assertIn('refusing', output)
                self.assertEqual('original good table', good_table.read_text())
                self.assertEqual('original bad table', bad_table.read_text())

    def test_description_failure_does_not_write_prepared_table(self):
        folder = self.root / 'good'
        self.example(folder, '<Good id="NP:Good:1"/>')
        table, desc = folder / 'Table_Good.md', folder / 'Description_Good.md'
        table.write_text('original table', encoding='utf-8')
        desc.write_text('No structure section here', encoding='utf-8')
        code, _ = self.run_main({'Good': g.Documentation('nordic', folder, 'Good')}, ['Good'])
        self.assertEqual(2, code)
        self.assertEqual('original table', table.read_text())
        self.assertEqual('No structure section here', desc.read_text())

    def test_generation_is_idempotent_and_check_does_not_write(self):
        folder = self.root / 'good'
        xml = self.example(folder, '<Good id="NP:Good:1" version="1"><Name>Example</Name></Good>')
        docs = {'Good': g.Documentation('nordic', folder, 'Good')}
        code, _ = self.run_main(docs, ['Good', '--check'])
        self.assertEqual(1, code)
        self.assertFalse((folder / 'Table_Good.md').exists())
        self.assertEqual(0, self.run_main(docs, ['Good'])[0])
        snapshot = {p: p.read_bytes() for p in folder.iterdir()}
        self.assertEqual(0, self.run_main(docs, ['Good', '--check'])[0])
        self.assertEqual(0, self.run_main(docs, ['Good'])[0])
        self.assertEqual(snapshot, {p: p.read_bytes() for p in folder.iterdir()})

    def test_unprofiled_documentation_requires_an_explicit_target(self):
        index = self.root / 'index.ttl'
        index.write_text('@prefix doc: <https://netex-cen.eu/doc#> . <urn:unprofiled> doc:table "objects/Friendly/Table_Friendly.md" ; doc:forClass <https://netex-cen.eu/ontology#Organisation> .', encoding='utf-8')
        with patch.object(g, 'REPO_ROOT', self.root), patch.object(g, 'DOC_TTL', index), patch.object(g, 'NORDIC_DIR', self.root / 'absent'), patch.object(g, 'ENTUR_DIR', self.root / 'absent'):
            docs = g.documented_classes()
        self.assertEqual('Organisation', docs['Friendly'].target)

    def test_coverage_can_audit_empty_class_without_overwriting_it(self):
        folder = self.root / 'Empty'
        folder.mkdir()
        table = folder / 'Table_Empty.md'
        table.write_text('Retain existing documentation', encoding='utf-8')
        docs = {'Empty': g.Documentation('nordic', folder, 'Empty')}
        code, output = self.run_main(docs, ['Empty', '--coverage'])
        self.assertEqual(0, code)
        self.assertIn('generation would fail', output)
        self.assertEqual('Retain existing documentation', table.read_text())
        self.assertEqual(2, self.run_main(docs, ['Empty', '--check'])[0])
        self.assertEqual('Retain existing documentation', table.read_text())

    def test_coverage_without_class_arguments_audits_every_documented_folder(self):
        folder = self.root / 'OtherClass'
        folder.mkdir()
        docs = {'OtherClass': g.Documentation('nordic', folder, 'OtherClass')}
        code, output = self.run_main(docs, ['--coverage'])
        self.assertEqual(0, code)
        self.assertIn('OtherClass', output)
        self.assertNotIn('ServiceJourney', output)

    def test_other_xml_namespace_is_not_a_netex_object(self):
        folder = self.root / 'Good'
        self.example(folder, '<external:Good xmlns:external="urn:unrelated" id="other:Good:1"/>')
        docs = {'Good': g.Documentation('nordic', folder, 'Good')}
        code, output = self.run_main(docs, ['Good'])
        self.assertEqual(2, code)
        self.assertIn('no Good instances', output)
        self.assertFalse((folder / 'Table_Good.md').exists())

    def test_structure_update_preserves_prose_and_provenance(self):
        before = '# Example\n\n## 2. Structure Overview\n\n```text\nold\n```\n\n## 3. Explanation\n\nKeep this prose.\n\n| Observed | example.xml |\n'
        block = g.TREE_START + '\n```text\nnew\n```\n' + g.TREE_END
        updated = g.with_description_tree(before, block)
        self.assertEqual(before.split('## 3.')[1], updated.split('## 3.')[1])
        self.assertIn('new', updated)
        self.assertEqual(updated, g.with_description_tree(updated, block))
        with self.assertRaises(ValueError):
            g.with_description_tree(g.TREE_START + '\nmissing end marker', block)

    def ordered_rows(self, body, graph, second=None):
        folder = self.root / 'Good'
        self.example(folder, body)
        if second:
            (folder / 'Example_Second.xml').write_text(
                '<PublicationDelivery xmlns="http://www.netex.org.uk/netex">' + second + '</PublicationDelivery>', encoding='utf-8')
        rows = g.collect('Good', {'Good': g.Documentation('nordic', folder, 'Good')})
        report = []
        g.order_rows(rows, 'Good', g.Ontology(base=graph, base_shapes=g.scoped_base_shapes(graph)), report)
        return rows, report

    def order_graph(self):
        graph = Graph()
        graph.add((g.NETEX.Good, RDFS.subClassOf, g.NETEX.Good_VersionStructure))
        self.sequence(graph, g.NETEX.Good_VersionStructure, g.NETEX.name, 1)
        self.sequence(graph, g.NETEX.Good, g.NETEX.centroid, 1)
        self.sequence(graph, g.NETEX.Good, g.NETEX.quays, 2)
        return graph

    def test_order_follows_xsd_sequence_with_inherited_properties_first(self):
        # Merging the examples alone would append Centroid after quays.
        rows, report = self.ordered_rows('<Good id="NP:Good:1"><Name>x</Name><quays/></Good>', self.order_graph(),
                                         second='<Good id="NP:Good:2"><Centroid/></Good>')
        self.assertEqual(['@id', 'Name', 'Centroid', 'quays'], rows.children[''])
        self.assertEqual([], report)

    def test_order_contradicting_a_valid_example_stops_generation(self):
        with self.assertRaisesRegex(ValueError, 'contradicts'):
            self.ordered_rows('<Good id="NP:Good:1"><quays/><Name>x</Name></Good>', self.order_graph())

    def test_element_without_sequence_position_keeps_its_example_neighbour_and_is_reported(self):
        graph = Graph()
        self.sequence(graph, g.NETEX.Good, g.NETEX.operatorRef, 1)
        self.sequence(graph, g.NETEX.Good, g.NETEX.lineRef, 2)
        rows, report = self.ordered_rows('<Good id="NP:Good:1"><OperatorRef ref="x"/><FlexibleLineRef ref="y"/><LineRef ref="z"/></Good>', graph)
        self.assertEqual(['@id', 'OperatorRef/@ref', 'FlexibleLineRef/@ref', 'LineRef/@ref'], rows.children[''])
        self.assertEqual(1, len(report))
        self.assertIn('FlexibleLineRef/@ref (no XSD sequence position', report[0])

    def test_manual_description_wins_over_netex_base_but_not_over_profile(self):
        graph = Graph()
        self.shape(graph, g.NETEX.Good, g.NETEX.alternativeNames, description='ALTERNATIVE NAME for Element.')
        ont = g.Ontology(base=graph, base_shapes=g.scoped_base_shapes(graph))
        manual = {'description': 'Alternative names or aliases'}
        self.assertEqual(('Alternative names or aliases', 'Manual'), g.resolve('Good', 'nordic', 'alternativeNames', ont, manual)[2:4])
        self.assertEqual(('ALTERNATIVE NAME for Element.', 'NeTEx'), g.resolve('Good', 'nordic', 'alternativeNames', ont)[2:4])
        ont.np[('Good', 'alternativeNames')] = g.FieldRule(card='0..1', definition='Profile text')
        self.assertEqual(('Profile text', 'Nordic'), g.resolve('Good', 'nordic', 'alternativeNames', ont, manual)[2:4])

    def test_overrides_fill_type_and_link_and_are_marked(self):
        folder = self.root / 'Good'
        self.example(folder, '<Good id="NP:Good:1"><Note>x</Note></Good>')
        (folder / 'Overrides_Good.json').write_text(
            '{"fields": {"@id": {"type": "xsd:ID"}, "Note": {"description": "Hand text", "link": "../Other/Table_Other.md"}},'
            ' "structure_note": "Variant explained by hand."}', encoding='utf-8')
        (folder / 'Description_Good.md').write_text('## 2. Structure Overview\n\n```text\nold\n```\n', encoding='utf-8')
        self.assertEqual(0, self.run_main({'Good': g.Documentation('nordic', folder, 'Good')}, ['Good'])[0])
        table = (folder / 'Table_Good.md').read_text(encoding='utf-8')
        self.assertIn('| @id | xsd:ID *(manual)* |', table)
        self.assertIn('| [Note](../Other/Table_Other.md) | ? | ? | Hand text | Manual | Note |', table)
        self.assertIn('**Source** shows where the description comes from', table)
        self.assertIn('**Manual:** Variant explained by hand.', (folder / 'Description_Good.md').read_text(encoding='utf-8'))

    def test_nordic_shapes_require_and_exclude_fields(self):
        graph = Graph()
        self.shape(graph, g.NETEX.Good, g.NETEX.passingTimes, mx=1)
        self.shape(graph, g.NETEX.Good, g.NETEX.blockRef, mx=1)
        ont = g.Ontology(base=graph, base_shapes=g.scoped_base_shapes(graph))
        ont.np_shapes[('Good', 'passingTimes')] = (1, 1, 'XSD allows 0..1, NP mandates 1..1')
        ont.np_shapes[('Good', 'blockRef')] = (None, 0, 'Not used in NP')
        self.assertEqual(('1..1', 'XSD allows 0..1, NP mandates 1..1', 'Nordic'),
                         tuple(g.resolve('Good', 'nordic', 'passingTimes', ont)[i] for i in (0, 2, 3)))
        # The exclusion reason wins over a hand-written description.
        resolved = g.resolve('Good', 'nordic', 'BlockRef/@ref', ont, {'description': 'Reference to a Block'})
        self.assertEqual(('0..0', 'Not used in NP', 'Nordic'), tuple(resolved[i] for i in (0, 2, 3)))

    def test_excluded_field_is_never_conditional_and_says_not_used(self):
        graph = Graph()
        self.shape(graph, g.NETEX.Good, g.NETEX.tariffZones, mx=1)
        ont = g.Ontology(base=graph, base_shapes=g.scoped_base_shapes(graph))
        # A sub-profile still describes how it used the field.
        ont.services[('Good', 'tariffZones')] = [('Stop Place Registry', None, None, 'FareZoneRef')]

        ont.np[('Good', 'tariffZones')] = g.FieldRule(card='0..0')
        card, _, desc, source, _ = g.resolve('Good', 'nordic', 'tariffZones', ont)
        self.assertEqual(('0..0', 'Not used.', 'Nordic'), (card, desc, source))

        ont.np[('Good', 'tariffZones')] = g.FieldRule(card='0..0', definition='Replaced by FareZone')
        self.assertEqual('Not used. Replaced by FareZone', g.resolve('Good', 'nordic', 'tariffZones', ont)[2])

        del ont.np[('Good', 'tariffZones')]
        ont.entur[('Good', 'tariffZones')] = g.FieldRule(card='0..0', definition='Not used in Norway')
        card, _, desc, source, _ = g.resolve('Good', 'nordic', 'tariffZones', ont)
        self.assertEqual(('**Entur:** 0..0', 'Not used in Norway', 'Entur'), (card, desc, source))

    def test_allowed_values_are_listed_nordic_first(self):
        ont = g.Ontology(base=Graph())
        ont.np[('Good', 'BusSubmode')] = g.FieldRule(card='0..1', definition='Bus submode', allowed=('localBus', 'schoolAndPublicServiceBus'))
        ont.entur[('Good', 'BusSubmode')] = g.FieldRule(allowed=('localBus',))
        self.assertEqual('Bus submode. Allowed values: `localBus`, `schoolAndPublicServiceBus`.',
                         g.resolve('Good', 'nordic', 'BusSubmode', ont)[2])
        # Only an Entur member restricts the values: marked as Entur's in a Nordic table.
        del ont.np[('Good', 'BusSubmode')]
        self.assertEqual('**Entur:** Allowed values: `localBus`.', g.resolve('Good', 'nordic', 'BusSubmode', ont)[2])
        # An excluded field lists no values.
        ont.np[('Good', 'BusSubmode')] = g.FieldRule(card='0..0', allowed=('localBus',))
        self.assertEqual('Not used.', g.resolve('Good', 'nordic', 'BusSubmode', ont)[2])

    def test_allowed_values_keep_the_profile_list_order(self):
        graph = Graph()
        graph.parse(data="""@prefix profile: <https://netex-cen.eu/profile#> .
            [] profile:allowedValues ( "shuttleBus" "schoolAndPublicServiceBus" "unknown" ) .""", format="turtle")
        member = next(graph.subjects(g.PROFILE.allowedValues, None))
        self.assertEqual(('shuttleBus', 'schoolAndPublicServiceBus', 'unknown'), g.allowed_values(graph, member))

    def test_override_with_unknown_key_is_rejected(self):
        folder = self.root / 'Good'
        self.example(folder, '<Good id="NP:Good:1"/>')
        (folder / 'Overrides_Good.json').write_text('{"fields": {"@id": {"cardinality": "1..1"}}}', encoding='utf-8')
        code, output = self.run_main({'Good': g.Documentation('nordic', folder, 'Good')}, ['Good'])
        self.assertEqual(2, code)
        self.assertIn('unknown keys', output)


if __name__ == '__main__':
    unittest.main()
