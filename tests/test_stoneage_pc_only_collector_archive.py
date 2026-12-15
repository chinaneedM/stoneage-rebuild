"""Verify bounded PC package/optical-disc article extracts."""
from pathlib import Path
import re
import unittest

PATH = Path(__file__).resolve().parents[1] / 'research/recovered/STONEAGE-SA25-COLLECTOR-MIRROR-CONTEXT-R1.txt'

class CollectorArchive(unittest.TestCase):
    def test_only_article_images_and_adjacencies(self):
        text = PATH.read_text(encoding='utf-8')
        rows = text.splitlines()
        self.assertNotRegex(text, r'手游|曾经希望新石器|石器时代觉醒|StoneAge World')
        for page, n in [('disc-collector', 5), ('package-collector', 11)]:
            images = [l for l in rows if l.startswith('IMAGE|page='+page+'|')]
            between = [l for l in rows if l.startswith('BETWEEN|page='+page+'|')]
            urls = [re.search(r'\|url=([^|]+)', l)[1] for l in images]
            self.assertEqual(len(urls), n)
            self.assertEqual(len(set(urls)), n)
            self.assertEqual(len(between), n-1)
            for i, l in enumerate(images):
                self.assertIn(f'|order={i}|source_index={i}|', l)
                self.assertIn('/zb_users/upload/2020/', urls[i])
            for i, l in enumerate(between):
                self.assertIn(f'|left_source_index={i}|right_source_index={i+1}|', l)
                self.assertIn(f'|left_url={urls[i]}|right_url={urls[i+1]}|', l)
            for kind in ('IMAGE_PRE', 'IMAGE_POST'):
                self.assertEqual(len([l for l in rows if l.startswith(kind+'|page='+page+'|')]), n)
        self.assertIn('COUNT|images|16', rows)
        self.assertIn('图中4张盘均为台版2.0客户端盒子中的盘', text)
        self.assertIn('2.0时期出过一个WGS的橙色礼盒', text)
