import unittest
from unittest.mock import Mock, patch

from pilot import check_pending, PendingIMDb
from matcher import classify
from test_matcher import album, film


@patch('pilot.visit')
class PendingTests(unittest.TestCase):
    def check(self, total, *pages):
        page = Mock()
        locator = page.locator.return_value
        locator.first.inner_text.return_value = f'Found {total} edits'
        locator.evaluate_all.side_effect = pages
        check_pending(page, 'https://musicbrainz.org/release-group/test')

    def test_unrelated(self, visit):
        self.assertEqual(classify(dict(album,pending=2),[film])[0], 'review')
        self.check(2, [('1','edit-release-group','Title change',[]),
                       ('2','add-relationship','Stream',['https://example.com/'])])

    def test_imdb_on_second_page(self, visit):
        with self.assertRaises(PendingIMDb):
            self.check(2, [('1','edit-release-group','Title change',[])],
                       [('2','add-relationship','Film',['https://www.imdb.com/title/tt1234567/'])])
        self.assertTrue(visit.call_args.args[1].endswith('?page=2'))

    def test_change_and_removal(self, visit):
        for kind in ['edit-relationship','remove-relationship']:
            with self.assertRaises(PendingIMDb):
                self.check(1, [('1',kind,'IMDb link',[])])

    def test_incomplete(self, visit):
        self.check(0, [])
        with self.assertRaisesRegex(ValueError, 'Incomplete'):
            self.check(1, [])
