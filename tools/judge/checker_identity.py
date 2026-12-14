"""Checker identities shared by the judge, the result cache and the landing state cache; no compiler initialization.

verdict_digest: every input that can change a verdict, or which cached verdict is served (including bin/demangle,
  checker_configuration.py, runner-tools/, and tools/gates/cpp.py). The result-cache key and main's recorded landing
  state use it, so a change here empties the cache. Missing files fail closed.
checker_digest: every byte of every checker file.
"""
import ast,hashlib
from pathlib import Path
from checker_configuration import DEMANGLER, RUNNER_MODULES
OWN=['bin/judge.py','bin/demangle','binary_model.py','relocation_proof.py','emission_policy.py','identity_index.py','result_cache.py','checker_identity.py','checker_configuration.py','compiler_support.py','host_permits.py','upstream_proof.py','asm_policy.py','asm_allowlist.py','import_aliases.py','source_constructs.py']
REFERENCE=['build.py','cl_flags.py','portable_lock.py','stlport_overlay.py']
SHARED_GATES=['cpp.py']
OPERATIONAL_FILES=('host_permits.py',)
OPERATIONAL_FUNCTIONS={'bin/judge.py':('remote_judge','judge_workers','cache_enabled','judge_file','setup_permit','run_stats','log_run','disasm','show_diff')}

def _gates_dir(root):
 return Path(root).resolve().parent/'gates'

def _read_required(path):
 if not path.is_file():raise FileNotFoundError(f'required checker identity file missing: {path}')
 return path.read_bytes()

def _demangler_path(root):
 return Path(DEMANGLER) if DEMANGLER is not None else Path(root)/'bin/demangle'

def checker_digest(root):
 root=Path(root);h=hashlib.sha256()
 for name in OWN:
  target=_demangler_path(root) if name=='bin/demangle' else root/name
  h.update(name.encode()+b'\0');h.update(_read_required(target))
 for name in REFERENCE:
  h.update(('reference/'+name).encode()+b'\0');h.update(_read_required(RUNNER_MODULES/name))
 gdir=_gates_dir(root)
 for name in SHARED_GATES:
  h.update(('gates/'+name).encode()+b'\0');h.update(_read_required(gdir/name))
 return h.hexdigest()

def verdict_source(name,payload):
 """PAYLOAD without its operational top-level functions. Anything unexpected keeps the whole file (conservative)."""
 names=OPERATIONAL_FUNCTIONS.get(name)
 if not names:return payload
 try:tree=ast.parse(payload)
 except (SyntaxError,ValueError):return payload
 drop=set();found=[]
 for node in tree.body:
  if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)) and node.name in names:
   if node.name in found or not isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)):return payload
   found.append(node.name);start=min([node.lineno]+[d.lineno for d in node.decorator_list])
   drop.update(range(start,node.end_lineno+1))
 lines=payload.split(b'\n')
 kept=[line for number,line in enumerate(lines,1) if number not in drop]
 return b'\n'.join(kept)+b'\0operational-cut:'+','.join(found).encode()

def verdict_digest(root):
 root=Path(root);h=hashlib.sha256(b'verdict-identity-v1\0')
 for name in OWN:
  if name in OPERATIONAL_FILES:continue
  target=_demangler_path(root) if name=='bin/demangle' else root/name
  h.update(name.encode()+b'\0');h.update(verdict_source(name,_read_required(target)))
 for name in REFERENCE:
  h.update(('reference/'+name).encode()+b'\0');h.update(_read_required(RUNNER_MODULES/name))
 gdir=_gates_dir(root)
 for name in SHARED_GATES:
  h.update(('gates/'+name).encode()+b'\0');h.update(_read_required(gdir/name))
 return h.hexdigest()
