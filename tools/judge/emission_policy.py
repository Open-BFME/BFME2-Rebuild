"""Linked-image emission policy: typed template folds and conservative COFF reachability."""
import re,subprocess,struct
from pathlib import Path
from functools import lru_cache
from collections import Counter
PLACEHOLDER=re.compile(r"[Rr]va[0-9A-Fa-f]{6,8}|Bfme|Gen_t_|_0x[0-9A-Fa-f]{6}")
ANON=re.compile(r"\?A0x[0-9A-Fa-f]{8}")
# VC7.1 names a dynamic initializer or atexit terminator _$E<n>, numbered afresh in every object: the name identifies
# nothing across objects, so it never binds by name. Its address comes from where it is used:
# the .CRT$XCU slot, the atexit operand of the body that registers it. ??__E/??__F are the later compilers' spellings
# of the same functions; VC7.1 never emits them, so on a map row they describe the role, not a compilable name.
COMPILER_LOCAL=re.compile(r"_?\$E\d+")
GENERATED_DESCRIPTIONS=('??__E','??__F')
def compiler_local(name):return bool(name) and COMPILER_LOCAL.fullmatch(name) is not None
# The demangler is the retained LLVM helper; failed/unsupported signatures never establish a fold.
# The demangler binary path is supplied by the local checker settings.
import atexit,hashlib,os,select,threading,queue
from pathlib import PureWindowsPath
from checker_configuration import DEMANGLER

_DEMANGLE_PROC=None
_DEMANGLE_PID=None
_DEMANGLE_PATH=None
_DEMANGLE_STREAM_OK=None
_VERIFIED_DEMANGLER=None

def _close_demangler():
 global _DEMANGLE_PROC,_DEMANGLE_PID,_DEMANGLE_PATH
 if _DEMANGLE_PID is not None and _DEMANGLE_PID!=os.getpid():
  # Inherited across fork(): never signal/kill the parent's demangler process.
  _DEMANGLE_PROC=None;_DEMANGLE_PID=None;_DEMANGLE_PATH=None
  return
 proc=_DEMANGLE_PROC
 _DEMANGLE_PROC=None;_DEMANGLE_PID=None;_DEMANGLE_PATH=None
 if proc is not None:
  for pipe in (proc.stdin,proc.stdout,proc.stderr):
   if pipe is not None:
    try:pipe.close()
    except OSError:pass
  try:proc.kill()
  except OSError:pass
  try:proc.wait(timeout=2)
  except Exception:pass

atexit.register(_close_demangler)

def _windows_elf_argv(exe):
 """Native Windows cannot execute the pinned Linux ELF demangler; WSL runs that same verified file. A path on a
 WSL distribution's share (wsl.localhost or wsl$) runs in that distribution, a drive path through /mnt/<drive>.
 Native Windows executables, and every POSIX host, run directly."""
 try:
  with open(exe,'rb') as stream:magic=stream.read(4)
 except OSError:
  return None
 if magic!=b'\x7fELF':return None
 w=PureWindowsPath(exe)
 if w.drive.startswith('\\\\'):
  host,_,distro=w.drive.lstrip('\\').partition('\\')
  if host.lower() not in ('wsl$','wsl.localhost') or not distro:
   raise RuntimeError('demangler unavailable: %s (not a WSL path)'%exe)
  return ['wsl.exe','-d',distro,'-e','/'+'/'.join(w.parts[1:])]
 if not w.drive:raise RuntimeError('demangler unavailable: %s (expected an absolute path)'%exe)
 return ['wsl.exe','-e','/mnt/'+w.drive[0].lower()+'/'+'/'.join(w.parts[1:])]

def _demangler_argv(exe):
 if os.name=='nt':
  wsl=_windows_elf_argv(exe)
  if wsl is not None:return wsl
 return [exe]

def _demangle_oneshot(exe,name):
 try:
  p=subprocess.run(_demangler_argv(exe),input=name+'\n',text=True,capture_output=True,timeout=10 if os.name!='nt' else 60,check=True)
 except OSError as error:
  raise RuntimeError('demangler unavailable: %s (%s)'%(exe,error)) from error
 except subprocess.SubprocessError as error:
  raise RuntimeError('demangler failed on %s: %s (%s)'%(name,exe,error)) from error
 value=p.stdout.strip()
 return value if value and value!=name else None

def _demangle_stream(exe,name):
 global _DEMANGLE_PROC,_DEMANGLE_PID,_DEMANGLE_PATH,_DEMANGLE_STREAM_OK
 pid=os.getpid()
 if _DEMANGLE_PROC is not None and (_DEMANGLE_PID!=pid or _DEMANGLE_PATH!=exe or _DEMANGLE_PROC.poll() is not None):
  if _DEMANGLE_PID!=pid:
   # Inherited across fork(): drop handle without killing parent's process.
   _DEMANGLE_PROC=None;_DEMANGLE_PID=None;_DEMANGLE_PATH=None
  else:
   _close_demangler()
 if _DEMANGLE_PROC is None:
  try:
   _DEMANGLE_PROC=subprocess.Popen([exe],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,bufsize=1)
   _DEMANGLE_PID=pid;_DEMANGLE_PATH=exe
  except OSError as error:
   raise RuntimeError('demangler unavailable: %s (%s)'%(exe,error)) from error
 proc=_DEMANGLE_PROC
 try:
  proc.stdin.write(name+'\n');proc.stdin.flush()
  timeout=0.5 if _DEMANGLE_STREAM_OK is None else 10.0
  ready,_,_=select.select([proc.stdout],[],[],timeout)
  if not ready:
   _close_demangler()
   if _DEMANGLE_STREAM_OK is None:
    # Older binary without stdout flush: verify via one-shot and switch mode safely.
    _DEMANGLE_STREAM_OK=False
    return _demangle_oneshot(exe,name)
   raise RuntimeError('demangler timed out on %s: %s'%(name,exe))
  line=proc.stdout.readline()
  if not line:
   rc=proc.poll()
   _close_demangler()
   raise RuntimeError('demangler exited unexpectedly (%s): %s'%(rc,exe))
  _DEMANGLE_STREAM_OK=True
  value=line.strip()
  return value if value and value!=name else None
 except OSError as error:
  _close_demangler()
  raise RuntimeError('demangler pipe failed: %s (%s)'%(exe,error)) from error

