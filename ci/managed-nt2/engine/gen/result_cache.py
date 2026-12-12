"""Dependency-keyed verifier results. Git blobs bind committed inputs; SHA256 binds read content.
An index key only finds candidates. Every actual dependency and include namespace is checked before use.
The cache contains compiler artifacts and decisions under a specific checker/toolchain/retail identity.
Schema 4 binds uncertain include operands to the full name list.
Schema 3 validates matching compiler captures and receipt dependencies.
Schema 2: the repo's file list no longer keys a request. Each entry records the include-name scope that can change
the compiler's include resolution (the folded basenames of every file the compile read, plus every symlink and
submodule) and is valid only while the tree's entries under those names are unchanged. A compile error, a computed
#include or an 8.3 (~) spelling keeps the whole file list as its scope.
"""
import os,re,json,hashlib,subprocess,fcntl,tempfile,shutil,time,threading
import io,select,signal
from collections.abc import Mapping
from contextlib import contextmanager,ExitStack
from functools import cached_property
from pathlib import Path
from stat import S_ISDIR,S_ISLNK,S_ISREG
from compiler_inputs import capture_agrees,fold_name,input_facts,literal_includes_one,request_volatile,volatile_reason_facts
SCHEMA=4
CANONICAL_CONFIGS=('config/map.json','config/header_manifest.json','config/symbols.json')
H=lambda value:hashlib.sha256(value).hexdigest()
_ENCODE=json.JSONEncoder(sort_keys=True,separators=(',',':')).encode
def encoded(value):return _ENCODE(value).encode()
def digest_file(path):
 digest=hashlib.sha256()
 with open(os.fspath(path),'rb',buffering=0) as stream:
  while chunk:=stream.read(64*1024):digest.update(chunk)
 return digest.hexdigest()
def blob_id(payload):
 digest=hashlib.sha1(b'blob %d\0'%len(payload))
 digest.update(payload)
 return digest.hexdigest()
# Keeping the exact immutable controls lets a worker validate each fresh
# staging directory by byte equality. No file path or timestamp is trusted.
_controls={}
_CONTROLS_LOCK=threading.Lock()
_CONTROL_LIMIT=256*1024**2
_CONTROL_CHUNK=1024*1024
_LOCAL=threading.local()
_BLOB_OIDS={}
_BLOB_OID_LIMIT=16384

def _control_digest(payload,oid,*,cache_small=False):
 cached=_controls.get(oid)
 if cached is not None:
  return cached[1] if cached[0]==payload else None
 if blob_id(payload)!=oid:return None
 digest=H(payload)
 if (cache_small or 1024**2<=len(payload)) and len(payload)<=_CONTROL_LIMIT:
  with _CONTROLS_LOCK:
   if oid not in _controls:
    if len(payload)+sum(len(body) for body,_ in _controls.values())>_CONTROL_LIMIT:
     _controls.clear()
    _controls[oid]=(payload,digest)
 return digest

def _control_file_digest(path,oid,*,cache_small=False):
 cached=_controls.get(oid)
 if cached is not None:
  ref,digest=cached
  buf=getattr(_LOCAL,'buf',None)
  if buf is None:buf=bytearray(_CONTROL_CHUNK);_LOCAL.buf=buf
  view=memoryview(buf);ref_len=len(ref);offset=0
  with path.open('rb',buffering=0) as stream:
   while True:
    n=stream.readinto(buf)
    if not n:return digest if offset==ref_len else None
    if offset+n>ref_len:return None
    piece=view if n==_CONTROL_CHUNK else view[:n]
    if not ref.startswith(piece,offset):return None
    offset+=n
 size=path.stat().st_size
 if size<=_CONTROL_LIMIT:
  return _control_digest(path.read_bytes(),oid,cache_small=cache_small)
 sha1=hashlib.sha1(b'blob %d\0'%size);sha256=hashlib.sha256();total=0
 with path.open('rb',buffering=0) as stream:
  while chunk:=stream.read(_CONTROL_CHUNK):
   total+=len(chunk);sha1.update(chunk);sha256.update(chunk)
 if total!=size or sha1.hexdigest()!=oid:return None
 return sha256.hexdigest()

def _blob_matches(content,digest_bytes,expected_oid):
 oid=_BLOB_OIDS.get(digest_bytes)
 if oid is None:
  oid=blob_id(content)
  if len(_BLOB_OIDS)>=_BLOB_OID_LIMIT:_BLOB_OIDS.clear()
  _BLOB_OIDS[digest_bytes]=oid
 return oid==expected_oid

def prime_controls(blobs):
 """Optional before fork. Share the immutable ledger pages across process workers."""
 for oid,body in blobs.items():
  if len(body)>=1024**2 and _control_digest(body,oid.decode('ascii')) is None:
   raise ValueError('pinned control does not match Git')

def prime_store(view,job):
 """Optional before fork. Share verified config controls and Git scope index across workers."""
 job=Path(job)
 for rel,(mode,oid) in view._config.items():
  if mode in ('100644','100755') and oid not in _controls:
   path=job/rel
   if path.is_file() and _control_file_digest(path,oid,cache_small=True) is None:
    raise ValueError('pinned control does not match Git: '+rel)
 if view._by_name is None:
  view.scoped_namespace(())

