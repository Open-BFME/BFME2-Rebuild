"""Checker identities shared by the judge, the result cache and the landing state cache; no compiler initialization.

verdict_digest: every input that can change a verdict, or which cached verdict is served. The result-cache key and
  main's recorded landing state use it, so a change here empties the cache.
  Excluded, because they decide only when, where and how fast a check runs, or what is printed: host_permits.py,
  and the top-level functions of bin/judge.py named in OPERATIONAL_FUNCTIONS (source lines cut by line range, so the
  digest does not depend on the Python version). Verdict code may not call them (test_identity_split.py), and this
  file itself is part of the digest, so editing the list empties the cache.
checker_digest: every byte of every checker file; for logs, receipts and audit.
"""
import ast,hashlib
from pathlib import Path
OWN=['bin/judge.py','binary_model.py','byte_similarity.py','relocation_proof.py','emission_policy.py','identity_index.py','compiler_inputs.py','result_cache.py','checker_identity.py','compiler_support.py','host_permits.py','upstream_proof.py','asm_policy.py','asm_allowlist.py','import_aliases.py','cpp.py','source_constructs.py']
REFERENCE=['build.py','cl_flags.py','stlport_overlay.py']
SHARED=['coffar.py','compiler_profiles.py','flag_defaults.py','gen_case_shims.py','ledger_io.py','portable_lock.py','stlport_folds.py']
# Keep the two installed layouts' input order and helper encoding. The managed
# engine must never discover a local checker_configuration on the import path.
_ROOT=Path(__file__).resolve().parent
_LOCAL=_ROOT.name=='judge'
if _LOCAL:
 from checker_configuration import DEMANGLER, RUNNER_MODULES, SHARED_MODULES
 OWN.append('checker_configuration.py')
elif _ROOT.name=='gen':
 DEMANGLER=_ROOT/'bin'/'demangle'
 OWN.insert(1,'bin/demangle')
 REFERENCE+=SHARED
else:raise RuntimeError('unrecognized checker layout: %s'%_ROOT)
OPERATIONAL_FILES=('host_permits.py',)
OPERATIONAL_FUNCTIONS={'bin/judge.py':('remote_judge','judge_workers','cache_enabled','judge_file','setup_permit','run_stats','log_run','disasm','show_diff')}

def demangler_digest():
 """Bind a cached judgment to the configured helper or its explicit absence."""
 if DEMANGLER is None or not DEMANGLER.is_file():return b'absent'
 return hashlib.sha256(DEMANGLER.read_bytes()).digest()

def _inputs(root,verdict):
 root=Path(root)
 for name in OWN:
  if verdict and name in OPERATIONAL_FILES:continue
  yield name,(root/name).read_bytes()
 if _LOCAL:
  yield 'demangler',demangler_digest()
  for name in REFERENCE + SHARED:
   path=(RUNNER_MODULES if name in REFERENCE else SHARED_MODULES)/name
   yield 'reference/'+name,path.read_bytes()
 else:
  for name in REFERENCE:
   yield 'reference/'+name,(Path.home()/'bfme2-runner/repo/tools'/name).read_bytes()

def checker_digest(root):
 h=hashlib.sha256()
 for name,payload in _inputs(root,False):
  h.update(name.encode()+b'\0');h.update(payload)
 return h.hexdigest()

def verdict_source(name,payload,*,cut=None):
 """PAYLOAD without its operational top-level functions. Anything unexpected keeps the whole file (conservative)."""
 names=OPERATIONAL_FUNCTIONS.get(name) if cut is None else cut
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

# Re-read every input at each CHECKER_CHANGED guard. Comparing one immutable snapshot
# by value avoids both the AST walk and hashing all the files again on a hit.
_LAST_VERDICT=None
def verdict_digest(root):
 global _LAST_VERDICT
 snapshot=tuple((name,payload,tuple(OPERATIONAL_FUNCTIONS.get(name,())) if name in OWN else ())
                for name,payload in _inputs(root,True))
 previous=_LAST_VERDICT
 if previous is not None and previous[0]==snapshot:return previous[1]
 h=hashlib.sha256(b'verdict-identity-v1\0')
 for name,payload,cut in snapshot:
  h.update(name.encode()+b'\0');h.update(verdict_source(name,payload,cut=cut))
 digest=h.hexdigest()
 _LAST_VERDICT=snapshot,digest
 return digest
