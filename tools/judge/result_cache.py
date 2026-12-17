"""Dependency-keyed verifier results. Git blobs bind committed inputs; SHA256 binds read content.
An index key only finds candidates. Every actual dependency and include namespace is checked before use.
The cache contains compiler artifacts and decisions under a specific checker/toolchain/retail identity.
Schema 2: the repo's file list no longer keys a request. Each entry records the include-name scope that can change
the compiler's include resolution (the folded basenames of every file the compile read, plus every symlink and
submodule) and is valid only while the tree's entries under those names are unchanged. A compile error, a computed
#include or an 8.3 (~) spelling keeps the whole file list as its scope.
"""
import os,re,sys,json,hashlib,subprocess,tempfile,shutil,time
from pathlib import Path
_RUNNER_MODULES=str(Path(__file__).resolve().parent/'runner-tools')
if _RUNNER_MODULES not in sys.path:sys.path.append(_RUNNER_MODULES)
import portable_lock
SCHEMA=2
VOLATILE=re.compile(rb'\b__(?:DATE|TIME|TIMESTAMP)__\b|^\s*#\s*import\b',re.M)
H=lambda value:hashlib.sha256(value).hexdigest()
def encoded(value):return json.dumps(value,sort_keys=True,separators=(',',':')).encode()
def digest_file(path):
 with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def blob_id(payload):return hashlib.sha1(b'blob '+str(len(payload)).encode()+b'\0'+payload).hexdigest()
def atomic_json(path,value):
 path.parent.mkdir(parents=True,exist_ok=True)
 fd,name=tempfile.mkstemp(prefix=path.name+'.',dir=path.parent)
 try:
  with os.fdopen(fd,'wb') as stream:stream.write(encoded(value))
  os.replace(name,path)
 finally:
  if os.path.exists(name):os.unlink(name)

import stat as _stat

NAMESPACE_BOUND=50000
def _walk(root,budget):
 """One root's part of the include-resolution graph and the number of names in it (ValueError past BUDGET)."""
 root=Path(root);items=[];visited=set();count=0
 root_str=str(root);root_res=str(root.resolve())
 try:
  root_is_dir=root.is_dir()
 except OSError:
  root_is_dir=False
 if root_is_dir:
  stack=[(root_str,'')]
  while stack:
   base,prefix=stack.pop()
   st_base=os.stat(base);identity=(st_base.st_dev,st_base.st_ino)
   if identity in visited:continue
   visited.add(identity)
   entries=[]
   with os.scandir(base) as it:
    for e in it:
     entries.append((e.name,e))
   entries.sort(key=lambda pair:pair[0])
   subdirs=[]
   for name,e in entries:
    rel=f'{prefix}/{name}' if prefix else name
    count+=1
    if count>budget:raise ValueError('include namespace exceeds cache bound')
    if e.is_symlink():
     items.append((rel,'link',os.readlink(e.path)))
     if e.is_dir(follow_symlinks=True):
      subdirs.append((e.path,rel))
    else:
     st=e.stat(follow_symlinks=False)
     if _stat.S_ISDIR(st.st_mode):
      items.append((rel,'dir',st.st_mode&0o777))
      subdirs.append((e.path,rel))
     else:
      items.append((rel,'file',st.st_mode&0o777))
   # Match os.walk(topdown=True) sorted-dirs depth-first traversal order exactly.
   for sub in reversed(subdirs):
    stack.append(sub)
 return (root_str,root_res,'dir' if root_is_dir else 'missing',items),count

def _combine(parts):
 if sum(n for _e,n in parts)>NAMESPACE_BOUND:raise ValueError('include namespace exceeds cache bound')
 return H(encoded([e for e,_n in parts]))

def namespace(roots):
 """Include-resolution graph: names, permissions and symlink targets, following directory links once. Always walks."""
 parts=[];left=NAMESPACE_BOUND
 for root in roots:
  entry,n=_walk(root,left);parts.append((entry,n));left-=n
 return _combine(parts)