def _real_path_key(path):
 return os.path.normcase(os.path.realpath(os.fspath(path)))

def dir_identity(path):
 st=os.lstat(os.fspath(Path(path)))
 if not S_ISDIR(st.st_mode):raise ValueError('staged job is not a directory: '+str(path))
 return _real_path_key(path),((st.st_dev,st.st_ino) if st.st_ino else None)

def _open_regular_nofollow(job,rel):
 parts=rel.split('/')
 if not parts or any(p in ('','.','..') or '\\' in p or '\x00' in p for p in parts):
  raise ValueError('invalid staged path: '+rel)
 ro=os.O_RDONLY|getattr(os,'O_BINARY',0);nf=getattr(os,'O_NOFOLLOW',0);od=getattr(os,'O_DIRECTORY',0)
 if od and os.open in os.supports_dir_fd:
  cur=os.open(os.fspath(job),ro|od|nf)
  try:
   for part in parts[:-1]:nxt=os.open(part,ro|od|nf,dir_fd=cur);os.close(cur);cur=nxt
   fd=os.open(parts[-1],ro|nf,dir_fd=cur)
  finally:os.close(cur)
 else:
  if os.path.islink(os.fspath(job)):raise ValueError('staged job is a symlink: '+str(job))
  full=Path(job)
  for part in parts:
   full=full/part
   if os.path.islink(os.fspath(full)):raise ValueError('staged path is a symlink: '+rel)
  fd=os.open(os.fspath(full),ro|nf)
  if _real_path_key(full)!=os.path.normcase(os.path.join(_real_path_key(job),*parts)):
   os.close(fd);raise ValueError('staged path resolved outside job: '+rel)
 try:
  st=os.fstat(fd)
  if not S_ISREG(st.st_mode):raise ValueError('staged path is not a regular file: '+rel)
  return fd,st
 except BaseException:os.close(fd);raise

def read_staged_file(job,rel):
 fd,st=_open_regular_nofollow(job,rel)
 with os.fdopen(fd,'rb',buffering=0) as stream:data=stream.read()
 if len(data)!=st.st_size:raise ValueError('staged file changed while reading: '+rel)
 return data,((st.st_dev,st.st_ino) if st.st_ino else None)

def verify_staged_file(job,rel,expected_oid,expected_sha):
 fd,st=_open_regular_nofollow(job,rel)
 with os.fdopen(fd,'rb',buffering=0) as stream:
  sha1=hashlib.sha1(b'blob %d\0'%st.st_size);sha256=hashlib.sha256();total=0
  buf=bytearray(_CONTROL_CHUNK);view=memoryview(buf)
  while n:=stream.readinto(buf):
   piece=view if n==_CONTROL_CHUNK else view[:n]
   total+=n;sha1.update(piece);sha256.update(piece)
 if total!=st.st_size or sha1.hexdigest()!=expected_oid or sha256.hexdigest()!=expected_sha:
  raise ValueError('staged config changed: '+rel)

def _batch_canonical_digest(path,rel,meta,req_meta,job_real,batch_files,compiler_inodes):
 entry=batch_files.get(rel)
 if not isinstance(entry,tuple) or len(entry)!=4:return None
 mode,oid,sha_hex,pre_inode=entry
 if (mode not in ('100644','100755') or tuple(meta)!=(mode,oid) or req_meta!=[mode,oid]
     or not isinstance(sha_hex,str) or not _HEX64.fullmatch(sha_hex)):return None
 try:st=os.lstat(os.fspath(path))
 except OSError:return False
 if not S_ISREG(st.st_mode):return None
 real=_real_path_key(path)
 if real!=os.path.normcase(os.path.join(job_real,*rel.split('/'))):return None
 if pre_inode is None or not st.st_ino or (st.st_dev,st.st_ino)!=pre_inode:return False
 if None in compiler_inodes or pre_inode in compiler_inodes:return False
 return sha_hex

def atomic_json(path,value):
 path.parent.mkdir(parents=True,exist_ok=True)
 fd,name=tempfile.mkstemp(prefix=path.name+'.',dir=path.parent)
 try:
  with os.fdopen(fd,'wb') as stream:stream.write(encoded(value))
  os.replace(name,path)
 finally:
  if os.path.exists(name):os.unlink(name)