def verify_demangler(expected_sha256=None):
 """Fail fast before compilation: verify DEMANGLER exists, matches any pinned digest, and executes live."""
 global _VERIFIED_DEMANGLER,_DEMANGLE_STREAM_OK
 path=Path(DEMANGLER)
 if not path.is_file():
  raise RuntimeError('demangler unavailable: %s (not found)'%path)
 digest=hashlib.sha256(path.read_bytes()).hexdigest()
 want=expected_sha256 if expected_sha256 is not None else os.environ.get('BFME_EXPECTED_DEMANGLER_SHA256','')
 if want and digest!=want:
  raise RuntimeError('demangler SHA-256 mismatch for %s: expected %s, got %s'%(path,want,digest))
 identity=(str(path),digest)
 if _VERIFIED_DEMANGLER!=identity:
  # Binary path or bytes changed: drop memoized symbols and restart any persistent worker.
  _close_demangler()
  _close_nt_pipe()
  _DEMANGLE_STREAM_OK=None
  demangle.cache_clear()
  sample=demangle('?f@@YAXXZ')
  if not sample or 'f' not in sample:
   raise RuntimeError('demangler smoke test failed: %s returned %r'%(path,sample))
  _VERIFIED_DEMANGLER=identity
 return digest

_NT_LOCK=threading.Lock()
_NT_PIPE=None   # (exe, Popen, queue of stdout lines)

def _close_nt_pipe():
 global _NT_PIPE
 pipe,_NT_PIPE=_NT_PIPE,None
 if pipe is not None:
  proc=pipe[1]
  for stream in (proc.stdin,proc.stdout):
   try:stream.close()
   except OSError:pass
  try:proc.kill()
  except OSError:pass
  try:proc.wait(timeout=5)
  except Exception:pass

atexit.register(_close_nt_pipe)

def _demangle_pipe_nt(exe,name):
 """Windows has no select() on pipes: one persistent demangler with a reader thread, the same one-line protocol as
 _demangle_stream, serialized for threaded workers. Binary pipes keep the line ending a bare LF."""
 global _NT_PIPE,_DEMANGLE_STREAM_OK
 with _NT_LOCK:
  if _NT_PIPE is not None and (_NT_PIPE[0]!=exe or _NT_PIPE[1].poll() is not None):
   _close_nt_pipe()
  if _NT_PIPE is None:
   try:proc=subprocess.Popen(_demangler_argv(exe),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,bufsize=0)
   except OSError as error:raise RuntimeError('demangler unavailable: %s (%s)'%(exe,error)) from error
   lines=queue.Queue()
   def pump(stream=proc.stdout,lines=lines):
    try:
     for line in iter(stream.readline,b''):lines.put(line)
    except (OSError,ValueError):pass
    lines.put(None)
   threading.Thread(target=pump,daemon=True).start()
   _NT_PIPE=(exe,proc,lines)
  _exe,proc,lines=_NT_PIPE
  try:
   proc.stdin.write(name.encode('utf-8')+b'\n');proc.stdin.flush()
  except OSError as error:
   _close_nt_pipe()
   raise RuntimeError('demangler pipe failed: %s (%s)'%(exe,error)) from error
  try:line=lines.get(timeout=60 if _DEMANGLE_STREAM_OK is None else 10)
  except queue.Empty:
   _close_nt_pipe()
   if _DEMANGLE_STREAM_OK is None:
    _DEMANGLE_STREAM_OK=False
    return _demangle_oneshot(exe,name)
   raise RuntimeError('demangler timed out on %s: %s'%(name,exe))
  if line is None:
   rc=proc.poll();_close_nt_pipe()
   raise RuntimeError('demangler exited unexpectedly (%s): %s'%(rc,exe))
  _DEMANGLE_STREAM_OK=True
  value=line.decode('utf-8','replace').strip()
  return value if value and value!=name else None

@lru_cache(maxsize=8192)
def demangle(name):
 if not isinstance(name,str) or not name or '\n' in name or '\r' in name:
  return None
 exe=str(DEMANGLER)
 if os.name=='nt' and _DEMANGLE_STREAM_OK is not False:
  return _demangle_pipe_nt(exe,name)
 if _DEMANGLE_STREAM_OK is False or not hasattr(select,'select') or os.name!='posix':
  return _demangle_oneshot(exe,name)
 return _demangle_stream(exe,name)

def split_args(text):
 level=0;out=[];start=0
 for i,c in enumerate(text):
  if c=='<':level+=1
  elif c=='>':
   level-=1
   if level<0:return None
  elif c==',' and not level:out.append(text[start:i].strip());start=i+1
 if level:return None
 out.append(text[start:].strip());return out if all(out) else None