# Per-process memo of each root's walk. A run's compiler/include contexts (one per settings
# group) and cache lookups share one walk per root instead of one per group. judge.py calls forget_namespaces() after the
# run's last lookup, so its end-of-run recheck walks every root afresh (once, shared by the groups) and recomputes every
# environment a hit rests on from scratch. Stores always walk. remembered_namespace(roots) == namespace(roots) whenever
# no root changed since its walk.
_NAMESPACE_MEMO={}
def remembered_namespace(roots):
 parts=[]
 for root in roots:
  key=str(root)
  if key not in _NAMESPACE_MEMO:_NAMESPACE_MEMO[key]=_walk(root,NAMESPACE_BOUND)
  parts.append(_NAMESPACE_MEMO[key])
 return _combine(parts)
def forget_namespaces():_NAMESPACE_MEMO.clear()

def fold_name(name):
 # Wine resolves names case-insensitively and Windows drops trailing dots and spaces.
 return name.casefold().rstrip(' .')

INCLUDE_LINE=re.compile(rb'^[ \t]*#[ \t]*include\b[ \t]*(.*)$',re.M)
def literal_includes_only(contents):
 """True when every #include in the compiler inputs names a literal path without an 8.3 short-name spelling."""
 for text in contents:
  for before,after in [(b'??=',b'#'),(b'%:',b'#')]:text=text.replace(before,after)
  text=re.sub(rb'\\\r?\n',b'',text)
  for operand in INCLUDE_LINE.findall(text):
   operand=operand.strip()
   match=re.match(rb'"([^"]*)"|<([^>]*)>',operand)
   if not match:return False
   if b'~' in (match.group(1) if match.group(1) is not None else match.group(2)):return False
 return True

_COMMENT_OR_STR=re.compile(rb'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|/\*[\s\S]*?\*/|//[^\n]*')
_DEFINE_LINE=re.compile(rb'^[ \t]*#[ \t]*define[ \t]+([A-Za-z_][A-Za-z_0-9]*)(\([^)\n]*\))?(.*)$')
_PP_TOK=re.compile(rb'##|[A-Za-z_][A-Za-z_0-9]*|[0-9]+|\S')
_IDENT_OR_NUM=re.compile(rb'^[A-Za-z_0-9]+$')
_CLOCK_WORDS=(b'__DATE__',b'__TIME__',b'__TIMESTAMP__')

def _dp_volatile_paste(text):
 tokens=set(re.findall(rb'[A-Za-z_][A-Za-z_0-9]*',text))
 for word in _CLOCK_WORDS:
  reachable={0}
  for start in range(len(word)):
   if start not in reachable:continue
   for end in range(start+1,len(word)+1):
    if word[start:end] in tokens:reachable.add(end)
  if len(word) in reachable:return 'token paste can construct an implicit clock builtin'
 return None

def _strip_comments_and_strings(text):
 def repl(m):
  tok=m.group(0)
  # ISO C++98 Phase 3: block comments (including multi-line) become a single space before directive splitting.
  if tok.startswith(b'/*'):return b' '
  if tok.startswith(b'//'):return b''
  return b' "" '
 return _COMMENT_OR_STR.sub(repl,text)

def _chain_can_match_name(name, params, chain, *, allow_split):
 """True if CHAIN (or its parameter-split sub-chains when ALLOW_SPLIT is True) has
 fixed literals appearing in order inside NAME."""
 m_len=len(chain)
 slices=([chain] if (not allow_split or not params) else
         [chain[a:b+1] for a in range(m_len) for b in range(a+1,m_len)
          if (a==0 or chain[a] in params) and (b==m_len-1 or chain[b] in params)])
 for sub in slices:
  if any(not _IDENT_OR_NUM.match(t) for t in sub):continue
  lits=[t for t in sub if t not in params]
  if not lits:return True
  pos=0;ok=True
  for lit in lits:
   idx=name.find(lit,pos)
   if idx<0:ok=False;break
   pos=idx+len(lit)
  if ok:return True
 return False

