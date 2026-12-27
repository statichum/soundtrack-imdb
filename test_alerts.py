import unittest
from alerts import update


class FeedbackTests(unittest.TestCase):
    def setUp(self):
        self.state = {}
        self.sent = []
        self.row = dict(id='42', tally='2 yes : 0 no',
                        notes=[('/edit-note/1', '/user/My%20Bot')])

    def poll(self):
        update(self.row, 'my bot', self.state, self.sent.append)

    def test_one_alert_per_change(self):
        self.poll()
        self.assertEqual(self.sent, [])
        self.row['tally'] = '2 yes : 1 no'
        self.row['notes'].append(('/edit-note/3', '/user/Reviewer'))
        self.poll()
        self.poll()
        self.assertEqual(len(self.sent), 1)
        self.assertIn('1 new edit note', self.sent[0])
        self.assertIn('1 new No vote', self.sent[0])
        self.assertIn('https://musicbrainz.org/edit/42', self.sent[0])
        self.row['tally'] = '3 yes : 0 no'
        self.poll()
        self.assertEqual(len(self.sent), 1)
        self.row['tally'] = '3 yes : 1 no'
        self.poll()
        self.assertEqual(len(self.sent), 2)

    def test_retry(self):
        self.row['tally'] = '1 yes : 2 no'
        def failed(_):
            raise OSError()
        with self.assertRaises(OSError):
            update(self.row, 'my bot', self.state, failed)
        self.assertFalse(self.state)
        self.poll()
        self.assertEqual(len(self.sent), 1)

    def test_hidden_tally(self):
        self.row['tally'] = ''
        with self.assertRaises(ValueError):
            self.poll()
        self.assertFalse(self.state)

    def test_closed_edit_note(self):
        self.row['tally'] = 'automatically applied'
        self.row['notes'].append(('/edit-note/7', '/user/Reviewer'))
        self.poll()
        self.assertEqual(len(self.sent), 1)