@lru_cache(maxsize=8192)
def template_member_key(name):
 if not name.startswith('?') or '?$' not in name or PLACEHOLDER.search(name):return None
 text=demangle(name)
 if not text:return None
 found=[]
 for match in re.finditer(r'(?:[A-Za-z_]\w*::)*[A-Za-z_]\w*<',text):
  begin=match.end()-1;level=1;end=begin+1
  while end<len(text) and level:
   if text[end]=='<':level+=1
   elif text[end]=='>':level-=1
   end+=1
  if level or text[end:end+2]!='::':continue
  member=re.match(r'(~?[A-Za-z_]\w*)',text[end+2:])
  if not member:continue
  family=text[match.start():begin];raw=text[begin+1:end-1];args=split_args(raw)
  if not args:continue
  tail=text[end+2+len(member[0]):]
  # Constructors/destructors repeat class arguments. Function templates and operator spellings abstain.
  if tail.startswith('<'):
   if not tail.startswith('<'+raw+'>'):continue
   tail=tail[len(raw)+2:]
  if not tail.startswith('('):continue
  signature=text[:match.start()]+'OWNER::'+member[0]+tail
  for index,arg in sorted(enumerate(args),key=lambda pair:len(pair[1]),reverse=True):
   signature=re.sub(r'(?<![A-Za-z0-9_])'+re.escape(arg)+r'(?![A-Za-z0-9_])','ARG'+str(index),signature)
  found.append((family,member[0],signature,len(args)))
 return found[0] if len(found)==1 else None

def folded_identity(symbol,names):
 key=template_member_key(symbol)
 if key is None:return None
 aliases=[n for n in names if n!=symbol and template_member_key(n)==key]
 if len(aliases)!=1:return None
 return {'kind':'folded_identity','compiled_name':symbol,'retail_name':aliases[0],'template':key[0],'member':key[1]}

def extra_candidates(checker,name):
 if compiler_local(name):return set()
 norm=lambda n:ANON.sub('?A0xHASH',n)
 if not hasattr(checker,'extra_name_index'):
  index={}
  for n,addresses in checker.names.items():index.setdefault(norm(n),set()).update(addresses)
  checker.extra_name_index=index
 exact=set(checker.extra_name_index.get(norm(name),()))
 # Another instantiation is a counterpart only when a verified retail reference already binds it.
 # Similar template families at other RVAs may have different layouts and code; do not guess a fold.
 try:index=checker.obj.index(name)
 except ValueError:index=None
 bound=checker.bindings.get(index)
 if not exact and bound in checker.rows:
  row=checker.rows[bound]
  if row['role'] in ('comdat','icf_fold') and folded_identity(name,row['accepted_names']):exact.add(bound)

 return {a for a in exact if checker.rows[a]['role'] in ('owned','comdat','icf_fold','thunk','import_thunk')}

def retained_sections(obj,kept):
 groups={};graph={};roots=set();notes=[]
 for sec,s in enumerate(obj.sections,1):
  root=obj.root(sec);groups.setdefault(root,[]).append(sec);graph.setdefault(root,set())
  if s['raw_size'] and not s['name'].startswith(('.debug','.drectve')) and not s['characteristics']&0x800: # IMAGE_SCN_LNK_REMOVE
   if not s['characteristics']&0x1000 or s['name'].startswith('.CRT'):roots.add(root)
 for name in kept:
  for index in obj.names.get(name,[]):
   if obj.symbols[index]['section']>0:roots.add(obj.root(obj.symbols[index]['section']))
 def local_sections(index,seen=None):
  seen=set() if seen is None else seen
  if index in seen:return set()
  seen.add(index);sym=obj.symbols[index];sec=sym['section']
  if sec>0:return {obj.root(sec)}
  out=set()
  if sec==0:
   for i in obj.names.get(sym['name'],[]):
    if obj.symbols[i]['section']>0:out.add(obj.root(obj.symbols[i]['section']))
   if index in obj.weak:out|=local_sections(obj.weak[index][0],seen)
  return out
 for sec,s in enumerate(obj.sections,1):
  if s['name']=='.drectve':
   text=obj.bytes((sec,0),s['raw_size']).decode('ascii',errors='replace')
   tokens=re.findall(r'(?:[^\s"]|"[^"]*")+',text)
   for token in tokens:
    option=token.lstrip('/-');key=option.split(':',1)[0].lower()
    if key in ('include','export','entry') and ':' in option:
     name=option.split(':',1)[1].strip('"').split(',')[0];name=name.split('=')[-1]
     for index in obj.names.get(name,[]):roots|=local_sections(index)
    elif key not in ('defaultlib','nodefaultlib','failifmismatch'):
     # Unknown linker directives may root otherwise unused symbols. Abstain rather than drop them.
     notes.append('unsupported linker directive '+token)
   continue
  if s['name'].startswith('.debug') or s['characteristics']&0x800:continue
  for off,kind,index in obj.relocs((sec,0),s['raw_size']):
   if kind!=0:graph[obj.root(sec)]|=local_sections(index)
 live=set(roots);pending=list(roots)
 while pending:
  for target in graph.get(pending.pop(),set()):
   if target not in live:live.add(target);pending.append(target)
 return live,notes

def selectable_copy(obj,sym,root,selection):
 positions={x['value'] for x in obj.symbols if x.get('section')==root and x.get('type',0)&32}
 return sym['section']==root and sym['value']==0 and positions=={0} and bool(obj.sections[root-1]['characteristics']&0x1000) and selection in (2,3,4,6)