def _direct_single_token_args(stripped, lines, non_def, macro_name, param_list, define_lines):
 """If MACRO_NAME is never referenced inside any other #define body and every occurrence
 outside #define MACRO_NAME is a direct call MACRO_NAME(id1, ..., idk) with plain single-token
 args, return per-param sets of concrete unexpanded argument tokens (ISO C++98 16.3.1). Else None."""
 pat_word=re.compile(rb'\b'+re.escape(macro_name)+rb'\b')
 for idx in define_lines:
  line=lines[idx]
  m=_DEFINE_LINE.match(line)
  if m and m.group(1)==macro_name:continue
  if pat_word.search(line):return None
 arity=len(param_list)
 per_param=[set() for _ in range(arity)]
 n=len(non_def)
 for match in pat_word.finditer(non_def):
  pos=match.end()
  while pos<n and non_def[pos:pos+1] in (b' ',b'\t',b'\r',b'\n'):pos+=1
  if pos>=n or non_def[pos:pos+1]!=b'(':return None
  pos+=1;depth=1;start=pos
  while pos<n and depth>0:
   ch=non_def[pos:pos+1]
   if ch==b'(':return None  # nested call/expr in arg: fail closed
   if ch==b')':depth-=1
   pos+=1
  if depth!=0:return None
  raw_args=non_def[start:pos-1].split(b',')
  if len(raw_args)!=arity:return None
  for k,raw_arg in enumerate(raw_args):
   tok=raw_arg.strip()
   if tok and not _IDENT_OR_NUM.match(tok):return None
   per_param[k].add(tok)
 return per_param

