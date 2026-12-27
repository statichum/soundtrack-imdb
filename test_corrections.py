import unittest
from corrections import reason
from summary import holds
from test_matcher import album, film


class CorrectionTests(unittest.TestCase):
    def setUp(self):
        self.row = dict(state='strict_conflict', album=dict(album, group='a'*36,
                        imdb=['https://www.imdb.com/title/tt7654321/']),
                        film=dict(film,title='Example'))
        self.records = {'tt7654321':dict(id='tt7654321',l='Other',y=1999,qid='movie'),
                        'tt1234567':dict(id='tt1234567',l='Example',y=2017,qid='movie')}

    def test_distinct(self):
        self.assertIsNone(reason(self.row,self.records.get))
        self.row['film']['composers'] = ['Another']
        self.assertTrue(reason(self.row,self.records.get))

    def test_uncertain(self):
        for change in [dict(id='tt1234567'),dict(y=2017),dict(l='Example'),dict(l=None)]:
            records = dict(self.records,tt7654321=dict(self.records['tt7654321'],**change))
            self.assertTrue(reason(self.row,records.get))
        self.assertTrue(reason(self.row,{}.get))
        self.row['album']['pending'] = 1
        self.assertIsNone(reason(self.row,self.records.get))

    def test_hold_messages(self):
        self.row['hold'] = 'Unconfirmed'
        messages = list(holds(dict(checks=[self.row]*24)))
        self.assertGreater(len(messages),1)
        self.assertTrue(all(len(msg)<1900 for msg in messages))
        self.assertEqual(''.join(messages).count('Unconfirmed'),24)