def select_any_key(checker, index, target):
    """Evidence for a select-any definition and its unique mapped provider."""
    obj = checker.obj
    sym = obj.symbols[index]
    section = sym['section']
    if sym.get('storage') != 2 or obj.comdat.get(section) != 2:
        return None
    name = sym['name']
    row = checker.rows[target]
    owner = row.get('object')
    if (not owner or owner == 'unknown' or row.get('object_id', owner) != owner
            or row.get('membership_hypothesis') or row.get('role') not in ('owned', 'comdat')
            or row.get('name') != name or checker.names.get(name) != {target}
            or compiler_local(name) or ANON.search(name) or PLACEHOLDER.search(name)):
        return None
    if (obj.root(section) != section or not selectable_copy(obj, sym, section, 2)
            or sum(x.get('storage') == 2 and x.get('section') == section for x in obj.symbols) != 1):
        return None

    # LINK's first direct input wins. Archive extraction and unknown order give no evidence.
    unit = checker.unit or {}
    order = str(unit.get('link_index', ''))
    oid = unit.get('object_id')
    if (not oid or oid == 'unknown' or not order.isascii() or not order.isdecimal()
            or unit.get('library') or unit.get('contradictions')):
        return None
    if not hasattr(checker, '_select_any_object_ids'):
        checker._select_any_object_ids = Counter(o.get('object_id') for o in checker.map['objects'])
    if checker._select_any_object_ids[oid] != 1 or checker._select_any_object_ids[owner] != 1:
        return None
    return {'object': oid, 'owner': owner, 'link_index': int(order), 'rva': target, 'symbol': name}


def extra_blocker(records):
    return 'unexpected compiled code symbols: ' + ', '.join(
        r['symbol'] + ' (' + r['why'] + ')' for r in records)


def resolve_batch_extras(results, state_providers=()):
    """Join independent verdicts from one revision after cache lookup, without changing row credit."""
    providers = {}
    for result in results.values():
        if result.get('object_verified'):
            for key in result.get('select_any_providers', ()):
                identity = (key['owner'], key['rva'], key['symbol'])
                providers.setdefault(identity, []).append((result['tu'], key))

    for tu, key in state_providers:
        if tu not in results:
            identity = (key['owner'], key['rva'], key['symbol'])
            providers.setdefault(identity, []).append((tu, key))

    for result in results.values():
        rejected = result.get('rejected_extras', [])
        remaining = []
        for extra in rejected:
            candidate = extra.get('select_any_candidate')
            if candidate:
                identity = (candidate['owner'], candidate['rva'], candidate['symbol'])
                matches = providers.get(identity, [])
                if len(matches) == 1:
                    tu, witness = matches[0]
                    if witness['link_index'] < candidate['link_index']:
                        accepted = {k: v for k, v in extra.items()
                                    if k not in ('why', 'relocation_check', 'select_any_candidate')}
                        accepted.update(classification='extra_discarded_select_any', provider_tu=tu,
                                        provider=witness, discarded_link_index=candidate['link_index'], credited=False)
                        result['accepted_extras'].append(accepted)
                        continue
            remaining.append(extra)
        if len(remaining) == len(rejected):
            continue
        blockers = result['verification_blockers']
        blockers.remove(extra_blocker(rejected))
        if remaining:
            blockers.append(extra_blocker(remaining))
        blockers.sort()
        result['rejected_extras'] = remaining
        result['unexpected_symbols'] = [r['symbol'] for r in remaining]
        result['object_verified'] = result['source_completeness']['object_verified'] = not blockers


def fold_member(checker,index,name):
 """An extra that the verified walk bound, through retail's own operand (a vtable slot, a call), to an address where
 the linker folded identical bodies (map role icf_fold), and whose body and relocations equal retail's there: one more
 member of that fold. The map lists other names at the address, so this name stays unproven (recorded in the proof);
 a body that differs, any other role, or no binding leaves the extra rejected."""
 bound=checker.bindings.get(index)
 if compiler_local(name) or bound is None or bound not in checker.rows or checker.rows[bound]['role']!='icf_fold':return None
 return bound,checker.verify(index,bound,kind='fold-member')

PLAIN_MEMBER=re.compile(r'\?([A-Za-z_]\w*)((?:@[A-Za-z_]\w*)+)@@[A-Z]')
SPECIAL_MEMBER=re.compile(r'\?\?([01])([A-Za-z_]\w*(?:@[A-Za-z_]\w*)*)@@[A-Z]')
def plain_member(name):
 """('member', ('Outer','Inner')) for a plain out-of-line member '?member@Inner@Outer@@...'; None for templates,
 operators, compiler-local, anonymous or placeholder names (the rule abstains on those). Constructors and
 destructors ('??0Class@@', '??1Class@@') give ('()', scopes) and ('~', scopes)."""
 if not name or PLACEHOLDER.search(name) or ANON.search(name) or '?$' in name:return None
 m=SPECIAL_MEMBER.match(name)
 if m:return ('~' if m.group(1)=='1' else '()'),tuple(reversed(m.group(2).split('@')))
 m=PLAIN_MEMBER.match(name)
 if not m:return None
 return m.group(1),tuple(reversed(m.group(2)[1:].split('@')))

def whole_section(obj,sym,root):
 positions={x['value'] for x in obj.symbols if x.get('section')==root and x.get('type',0)&32}
 return sym['section']==root and sym['value']==0 and positions=={0} and bool(obj.sections[root-1]['characteristics']&0x1000)