NAMESPACE_BOUND=50000
def _walk(root,budget):
 """One root's part of the include-resolution graph and the number of names in it (ValueError past BUDGET)."""
 from errno import ELOOP,ENOENT,ENOTDIR
 root=Path(root);items=[];visited=set()
 try:info=root.stat()
 except OSError as exc:
  if exc.errno not in (ENOENT,ENOTDIR,ELOOP):raise
  info=None
 is_dir=info is not None and S_ISDIR(info.st_mode)
 pending=[(str(root),'',info)] if is_dir else []
 while pending:
  base,prefix,info=pending.pop()
  # Mark on descent: the first path in sorted depth-first order owns an aliased subtree.
  identity=info.st_dev,info.st_ino
  if identity in visited:continue
  visited.add(identity)
  entries=[];left=budget-len(items)
  with os.scandir(base) as scan:
   for entry in scan:
    if len(entries)>=left:raise ValueError('include namespace exceeds cache bound')
    entries.append(entry)
  entries.sort(key=lambda entry:entry.name)
  children=[]
  for entry in entries:
   rel=prefix+entry.name
   info=entry.stat(follow_symlinks=False);mode=info.st_mode
   if S_ISLNK(mode):
    items.append((rel,'link',os.readlink(entry.path)))
    try:info=os.stat(entry.path)
    except OSError as exc:
     if exc.errno not in (ENOENT,ENOTDIR,ELOOP):raise
     continue
    if not S_ISDIR(info.st_mode):continue
   elif S_ISDIR(mode):
    items.append((rel,'dir',mode&0o777))
    # Windows DirEntry.stat can report zero for both identity fields.
    if os.name=='nt':info=os.stat(entry.path)
   else:
    items.append((rel,'file',mode&0o777))
    continue
   children.append((entry.path,rel+'/',info))
  pending.extend(reversed(children))
 return (str(root),str(root.resolve()),'dir' if is_dir else 'missing',items),len(items)

def _combine(parts):
 if sum(n for _e,n in parts)>NAMESPACE_BOUND:raise ValueError('include namespace exceeds cache bound')
 return H(encoded([e for e,_n in parts]))

def namespace(roots):
 """Measure names, permissions and symlink targets in a fresh pass on every call."""
 return LookupPass().namespace(roots)

class LookupPass:
 """Share actual reads within one pass. The final validation starts with a fresh instance."""
 def __init__(self):
  self._walks={};self._namespaces={};self._digests={}
 def namespace(self,roots):
  keys=tuple(map(os.fspath,roots))
  if keys not in self._namespaces:
   parts=[];left=NAMESPACE_BOUND
   for root in keys:
    if root not in self._walks:self._walks[root]=_walk(root,left)
    part=self._walks[root];left-=part[1]
    if left<0:raise ValueError('include namespace exceeds cache bound')
    parts.append(part)
   self._namespaces[keys]=_combine(parts)
  return self._namespaces[keys]
 def external_digest(self,path):
  # Cache the measured SHA, never a previous entry's decision or its expected digest.
  path=os.fspath(path)
  if path not in self._digests:self._digests[path]=digest_file(path)
  return self._digests[path]

_GIT_TIMEOUT=30
_GIT_TREE_LIMIT=64*1024**2
_GIT_CACHE_LIMIT=512*1024**2
_GIT_MODES={b'100644':b'blob',b'100755':b'blob',b'120000':b'blob',b'160000':b'commit'}
_OID=re.compile(rb'[0-9a-f]{40}')

class _GitPipe(io.RawIOBase):
 """Let BufferedReader assemble short reads without ever blocking past the exchange deadline."""
 def __init__(self,pipe,remaining):
  self.pipe=pipe;self.remaining=remaining
  os.set_blocking(pipe.fileno(),False)
  self.poll=select.poll()
  self.poll.register(pipe,select.POLLIN)
 def readable(self):return True
 def readinto(self,buffer):
  while True:
   left=self.remaining()
   count=self.pipe.readinto(buffer)
   if count is not None:return count
   self.poll.poll(int(left*1000)+1)

@contextmanager
def _git_output(command,oids=(),deadline=None):
 """One monotonic budget for the complete command, including EOF and child exit."""
 start=time.monotonic()
 end=start+_GIT_TIMEOUT
 if deadline is not None:end=min(end,deadline)
 def remaining():
  left=end-time.monotonic()
  if left<=0:raise subprocess.TimeoutExpired(command,max(0,end-start))
  return left
 with ExitStack() as files:
  remaining()
  source=subprocess.DEVNULL
  if oids:
   # Give Git the small request list up front. Neither side can block writing to a full pipe.
   source=files.enter_context(tempfile.TemporaryFile())
   source.writelines(oid.encode('ascii')+b'\n' for oid in oids)
   source.seek(0)
  # Windows cannot poll anonymous pipes. Spool there and read only after a bounded wait.
  pipes=hasattr(select,'poll')
  sink=subprocess.PIPE if pipes else files.enter_context(tempfile.TemporaryFile())
  remaining()
  git=subprocess.Popen(command,stdin=source,stdout=sink,bufsize=0,start_new_session=os.name=='posix')
  try:
   if pipes:
    pipe=files.enter_context(git.stdout)
    output=files.enter_context(io.BufferedReader(_GitPipe(pipe,remaining),64*1024))
   else:
    git.wait(timeout=remaining())
    sink.seek(0);output=sink
   yield output
   if output.read(1):raise ValueError('unexpected trailing Git data')
   status=git.wait(timeout=remaining())
   remaining()
   if status:raise subprocess.CalledProcessError(status,command)
  finally:
   # Popen.__exit__ would wait without a timeout, including after a bad frame.
   if git.returncode is None:
    if os.name=='posix':
     try:os.killpg(git.pid,signal.SIGKILL)
     except OSError:git.kill()
    else:git.kill()
    git.wait(timeout=2)

