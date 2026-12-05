import sqlite3
import tempfile
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET

from core.interaction_history import begin, finish, listing, context_from_nodes
from core.operator_audit import record, ZONE, datetime


class InteractionHistoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.path = self.root/'data/operator_audit.sqlite'
        self.day = datetime.now(ZONE).date().isoformat()

    def read(self, **kwargs):
        return listing(self.path, self.day, self.day, **kwargs)

    def test_attempt_lifecycle_filters_and_missing_identity(self):
        identifier = begin(self.path, 'plate-1', 'run-1', 'comment', {}, 'Descripci\u00f3n de prueba')
        self.assertEqual(self.read()['items'][0]['outcome'], 'attempt_started_unconfirmed')
        finish(self.path, identifier)
        item = self.read(action='comment', q='DESCRIPCI\u00d3N', serial='plate-1')['items'][0]
        self.assertEqual(item['comment_text'], 'Descripci\u00f3n de prueba')
        self.assertEqual(item['context_quality'], 'unidentified')
        self.assertIsNone(item['post_id'])
        self.assertEqual(item['outcome'], 'input_finished_unconfirmed')
        self.assertEqual(self.read(action='like')['items'], [])
        self.assertEqual(self.read(q="' OR 1=1 --")['items'], [])
        finish(self.path, identifier, failed=True)
        self.assertEqual(self.read(outcome='failed_unconfirmed')['summary']['failed'], 1)

    def test_context_does_not_infer_author_from_mentions(self):
        nodes = list(ET.fromstring('<hierarchy><node text="@mention" resource-id="app:id/random"/><node text="A caption" resource-id="app:id/video_description"/></hierarchy>'))
        context = context_from_nodes(nodes)
        self.assertIsNone(context['author'])
        self.assertEqual(context['description'], 'A caption')
        self.assertIsNone(context['post_id'])
        identifier = begin(self.path, 'p', 'r', 'like', dict(post_url='javascript:alert(1)', post_id='false'))
        self.assertIsNone(self.read()['items'][0]['post_url'])

    def test_identified_post_and_repeated_comment_insight(self):
        context = context_from_nodes(list(ET.fromstring('<hierarchy><node resource-id="app:id/video_url" text="https://www.tiktok.com/@example/video/123"/></hierarchy>')))
        self.assertEqual(context['post_id'], '123')
        for _ in range(2):
            finish(self.path, begin(self.path, 'p', 'r', 'comment', context, 'Same text'))
        result = self.read(context='identified')
        self.assertEqual(result['summary']['publications'], 1)
        self.assertEqual(result['summary']['repeated_comments'], 1)
        self.assertEqual(self.read(context='missing')['items'], [])

    def test_ambiguous_posts_and_links_in_descriptions_are_not_identified(self):
        nodes = list(ET.fromstring('<hierarchy><node resource-id="app:id/desc" text="https://www.tiktok.com/@mention/video/123"/><node resource-id="app:id/video_url" text="https://www.tiktok.com/@first/video/124"/><node resource-id="app:id/video_url" text="https://www.tiktok.com/@second/video/125"/></hierarchy>'))
        context = context_from_nodes(nodes)
        self.assertIsNone(context['post_url'])
        self.assertIsNone(context['author'])

    def test_keyset_pages_do_not_duplicate_and_summary_spans_pages(self):
        for _ in range(7):
            begin(self.path, 'p', 'r', 'like', {})
        first = self.read(limit=3)
        second = self.read(limit=3, cursor=first['next_cursor'])
        third = self.read(limit=3, cursor=second['next_cursor'])
        all_items = first['items']+second['items']+third['items']
        self.assertEqual(len({item['id'] for item in all_items}), 7)
        self.assertEqual(second['summary']['total'], 7)
        self.assertIsNone(third['next_cursor'])

    def test_legacy_text_matches_only_same_attempt_and_history_is_not_modified(self):
        record(self.path, 'p', 'comment_text', 'Texto intentado: unrelated', run_id='old-run')
        record(self.path, 'p', 'comment', 'attempt_started_unconfirmed', run_id='r')
        record(self.path, 'p', 'comment_text', 'Texto intentado: Exact text', run_id='r')
        record(self.path, 'other', 'comment_text', 'Texto intentado: wrong plate', run_id='r')
        record(self.path, 'p', 'comment', 'input_finished_unconfirmed', run_id='r')
        before = self.path.read_bytes()
        item = self.read()['items'][0]
        self.assertEqual(item['comment_text'], 'Exact text')
        self.assertEqual(item['context_quality'], 'legacy_unidentified')
        self.assertIsNone(item['description'])
        self.assertEqual(before, self.path.read_bytes())

    def test_structured_record_does_not_duplicate_legacy_completion(self):
        identifier = begin(self.path, 'p', 'r', 'like', {})
        record(self.path, 'p', 'like', 'attempt_started_unconfirmed', run_id='r')
        record(self.path, 'p', 'like', 'input_finished_unconfirmed', run_id='r')
        finish(self.path, identifier)
        self.assertEqual(self.read()['summary']['total'], 1)

    def test_invalid_filters_and_missing_storage(self):
        self.assertEqual(self.read()['items'], [])
        self.assertFalse(self.path.exists())
        for kwargs in [dict(action='invalid'),dict(limit=1000),dict(cursor='invalid'),dict(context='x')]:
            with self.assertRaises(ValueError):
                self.read(**kwargs)

    def test_api_filters_are_read_only_and_validate_input(self):
        from fastapi.testclient import TestClient
        from ui.lab_api import create_app
        record(self.path, 'p', 'like', 'input_finished_unconfirmed', run_id='r')
        before = self.path.read_bytes()
        with TestClient(create_app(self.root), base_url='http://127.0.0.1') as client:
            response = client.get('/api/interactions', params=dict(since=self.day,until=self.day,action='like'))
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()['summary']['likes'], 1)
            self.assertEqual(client.get('/api/interactions', params=dict(since=self.day,until=self.day,cursor='bad')).status_code, 400)
        self.assertEqual(before, self.path.read_bytes())