def _paste_can_form_clock(text):
 stripped=_strip_comments_and_strings(text)
 if b'/*' in stripped:return _dp_volatile_paste(text)
 if b'##' not in stripped:return None
 lines=stripped.splitlines()
 define_lines={idx for idx,line in enumerate(lines) if _DEFINE_LINE.match(line)}
 non_def=b'\n'.join(b'' if idx in define_lines else line for idx,line in enumerate(lines))
 chains=[]
 macro_params={}
 for line in lines:
  if b'##' not in line:continue
  m=_DEFINE_LINE.match(line)
  if not m:return _dp_volatile_paste(text)
  macro_name=m.group(1)
  raw_params=m.group(2)
  param_list=[];params=set()
  if raw_params is not None:
   inner=raw_params[1:-1].strip()
   if b'...' in inner:return _dp_volatile_paste(text)
   if inner:
    for p in inner.split(b','):
     p=p.strip()
     if not re.fullmatch(rb'[A-Za-z_][A-Za-z_0-9]*',p):return _dp_volatile_paste(text)
     param_list.append(p);params.add(p)
  if macro_name in macro_params and macro_params[macro_name]!=tuple(param_list):
   macro_params[macro_name]=None  # redefined with different arity: treat as general
  else:
   macro_params.setdefault(macro_name,tuple(param_list))
  toks=_PP_TOK.findall(m.group(3))
  i=0;n=len(toks)
  while i<n:
   if toks[i]==b'##':
    # Leading or malformed ## fails closed.
    return _dp_volatile_paste(text)
   if i+1<n and toks[i+1]==b'##':
    chain=[toks[i]]
    i+=1
    while i<n and toks[i]==b'##':
     if i+1>=n or toks[i+1]==b'##':return _dp_volatile_paste(text)
     chain.append(toks[i+1]);i+=2
    # VC++ 7.1 permits pasting an identifier onto a punctuator (e.g. `__##x##[` with `M(TIME__)`)
    # by dropping the invalid paste and emitting separate tokens. Split every ## chain at
    # non-identifier/number tokens into maximal contiguous identifier/number runs (len >= 2).
    run=[]
    for tok in chain:
     if _IDENT_OR_NUM.match(tok):
      run.append(tok)
     else:
      if len(run)>=2:chains.append((macro_name,tuple(param_list),params,run))
      run=[]
    if len(run)>=2:chains.append((macro_name,tuple(param_list),params,run))
   else:i+=1
 # Least fixed point: classify every ## macro as dead (0 calls, unsynthesizable),
 # direct single-token-only (concrete finite arg sets), or general (may receive multi-token
 # args, be called inside #define, or be synthesized by any live ## macro).
 direct_args={}
 general_macros=set()
 live_macros=set()
 for mname,plist in macro_params.items():
  if not plist:
   # Object-like macro with ##: active whenever its name appears outside its own #define.
   if re.search(rb'\b'+re.escape(mname)+rb'\b',non_def) or any(
       re.search(rb'\b'+re.escape(mname)+rb'\b',lines[idx]) and (_DEFINE_LINE.match(lines[idx]).group(1)!=mname)
       for idx in define_lines):
    general_macros.add(mname);live_macros.add(mname)
  else:
   res=_direct_single_token_args(stripped,lines,non_def,mname,plist,define_lines)
   if res is None:
    general_macros.add(mname);live_macros.add(mname)
   else:
    direct_args[mname]=res
    if any(res):live_macros.add(mname)
 changed=True
 while changed:
  changed=False
  for src_name,_pl,params,chain in chains:
   if src_name not in live_macros:continue
   allow_split=src_name in general_macros
   for target in macro_params:
    if target in general_macros:continue
    if _chain_can_match_name(target,params,chain,allow_split=allow_split):
     general_macros.add(target);live_macros.add(target);direct_args.pop(target,None);changed=True
 # Filter live chains (and parameter-split sub-chains for general macros) that can contribute to clock builtins.
 relevant=[]
 for macro_name,param_list,params,chain in chains:
  if macro_name not in live_macros:continue
  if any(t==b'__VA_ARGS__' for t in chain):return _dp_volatile_paste(text)
  param_domains=None
  if param_list and macro_name not in general_macros and macro_name in direct_args:
   concrete=direct_args[macro_name]
   param_domains={p:concrete[k] for k,p in enumerate(param_list)}
  # When a macro is NOT proven single-token-only (param_domains is None), a multi-token argument
  # like P(TIME__ + z) or M(TIME__[7] <) splits `pre ## x ## suf` into separate pastes.
  # Check _IDENT_OR_NUM per sub-chain (not on the whole chain) so trailing punctuation like `<`
  # never hides a valid identifier sub-chain such as `__ ## x`.
  if param_domains is not None or not params:
   slices=[chain]
  else:
   m_len=len(chain)
   slices=[chain[a:b+1] for a in range(m_len) for b in range(a+1,m_len)
           if (a==0 or chain[a] in params) and (b==m_len-1 or chain[b] in params)]
  for sub in slices:
   if any(not _IDENT_OR_NUM.match(t) for t in sub):continue
   lits=[t for t in sub if t not in params]
   if not lits:
    return _dp_volatile_paste(text)
   matches_any=False
   for word in _CLOCK_WORDS:
    pos=0;ok=True
    for lit in lits:
     idx=word.find(lit,pos)
     if idx<0:ok=False;break
     pos=idx+len(lit)
    if ok:matches_any=True;break
   if not matches_any:continue
   pattern=tuple((None,None if param_domains is None else frozenset(param_domains[t])) if t in params else (t,None) for t in sub)
   if pattern not in relevant:relevant.append(pattern)
 if not relevant:return None
 base_tokens=set(re.findall(rb'[A-Za-z_0-9]+',stripped))|{b''}
 for word in _CLOCK_WORDS:
  L=len(word)
  subs={word[a:b] for a in range(L+1) for b in range(a,L+1)}
  reachable=(base_tokens&subs)|{b''}
  changed=True
  while changed:
   changed=False
   for pattern in relevant:
    for a in range(L+1):
     positions={a}
     for elem,domain in pattern:
      nxt=set()
      if elem is not None:
       elen=len(elem)
       for p in positions:
        if word.startswith(elem,p):nxt.add(p+elen)
      else:
       allowed=reachable if domain is None else (domain&subs)
       for p in positions:
        for q in range(p,L+1):
         if word[p:q] in allowed:nxt.add(q)
      positions=nxt
      if not positions:break
     for b in positions:
      sub=word[a:b]
      if sub not in reachable:
       reachable.add(sub);changed=True
  if word in reachable:return 'token paste can construct an implicit clock builtin'
 return None

