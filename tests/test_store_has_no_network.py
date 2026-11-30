"""
store.py must never make a network call. It is the only module that writes, and it
writes to local disk. Same guarantee the TikTok connector holds.
"""
import ast
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

FORBIDDEN = {"httpx", "requests", "urllib", "urllib3", "http", "socket",
             "aiohttp", "ftplib", "telnetlib"}


def test_store_imports_nothing_that_can_reach_the_network():
    tree = ast.parse((Path(__file__).resolve().parent.parent / "store.py").read_text())
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert not (imported & FORBIDDEN), f"store.py must stay offline: {imported & FORBIDDEN}"