def unit_scopes(checker):
 """The class scopes this translation unit's own map rows name (accepted names of rows of the unit's object)."""
 if not hasattr(checker,'_gen6_unit_scopes'):
  from identity_index import map_index
  oid=(checker.unit or {}).get('object_id');scopes=set()
  if oid and oid!='unknown':
   index=map_index(checker.map)['by_object']
   for row in index.get(oid,[])+index.get('retained:'+oid,[]):
    for n in row.get('accepted_names') or ():
     pm=plain_member(n)
     if pm:scopes.add(pm[1])
  checker._gen6_unit_scopes=scopes
 return checker._gen6_unit_scopes

def icf_member(checker,obj,index,name,sym,root,selection,candidates,verify=True):
 """UpdateModule::loadPostProcess example: an out-of-line member function (its own NODUPLICATES COMDAT,
 selection 1) whose name the map lists at a retail address where the linker folded identical bodies of DIFFERENT
 functions (role icf_fold): retail keeps one copy for all of them, so every other unit's definition is an ICF
 duplicate with no row of its own. Accepted (no credit, no VERIFIED cost) when (a) its body and relocations verify
 at that address, (b) the map row is an icf_fold row with a fold group, lists this name, and lists at least one other
 Class::member besides it, while no other accepted name there is another spelling of this same Class::member (a
 respelling would mean two definitions of one function), and (c) the address is not this unit's own row and this
 unit's own rows name the member's class, so the definition sits in its class's unit and not in a stranger's.
 Returns (target, check) or None when the rule does not apply (the caller keeps its refusal)."""
 if selection!=1 or not whole_section(obj,sym,root):return None
 pm=plain_member(name)
 if pm is None or len(candidates)!=1:return None
 target=next(iter(candidates));row=checker.rows.get(target) or {}
 if row.get('role')!='icf_fold' or not row.get('fold_group'):return None
 names=row.get('accepted_names') or ()
 if name not in names:return None
 others=[plain_member(n) for n in names if n!=name]
 if any(o==pm for o in others):return None
 if not any(o is not None and o!=pm for o in others):return None
 oid=(checker.unit or {}).get('object_id')
 if not oid or checker.object_of(row)==oid:return None
 if pm[1] not in unit_scopes(checker):return None
 return target,(checker.verify(index,target,kind='fold-member') if verify else None)

def _icf_relocation_key(obj,section,index):
 """A relocation target as /OPT:ICF compares it: a static symbol of the relocated section itself (a jump table's or
 a local branch's $L label) by its offset in that section; an external symbol (storage 2) by its name (one external
 name is one definition in the link); any other defined static symbol (storage 3, section > 0) by its exact section
 and offset. Weak externals (storage 105) and all other/absolute storage classes return None (fail closed)."""
 s=obj.symbols[index]
 st=s.get('storage');sec=s.get('section')
 if st==2:
  nm=s.get('name')
  return ('symbol',nm) if nm else None
 if st==3 and isinstance(sec,int) and sec>0:
  if sec==section:return ('self',s['value'])
  return ('static',sec,s['value'])
 return None

# Associative sections that never reach the image: VC7.1's CodeView records, which carry IMAGE_SCN_MEM_DISCARDABLE
# (0x02000000) or IMAGE_SCN_LNK_REMOVE (0x800). Any other associative section (an EH funclet, .xdata, a section that
# merely starts with ".debug") keeps the parent from being an image-invisible fold candidate.
ICF_DEBUG_SECTIONS=frozenset(('.debug$S','.debug$T','.debug$P','.debug$F'))
def _associative_descendants(obj,sec):
 """Every section whose associative chain leads to SEC (children, their children, ...)."""
 out=set();frontier={sec}
 while frontier:
  found={child for child,parent in obj.assoc.items() if parent in frontier and child not in out and child!=sec}
  out|=found;frontier=found
 return out
def _only_debug_descendants(obj,sec):
 for child in _associative_descendants(obj,sec):
  s=obj.sections[child-1]
  if s['name'] not in ICF_DEBUG_SECTIONS or not s['characteristics']&(0x02000000|0x800):return False
 return True

def icf_identical(obj,a,b):
 """True when the compiled symbols A and B (object indices) are each the only function of a whole section with no
 associative sections but discardable CodeView records anywhere in their associative trees (ICF_DEBUG_SECTIONS, which
 never reach the image; an EH funclet, .xdata or any other section refuses), and
 those two sections are what /OPT:ICF folds: equal characteristics, equal raw bytes
 (relocated fields hold their addends), and the same relocations at the same offsets, each of the same type and with
 the same target (_icf_relocation_key: a target inside the section itself by its offset there, an external by name, any
 other static by its exact section and offset)."""
 sa,sb=obj.symbols[a]['section'],obj.symbols[b]['section']
 if sa<=0 or sb<=0 or sa==sb:return False
 for idx,sec in ((a,sa),(b,sb)):
  if obj.root(sec)!=sec or not whole_section(obj,obj.symbols[idx],sec):return False
  if not _only_debug_descendants(obj,sec):return False
 x,y=obj.sections[sa-1],obj.sections[sb-1]
 if x['name']!=y['name'] or x['characteristics']!=y['characteristics'] or x['raw_size']!=y['raw_size'] or not x['raw_size']:return False
 if obj.bytes((sa,0),x['raw_size'])!=obj.bytes((sb,0),y['raw_size']):return False
 ra=[(o,k,_icf_relocation_key(obj,sa,i)) for o,k,i in obj.relocs((sa,0),x['raw_size'])]
 rb=[(o,k,_icf_relocation_key(obj,sb,i)) for o,k,i in obj.relocs((sb,0),y['raw_size'])]
 if any(t is None for _,_,t in ra) or any(t is None for _,_,t in rb):return False
 return sorted(ra)==sorted(rb)

