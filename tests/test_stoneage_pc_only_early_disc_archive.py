"""Verify cleaned early-disc article and unsuccessful original photo probes."""
from pathlib import Path
import unittest

PATH = Path(__file__).resolve().parents[1] / 'research/recovered/STONEAGE-SHIQI-BLOG-EARLY-DISCS-R1.txt'

class EarlyDiscArchive(unittest.TestCase):
    def test_no_page_chrome_or_unrelated_image_hashes(self):
        rows = PATH.read_text(encoding='utf-8').splitlines()
        text = [l for l in rows if l.startswith('TEXT_HIT|')]
        self.assertEqual(len(text), 1)
        self.assertIn('北京华义1.82版本', text[0])
        self.assertTrue(text[0].endswith('这个待考证'))
        self.assertNotIn('曾经希望新石器', '\n'.join(rows))
        self.assertFalse(any(l.startswith('IMAGE|') for l in rows))
        errors = [l for l in rows if l.startswith('ERROR|scope=image:')]
        self.assertEqual(len(errors), 5)
        for i, l in enumerate(errors, 1):
            self.assertIn(f'ERROR|scope=image:1:{i}:', l)
            self.assertIn('/zb_users/upload/2020/12/202012181357', l)
        self.assertIn('COUNT|images_hashed|0', rows)
        self.assertIn('COUNT|exact_smzdm_image_reuse|UNKNOWN_NO_ARTICLE_IMAGE_BYTES', rows)