def volatile_reason(contents):
 """Fail closed on implicit clocks, including line splicing and token-pasted builtin names."""
 text=b'\n'.join(contents)
 if b'\0' in text:return 'unsupported NUL/UTF16 compiler input'
 for before,after in [(b'??=',b'#'),(b'??/',b'\\'),(b'%:%:',b'##'),(b'%:',b'#')]:text=text.replace(before,after)
 text=re.sub(rb'\\\r?\n',b'',text)
 def universal(match):
  value=int(match[1],16)
  return bytes([value]) if value<128 else match[0]
 text=re.sub(rb'\\u([0-9A-Fa-f]{4})',universal,text)
 if VOLATILE.search(text):return 'volatile builtin or #import in compiler inputs'
 if b'##' in text:
  return _paste_can_form_clock(text)
 return None

CANONICAL_CONFIG=('config/map.json','config/header_manifest.json','config/symbols.json')

def resolve_git_treeish(bare,revision):
 """Resolve a commit, tag, or raw tree OID (for synthetic dirty trees) safely."""
 sha=subprocess.check_output(['git','--git-dir',str(bare),'rev-parse','--verify','--end-of-options',revision],text=True).strip()
 kind=subprocess.check_output(['git','--git-dir',str(bare),'cat-file','-t',sha],text=True).strip()
 if kind=='tag':
  sha=subprocess.check_output(['git','--git-dir',str(bare),'rev-parse','--verify','--end-of-options',sha+'^{commit}'],text=True).strip()
  kind='commit'
 if kind not in ('commit','tree'):
  raise ValueError('expected a Git commit or tree, got '+kind)
 return sha