def icf_sibling(checker,obj,index,name,sym,root,selection,candidates):
 """hcanim.cpp: two different functions of one unit, add_channel(TimeCodedMotionChannelClass *) and
 add_channel(AdaptiveDeltaMotionChannelClass *), each its own NODUPLICATES COMDAT, whose bodies are identical; the
 linker's /OPT:ICF kept one copy for both (map role icf_fold). This unit's emitted row at that address already pairs
 one of them; the other is an extra with no row of its own. It is accepted (no credit) only when every link holds:
 (a) it is an external plain member (not a template, operator, compiler-local, anonymous or placeholder name), the
 one function of a whole NODUPLICATES section; (b) its one map candidate is an icf_fold row with a fold group, in this
 unit's own object, that lists this exact name (the ledger records the fold); (c) this unit's finalized
 verdict pairs that row with a different compiled symbol the row also lists as a proven MATCH (equal bytes AND a
 relocation walk that ended MATCH: checker.proven_paired, set by the judge after every row's walk; a byte-only pairing
 does not count), that sibling holds a hard binding to the address, and the two compiled sections are ICF-identical
 (icf_identical); (d) a proven walk of this unit holds a hard (never soft) binding of this symbol to that address, so
 retail's own operands send this unit's references to the folded copy; and (e) its body and relocations verify at that
 address as an ordinary code target. Returns (target, check) or None when any link is missing (the caller keeps its
 refusal)."""
 if selection!=1 or sym.get('storage')!=2 or not whole_section(obj,sym,root):return None
 if compiler_local(name) or plain_member(name) is None:return None
 if len(candidates)!=1:return None
 target=next(iter(candidates));row=checker.rows.get(target) or {}
 if row.get('role')!='icf_fold' or not row.get('fold_group'):return None
 names=row.get('accepted_names') or ()
 if name not in names:return None
 oid=(checker.unit or {}).get('object_id')
 if not oid or oid=='unknown' or checker.object_of(row)!=oid:return None
 # Only the finalized proven pairing counts; a missing attribute (no finalized verdict) refuses.
 sibling=(getattr(checker,'proven_paired',None) or {}).get(target)
 if not sibling or sibling==name or sibling not in names:return None
 if (getattr(checker,'paired',None) or {}).get(target)!=sibling:return None
 try:other=obj.index(sibling)
 except ValueError:return None
 if obj.comdat.get(obj.symbols[other]['section'])!=1 or not icf_identical(obj,index,other):return None
 soft=getattr(checker,'soft',None)
 if soft is None:return None
 if checker.bindings.get(other)!=target or other in soft:return None
 if checker.bindings.get(index)!=target or index in soft:return None
 check=checker.verify(index,target)
 # verify() may have touched bindings; the sibling and this symbol must still be hard-bound to the fold.
 if index in checker.soft or other in checker.soft or checker.bindings.get(other)!=target:return None
 if checker.bindings.get(index)!=target:return None
 return target,check

def _codegen_profile(source_text):
 """(eff_opt, eff_arch, eff_tune, extra_codegen) from a TU's // cl* lines relative to BASE (-O1 -arch:SSE -G7)."""
 if not source_text:return ('-o1','-arch:sse','-g7',False)
 x87=re.search(r'^// cl-arch:[ \t]+x87[ \t]*$',source_text,re.M) is not None
 upstream=re.search(r'^// cl-profile:[ \t]+upstream[ \t]*$',source_text,re.M) is not None
 eff_opt='-o1';eff_arch='x87' if x87 else '-arch:sse';eff_tune='-g7';extra=upstream
 for line in source_text.splitlines():
  if not line.startswith('// cl:'):continue
  for tok in line[6:].split():
   low=(('-'+tok[1:]) if tok.startswith('/') else tok).lower()
   if low in ('-o1','-o2','-od','-ox','-os','-ot','-og'):eff_opt=low
   elif low.startswith('-arch:'):eff_arch=low
   elif low in ('-g3','-g4','-g5','-g6','-g7'):eff_tune=low
   elif low in ('-ob0','-ob2','-oi','-oy','-oy-'):extra=True
 return (eff_opt,eff_arch,eff_tune,extra)

def _unit_min_rva(unit,rows):
 ranges=(unit or {}).get('text_ranges') or ''
 los=[int(p.split('-',1)[0],16) for p in ranges.split(';') if '-' in p]
 if los:return min(los)
 oid=(unit or {}).get('object_id')
 if oid:
  own=[a for a,r in rows.items() if (r.get('object') or r.get('object_id'))==oid and r.get('section','.text')=='.text']
  if own:return min(own)
 return None

