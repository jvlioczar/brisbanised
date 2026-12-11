"""Unit tests for the generator's helpers. Run: python tools/test_build.py
They import build.py (which loads tools/data) but do not write any page."""
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build as B  # noqa: E402


class Addresses(unittest.TestCase):
    def test_folder_index_is_served_at_the_folder(self):
        self.assertEqual(B.served('index.html'), '')
        self.assertEqual(B.served('pt/index.html'), 'pt/')
        self.assertEqual(B.served('pt/historia.html'), 'pt/historia.html')
        self.assertEqual(B.served('places/index-of-things.html'), 'places/index-of-things.html')

    def test_relative_links_never_name_index_html(self):
        self.assertEqual(B.href('history.html', 'index.html'), './')
        self.assertEqual(B.href('pt/historia.html', 'index.html'), '../')
        self.assertEqual(B.href('pt/lugares/goma.html', 'pt/index.html'), '../../pt/')
        self.assertEqual(B.href('index.html', 'pt/index.html'), 'pt/')

    def test_item_paths(self):
        p = B.PLACE_BY_SLUG['goma']
        self.assertEqual(B.path_of('place', p, 'en'), 'places/goma.html')
        self.assertEqual(B.path_of('place', p, 'pt'), 'pt/lugares/goma.html')
        g = B.GEO['lgas'][0]
        self.assertEqual(B.path_of('council', g, 'en'), f"councils/{g['key']}.html")
        a = B.PLANT_LIST[0]
        self.assertTrue(B.path_of(a['_kind'], a, 'pt').startswith('pt/flora/'))

    def test_language_switch_maps_every_page(self):
        for path in B.all_paths():
            if path.startswith('pt/'):
                continue
            pt = B.alt_path(path, 'en', 'pt')
            self.assertTrue(pt.startswith('pt/'), path)
            self.assertEqual(B.alt_path(pt, 'pt', 'en'), path)

    def test_sitemap_paths_are_unique(self):
        paths = B.all_paths()
        self.assertEqual(len(paths), len(set(paths)))


class Text(unittest.TestCase):
    def test_translation_falls_back_to_english(self):
        self.assertEqual(B.T({'en': 'Hi', 'pt': 'Oi'}, 'pt'), 'Oi')
        self.assertEqual(B.T({'en': 'Hi'}, 'pt'), 'Hi')
        self.assertEqual(B.T(None, 'en'), '')

    def test_short_text_keeps_the_first_sentence(self):
        self.assertEqual(B.short_text({'en': 'One. Two.'}, 'en'), 'One.')
        s = B.short_text({'en': 'word ' * 80}, 'en', 50)
        self.assertTrue(s.endswith('…') and len(s) <= 51)

    def test_host_and_council_names(self):
        self.assertEqual(B.host_of('https://www.example.org/'), 'example.org')
        self.assertEqual(B.council_name({'name': {'en': 'City of Logan', 'pt': 'City of Logan (cidade de Logan)'}}, 'pt'), 'City of Logan')

    def test_free_text_suburbs_find_their_locality(self):
        self.assertIs(B.loc_named('South Bank'), B.LOC_BY_NAME['south brisbane'])
        self.assertIsNone(B.loc_named('Nowhere at all'))

    def test_sortable_headers_mark_numeric_columns(self):
        h = B.sort_heads(['Name', 'Year'], {1})
        self.assertIn('data-sort="0">', h)
        self.assertIn('data-sort="1" data-num="1">', h)


class Data(unittest.TestCase):
    def test_every_data_file_passes_check_data(self):
        import contextlib
        import io
        import check_data
        failed = []
        for d, _, files in os.walk(os.path.join(HERE, 'data')):
            for f in files:
                if f.endswith('.json'):
                    try:  # in this process: one interpreter per file took a minute
                        with contextlib.redirect_stdout(io.StringIO()):
                            check_data.main(os.path.join(d, f))
                    except SystemExit as e:
                        if e.code:
                            failed.append(f)
        self.assertEqual(failed, [])

    def test_broken_json_is_reported_even_without_other_checks(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, 'geography.json')
            open(f, 'w').write('{"a": 1,}')
            r = subprocess.run([sys.executable, os.path.join(HERE, 'check_data.py'), f], capture_output=True)
        self.assertEqual(r.returncode, 1)

    def test_blog_dates_follow_the_reading_order(self):
        by_order = sorted(B.POSTS, key=lambda p: p['order'])
        self.assertEqual([p['date'] for p in by_order], sorted(p['date'] for p in by_order))


if __name__ == '__main__':
    unittest.main()