class GitInputs:
 """Pass an absolute time.monotonic() deadline to shorten the per-command limit across a replay."""
 def __init__(self,bare,revision,*,deadline=None):
  self.bare=str(bare);self._deadline=deadline
  with self._git('rev-parse','--verify','--end-of-options',revision) as output:
   raw=output.readline(42)
  if not raw.endswith(b'\n') or not _OID.fullmatch(raw[:-1]):raise ValueError('invalid Git revision')
  self.sha=raw[:-1].decode('ascii')
  self.tree=self._tree(self.sha)
  self._config={p:v for p,v in self.tree.items() if p.startswith('config/')}
  self._bytes={};self._byte_count=0;self._by_name=None;self._scopes={}
 def _git(self,*args,oids=()):
  return _git_output(['git','--git-dir',self.bare,*args],oids,self._deadline)
 def _tree(self,revision,*paths):
  tree={};pending=b'';total=0
  with self._git('ls-tree','-rz','--full-tree',revision,'--',*paths) as output:
   while block:=output.read(64*1024):
    total+=len(block)
    if total>_GIT_TREE_LIMIT:raise ValueError('Git tree exceeds cache bound')
    items=(pending+block).split(b'\0');pending=items.pop()
    if len(pending)>64*1024:raise ValueError('oversized Git tree record')
    for item in items:
     if len(item)>64*1024:raise ValueError('oversized Git tree record')
     meta,path=item.split(b'\t',1);mode,kind,oid=meta.split(b' ')
     path=path.decode('utf-8','surrogateescape')
     if not path or path in tree or _GIT_MODES.get(mode)!=kind or not _OID.fullmatch(oid):
      raise ValueError('invalid Git tree record')
     tree[path]=(mode.decode('ascii'),oid.decode('ascii'))
   if pending:raise ValueError('truncated Git tree record')
  return tree
 @cached_property
 def namespace(self):
  names=[(p,m,oid if m=='120000' else '') for p,(m,oid) in sorted(self.tree.items())]
  return H(encoded(names))
 def scoped_namespace(self,basenames):
  """Digest of the tree entries that could change resolution of includes with these folded basenames."""
  if basenames is None:return self.namespace
  # Only the immutable Git tree may share this work across the two validation passes.
  if type(basenames) is tuple and all(type(x) is str for x in basenames):scope_key=basenames
  elif type(basenames) is list and all(type(x) is str for x in basenames):scope_key=tuple(basenames)
  else:scope_key=H(encoded(basenames))
  if scope_key in self._scopes:return self._scopes[scope_key]
  if self._by_name is None:
   index={}
   for p,(m,oid) in self.tree.items():
    key='\0link' if m in ('120000','160000') else fold_name(p.rsplit('/',1)[-1])
    index.setdefault(key,[]).append((p,m,oid if m in ('120000','160000') else ''))
   self._by_name=index
  items=sorted(x for name in {'\0link',*basenames} for x in self._by_name.get(name,()))
  digest=H(encoded(['scope-v1',sorted(set(basenames)),items]))
  if len(self._scopes)>=_VALIDATED_LIMIT:self._scopes.clear()
  self._scopes[scope_key]=digest
  return digest
 def prefetch(self,paths):
  """Read each distinct missing blob once. Stream the batch so --all needs no second copy."""
  missing=dict.fromkeys(oid for oid in (self.tree[p][1] for p in paths) if oid not in self._bytes)
  if not missing:return
  total=self._byte_count
  with self._git('cat-file','--batch',oids=missing) as output:
   for oid in missing:
    header=re.fullmatch(rb'([0-9a-f]{40}) blob (0|[1-9][0-9]{0,9})\n',output.readline(64))
    if not header or header[1]!=oid.encode('ascii'):
     raise ValueError('invalid Git blob response for '+oid)
    size=int(header[2]);total+=size
    if total>_GIT_CACHE_LIMIT:raise ValueError('Git blobs exceed cache bound')
    data=output.read(size)
    if len(data)!=size or output.read(1)!=b'\n' or blob_id(data)!=oid:
     raise ValueError('Git blob content differs for '+oid)
    missing[oid]=data
  self._bytes.update(missing);self._byte_count=total
 def read(self,path):
  oid=self.tree[path][1]
  if oid not in self._bytes:self.prefetch([path])
  return self._bytes[oid]
 def canonical(self,main=None):
  tree=main.tree if main is not None else self._tree('main',*CANONICAL_CONFIGS)
  for name in CANONICAL_CONFIGS:
   if self.tree.get(name)!=tree.get(name):raise ValueError('candidate '+name+' differs from generated main; rebase/regenerate before judging')
 def request(self,tu,context):
  if not tu.startswith('src/') or Path(tu).is_absolute() or '..' in Path(tu).parts:raise ValueError('invalid TU path')
  meta=self.tree.get(tu,('',''))
  if meta[0] not in ('100644','100755'):return None
  source=self.read(tu)
  source_hash=hashlib.sha256(source);ctx_bytes=encoded(context)
  if request_volatile(source,source_hash.digest(),ctx_bytes):return None
  # All config and expected packet identities bind the result; canonical config was checked before lookup.
  controls=self._config.copy()
  for path in ('expected/'+tu[4:]+'.json','expected/'+tu[4:]+'.neighbours.json'):
   if path in self.tree:controls[path]=self.tree[path]
  controls={p:list(controls[p]) for p in sorted(controls)}
  return {'schema':SCHEMA,'tu':tu,'source_sha256':source_hash.hexdigest(),'source_blob':list(meta),'controls':controls,'context':json.loads(ctx_bytes)}

