import unittest
from summary import summary


class SummaryTests(unittest.TestCase):
    def test_summary(self):
        report = dict(albums=1000, counts=dict(review=3, strict_conflict=1, other_conflict=2),
                      items=['private details'])
        text = summary(75, 'complete', report)
        self.assertIn('1,000 albums checked', text)
        self.assertIn('1m 15s', text)
        self.assertIn('3 conflicts', text)
        self.assertNotIn('private details', text)

    def test_failure(self):
        text = summary(5, 'film lookup')
        self.assertIn('failed', text)
        self.assertIn('film lookup', text)
        self.assertNotIn('albums checked', text)
