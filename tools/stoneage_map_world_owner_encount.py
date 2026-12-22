"""Require the exact recovered25 encounter configuration in owner runtime."""
from hashlib import sha256
from pathlib import Path
from tools.stoneage_map_world_owner_migrate import ordinary

ENCOUNT_SIZE=43420
ENCOUNT_SHA="70bbd997d98508a0587df183b5bdd48222ff42db91bf21bea632e0ed6f2fea87"

def read_owner_encount(path):
    p=Path(path)
    if not p.is_file():
        raise ValueError("缺少原始遇敌配置 encount.txt；请选择已解压2.5服务端 data/encount.txt")
    ordinary(p)
    raw=p.read_bytes()
    if len(raw)!=ENCOUNT_SIZE or sha256(raw).hexdigest()!=ENCOUNT_SHA:
        raise ValueError("原始遇敌配置身份不一致；拒绝替换为其他版本")
    return raw

def select_owner_encount(server,source=None):
    """Return target and qualified bytes, or None if existing exact file."""
    target=Path(server).parent/"encount.txt"
    if target.exists() or target.is_symlink():
        read_owner_encount(target)
        if source is not None:
            read_owner_encount(source)
        return target,None
    if source is None:
        raise ValueError("扩展地图缺少原始遇敌表；请指定 --encount")
    return target,read_owner_encount(source)