_HEX64=re.compile('[0-9a-f]{64}')
_VALIDATED_LIMIT=4096
_VALIDATED_DEPS_LIMIT=524288
_INTERN_LIMIT=65536

class _Cert:
 __slots__=('raw_sha','tu','object_sha','req_key','has_error','res_span','repo_deps','ext_deps','basenames','scope_digest','ext_ns','ref_cost')
 def __init__(self,raw_sha,tu,object_sha,req_key,has_error,res_span,repo_deps,ext_deps,basenames,scope_digest,ext_ns,ref_cost=0):
  self.raw_sha=raw_sha;self.tu=tu;self.object_sha=object_sha;self.req_key=req_key
  self.has_error=has_error;self.res_span=res_span
  self.repo_deps=repo_deps;self.ext_deps=ext_deps
  self.basenames=basenames;self.scope_digest=scope_digest;self.ext_ns=ext_ns;self.ref_cost=ref_cost

def _canonical_entry_check(entry,entry_key,raw):
 if not isinstance(entry,dict) or entry.get('entry_key')!=entry_key:
  raise ValueError('cache result integrity differs')
 payload_hash=hashlib.sha256(b'{')
 first=True;pos=1;res_span=None;req_key=None
 for k in sorted(entry):
  key_bytes=_ENCODE(k).encode()
  val_bytes=_ENCODE(entry[k]).encode()
  if k!='entry_key':
   if not first:payload_hash.update(b',')
   payload_hash.update(key_bytes);payload_hash.update(b':');payload_hash.update(val_bytes)
   first=False
  if pos>1:pos+=1
  val_start=pos+len(key_bytes)+1
  val_end=val_start+len(val_bytes)
  if k=='request':req_key=H(val_bytes)
  elif k=='result' and raw.startswith(val_bytes,val_start):res_span=(val_start,val_end)
  pos=val_end
 payload_hash.update(b'}')
 if payload_hash.hexdigest()!=entry_key:
  raise ValueError('cache result integrity differs')
 return req_key,res_span

