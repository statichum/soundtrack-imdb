import unittest
from matcher import classify, key, scan

album = dict(title='Example: Original Motion Picture Soundtrack', year=2017,
             artist='Example Composer', imdb=[], official=True, pending=0, comment='')
film = dict(key='example', imdb='tt1234567', date='2017-01-02', composers=['Example Composer'])


class MatchTests(unittest.TestCase):
    def test_exact(self):
        self.assertEqual(key(album), 'example')
        self.assertEqual(classify(album,[film])[0], 'review')
        self.assertIsNone(classify(album,[dict(film,composers=['Other'])]))
        self.assertEqual(classify(album,[film,film])[0], 'ambiguous')

    def test_same_year_unique_composer(self):
        for credits in ([], ['Different Composer']):
            other = dict(film, imdb='tt7654321', composers=credits)
            self.assertEqual(classify(album, [other, film]), ('review', film))
        self.assertEqual(classify(album, [film, dict(film, imdb='tt7654321')])[0], 'ambiguous')

    def test_album_without_suffix(self):
        self.assertEqual(classify(dict(album,title='Example'), [film])[0], 'review')
        self.assertIsNone(classify(dict(album,title='Other'), [film]))
        linked = dict(album, title='Example', imdb=['https://www.imdb.com/title/tt1234568/'], group='g')
        result = scan([linked, film])
        self.assertFalse(result['items'])
        self.assertEqual(result['checks'][0]['state'], 'strict_conflict')

    def test_uncertain(self):
        for change in (dict(official=False),dict(year=2018),dict(pending=1),
                       dict(comment='TV')):
            self.assertEqual(classify(dict(album,**change),[film])[0], 'withheld')
        self.assertEqual(classify(album,[dict(film,imdb=None)])[0], 'missing_id')

    def test_never_replace(self):
        for imdb, expected in [('tt1234567','strict_agree'),('tt1234568','strict_conflict')]:
            linked = dict(album,imdb=['https://www.imdb.com/title/'+imdb+'/'])
            self.assertEqual(classify(linked,[film])[0],expected)
        self.assertEqual(classify(dict(album,imdb=['unknown']),[film])[0],'multiple_or_invalid_links')

    def test_incomplete(self):
        with self.assertRaises(ValueError):
            scan([])