class GitInputs:
 def __init__(self,bare,revision):
  self.bare=str(bare);self.sha=resolve_git_treeish(self.bare,revision)
  raw=subprocess.check_output(['git','--git-dir',self.bare,'ls-tree','-rz','--full-tree',self.sha]);self.tree={}
  for item in raw.split(b'\0'):
   if not item:continue
   meta,path=item.split(b'\t',1);mode,kind,oid=meta.decode().split();self.tree[path.decode('utf-8','surrogateescape')]=(mode,oid)
  self._namespace=None;self._bytes={};self._by_name=None
  self._config_controls={p:v for p,v in self.tree.items() if p.startswith('config/')}
 @property
 def namespace(self):
  if self._namespace is None:
   names=[(p,m,oid if m=='120000' else '') for p,(m,oid) in sorted(self.tree.items())]
   self._namespace=H(encoded(names))
  return self._namespace
 def scoped_namespace(self,basenames):
  """Digest of the tree entries that could change resolution of includes with these folded basenames."""
  if basenames is None:return self.namespace
  if self._by_name is None:
   index={}
   for p,(m,oid) in self.tree.items():
    key='\0link' if m in ('120000','160000') else fold_name(p.rsplit('/',1)[-1])
    index.setdefault(key,[]).append((p,m,oid if m in ('120000','160000') else ''))
   self._by_name=index
  items=sorted(x for name in {'\0link',*basenames} for x in self._by_name.get(name,()))
  return H(encoded(['scope-v1',sorted(set(basenames)),items]))
 def read(self,path):
  if path not in self._bytes:self._bytes[path]=subprocess.check_output(['git','--git-dir',self.bare,'cat-file','blob',self.tree[path][1]])
  return self._bytes[path]
 def prefetch(self,paths):
  """Batch-read multiple blobs via one `git cat-file --batch` subprocess."""
  missing=[p for p in dict.fromkeys(paths) if p not in self._bytes and p in self.tree]
  if len(missing)<=1:
   for p in missing:self.read(p)
   return
  payload=''.join(self.tree[p][1]+'\n' for p in missing).encode('ascii')
  proc=subprocess.run(['git','--git-dir',self.bare,'cat-file','--batch'],input=payload,capture_output=True,check=True)
  buf=proc.stdout;pos=0
  for p in missing:
   nl=buf.index(b'\n',pos)
   header=buf[pos:nl].decode('ascii').split()
   pos=nl+1
   if len(header)<3 or header[1]!='blob':raise ValueError('missing Git blob for '+p)
   size=int(header[2])
   self._bytes[p]=buf[pos:pos+size]
   pos+=size+1
 def canonical(self,main):
  for name in CANONICAL_CONFIG:
   if self.tree.get(name)!=main.tree.get(name):raise ValueError('candidate '+name+' differs from generated main; rebase/regenerate before judging')
 def canonical_ref(self,ref='main'):
  """Check the three canonical config blob OIDs against REF without listing all 20k tree entries."""
  raw=subprocess.check_output(['git','--git-dir',self.bare,'ls-tree','-z',ref,'--',*CANONICAL_CONFIG])
  main_blobs={}
  for item in raw.split(b'\0'):
   if not item:continue
   meta,path=item.split(b'\t',1);mode,kind,oid=meta.decode().split()
   main_blobs[path.decode('utf-8','surrogateescape')]=(mode,oid)
  for name in CANONICAL_CONFIG:
   if self.tree.get(name)!=main_blobs.get(name):raise ValueError('candidate '+name+' differs from generated main; rebase/regenerate before judging')
  return main_blobs
 def request(self,tu,context):
  if not tu.startswith('src/') or Path(tu).is_absolute() or '..' in Path(tu).parts:raise ValueError('invalid TU path')
  if self.tree.get(tu,('',''))[0] not in ('100644','100755'):return None
  source=self.read(tu)
  if volatile_reason([source,encoded(context)]):return None
  # All config and expected packet identities bind the result; canonical config was checked before lookup.
  controls=dict(self._config_controls)
  for extra in ('expected/'+tu[4:]+'.json','expected/'+tu[4:]+'.neighbours.json'):
   if extra in self.tree:controls[extra]=self.tree[extra]
  return json.loads(encoded({'schema':SCHEMA,'tu':tu,'source_sha256':H(source),'source_blob':self.tree[tu],'controls':controls,'context':context}))

def precompute_control_deps(view,job,preverified_raw=None):
 """Verify and hash immutable job/config/* files ONCE per job instead of 160 MB per TU."""
 job=Path(job);out={}
 for path,meta in sorted(view._config_controls.items()):
  if meta[0] not in ('100644','100755'):continue
  if preverified_raw and path in preverified_raw:
   content=preverified_raw[path]
  else:
   full=job/path
   if not full.is_file():continue
   content=full.read_bytes()
  if blob_id(content)!=meta[1]:raise ValueError('exported control differs from committed blob: '+path)
  out[path]={'kind':'repo','path':path,'blob':meta,'sha256':H(content)}
 return out

