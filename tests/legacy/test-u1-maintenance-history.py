import copy
import importlib.util
import unittest
import uuid

from u1_data_store import DataStore
from u1_maintenance import KEY, view

spec = importlib.util.spec_from_file_location('maintenance_tests', 'test-u1-maintenance.py')
fixtures = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixtures)


class HistoryTests(unittest.TestCase):
    setUp = fixtures.Tests.setUp
    data = fixtures.Tests.data
    change = fixtures.Tests.change

    def test_generic_deletion_supports_service_and_bed_without_changing_counters(self):
        self.change('service', confirmed=True)
        self.change('bed', confirmed=True)
        original = self.data()
        for selected in original['history']:
            self.change('delete_history', id=selected['id'], confirmed=True)
            self.assertEqual(self.data()['service'], original['service'])
            self.assertEqual(self.data()['bed'], original['bed'])
        self.assertEqual(self.data()['history'], [])
        recovered = DataStore(self.api, self.temp.name)
        recovered.recover()
        self.assertEqual(recovered.get('b3_print_companion', KEY)['history'], [])

    def test_delete_only_selected_row_preserves_markers_counters_and_recovery(self):
        self.change('service', confirmed=True)
        self.change('bed', confirmed=True)
        self.change('bed', confirmed=True)
        before = self.data()
        selected = before['history'][1]['id']
        self.change('delete_bed_history', id=selected, confirmed=True)
        after = self.data()
        expected = copy.deepcopy(before)
        expected['history'] = [row for row in before['history'] if row['id'] != selected]
        expected['revision'] = after['revision']
        self.assertEqual(after, expected)
        self.assertNotEqual(after['revision'], before['revision'])
        self.assertEqual(view(after)['bedSeconds'], view(before)['bedSeconds'])
        recovered = DataStore(self.api, self.temp.name)
        recovered.recover()
        self.assertEqual(recovered.get('b3_print_companion', KEY), after)

    def test_rejects_missing_confirmation_service_and_unknown_id(self):
        self.change('service', confirmed=True)
        self.change('bed', confirmed=True)
        before = self.data()
        for extra in ({'id': before['history'][1]['id']},
                      {'id': before['history'][0]['id'], 'confirmed': True},
                      {'id': 'missing', 'confirmed': True}):
            with self.assertRaises(ValueError):
                self.change('delete_bed_history', **extra)
            self.assertEqual(self.data(), before)

    def test_stale_revision_cannot_delete_another_clients_record(self):
        stale = self.data()['revision']
        self.change('bed', confirmed=True)
        before = self.data()
        with self.assertRaises(ValueError):
            self.m.change(self.store, str(uuid.uuid4()), {'revision': stale, 'action': 'delete_bed_history',
                          'id': before['history'][0]['id'], 'confirmed': True})
        self.assertEqual(self.data(), before)


if __name__ == '__main__':
    unittest.main()