def unreferenced_profile_mismatch(checker,obj,index,name,sym,root,selection,target,live,notes):
 """An unreferenced external SELECT_ANY COMDAT whose unique retail copy sits strictly earlier in another object
 compiled under a different optimization/codegen profile (Issue #1747: e.g. an /O2 unit inlining DXWrapper::Convert_Color
 or Vector3::Normalize whose retail copy comes from an earlier /O1 unit). Because nothing in this unit references the
 COMDAT and retail kept the earlier object's copy, the linker discards this unit's copy. Only applies when this unit
 overrides the default -O1/-arch:SSE/-G7 codegen profile and the owner's map flag_profile does not contradict a profile
 difference (for a pure /O2 override, the owner must not be align=A)."""
 if notes or root in live:return None
 if sym.get('storage')!=2 or selection!=2 or obj.root(sym['section'])!=sym['section']:return None
 if not selectable_copy(obj,sym,root,2):return None
 if sum(x.get('storage')==2 and x.get('section')==root for x in obj.symbols)!=1:return None
 if compiler_local(name) or ANON.search(name) or PLACEHOLDER.search(name):return None
 row=checker.rows.get(target) or {}
 if row.get('role') not in ('owned','comdat'):return None
 accepted_names=row.get('accepted_names') or ([row['name']] if row.get('name') else ())
 if name not in accepted_names:return None
 owner=(row.get('object') or row.get('object_id') or 'unknown').split(':')[-1]
 if not owner or owner=='unknown' or not checker.kept_elsewhere(index,target):return None
 unit_min=_unit_min_rva(checker.unit,checker.rows)
 if unit_min is None or target>=unit_min:return None
 eff_opt,eff_arch,eff_tune,extra=_codegen_profile(getattr(checker,'source_text',''))
 if eff_opt=='-o1' and eff_arch=='-arch:sse' and eff_tune=='-g7' and not extra:return None
 if not hasattr(checker,'_objects_by_id'):
  checker._objects_by_id={o.get('object_id'):o for o in checker.map.get('objects',()) if o.get('object_id')}
 owner_unit=checker._objects_by_id.get(owner) or {}
 owner_fields=dict(x.split('=',1) for x in (owner_unit.get('flag_profile') or '').split(';') if '=' in x)
 if eff_opt in ('-o2','-ox','-ot','-og') and eff_arch=='-arch:sse' and eff_tune=='-g7' and not extra:
  if owner_fields.get('align')=='A':return None
 return {'owner_object':owner,'unit_profile':eff_opt,'owner_flag_profile':owner_unit.get('flag_profile') or ''}

NO_IDENTITY='extra is reachable from kept code/data, an associative parent or a linker root; no retail identity'
def classify_extras(checker,kept,extras):
 """order-independent. A pass that accepts an extra may bind (through its verified walk) another extra's
 retail address; extras rejected only for lacking a retail identity are classified again until nothing changes."""
 accepted,rejected=_classify_extras_once(checker,kept,extras)
 while True:
  retry=[r['symbol'] for r in rejected if r.get('why')==NO_IDENTITY]
  if not retry:return accepted,rejected
  more,still=_classify_extras_once(checker,kept,retry)
  if not more:return accepted,rejected
  accepted=accepted+more;rejected=[r for r in rejected if r.get('why')!=NO_IDENTITY]+still

def _classify_extras_once(checker,kept,extras):
 obj=checker.obj;live,notes=retained_sections(obj,kept);accepted=[];rejected=[]
 for name in extras:
  record={'symbol':name}
  try:
   index=obj.index(name);sym=obj.symbols[index];root=obj.root(sym['section']);selection=obj.comdat.get(root,0)
   record.update(section=sym['section'],comdat_selection=selection,referenced_by_kept=root in live)
   candidates=extra_candidates(checker,name)
   if candidates:
    # A known counterpart which differs must never slip through the unreferenced case.
    if not selectable_copy(obj,sym,root,selection):
     member=icf_member(checker,obj,index,name,sym,root,selection,candidates)
     classification='extra_icf_member'
     if member is None:
      member=icf_sibling(checker,obj,index,name,sym,root,selection,candidates);classification='extra_icf_sibling'
     if member is None:raise ValueError('retail duplicate is not a selectable COMDAT copy')
     target,check=member
     record.update(retail_rva='0x%08X'%target,retail_names=checker.rows[target]['accepted_names'],relocation_check=check)
     if check['status']!='MATCH':raise ValueError('ICF fold member at 0x%X but %s: %s'%(target,check['status'],check.get('why','')))
     if classification=='extra_icf_sibling':record.update(icf_sibling_of=checker.proven_paired[target],credited=False)
     record['classification']=classification;accepted.append(record);continue
    bound=checker.bindings.get(index)
    if bound is not None:candidates&={bound}
    if len(candidates)!=1:raise ValueError('retail duplicate identity has multiple/contradictory locations')
    target=next(iter(candidates));check=checker.verify(index,target)
    record.update(retail_rva='0x%08X'%target,retail_names=checker.rows[target]['accepted_names'],relocation_check=check)
    if check['status']!='MATCH':
     unreferenced=unreferenced_profile_mismatch(checker,obj,index,name,sym,root,selection,target,live,notes)
     if unreferenced is not None:
      record.pop('relocation_check',None)
      record.update(classification='extra_unreferenced_kept_elsewhere',credited=False,**unreferenced)
      accepted.append(record);continue
     key=select_any_key(checker,index,target)
     if key and key['owner']!=key['object'] and checker.kept_elsewhere(index,target):
      record['select_any_candidate']=key
     raise ValueError('retail duplicate '+check['status']+': '+check.get('why',''))
    record['classification']='extra_duplicate';accepted.append(record);continue
   member=fold_member(checker,index,name)
   if member is not None:
    target,check=member
    if not selectable_copy(obj,sym,root,selection):
     if icf_member(checker,obj,index,name,sym,root,selection,{target},verify=False) is None:raise ValueError('fold member is not a selectable COMDAT copy')
    record.update(retail_rva='0x%08X'%target,retail_names=checker.rows[target]['accepted_names'],relocation_check=check)
    if check['status']!='MATCH':raise ValueError('bound to fold 0x%X but %s: %s'%(target,check['status'],check.get('why','')))
    record['classification']='extra_fold_member';accepted.append(record);continue
   if notes:raise ValueError('; '.join(notes))
   if root in live:raise ValueError(NO_IDENTITY)
   if not obj.sections[root-1]['characteristics']&0x1000 or selection not in (1,2,3,4,6):
    raise ValueError('extra has no independently discardable COMDAT section')
   record['classification']='extra_unreferenced';accepted.append(record)
  except (ValueError,KeyError,IndexError,struct.error) as exc:
   record.update(classification='extra_rejected',why=str(exc));rejected.append(record)
 return accepted,rejected


