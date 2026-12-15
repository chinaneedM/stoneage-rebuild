import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from PIL import Image
from tools.stoneage_map_actor_preview import ActorPreview,DIRECTION

class ActorTest(unittest.TestCase):
    def test_wrong_archive_rejected(self):
        with TemporaryDirectory() as d:
            path=Path(d)/"wrong.zip"
            path.write_bytes(b"not the approved actor archive")
            with self.assertRaisesRegex(ValueError,"archive identity"):ActorPreview(path)

    def test_direction_order_and_offsets_with_synthetic_pixels(self):
        a=ActorPreview.__new__(ActorPreview)
        a.sequences={d:[[d*4+i,1,-1,0] for i in range(4)] for d in range(8)}
        a.images={n:Image.new("RGBA",(4,4),(n,90,150,255)) for n in range(32)}
        a.records={n:{"xoff":-2,"yoff":-3} for n in a.images}
        for key,d in DIRECTION.items():
            for i in range(4):
                a.pose(key,i)
                canvas=Image.new("RGBA",(32,32),"black")
                receipt=a.draw(canvas,(16,16))
                self.assertEqual(canvas.getpixel((15,12)),(d*4+i,90,150,255))
                self.assertEqual(receipt["actor_frame_index"],i)
                self.assertEqual(receipt["actor_direction"],d)
                self.assertFalse(receipt["native_timing_verified"])
        for key,i in (("bad",0),("Down",4),("Down",-1),("Down",True)):
            with self.assertRaises(ValueError):a.pose(key,i)

if __name__=="__main__":unittest.main()