class ResultCache:
 def __init__(self,root):
  self.root=Path(root);self.root.mkdir(parents=True,exist_ok=True)
  # Invocation-local certificates contain no mutable results or decisions about
  # dependencies. Only an identical byte stream can reuse canonical validation.
  self._validated={};self._intern={};self._validated_refs=0
 def _remember(self,entry_key,raw_sha,tu,object_sha,req_key,has_error,res_span,repo_deps,ext_deps,basenames,scope_digest,ext_ns,fast_ok):
  old=self._validated.pop(entry_key,None)
  if old is not None:self._validated_refs-=old.ref_cost
  if len(self._validated)>=_VALIDATED_LIMIT:
   self._validated.clear();self._intern.clear();self._validated_refs=0
  ref_cost=len(repo_deps)+len(ext_deps)+(0 if basenames is None else len(basenames))+len(ext_ns)
  if fast_ok and res_span is not None and self._validated_refs+ref_cost<=_VALIDATED_DEPS_LIMIT:
   intern=self._intern.setdefault if len(self._intern)<_INTERN_LIMIT else None
   if intern is not None:
    r_deps=tuple(intern(x,x) for x in repo_deps)
    e_deps=tuple(intern(x,x) for x in ext_deps)
    e_ns=tuple(intern(x,x) for x in ext_ns)
   else:
    r_deps=tuple(repo_deps);e_deps=tuple(ext_deps);e_ns=tuple(ext_ns)
   self._validated_refs+=ref_cost
   self._validated[entry_key]=_Cert(raw_sha,tu,object_sha,req_key,has_error,res_span,r_deps,e_deps,basenames,scope_digest,e_ns,ref_cost)
  else:
   self._validated[entry_key]=_Cert(raw_sha,tu,object_sha,req_key,has_error,res_span,None,None,None,None,None,0)
 def _candidates_for_key(self,key):
  path=self.root/'index'/(key+'.json')
  try:entries=json.loads(path.read_bytes())['entries']
  except (OSError,ValueError,TypeError,KeyError):return key,[]
  if not isinstance(entries,list) or any(not isinstance(k,str) or not _HEX64.fullmatch(k) for k in entries):return key,[]
  return key,entries
 def candidates(self,request):
  return self._candidates_for_key(H(encoded(request)))
 def _verify_cert(self,cert,directory,view,checks):
  tree=view.tree
  for path,blob in cert.repo_deps:
   if tree.get(path)!=blob:raise ValueError('repo dependency changed: '+path)
  for path,sha in cert.ext_deps:
   if checks.external_digest(path)!=sha:raise ValueError('external dependency changed: '+path)
  if view.scoped_namespace(cert.basenames)!=cert.scope_digest:raise ValueError('include name scope changed')
  for root,digest in cert.ext_ns:
   if checks.namespace([root])!=digest:raise ValueError('external include resolution changed: '+root)
  if cert.object_sha is not None:
   if digest_file(directory/'object.obj')!=cert.object_sha:raise ValueError('cached object changed')
  elif not cert.has_error:raise ValueError('result has no compiler artifact or compile error')
 def _confirm_latest(self,view,request,entry_key,checks):
  """Recheck a private, untouched CLI hit. Any change requires ordinary lookup."""
  cert=self._validated.get(entry_key)
  if cert is None or cert.repo_deps is None or cert.res_span is None:return False
  try:
   key,entries=self.candidates(request)
   if not entries or entries[-1]!=entry_key or key!=cert.req_key or request['tu']!=cert.tu:return False
   directory=self.root/'entries'/entry_key
   if digest_file(directory/'result.json')!=cert.raw_sha:return False
   self._verify_cert(cert,directory,view,checks)
   return True
  except (OSError,ValueError,TypeError,KeyError):
   return False
 def lookup(self,view,request,*,checks=None):
  if request is None:return None,'volatile or unsupported source inputs'
  if checks is None:checks=LookupPass()
  key,entries=self.candidates(request)
  reason='no matching dependency result'
  for entry_key in reversed(entries):
   try:
    directory=self.root/'entries'/entry_key
    raw=(directory/'result.json').read_bytes()
    raw_sha=H(raw)
    cert=self._validated.get(entry_key)
    if cert is None or cert.raw_sha!=raw_sha or cert.req_key!=key:cert=None
    if cert is not None and cert.repo_deps is not None and cert.res_span is not None:
     self._verify_cert(cert,directory,view,checks)
     start,end=cert.res_span
     # Fresh JSON parse of only the verified result slice from the bytes just read.
     result=json.loads(raw[start:end]);result.update(cache_hit=True,cache_key=entry_key,cache_artifact=str(directory),compile_s=0)
     return result,'validated actual dependencies'
    entry=json.loads(raw)
    if entry['request']!=request or entry['schema']!=SCHEMA:continue
    if cert is not None:req_key=cert.req_key;res_span=cert.res_span
    else:req_key,res_span=_canonical_entry_check(entry,entry_key,raw)
    if not isinstance(entry['result'],dict):raise ValueError('malformed cached result')
    tree=view.tree;repo_deps=[];ext_deps=[];fast_ok=res_span is not None
    for dep in entry['dependencies']:
     if dep['kind']=='repo':
      path=dep['path'];blob=tuple(dep['blob'])
      if tree.get(path)!=blob:raise ValueError('repo dependency changed: '+path)
      if fast_ok:
       if type(path) is str and len(blob)==2 and type(blob[0]) is str and type(blob[1]) is str:repo_deps.append((path,blob))
       else:fast_ok=False
     else:
      path=dep['path'];sha=dep['sha256']
      if checks.external_digest(path)!=sha:raise ValueError('external dependency changed: '+path)
      if fast_ok:
       if type(path) is str and type(sha) is str:ext_deps.append((path,sha))
       else:fast_ok=False
    scope=entry['name_scope']
    raw_basenames=scope['basenames'];scope_digest=scope['digest']
    if fast_ok and raw_basenames is not None:
     if type(raw_basenames) is list and all(type(x) is str for x in raw_basenames):
      intern=self._intern.setdefault if len(self._intern)<_INTERN_LIMIT else None
      b_names=tuple(intern(s,s) for s in raw_basenames) if intern is not None else tuple(raw_basenames)
     else:b_names=raw_basenames;fast_ok=False
    else:b_names=raw_basenames
    if view.scoped_namespace(b_names)!=scope_digest:raise ValueError('include name scope changed')
    if type(scope_digest) is not str:fast_ok=False
    ext_ns=[]
    for ext_scope in entry.get('external_namespaces',[]):
     root=ext_scope['root'];digest=ext_scope['digest']
     if checks.namespace([root])!=digest:raise ValueError('external include resolution changed: '+root)
     if fast_ok:
      if type(root) is str and type(digest) is str:ext_ns.append((root,digest))
      else:fast_ok=False
    object_sha=entry['object_sha256'];has_error=bool(entry['result'].get('error'))
    if object_sha is not None:
     if digest_file(directory/'object.obj')!=object_sha:raise ValueError('cached object changed')
     if type(object_sha) is not str:fast_ok=False
    elif not has_error:raise ValueError('result has no compiler artifact or compile error')
    tu=request['tu']
    if type(tu) is not str:fast_ok=False
    if cert is None:
     self._remember(entry_key,raw_sha,tu,object_sha,req_key,has_error,res_span,repo_deps,ext_deps,b_names if fast_ok else None,scope_digest,ext_ns,fast_ok)
    # Each lookup owns a fresh JSON parse. Its result can be annotated in place.
    result=entry['result'];result.update(cache_hit=True,cache_key=entry_key,cache_artifact=str(directory),compile_s=0)
    return result,'validated actual dependencies'
   except (OSError,ValueError,TypeError,KeyError) as exc:reason=str(exc)
  return None,reason
 def store(self,view,request,job,tu,result,*,batch_controls=None):
  if request is None:return None,'volatile or unsupported source inputs'
  job=Path(job);obj=job/'obj'/(tu.replace('/','_')+'.obj');capture=obj.with_suffix('.obj.includes.json');receipt=obj.with_suffix('.obj.compile.json')
  if not capture.exists():return None,'no complete compiler include capture'
  includes=json.loads(capture.read_bytes())
  if not isinstance(includes,list):return None,'compiler include path unresolved'
  unique_includes=[];seen_inc=set()
  for p in includes:
   if not isinstance(p,str) or not p or p.startswith('!UNRESOLVED! '):
    return None,'compiler include path unresolved'
   if p not in seen_inc:seen_inc.add(p);unique_includes.append(p)
  batch_files=None;batch_job_real=None
  if batch_controls is not None:
   try:
    sha=getattr(view,'sha',None);job_id=dir_identity(job)
    if (not isinstance(batch_controls,Mapping) or not isinstance(batch_controls.get('files'),Mapping)
        or not isinstance(sha,str) or len(sha)!=40 or not _OID.fullmatch(sha.encode('ascii','replace'))
        or batch_controls.get('sha')!=sha or batch_controls.get('job')!=job_id
        or set(batch_controls['files'])!=set(CANONICAL_CONFIGS)):
     return None,'batch controls do not match view or job'
    batch_files=batch_controls['files'];batch_job_real=job_id[0]
   except (OSError,ValueError,KeyError,TypeError):
    return None,'batch controls do not match view or job'
  initial=None;initial_raw=None
  if obj.exists():
   if not receipt.exists():return None,'no compiler artifact receipt'
   initial_raw=receipt.read_bytes()
   initial=json.loads(initial_raw)
   if not capture_agrees(unique_includes,initial.get('headers')):return None,'compiler capture differs from receipt'
  tree=view.tree;controls=request['controls']
  tu_path=job/tu;inc_paths=[Path(p) for p in unique_includes];actual_headers=set(inc_paths)
  compiler_paths={tu_path}|actual_headers
  compiler_inodes=set() if batch_files is not None else None
  collected={};dependencies=[];compiler_headers=[];compiler_facts=[];ext_paths=[]
  literal_ok=not result.get('error')
  paths=[tu_path,*inc_paths,*(job/rel for rel in controls)]
  for path in dict.fromkeys(paths):
   try:relative=path.relative_to(job).as_posix()
   except ValueError:relative=None
   # Compiler inputs need the actual bytes once. Standalone ledger files
   # can be compared against a verified image with a bounded read buffer.
   if path in compiler_paths:
    if batch_files is None:
     content=path.read_bytes()
    else:
     # Bind aliases to the descriptor that actually supplied the
     # compiler input. Unknown inode identity disables digest reuse.
     with path.open('rb') as stream:
      st=os.fstat(stream.fileno())
      compiler_inodes.add((st.st_dev,st.st_ino) if st.st_ino else None)
      content=stream.read()
    digest_bytes=hashlib.sha256(content).digest()
    digest=digest_bytes.hex()
    compiler_facts.append(input_facts(content,digest_bytes))
    if literal_ok:literal_ok=literal_includes_one(content,digest_bytes)
    collected[path]=digest
   if relative is not None:
    meta=tree.get(relative)
    if not meta or meta[0] not in ('100644','100755'):
     return None,'repo input is not a committed regular file: '+str(path)
    if path not in compiler_paths:
     digest=False
     if batch_files is not None and relative in CANONICAL_CONFIGS:
      digest=_batch_canonical_digest(path,relative,meta,controls.get(relative),batch_job_real,batch_files,compiler_inodes)
     if digest is False:
      digest=_control_file_digest(path,meta[1],cache_small=relative.startswith('config/'))
    elif not _blob_matches(content,digest_bytes,meta[1]):digest=None
    if digest is None:return None,'compiled repo input differs from committed blob: '+str(path)
    dep={'kind':'repo','path':relative,'blob':meta,'sha256':digest}
   else:
    if path not in compiler_paths:return None,'control outside job: '+str(path)
    dep={'kind':'external','path':str(path),'sha256':digest}
    ext_paths.append(path)
   if path in actual_headers:compiler_headers.append(dep)
   dependencies.append(dep)
  ctx_bytes=encoded(request['context'])
  volatile=volatile_reason_facts(compiler_facts,ctx_bytes)
  if volatile:return None,volatile
  if not literal_ok:basenames=None
  else:basenames=sorted({fold_name(p.name) for p in inc_paths}|{fold_name(Path(tu).name)})
  name_scope={'basenames':basenames,'digest':view.scoped_namespace(basenames)}
  object_sha=None
  if obj.exists():
   if not receipt.exists():return None,'no compiler artifact receipt'
   meta_raw=receipt.read_bytes()
   meta=initial if meta_raw==initial_raw else json.loads(meta_raw)
   if meta!=initial:return None,'compiler receipt changed during collection'
   object_data=obj.read_bytes();object_sha=H(object_data)
   if not meta.get('compiler_contract') or meta.get('compiler_contract')!=request['context'].get('compiler_contract'):return None,'unattested or different compiler contract'
   if meta.get('include_capture')!='msvc-showIncludes-v1':return None,'compiler include capture contract missing'
   if (meta['source_sha256']!=collected[tu_path] or meta['source_sha256']!=request['source_sha256']
       or meta['object_sha256']!=object_sha):
    return None,'stale compiler artifact receipt'
   for path,digest in meta['headers'].items():
    if collected.get(Path(path))!=digest:return None,'stale actual header receipt'
  elif not result.get('error'):return None,'no compiler artifact'
  known=[Path(p).resolve() for p in request['context'].get('external_roots',[])]
  other=set()
  for path in ext_paths:
   resolved=path.resolve()
   if not any(resolved.is_relative_to(root) for root in known):other.add(path.parent)
  scopes=[{'root':str(path),'digest':namespace([path])} for path in sorted(other)]
  # Normalize result keys to strings before sorting, including numeric keys in diagnostics.
  clean=json.loads(json.dumps(result));clean.pop('cache_hit',None)
  entry={'schema':SCHEMA,'request':request,'dependencies':dependencies,'compiler_headers':compiler_headers,'name_scope':name_scope,'external_namespaces':scopes,'object_sha256':object_sha,'result':clean}
  entry_key=H(encoded(entry));entry['entry_key']=entry_key;directory=self.root/'entries'/entry_key
  req_key=H(encoded(request))
  lockpath=self.root/'locks'/(req_key+'.lock');lockpath.parent.mkdir(exist_ok=True)
  with lockpath.open('a+') as lock:
   fcntl.flock(lock,fcntl.LOCK_EX);directory.mkdir(parents=True,exist_ok=True)
   if object_sha is not None:
    temp=directory/('object.'+str(os.getpid())+'.tmp');temp.write_bytes(object_data);os.replace(temp,directory/'object.obj')
   atomic_json(directory/'result.json',entry)
   key,entries=self._candidates_for_key(req_key)
   if entry_key not in entries:entries.append(entry_key)
   # Bounded variants per source/control context; a removed artifact causes a safe miss for concurrent readers.
   discarded=entries[:-8];entries=entries[-8:]
   atomic_json(self.root/'index'/(key+'.json'),{'entries':entries})
   for old in discarded:
    if old!=entry_key:shutil.rmtree(self.root/'entries'/old,ignore_errors=True)
  return entry_key,'stored actual compiler inputs'

 def export_bytes(self,result,tu):
  """Re-read the actual entry and object. The bytes checked here are the bytes exported."""
  key=result['cache_key'];cert=self._validated.get(key)
  if cert is None:return self.verified_artifact(result,tu)[1]
  directory=self.root/'entries'/key
  if (directory!=Path(result['cache_artifact']) or cert.tu!=tu or not cert.object_sha or
      H((directory/'result.json').read_bytes())!=cert.raw_sha):
   raise ValueError('cached decision changed before export')
  contents=(directory/'object.obj').read_bytes()
  if H(contents)!=cert.object_sha:raise ValueError('cached object changed before export')
  return contents

 def _verified_artifact(self,result,tu):
  key=result['cache_key'];cert=self._validated.get(key)
  if cert is None:return self.verified_artifact(result,tu)
  directory=self.root/'entries'/key
  if directory!=Path(result['cache_artifact']) or cert.tu!=tu:
   raise ValueError('cached decision changed before export')
  raw=(directory/'result.json').read_bytes()
  if H(raw)!=cert.raw_sha:raise ValueError('cached decision changed before export')
  data=None
  if cert.object_sha is not None:
   data=(directory/'object.obj').read_bytes()
   if H(data)!=cert.object_sha:raise ValueError('cached object changed before export')
  elif not cert.has_error:raise ValueError('missing cached object')
  return json.loads(raw),data

 @staticmethod
 def verified_artifact(result,tu):
  """Bind the returned bytes to the entry validated during lookup, even after cache eviction."""
  directory=Path(result['cache_artifact'])
  entry=json.loads((directory/'result.json').read_bytes())
  key=result['cache_key']
  if (not isinstance(entry,dict) or entry.get('entry_key')!=key or directory.name!=key or
      H(encoded({k:v for k,v in entry.items() if k!='entry_key'}))!=key or
      entry['request']['tu']!=tu or entry['schema']!=SCHEMA):
   raise ValueError('cached decision changed before export')
  data=None
  if entry['object_sha256'] is not None:
   data=(directory/'object.obj').read_bytes()
   if H(data)!=entry['object_sha256']:raise ValueError('cached object changed before export')
  elif not entry['result'].get('error'):raise ValueError('missing cached object')
  return entry,data

 def materialize(self,result,job,tu):
  """Expose the cached compiler artifact in a requested debug job, retaining its dependency certificate."""
  entry,data=self._verified_artifact(result,tu);job=Path(job)
  obj=job/'obj'/(tu.replace('/','_')+'.obj');obj.parent.mkdir(exist_ok=True)
  headers={str(job/d['path']) if d['kind']=='repo' else d['path']:d['sha256'] for d in entry['compiler_headers']}
  if entry['object_sha256'] is not None:
   obj.write_bytes(data)
   atomic_json(obj.with_suffix('.obj.compile.json'),{'source_sha256':entry['request']['source_sha256'],'object_sha256':entry['object_sha256'],'headers':headers,'imported_from_result_cache':entry['entry_key'],'compiler_contract':entry['request']['context']['compiler_contract'],'include_capture':'msvc-showIncludes-v1'})
  atomic_json(obj.with_suffix('.obj.includes.json'),list(headers))
  return obj
