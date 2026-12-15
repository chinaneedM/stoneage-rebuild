"""PC-only cleaned historical package receipts; never republish raw site chrome."""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1] / 'research/recovered'
NAMES = ["STONEAGE-SA25-SHIQICLUB-PACKAGE-MIRROR-R1.txt","STONEAGE-SA25-SHIQICLUB-BODY-IMAGES-R1.txt","STONEAGE-MAINLAND-PACKAGE-MIRROR-MATCH-R1.txt"]
def rows(i):
    return (ROOT / NAMES[i]).read_text(encoding='utf-8').splitlines()

class PCOnlyPackageArchive(unittest.TestCase):
    def test_scope_and_retained_article(self):
        for i in range(3):
            self.assertNotRegex('\n'.join(rows(i)), r'手游|新石器时代|石器时代觉醒|石器时代：觉醒|石器时代放置冒险|StoneAgeM|stoneageworld|/AD/2025/')
        a, b = rows(0), rows(1)
        text = [s for s in a if s.startswith('TEXT|')]
        self.assertEqual(len(text), 11)
        self.assertTrue(all('WGS' in s and s.endswith('欢迎留言讨论') and '|value=我又来更新' in s for s in text))
        attrs = [s.rsplit('/', 1)[-1] for s in a if s.startswith('ATTR|')]
        images = [s.rsplit('/', 1)[-1] for s in b if s.startswith('BODY_IMAGE|')]
        self.assertEqual(len(attrs), 121)
        self.assertEqual(len(images), 11)
        self.assertEqual(set(attrs), set(images))
        self.assertEqual([attrs.count(n) for n in images], [11] * 11)
        self.assertIn('COUNT|body_images|11', b)
    def test_package_metrics_only(self):
        c = rows(2)
        references = [s for s in c if s.startswith('REFERENCE|')]
        pairs = [s for s in c if s.startswith('MATCH|')]
        self.assertEqual(len(references), 7)
        self.assertEqual(len(pairs), 63)
        self.assertEqual(len({re.search(r'\|query=([^|]+)', s)[1] for s in pairs}), 9)
        for s in pairs:
            self.assertRegex(s, r'\|target=mirror-20:[2-9]\|')
        self.assertIn('COUNT|pairs|63', c)
        self.assertIn('COUNT|references|7', c)
        self.assertTrue(any('target=mirror-20:2|' in s and 'ransac_inliers=400|' in s for s in pairs))