# ---------------------------------------------------------------------------------------- linker directives & select-any
# Every .drectve token of a compiled object is audited, whether or not the judge needs the linked image. Allowed:
# library selection, a retail export, and the /INCLUDE: the compiler writes for a template static it initializes.
from binary_model import parse_object, drectve_tokens, SCN_LNK_COMDAT, SCN_CODE, CLS_EXTERNAL, CLS_STATIC
TEMPLATE_SCOPED = re.compile(r'^\?[A-Za-z_$][\w$]*@(?:[A-Za-z_$][\w$]*@)*\?\$')
STORAGE_CODE = re.compile(r'@@[0-5]')
LOCAL_STATIC = re.compile(r'@\?\d+\?\?')
# Compiler metadata: vtables, vbtables, RTTI, string literals, FP constants, and the C++ EH throw descriptors
# (__TI throw info, __CTA catchable-type arrays, __CT catchable types) every `throw` writes.
METADATA_PREFIXES = ('??_7', '??_8', '??_R', '??_C@', '__real@', '__xmm@', '__TI', '__CTA', '__CT??_R0')
LIBRARY_DIRECTIVES = ('defaultlib', 'nodefaultlib', 'failifmismatch')
# An in-class initialized static const integral or enum member (`static const UnsignedInt N = 3;`): VC7.1 emits its
# storage as a select-any data COMDAT in every unit that uses its address.
STATIC_CONST_MEMBER = re.compile(r'^\?[A-Za-z_$][\w$]*@(?:[^@]+@)+@[0-2](?:[C-K]|_[JKN]|W4(?:[A-Za-z_$][\w$]*@)+@)B$')


def template_scoped(name):
    """A static data member whose scope qualifier is a class template (`?s@?$Foo@H@@2HA`), never a variable whose
    type merely mentions a template (`?g_w@@3U?$W@H@@A`)."""
    return bool(TEMPLATE_SCOPED.match(name)) and bool(STORAGE_CODE.search(name))


def template_static(coff, name):
    """NAME is a template-scoped static defined in COFF whose initializer is an associative (selection 5)
    .CRT$XCU section of the static's own section: the /INCLUDE: the compiler writes for it."""
    if not template_scoped(name):
        return False
    for idx in coff.order:
        sym = coff.symbols[idx]
        if sym.name == name and sym.section > 0 and sym.cls == CLS_EXTERNAL:
            if any(s.name == '.CRT$XCU' and s.selection == 5 and s.associated == sym.section for s in coff.sections):
                return True
    return False


def export_name(spec):
    """The exported name of an /EXPORT: operand (`name[=internal][,@ordinal][,NONAME][,DATA|PRIVATE]`), or None
    for an alias that exports one name under another."""
    spec = spec.strip('"')
    name = spec.split(',', 1)[0].strip('"')
    if '=' in name:
        public, _, internal = name.partition('=')
        return public if public == internal else None
    return name or None


def drectve_findings(coff, retail_exports):
    """Linker directive tokens outside policy, one per occurrence."""
    out = []
    for s in coff.sections:
        if s.name != '.drectve':
            continue
        for token in drectve_tokens(s.raw):
            if token[:1] not in '/-':
                out.append(token)
                continue
            key, colon, value = token[1:].partition(':')
            key = key.lower()
            if key in LIBRARY_DIRECTIVES:
                continue
            if key == 'export' and colon and export_name(value) in retail_exports:
                continue
            if key == 'include' and colon and template_static(coff, value.strip('"')):
                continue
            out.append(token)
    return out


def select_any_data_allowed(sym):
    name = sym.name
    return (sym.cls == CLS_STATIC or bool(LOCAL_STATIC.search(name)) or name.startswith('??_B')
            or template_scoped(name) or name.startswith(METADATA_PREFIXES) or bool(STATIC_CONST_MEMBER.match(name)))


def select_any_data_findings(coff):
    """Symbols defined in a data (non-code) IMAGE_COMDAT_SELECT_ANY section that VC7.1 writes only for
    __declspec(selectany) source: everything but statics, function-local statics and their guards, template
    statics and compiler metadata."""
    out = []
    for idx in coff.order:
        sym = coff.symbols[idx]
        if sym.section <= 0 or sym.section > len(coff.sections):
            continue
        s = coff.sections[sym.section - 1]
        if not s.characteristics & SCN_LNK_COMDAT or s.characteristics & SCN_CODE or s.selection != 2:
            continue
        if sym.name == s.name and sym.aux_count:
            continue
        if not select_any_data_allowed(sym):
            out.append(sym.name)
    return out


def object_findings(data, retail_exports):
    """(gate phrase, semantic key) per object-policy occurrence in one compiled object's bytes."""
    coff = parse_object(data)
    found = [('banned construct', ('drectve', token)) for token in drectve_findings(coff, retail_exports)]
    found += [('banned construct', ('select-any data', name)) for name in select_any_data_findings(coff)]
    return found
