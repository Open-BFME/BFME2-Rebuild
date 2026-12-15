"""Recorded VC7.1 compiles for the H5 tests.

Every compile a test makes goes through a Store: the key is the SHA-256 of the exact files, the main unit and the
flags; the value is the compiler's return code, its output text and the object it wrote. The stores in fixtures/ were
recorded with the real compiler (cl.exe 13.10.3077, the SHA-256 pinned in docs/compiler-image.md) by

    python -B ci/header-witness/tests/live_vc71.py --record

which runs these tests with BFME_VC71_RECORD=1: a compile missing from a store then runs the native compiler
(Windows; the toolchain from tools/local_check/setup_toolchain.py) and is added. Without that switch a missing
compile raises Held("not recorded"), so the unit tests never need a compiler.
"""
import atexit
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import h5_witness as witness  # noqa: E402

FIXTURES = Path(__file__).resolve().parent / "fixtures"
RECORD = os.environ.get("BFME_VC71_RECORD") == "1"
CL_SHA256 = "2ecf86a3edfd3deae498e08298e210e984537ce9e11759930561e43f40bd2515"
_STORES = {}


def toolchain():
    """(cl.exe path, environment) of the verified local VC7.1 toolchain, or None."""
    configured = os.environ.get("BFME_TOOLCHAIN_JSON")
    path = Path(configured) if configured else Path(os.environ.get("LOCALAPPDATA", "~")).expanduser() / \
        "bfme2-rebuild" / "toolchain.json"
    if not path.is_file():
        return None
    data = json.loads(path.read_text())
    roots = data.get("roots") or {}
    if not roots.get("vc71") or data.get("cl_sha256") != CL_SHA256:
        return None
    vc = Path(roots["vc71"])
    cl = vc / "Vc7" / "bin" / "cl.exe"
    if not cl.is_file() or hashlib.sha256(cl.read_bytes()).hexdigest() != CL_SHA256:
        return None
    env = dict(os.environ)
    dlls = [vc / "Vc7" / "bin", vc / "Common7" / "IDE"] + ([Path(roots["vcruntime"])] if roots.get("vcruntime") else [])
    env["PATH"] = os.pathsep.join([*map(str, dlls), env.get("PATH", "")])
    env["INCLUDE"] = str(vc / "Vc7" / "include")
    env["LIB"] = str(vc / "Vc7" / "lib")
    env.update(LANG="C", LC_ALL="C")
    return cl, env


def live(files, main, flags):
    """Compile one unit with the native compiler in a fresh directory: (return code, output, object or None)."""
    found = toolchain()
    if found is None:
        raise RuntimeError("The verified VC7.1 toolchain is not installed here.")
    cl, env = found
    with tempfile.TemporaryDirectory(prefix="bfme-vc71-") as name:
        root = Path(name)
        for path, data in files.items():
            target = root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        out = root / "out.obj"
        flags = [flag for flag in flags if flag not in ("-nologo", "-c")]
        done = subprocess.run([str(cl), "-nologo", "-c", *flags, "-Iinclude", "-Fo" + str(out),
                               main.replace("/", "\\")], cwd=root, env=env, capture_output=True, timeout=300)
        text = (done.stdout + done.stderr).decode("latin-1").replace("\r\n", "\n")
        text = text.replace(str(root) + "\\", "").replace(str(root), ".")
        obj = out.read_bytes() if done.returncode == 0 and out.is_file() else None
        return done.returncode, text, obj


def key(files, main, flags):
    listing = {path: hashlib.sha256(data).hexdigest() for path, data in sorted(files.items())}
    return hashlib.sha256(json.dumps({"files": listing, "main": main, "flags": list(flags)}, sort_keys=True)
                          .encode()).hexdigest()


class Store:
    """One fixture file of recorded compiles."""

    def __init__(self, name):
        self.path = FIXTURES / name
        self.data = json.loads(self.path.read_text()) if self.path.is_file() else {}
        self.data.setdefault("compiler", "VC7.1 cl.exe 13.10.3077")
        self.data.setdefault("objects", {})
        if RECORD and os.environ.get("BFME_VC71_FRESH") == "1" and name not in _STORES:
            self.data["objects"] = {}
        self.dirty = RECORD
        _STORES[name] = self

    def compile(self, files, main, flags):
        """{"rc", "output", "object"} of one compile (object is bytes or None)."""
        item = key(files, main, flags)
        entry = self.data["objects"].get(item)
        if entry is None:
            if not RECORD:
                raise witness.Held("not recorded")
            rc, output, obj = live(files, main, flags)
            entry = {"rc": rc, "output": output, "object": obj.hex() if obj is not None else None}
            self.data["objects"][item] = entry
            self.dirty = True
        return {"rc": entry["rc"], "output": entry["output"],
                "object": bytes.fromhex(entry["object"]) if entry["object"] is not None else None}

    def object(self, files, main, flags):
        result = self.compile(files, main, flags)
        if result["object"] is None:
            raise witness.Held(f"The recorded compile failed: {result['output'][-200:]}")
        return result["object"]

    def save(self):
        if self.dirty:
            self.path.write_text(json.dumps(self.data, indent=1, sort_keys=True) + "\n", newline="\n")
            self.dirty = False


def store(name):
    return _STORES.get(name) or Store(name)


@atexit.register
def _save_all():
    if RECORD:
        for item in _STORES.values():
            item.save()
