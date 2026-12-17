import io,struct,unittest
from unittest.mock import patch
from hashlib import sha256
from tools.stoneage_map_world_tw85_residual_pixels import scan,WANTED
class TW85ResidualTest(unittest.TestCase):
    def test_exact_record_and_duplicate_preservation(self):
        raw=b"RD"+b"x"*14
        records=[];refs={}
        for i,k in enumerate(WANTED):
            record=struct.pack("<IIIiiii",i,0,len(raw),-32,-24,1,1)+bytes(48)+struct.pack("<I",k)
            records.append(record)
            refs[k]=[dict(native_index=i,bitmapno=i,width=1,height=1,xoff=-32,yoff=-24,
                record_sha256=sha256(record).hexdigest(),attr_sha256=sha256(record[28:]).hexdigest(),
                rd_sha256=sha256(raw).hexdigest())]
        with patch("tools.stoneage_map_world_tw85_residual_pixels.render_bitmap",return_value=("strict",None,b"x",b"png")):
            result=scan(b"".join(records+[records[-1]]),io.BytesIO(raw),len(raw),refs,[],record_count=5)
            self.assertEqual([r["physical_match_count"] for r in result],[1,1,1,2])
            self.assertEqual(sum(r["exact_repair_native_match"] for r in result[-1]["candidates"]),1)
            with self.assertRaisesRegex(ValueError,"physical extent"):
                scan(b"x",io.BytesIO(raw),len(raw),refs,[],record_count=5)
    def test_private_candidate_archive_rejects_tampering(self):
        import json,tempfile,zipfile
        from pathlib import Path
        from PIL import Image
        from tools.stoneage_map_world_tw85_residual_pixels import verify_private_archive
        buf=io.BytesIO()
        Image.new("P",(1,1),1).save(buf,"PNG")
        png=buf.getvalue()
        report={"rows":[dict(alias=k,physical_match_count=1,candidates=[
                dict(exact_repair_native_match=True,decode_status="strict",width=1,height=1,
                     indices_sha256=sha256(b"\x01").hexdigest(),png_sha256=sha256(png).hexdigest())])
                for k in WANTED],"admitted_new_aliases":0}
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"candidate.zip"
            def write(tampered=False):
                with zipfile.ZipFile(path,"w") as z:
                    z.writestr("candidate-report.json",json.dumps(report))
                    for k in WANTED:z.writestr(f"tiles/{k}.png",b"bad" if tampered and k==WANTED[0] else png)
            write()
            verify_private_archive(path,report)
            write(True)
            with self.assertRaisesRegex(ValueError,"PNG mismatch"):
                verify_private_archive(path,report)
if __name__=="__main__":unittest.main()
