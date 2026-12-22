"""One-time owner-only encrypted handoff. Not a production module; never merge."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from tools.stoneage_map_world_bundle import REQUIRED_DIRS, REQUIRED_FILES, COMBINED_FILES
from tools.stoneage_map_world_full_provision import provision
from tools.stoneage_map_world_expansion_owner_layout import EXPANSION_FILES
from tools.stoneage_map_world_tw85_residual_pixels import CARRIER, acquire_tw85

ROOT=Path(__file__).resolve().parents[1]
SOURCE="e938e96970a1bc21900dce1c7a1d9df3e666776e"
PUBLIC_KEY="-----BEGIN PUBLIC KEY-----\nMIIBojANBgkqhkiG9w0BAQEFAAOCAY8AMIIBigKCAYEAyDSnsme2fwW9luB19FES\nJ6arcVBHDF/Z+m54JG1j39ErBV3UIpt9PiZE9kq4TrfF+8WFGWH3LNJMgTpr109x\n8MH5VIQB2Bl0IbhNW1FLMHGUsPx0WsCx+Y6/WJYIIT4p1tcMwO/4ZZ9//piDqO3o\naDoJpRacR1AniSvBScaiLslmDbuKpl4Y19BErlLP5jafLOHjtK4QE17+MKSTc4QT\nYniNx9mjusUvWvJq+yakiNx5jM+ATbjGvwSv/43It+nfusI8O9gwO7LmsY2ghN3T\nzUUycFWaGf/6OP7SkzjRQvkWHduiYLLNMEdgh0h2GU51DYSAwOFXTqdWp1E3g8bL\nJyMnZhrUxXNhyLSRXwpxsuRDtdUjyIU33IlCuiz1jcykzJGJ0admdtoVZIxou5vJ\nyOuOWrXJK1hNJkhTXbJwtl5wdhcCBJ1EcLIU/rhHN53qotLdrEI99VCCMf7QI9Xa\nAfySbd3zjq06S4v4zKN3BGIAcmOAQNpqeTdds7VhAGf9AgMBAAE=\n-----END PUBLIC KEY-----\n".encode()
PUBLIC_SHA="81dc6847ac9caf244fdf08c4fc4f8146dab2f184f1cc9622534ffc8d0a03bd78"
GAP_SHA="501234541124e2474e0d5cf5bc1dccc237302fb793de7e265ad5b0d43f346206"
CHUNK=48*1024*1024

def sha(path):
    with Path(path).open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def main():
    p=argparse.ArgumentParser()
    for name in ("carrier","client","npc","server","setup","mapset","adrn","real","palette","out"):
        p.add_argument("--"+name,type=Path,required=True)
    a=p.parse_args()
    out=a.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    pub=serialization.load_pem_public_key(PUBLIC_KEY)
    assert hashlib.sha256(pub.public_bytes(serialization.Encoding.DER,serialization.PublicFormat.SubjectPublicKeyInfo)).hexdigest()==PUBLIC_SHA
    with tempfile.TemporaryDirectory(prefix="stoneage-owner-handoff-") as tmp:
        work=Path(tmp); owner=work/"owner"; owner.mkdir()
        for k,src in (("client_dat_dir",a.client),("npc_dir",a.npc),("server_map_root",a.server)):
            shutil.copytree(src,owner/REQUIRED_DIRS[k])
        for k,src in (("setup",a.setup),("mapset",a.mapset),("client_adrn",a.adrn)):
            target=owner/REQUIRED_FILES[k];target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,target)
        # These placeholders are used only for installer preflight, never for image acceptance or transfer.
        for k,name in (("map09",REQUIRED_FILES["map09"]),("villages",COMBINED_FILES["village_all_preview"])):
            target=owner/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(b"UNUSED PATH FIXTURE - NOT A MAP ASSET")
        source=work/"tw85";source.mkdir()
        old=json.loads((ROOT/CARRIER).read_bytes())["inspection"]["inventory"]["samples"][0]["files"]
        rec=source/"acquisition.json"
        acquire_tw85(source,rec)
        now=json.loads(rec.read_bytes())["inspection"]["inventory"]["samples"][0]["files"]
        key=lambda rows:{r["path"]:(r["size"],r["sha256"]) for r in rows}
        assert len(old)==len(now)==557 and key(old)==key(now)
        tw85=source/"msi-client/Program Files/WAYI/石器時代 魔域大冒險"
        result=provision(owner,a.carrier,a.real,a.palette,tw85)
        assert result["base_gap"]["member_identity_sha256"]==GAP_SHA
        assert result["base_gap_installed"] and result["expansion_installed"] and not result["save_modified"]
        # Transfer only the missing resource groups. Existing qualified R1 base resources remain local.
        allowed=["assets/world-gap.zip"]+["expansion/"+n for n in EXPANSION_FILES.values()]
        package=work/"private-missing.zip"; members={}
        with zipfile.ZipFile(package,"x",compression=zipfile.ZIP_STORED) as z:
            for name in sorted(allowed):
                f=owner/name; members[name]={"bytes":f.stat().st_size,"sha256":sha(f)}
                z.write(f,name)
        with zipfile.ZipFile(package) as z:
            assert z.testzip() is None and sorted(z.namelist())==sorted(allowed)
        keybytes=AESGCM.generate_key(bit_length=256)
        wrapped=pub.encrypt(keybytes,padding.OAEP(mgf=padding.MGF1(algorithm=hashes.SHA256()),algorithm=hashes.SHA256(),label=None))
        cipher=AESGCM(keybytes); chunks=[]
        with package.open("rb") as f:
            i=0
            while block:=f.read(CHUNK):
                i+=1;nonce=os.urandom(12)
                aad=f"stoneage-map-transfer-v1:{SOURCE}:{i}".encode()
                encrypted=cipher.encrypt(nonce,block,aad)
                name=f"part-{i:02d}.bin";(out/name).write_bytes(encrypted)
                chunks.append(dict(name=name,ordinal=i,nonce=nonce.hex(),bytes=len(encrypted),sha256=hashlib.sha256(encrypted).hexdigest()))
        assert 1<=len(chunks)<=12
        manifest=dict(schema="stoneage.map-world.owner-encrypted-transfer.r1",source=SOURCE,
                      recipient_public_sha256=PUBLIC_SHA,wrapped_key=wrapped.hex(),
                      plaintext_bytes=package.stat().st_size,plaintext_sha256=sha(package),
                      chunks=chunks,members=members,installer=result,
                      base_preview_fixture_only=True,full_1067_joint_private_acceptance=False)
        (out/"manifest.json").write_text(json.dumps(manifest,sort_keys=True,indent=2),encoding="utf-8")
        # Source-only capsule: use tracked Python, never original resource data; metadata is already in R5.
        capsule=out/"source-code.zip"
        names=subprocess.check_output(["git","ls-tree","-r","--name-only",SOURCE,"tools"],cwd=ROOT,text=True).splitlines()
        names=[name for name in names if name.endswith(".py")]
        with zipfile.ZipFile(capsule,"x",compression=zipfile.ZIP_DEFLATED) as z:
            for name in names:
                raw=subprocess.check_output(["git","show",SOURCE+":"+name],cwd=ROOT)
                z.writestr(name,raw)
            z.writestr("SOURCE.json",json.dumps(dict(source=SOURCE,files=len(names))))
        print(json.dumps(dict(source=SOURCE,recipient_public_sha256=PUBLIC_SHA,encrypted_chunks=len(chunks),private_member_count=len(members),base_gap_member_identity=GAP_SHA,source_code_files=len(names),full_1067_joint_private_acceptance=False,raw_assets_published=False),sort_keys=True),flush=True)
if __name__=="__main__":main()