class ResultCache:
 def __init__(self,root):self.root=Path(root);self.root.mkdir(parents=True,exist_ok=True)
 def candidates(self,request):
  key=H(encoded(request));path=self.root/'index'/(key+'.json')
  try:return key,json.loads(path.read_text()).get('entries',[])
  except (OSError,ValueError,TypeError):return key,[]
 def lookup(self,view,request):
  if request is None:return None,'volatile or unsupported source inputs'
  key,entries=self.candidates(request)
  reason='no matching dependency result'
  for entry_key in reversed(entries):
   try:
    directory=self.root/'entries'/entry_key;entry=json.loads((directory/'result.json').read_text())
    if entry['request']!=request or entry['schema']!=SCHEMA:continue
    payload={k:v for k,v in entry.items() if k!='entry_key'}
    if H(encoded(payload))!=entry_key:raise ValueError('cache result integrity differs')
    for dep in entry['dependencies']:
     if dep['kind']=='repo':
      if view.tree.get(dep['path'])!=tuple(dep['blob']):raise ValueError('repo dependency changed: '+dep['path'])
     else:
      if digest_file(dep['path'])!=dep['sha256']:raise ValueError('external dependency changed: '+dep['path'])
    scope=entry['name_scope']
    if view.scoped_namespace(scope['basenames'])!=scope['digest']:raise ValueError('include name scope changed')
    for scope in entry.get('external_namespaces',[]):
     if remembered_namespace([scope['root']])!=scope['digest']:raise ValueError('external include resolution changed: '+scope['root'])
    if entry['object_sha256'] is not None:
     if digest_file(directory/'object.obj')!=entry['object_sha256']:raise ValueError('cached object changed')
    elif not entry['result'].get('error'):raise ValueError('result has no compiler artifact or compile error')
    result=json.loads(json.dumps(entry['result']));result.update(cache_hit=True,cache_key=entry_key,cache_artifact=str(directory),compile_s=0)
    return result,'validated actual dependencies'
   except (OSError,ValueError,TypeError,KeyError) as exc:reason=str(exc)
  return None,reason
 def store(self,view,request,job,tu,result,*,control_deps=None,verify_namespace=True):
  if request is None:return None,'volatile or unsupported source inputs'
  if result.get('compile_timed_out'):return None,'compiler timed out; operational failure is not cached'
  job=Path(job);job_resolved=job.resolve()
  obj=job/'obj'/(tu.replace('/','_')+'.obj');capture=obj.with_suffix('.obj.includes.json');receipt=obj.with_suffix('.obj.compile.json')
  if not capture.exists():return None,'no complete compiler include capture'
  includes=json.loads(capture.read_text())
  if not isinstance(includes,list) or any(not isinstance(p,str) or p.startswith('!UNRESOLVED! ') for p in includes):return None,'compiler include path unresolved'
  # Re-verify external include namespace post-compile to close pre/post-compile TOCTOU.
  ext_roots=request['context'].get('external_roots',[])
  if verify_namespace and ext_roots and namespace(ext_roots)!=request['context'].get('external_namespace'):
   return None,'external include namespace changed during compilation'
  dependencies=[];compiler_contents=[];digests_by_path={}
  tu_path=job/tu
  include_paths=[Path(p) for p in includes]
  include_set=set(include_paths)
  compiler_paths={tu_path}|include_set
  all_paths=[tu_path]+include_paths+[job/p for p in request['controls']]
  seen=set()
  for path in all_paths:
   if path in seen:continue
   seen.add(path)
   # Reuse parent-verified immutable config/* digests (eliminates 160 MB/TU re-hashing).
   relative=None
   try:relative=path.relative_to(job).as_posix()
   except ValueError:
    try:relative=path.resolve().relative_to(job_resolved).as_posix()
    except ValueError:relative=None
   if control_deps is not None and relative in control_deps and path not in compiler_paths:
    dependencies.append(control_deps[relative])
    continue
   content=path.read_bytes()
   sha256=H(content)
   digests_by_path[str(path)]=sha256
   if path in compiler_paths:compiler_contents.append(content)
   if relative is not None:
    meta=view.tree.get(relative)
    if not meta or meta[0] not in ('100644','100755') or blob_id(content)!=meta[1]:return None,'compiled repo input differs from committed blob: '+str(path)
    dependencies.append({'kind':'repo','path':relative,'blob':meta,'sha256':sha256})
   else:dependencies.append({'kind':'external','path':str(path),'sha256':sha256})
  volatile=volatile_reason(compiler_contents+[encoded(request['context'])])
  if volatile:return None,volatile
  if result.get('error') or not literal_includes_only(compiler_contents):basenames=None
  else:basenames=sorted({fold_name(Path(p).name) for p in includes}|{fold_name(Path(tu).name)})
  name_scope={'basenames':basenames,'digest':view.scoped_namespace(basenames)}
  object_sha=None
  if obj.exists():
   if not receipt.exists():return None,'no compiler artifact receipt'
   meta=json.loads(receipt.read_text());object_sha=digest_file(obj)
   if not meta.get('compiler_contract') or meta.get('compiler_contract')!=request['context'].get('compiler_contract'):return None,'unattested or different compiler contract'
   if meta.get('include_capture')!='msvc-showIncludes-v1':return None,'compiler include capture contract missing'
   if not isinstance(meta.get('headers'),dict) or set(includes)!=meta['headers'].keys():return None,'include capture differs from receipt headers'
   if meta['source_sha256']!=digests_by_path.get(str(tu_path),digest_file(tu_path)) or meta['object_sha256']!=object_sha:return None,'stale compiler artifact receipt'
   for path_s,digest in meta['headers'].items():
    actual=digests_by_path.get(path_s)
    if actual is None:actual=digest_file(path_s)
    if actual!=digest:return None,'stale actual header receipt'
  elif not result.get('error'):return None,'no compiler artifact'
  known=[Path(p).resolve() for p in ext_roots]
  other=set()
  for path in include_set:
   rp=path.resolve()
   if rp.is_relative_to(job_resolved) or any(rp.is_relative_to(root) for root in known):continue
   other.add(rp.parent)
  scopes=[{'root':str(path),'digest':namespace([path])} for path in sorted(other)]
  clean=json.loads(json.dumps(result));clean.pop('cache_hit',None)
  compiler_headers=[d for d in dependencies if (job/d['path'] if d['kind']=='repo' else Path(d['path'])) in include_set]
  entry={'schema':SCHEMA,'request':request,'dependencies':dependencies,'compiler_headers':compiler_headers,'name_scope':name_scope,'external_namespaces':scopes,'object_sha256':object_sha,'result':clean}
  entry_key=H(encoded(entry));entry['entry_key']=entry_key;directory=self.root/'entries'/entry_key
  lockpath=self.root/'locks'/(H(encoded(request))+'.lock');lockpath.parent.mkdir(exist_ok=True)
  with lockpath.open('a+') as lock:
   portable_lock.lock(lock,exclusive=True);directory.mkdir(parents=True,exist_ok=True)
   if obj.exists():
    temp=directory/('object.'+str(os.getpid())+'.tmp');shutil.copyfile(obj,temp);os.replace(temp,directory/'object.obj')
   atomic_json(directory/'result.json',entry)
   key,entries=self.candidates(request)
   if entry_key not in entries:entries.append(entry_key)
   # Bounded variants per source/control context; a removed artifact causes a safe miss for concurrent readers.
   discarded=entries[:-8];entries=entries[-8:]
   atomic_json(self.root/'index'/(key+'.json'),{'entries':entries})
   for old in discarded:
    if old!=entry_key:shutil.rmtree(self.root/'entries'/old,ignore_errors=True)
  return entry_key,'stored actual compiler inputs'

 def materialize(self,result,job,tu):
  """Expose the cached compiler artifact in a requested debug job, retaining its dependency certificate."""
  directory=Path(result['cache_artifact']);entry=json.loads((directory/'result.json').read_text());job=Path(job)
  obj=job/'obj'/(tu.replace('/','_')+'.obj');obj.parent.mkdir(exist_ok=True)
  headers={str(job/d['path']) if d['kind']=='repo' else d['path']:d['sha256'] for d in entry['compiler_headers']}
  if entry['object_sha256'] is not None:
   shutil.copyfile(directory/'object.obj',obj)
   atomic_json(obj.with_suffix('.obj.compile.json'),{'source_sha256':entry['request']['source_sha256'],'object_sha256':entry['object_sha256'],'headers':headers,'imported_from_result_cache':entry['entry_key'],'compiler_contract':entry['request']['context']['compiler_contract'],'include_capture':'msvc-showIncludes-v1'})
  atomic_json(obj.with_suffix('.obj.includes.json'),list(headers))
  return obj
