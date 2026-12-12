"""Fail-closed recursive comparison of linked relocation targets and compiler metadata."""
import struct,re,json
from binary_model import PE,U
from identity_index import map_index,symbol_index,function_span
from emission_policy import folded_identity,compiler_local
ANON=re.compile(r'\?A0x[0-9A-Fa-f]{8}')
_U=struct.Struct('<I').unpack_from
_STDCALL_SUFFIX=re.compile(r'@\d+$')
_ATEXIT_REG=re.compile(r'X:atexit-registered-by (0x[0-9A-Fa-f]+)')
_HEX_RVA=re.compile(r'0x[0-9A-Fa-f]+')
_SLOT_WRONG_NAMED=re.compile(r'(?:dependency: callee )?wrong named target (\S+): 0x([0-9A-Fa-f]+)')
_SLOT_IDENTITY=re.compile(r'(?:dependency: callee )?code target identity at 0x([0-9A-Fa-f]+): compiled as (\S+?)[;:]')
_PUSH_MINUS1=b'\x6a\xff'
_INSTALL_FS0=b'\x64\x89\x25\x00\x00\x00\x00'
_MISSING=object()
def _is_compiler_local(name):return name.startswith(('_$E','$E')) and compiler_local(name)
def _anon_norm(name):return ANON.sub('?A0xHASH',name) if '?A0x' in name else name
_MAX_BLOCKS=5000
_MAX_VISITS=4*_MAX_BLOCKS
class _BatchLimit(Exception):pass
class Unverified(Exception):pass
CODE_ROLES=('owned','comdat','icf_fold','unwind','funclet','ehhandler','initializer','terminator','thunk','import_thunk')
class Mismatch(Exception):pass
MASK=0xffffffff
def pe_import_name(symbol):
 """The PE import name a compiled __imp_ symbol refers to: C++ decorated names as they are; C names without the
 leading underscore and without a stdcall @N suffix (__imp__RegQueryValueExA@24 -> RegQueryValueExA)."""
 name=symbol[len('__imp_'):]
 if name.startswith('?'):return name
 if name.startswith('_'):name=name[1:]
 if '@' in name:return _STDCALL_SUFFIX.sub('',name)
 return name

# Map each lower-case DLL name and compiled __imp_ import
# to the equivalent exports that retail bound to one entry (import_aliases.py,
# generated from the real DLL's export addresses, or a reviewed retail-witnessed pair). Read as a literal, never executed.
def _import_aliases():
 import ast
 from pathlib import Path as _P
 tree=ast.parse((_P(__file__).resolve().parent/'import_aliases.py').read_text())
 classes=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and [t.id for t in n.targets if isinstance(t,ast.Name)]==['CLASSES'])
 out={}
 for c in classes:
  for name in c['names']:out.setdefault((c['dll'].lower(),name),set()).update(n for n in c['names'] if n!=name)
 return {k:frozenset(v) for k,v in out.items()}
IMPORT_ALIASES=_import_aliases()

class Resolver:
 def __init__(self,obj,pe,mapdoc,symbols,identity,paired=None,unit=None):
  # UNIT: the map object of the translation unit being judged (object_id, text_ranges); None disables the
  # kept-elsewhere rule below.
  self.unit=unit;self.paired=paired or {};self.obj=obj;self.pe=pe;self.map=mapdoc;self.symbols=symbols;self.identity=identity
  index=map_index(mapdoc);self.rows=index['rows'];self.names=index['names'];self.extra_name_index=index['normalized_names'];self.bindings={};self.done={};self.active=set();self.proofs=[];self.nodes=0;self.code_frames=[];self.unproven=[];self._alias_slots=None
  # SOFT: symbols whose binding comes from a walk that ended unproven (verify()). The extras rules still read it, but
  # a later walk may bind the symbol elsewhere: an unproven walk leaves no binding that later checks must agree with.
  self.soft=set()
  self.conflicts=set();self._seen=None;self.exhausted=False;self.proposals=None;self.batch_nodes=0;self.extra_hints={}
  self.named=symbols.get('symbols',{});self.tables=symbols.get('vtables',{})
  self.children=index['children'];self.import_thunks=index['import_thunks']
  lookup=symbol_index(symbols);self.data_items=lookup['data_items']
  self.table_sizes=lookup['table_sizes'];self.table_names=lookup['table_names'];self.table_open=lookup['table_open']
  self._eh_parents=symbols.get('eh_parents') or {};self._typed_tables=symbols.get('typed_tables') or {}
  self._bind_log=[];self._tx_depth=0
  self._local_sizes={};self._local_depth={}
  self._root_cache={};self._defined_cache={};self._extent_cache={};self._span_cache={}
  self._data_owners=None;self._section_funcs=None;self._parent_root_cache={};self._frame_handler_cache={};self._binary_parents_cache={}
  self._pe_ranges=None;self._unit_ranges=None;self._named_cache={};self._vtable_cache={}
 def _root(self,section):
  root=self._root_cache.get(section)
  if root is None:
   root=self.obj.root(section);self._root_cache[section]=root
  return root
 def _defined_indices(self,name):
  found=self._defined_cache.get(name)
  if found is None:
   syms=self.obj.symbols
   found=tuple(i for i in self.obj.names.get(name,()) if syms[i]['section']>0)
   self._defined_cache[name]=found
  return found
 def _extent(self,index,code=False):
  key=(index,code);n=self._extent_cache.get(key)
  if n is None:
   n=self.obj.extent(index,code=code);self._extent_cache[key]=n
  return n
 def _function_span(self,rva):
  span=self._span_cache.get(rva)
  if span is None:
   span=function_span(self.map,rva);self._span_cache[rva]=span
  return span
 def _section_func_index(self):
  idx=self._section_funcs
  if idx is None:
   root_pos={};local_funcs={}
   for x in self.obj.symbols:
    if not (x.get('type',0)&32):continue
    name=x.get('name')
    if name is None or name.startswith(('$L','__ehhandler$')):continue
    sec=x.get('section');val=x['value']
    pos=root_pos.get(sec)
    if pos is None:root_pos[sec]={val}
    else:pos.add(val)
    if name and not name.startswith('.'):
     fl=local_funcs.get(sec)
     if fl is None:local_funcs[sec]=[val]
     elif len(fl)<2:fl.append(val)
   idx=(root_pos,local_funcs);self._section_funcs=idx
  return idx
 def _pe_section_ranges(self):
  ranges=self._pe_ranges
  if ranges is None:
   if type(self.pe) is PE:
    ranges=tuple((s['rva'],s['rva']+max(s['vsize'],s['raw_size']),s['flags']) for s in self.pe.sections)
   else:
    ranges=False
   self._pe_ranges=ranges
  return ranges
 def _rollback_bindings(self,mark_log):
  log=self._bind_log;bindings=self.bindings;soft=self.soft
  while len(log)>mark_log:
   idx,prev_rva,prev_soft=log.pop()
   if prev_rva is _MISSING:bindings.pop(idx,None)
   else:bindings[idx]=prev_rva
   if prev_soft:soft.add(idx)
   else:soft.discard(idx)
 def _soften_bindings(self,mark_log):
  log=self._bind_log
  if len(log)<=mark_log:return
  entries=log[mark_log:];del log[mark_log:]
  first_state={}
  for idx,prev_rva,prev_soft in entries:
   if idx not in first_state:first_state[idx]=(prev_rva,prev_soft)
  bindings=self.bindings;soft=self.soft;nested=self._tx_depth>1
  for idx,(orig_rva,orig_soft) in first_state.items():
   if orig_rva is _MISSING:
    if idx in bindings:
     soft.add(idx)
     if nested:log.append((idx,_MISSING,False))
   else:
    bindings[idx]=orig_rva
    if orig_soft:soft.add(idx)
    else:soft.discard(idx)
 def code_run(self,rva,limit=1024):
  """Retail's run of code pointers from RVA, up to the next listed table or the first dword not pointing into code."""
  k=0;ranges=self._pe_section_ranges();pe_base=self.pe.base;table_sizes=self.table_sizes
  while k<limit:
   at=rva+4*k
   if k and at in table_sizes:break
   try:
    word=(_U(self.pe.read(at,4),0)[0]-pe_base)&MASK
    if ranges is not False:
     ok=False
     for lo,hi,flags in ranges:
      if lo<=word<hi:ok=bool(flags&32);break
     if not ok:break
    elif not self.pe.section(word,1)['flags']&32:break
   except ValueError:break
   k+=1
  return k
 def open_length(self,rva,compiled):
  """The range of lengths the map leaves open for the table listed at RVA holds COMPILED slots: the length is
  unproven, not wrong. A length outside it, or any other listed table's different length, is wrong."""
  kind=self.table_open.get(rva)
  if not kind or compiled<=0:return False
  if kind[0]=='abut':return kind[1]<=compiled<kind[2]
  return compiled<=self.code_run(rva)
 def fail(self,why,mismatch=False):raise (Mismatch if mismatch else Unverified)(why)
 def kept_elsewhere(self,index,rva):
  """True when this unit's copy of the code target at RVA is a select-any COMDAT with external linkage (an inline or
  template function) that the map places outside this unit: in another object, or in none but outside this unit's
  text ranges. The linker keeps one copy per name and retail kept that other copy, so this one is discarded."""
  if not self.unit:return False
  s=self.obj.symbols[index]
  if s.get('storage')!=2 or s['section']<=0:return False
  if not self.obj.sections[s['section']-1]['characteristics']&0x1000 or self.obj.comdat.get(s['section'])!=2:return False
  row=self.rows[rva];owner=(row.get('object') or row.get('object_id') or 'unknown').split(':')[-1]
  if owner==self.unit.get('object_id'):return False
  ranges=self._unit_ranges
  if ranges is None:
   ranges=tuple((int(lo,16),int(hi,16)) for part in (self.unit.get('text_ranges') or '').split(';') if '-' in part for lo,hi in (part.split('-',1),))
   self._unit_ranges=ranges
  for lo,hi in ranges:
   if lo<=rva<hi:return False
  return True
 def candidate_applies(self,v,s):
  """Batch9b: a rebuilt-evidence identity (class 'R') scoped to a map object names a static of that object: it counts
  only for that static defined in the unit judged. An unscoped 'R' identity names an external and never counts for a
  static. Other candidates count as before."""
  static=s['section']>0 and s.get('storage')==3
  if v.get('scope'):return static and bool(self.unit) and self.unit.get('object_id')==v['scope']
  if v.get('evidence_class')=='R':return not static
  return True
 def import_alias_slots(self):
  """{IAT slot rva: designation} for the slots the map's import thunks designate for an IMPORT_ALIASES alias: a thunk
  row named for the alias whose retail bytes are jmp [slot], where retail's import directory names the slot with the
  alias's export. A slot that thunks of different imports jump through maps to None (unproven)."""
  if self._alias_slots is None:
   imports=getattr(self.pe,'imports',{});claims={}
   aliased_slots={}
   for slot,imp in imports.items():
    imp_name=imp.get('name')
    if not imp_name:continue
    dll_low=imp['dll'].lower()
    others=IMPORT_ALIASES.get((dll_low,imp_name))
    if others is not None:aliased_slots[slot]=(imp,dll_low,others)
   if aliased_slots:
    pe_base=self.pe.base
    for a,row in self.import_thunks:
     try:b=self.pe.read(a,6)
     except ValueError:continue
     if b[:2]!=b'\xff\x25':continue
     slot=(_U(b,2)[0]-pe_base)&MASK;hit=aliased_slots.get(slot)
     if hit is None:continue
     imp,dll_low,_others=hit;imp_name=imp['name']
     for thunk_name in row.get('accepted_names') or [row.get('name','')]:
      want=pe_import_name('__imp_'+thunk_name)
      if want==imp_name:claims.setdefault(slot,[]).append(None)
      elif imp_name in IMPORT_ALIASES.get((dll_low,want),()):
       claims.setdefault(slot,[]).append({'name':want,'thunk':a,'thunk_name':thunk_name,'import':'%s!%s'%(imp['dll'],imp_name)})
   self._alias_slots={}
   for slot,found in claims.items():
    aliases={d['name'] for d in found if d}
    if not aliases:continue
    self._alias_slots[slot]=[d for d in found if d][0] if len(aliases)==1 and None not in found else None
   # If the DLL has just one slot for the class, every spelling binds to it.
   # For example, the import library binds _strdup to retail's _mbsdup slot.
   groups={}
   for slot,(imp,dll_low,others) in aliased_slots.items():
    if others:groups.setdefault((dll_low,frozenset(others|{imp['name']})),[]).append(slot)
   for (dll,names),slots in groups.items():
    if len(slots)==1 and slots[0] not in claims:
     imp=imports[slots[0]]
     self._alias_slots[slots[0]]={'single':True,'names':names,'import':'%s!%s'%(imp['dll'],imp['name']),'own':imp['name']}
  return self._alias_slots
 def in_image(self,rva):
  ranges=self._pe_section_ranges()
  if ranges is not False:
   for lo,hi,_flags in ranges:
    if lo<=rva<hi:return True
   return False
  try:self.pe.section(rva,1);return True
  except ValueError:return False
 def bind(self,index,rva):
  if index in self.conflicts:self.fail('disputed object binding for '+self.obj.symbols[index]['name'])
  prev=self.bindings.get(index,_MISSING)
  was_soft=index in self.soft
  if prev is not _MISSING and prev!=rva and not was_soft:
   self.fail('inconsistent relocation binding for %s: 0x%08X already established, also requires 0x%08X'%
             (self.obj.symbols[index]['name'],prev,rva),True)
  if prev!=rva or was_soft:
   if self._tx_depth:self._bind_log.append((index,prev,was_soft))
   self.bindings[index]=rva
   if was_soft:self.soft.discard(index)
 def discard_blocks(self,mark):
  # A recursive callee can finish before its active caller discovers a missing reference.
  # Blocks are inserted once in completion order. Discard the whole inconclusive walk,
  # including callees that recorded no notes of their own.
  while len(self.done)>mark:self.done.popitem()
 def named_data(self,index,rva,n,parent,name):
  """Check a data item whose address is established by the ledger or symbol evidence.

  Contradictory contents invalidate the reference. Unresolved contents such as an
  unlisted vtable remain a separate finding for the data rule. The caller keeps
  its established address proof in that case."""
  mark=len(self.unproven);cached=len(self.done);first=len(self.proofs);mark_log=len(self._bind_log)
  self._tx_depth+=1
  try:
   # An inconclusive descendant must also release its direct-use evidence.
   depths=self._local_depth.copy()
   self.block(self.obj.loc(index),rva,n,parent,'named-data')
   notes=self.unproven[mark:];del self.unproven[mark:]
   if notes:
    self.discard_blocks(cached)
    # The caller knows the address. A provisional descendant, including a
    # shared unwind funclet, cannot discharge a second obligation elsewhere.
    del self.proofs[first:]
    self._rollback_bindings(mark_log)
    self._local_depth=depths
    self.proofs.append({'kind':'named-data-contents-unproven','name':name,'rva':'0x%08X'%rva,'notes':notes[:8]})
  finally:
   self._tx_depth-=1
   if not self._tx_depth:self._bind_log.clear()
 def code_loc(self,index):
  s=self.obj.symbols[index];return s['section']>0 and bool(self.obj.sections[s['section']-1]['characteristics']&32)
 def folded_frame_symbol(self,rva):
  """Return the symbol in the active code frame at this RVA, if any.
  Frames open after code() validates the identity, role and extent."""
  if rva is None:return None
  for f in reversed(self.code_frames):
   if f['rva']==rva:return self.obj.symbols[f['index']]['name']
  return None
 def folded_frame_root(self,parent):
  n=self.folded_frame_symbol(parent)
  if n is None:return self.parent_root(parent)
  syms=self.obj.symbols
  roots={self._root(syms[i]['section']) for i in self._defined_indices(n)}
  if len(roots)!=1:self.fail('compiled parent is not uniquely identified at 0x%X'%parent)
  return next(iter(roots))
 def parent_root(self,parent):
  cached=self._parent_root_cache.get(parent)
  if cached is not None:
   if cached[0]:return cached[1]
   self.fail(cached[1])
  row=self.rows.get(parent)
  if not row:
   why='parent missing from identity map: '+str(parent)
   self._parent_root_cache[parent]=(False,why)
   self.fail(why)
  found=set();syms=self.obj.symbols
  paired_name=self.paired.get(parent,'')
  if paired_name:
   for i in self._defined_indices(paired_name):
    found.add(self._root(syms[i]['section']))
  for name in row['accepted_names']:
   for i in self._defined_indices(name):
    found.add(self._root(syms[i]['section']))
  if len(found)!=1:
   why='compiled parent is not uniquely identified at 0x%X'%parent
   self._parent_root_cache[parent]=(False,why)
   self.fail(why)
  root=next(iter(found))
  positions=self._section_func_index()[0].get(root)
  if positions and len(positions)>1:
   why='associative root contains multiple functions; exact parent is not proven'
   self._parent_root_cache[parent]=(False,why)
   self.fail(why)
  self._parent_root_cache[parent]=(True,root)
  return root
 def prologue_handler(self,parent):
  row=self.rows.get(parent)
  if not row or row['size']<10:return None
  b=self.pe.read(parent,10)
  # VC7.1's EAX handler, call __EH_prolog form. Other forms are deliberately not guessed.
  if b[0]!=0xb8 or b[5]!=0xe8:return None
  helper=(parent+10+_U(b,6)[0])&MASK
  if helper not in self.names.get('__EH_prolog',()):return None
  return (_U(b,1)[0]-self.pe.base)&MASK
 def handler_rva(self,parent):
  # The proof's note of the handler a parent's __EH_prolog loads; None for any other frame form (inline SEH pushes
  # its handler instead), which prologue_handler deliberately does not guess (m02 2026-11-17: '%X' % None crashed).
  h=self.frame_handler(parent)[0]
  return '0x%08X'%h if h is not None else None
 def frame_handler(self,parent):
  """Read the installed (handler RVA, frame form) from the retail prologue, or return (None, None).
  'eh-prolog': mov eax,handler / call __EH_prolog (prologue_handler). 'inline-seh': the C++ EH frame VC7.1 writes inline:
  push -1 ... push offset handler ... mov fs:[0],esp within the prologue, in any of the orders retail schedules
  (55 8B EC 6A FF 68, 6A FF 68 .. 64 A1, 64 A1 .. 6A FF 68, 6A FF 64 A1 .. 68); the pushed constant counts only if its
  target has the handler stub's shape (mov eax,FuncInfo / jmp) and it is the only such push. Nothing else is guessed."""
  cached=self._frame_handler_cache.get(parent)
  if cached is not None:return cached
  h=self.prologue_handler(parent)
  if h is not None:
   result=(h,'eh-prolog');self._frame_handler_cache[parent]=result;return result
  row=self.rows.get(parent)
  if not row or row['size']<12:
   result=(None,None);self._frame_handler_cache[parent]=result;return result
  b=self.pe.read(parent,min(row['size'],48))
  minus1=b.find(_PUSH_MINUS1);install=b.find(_INSTALL_FS0)
  if minus1<0 or minus1>12 or install<0:
   result=(None,None);self._frame_handler_cache[parent]=result;return result
  found=set();limit=install-4;pe_base=self.pe.base
  k=b.find(b'\x68',minus1+2,limit)
  while k>=0:
   target=(_U(b,k+1)[0]-pe_base)&MASK
   try:stub=self.pe.read(target,10)
   except ValueError:pass
   else:
    if stub[0]==0xb8 and stub[5]==0xe9:found.add(target)
   k=b.find(b'\x68',k+1,limit)
  result=(found.pop(),'inline-seh') if len(found)==1 else (None,None)
  self._frame_handler_cache[parent]=result
  return result
 def same_eh_parent_family(self,a,b):
  aa=self.frame_handler(a)[0];bb=self.frame_handler(b)[0]
  return aa is not None and aa==bb
 def witnessed_parents(self,rva,row,binary_parents):
  """Check the complete set of parents for a shared handler or funclet.
  Each entry in eh_parents must identify a code row. For a handler row, each
  parent that installs a handler must install this one. Map each parent RVA to
  its installed handler RVA or None."""
  out={}
  for p in sorted(binary_parents):
   prow=self.rows.get(p)
   if not prow or prow.get('role') not in CODE_ROLES:self.fail('retail EH parent 0x%X of 0x%X has no code row in the map'%(p,rva))
   h=self.frame_handler(p)[0]
   if row['role']=='ehhandler' and h is not None and h!=rva:self.fail('retail EH parent 0x%X installs handler 0x%X, not 0x%X'%(p,h,rva))
   out[p]=h
  return out
 def object_of(self,row):
  """A map row's object id; a preserved contract's 'retained:<id>' is the same object as <id>."""
  o=(row or {}).get('object')
  return o[len('retained:'):] if isinstance(o,str) and o.startswith('retained:') else o
 def folded_eh_owner(self,s,row,expected,context):
  """The linker folds identical EH handlers and unwind funclets across functions, and the map gives the folded copy to
  one of them (or, for a handler, only names it after one). Another function of the same object may use it when the
  compiled handler/funclet belongs to that function's own COMDAT group and, for a handler, carries that function's
  decoration; the caller then compares its bytes and references (FuncInfo, unwind map, funclets) with retail. Returns
  the map's parent, or None."""
  other=expected
  if other is None and row['role']=='ehhandler' and row['name'].startswith('__ehhandler$'):
   named=self.names.get(row['name'][len('__ehhandler$'):])
   other=next(iter(named)) if named and len(named)==1 else None
  if other is None and row['role'] in ('unwind','funclet'):
   # A folded funclet the map gives no parent: only through a handler this check is verifying (a code frame above
   # this one, inside the context function's verified code), mapped in the context function's object, compiled in
   # its COMDAT group. The caller then compares its bytes and references with retail.
   obj=self.object_of(self.rows[context])
   if obj in (None,'unknown') or self.object_of(row)!=obj:return None
   if not any(self.rows.get(f['rva'],{}).get('role')=='ehhandler' for f in self.code_frames):return None
   try:
    if self._root(s['section'])!=self.parent_root(context):return None
   except Unverified:return None
   return context
  if other is None or other not in self.rows:return None
  obj=self.object_of(self.rows[context])
  if obj in (None,'unknown') or self.object_of(self.rows[other])!=obj:return None
  try:
   if self._root(s['section'])!=self.parent_root(context):return None
  except Unverified:return None
  if row['role']=='ehhandler':
   ps=self.paired.get(context)
   if ps is None:
    found=[n for n in self.rows[context]['accepted_names'] if n in self.obj.names]
    ps=found[0] if len(found)==1 else None
   if ps is None or s['name']!='__ehhandler$'+ps:return None
  return other
 def code(self,index,rva,parent=None,member=False):
  s=self.obj.symbols[index];row=self.rows.get(rva)
  if not row:self.fail('code target 0x%X has no mapped identity'%rva)
  role=row['role']
  if member and role!='icf_fold':self.fail('fold member target 0x%X is not a folded body (role %s)'%(rva,role),True)
  if role not in CODE_ROLES:self.fail('code target has non-code map role '+role)
  sname=s['name']
  local=sname.startswith('$L') and role in ('unwind','funclet')
  expected=int(row['parent'],16) if row.get('parent') else None
  bp_entry=self._binary_parents_cache.get(rva)
  if bp_entry is None:
   raw_bp=self._eh_parents.get('0x%08X'%rva) if self._eh_parents else None
   if raw_bp:
    bp_set=frozenset(int(x['parent'],16) for x in raw_bp)
    bp_entry=(bp_set,tuple(sorted(bp_set)))
   else:
    bp_entry=((),())
   self._binary_parents_cache[rva]=bp_entry
  binary_parents,bp_sorted=bp_entry
  context=parent if parent is not None else expected
  is_eh=role in ('unwind','funclet','ehhandler')
  if is_eh and context is None and binary_parents:
   sym_root=self._root(s['section'])
   candidates=[]
   for a in bp_sorted:
    try:
     if sym_root==self.parent_root(a):candidates.append(a)
    except Unverified:continue
   if len(candidates)==1:context=candidates[0]
  if binary_parents and expected is not None and expected not in binary_parents:self.fail('map parent contradicts retail EH operand graph at 0x%X'%rva,True)
  derived=is_eh and context in binary_parents
  shared=derived or is_eh and expected is not None and context is not None and expected!=context and self.same_eh_parent_family(expected,context)
  witnessed=self.witnessed_parents(rva,row,bp_sorted) if shared and binary_parents else {}
  if role=='ehhandler' and shared:
   ps=self.paired.get(context)
   if ps is None:
    found=[n for n in self.rows[context]['accepted_names'] if n in self.obj.names]
    ps=found[0] if len(found)==1 else None
   if (ps is None or sname!='__ehhandler$'+ps) and sname!='__ehhandler$'+(self.folded_frame_symbol(context) or ''):
    self.fail('shared EH alias has no exact compiled parent decoration',True)
  content_shared=None
  # Only inside the context function's own verified code: retail's operand there is the evidence that it uses this copy.
  if not shared and is_eh and context is not None and context in self.rows and expected!=context      and any(frame['rva']==context for frame in self.code_frames):
   content_shared=self.folded_eh_owner(s,row,expected,context)
  # member: an extra bound to this folded body by retail's own operand (emission_policy.fold_member). Its name is
  # not one the map lists here; everything but the name is checked, and the proof says the name is unproven.
  why=None if local or shared or content_shared or member else self.identity(sname,row['accepted_names'],{})
  fold=folded_identity(sname,[row['name']]) if role in ('comdat','icf_fold') and not member else None
  unmapped_fold=None
  if member:self.proofs.append({'kind':'icf-fold-member','rva':'0x%08X'%rva,'compiled':sname,'listed_as':sorted(row['accepted_names']),'name':'unproven: the map does not list it at this address'})
  if why and not fold and self.code_frames and role in ('icf_fold','comdat') and why.startswith('compiled as ') and not self.names.get(sname) and not self.extra_name_index.get(_anon_norm(sname)):
   # The linker folded identical bodies; the map names one member and has no row for this one. Its body is still
   # compared below; the name stays unproven until the map lists it.
   unmapped_fold='fold name absent from map at 0x%X: compiled %s, map row %s'%(rva,sname,row['name'])
  elif why and not fold:self.fail('code target identity at 0x%X: '%rva+why,True)
  # A COMDAT kept in another unit (kept_elsewhere): this copy is discarded at link, so the reference is proven by
  # name, as a call into another unit is, and its body is judged in the unit the map places it in. Only when the map
  # row names this symbol exactly: a row with placeholder names only (identity allows a rename) has no name to prove
  # the reference by, so its body is compared as before (batch8: batch6 let placeholder rows through).
  if self.code_frames and self.unit and why is None and not fold and role in ('comdat','owned') and not _is_compiler_local(sname):
   accepted=row['accepted_names']
   named_exactly=sname in accepted or ('?A0x' in sname and _anon_norm(sname) in {_anon_norm(n) for n in accepted})
   if named_exactly and self.kept_elsewhere(index,rva):
    self.bind(index,rva)
    self.proofs.append({'kind':'comdat-kept-elsewhere','rva':'0x%08X'%rva,'name':sname,'map_object':row.get('object') or row.get('object_id') or 'unknown'})
    return
  if is_eh:
   if not content_shared and (expected is None and not derived or context is not None and expected!=context and not shared):self.fail('wrong funclet/handler parent at 0x%X'%rva,True)
   parent=context if shared or content_shared else expected
   if self._root(s['section'])!=self.folded_frame_root(parent):self.fail('COFF associative parent differs at 0x%X'%rva,True)
   if content_shared:self.proofs.append({'kind':'content-shared-EH','rva':'0x%08X'%rva,'map_parent':('0x%08X'%content_shared if content_shared!=context else None),'compiled_parent':'0x%08X'%context})
   if shared:
    h_rva,h_frame=self.frame_handler(parent)
    self.proofs.append({'kind':'binary-shared-EH-parent','rva':'0x%08X'%rva,'canonical_parent':('0x%08X'%expected if expected is not None else None),'compiled_parent':'0x%08X'%parent,'handler_rva':('0x%08X'%h_rva if h_rva is not None else None),'frame':h_frame,
     'witnessed_parents':['0x%08X'%p for p in sorted(witnessed)],'handlers':{'0x%08X'%p:('0x%08X'%h if h is not None else None) for p,h in sorted({**witnessed,parent:h_rva}.items())}})
  self.bind(index,rva)
  n=self._extent(index,code=True);span=self._function_span(rva);size=span['size']
  if span['problems']:self.fail('; '.join(span['problems']))
  loc=self.obj.loc(index)
  blob=self.obj.bytes(loc,n)
  # Alignment bytes may end a section; never strip an instruction or the beginning of another function.
  if n>size and not blob[size:].lstrip(b'\xcc'):n=size
  if n!=size:self.fail(('dependency: callee ' if self.code_frames else '')+'code extent %d != retail %d at 0x%X'%(n,size,rva),not self.code_frames)
  cb=blob if len(blob)==size else blob[:size]
  reg=self.terminator_registrar(row) if role=='terminator' else None
  context=parent if role in ('unwind','funclet','ehhandler','thunk') else reg if reg is not None and self.rows[reg]['role'] not in ('initializer','terminator') else rva
  if role=='thunk':
   raw=cb;ret=self.pe.read(rva,size)
   tail=[(o,k,j) for o,k,j in self.obj.relocs(loc,size) if k==20 and o+4==size and o>0 and raw[o-1]==0xe9]
   if len(tail)!=1:self.fail('thunk has no unique terminal direct-jump target')
   off=tail[0][0];target=(rva+off+4+_U(ret,off)[0])&MASK
   if expected is not None and expected!=target:self.fail('map thunk parent differs from retail tail-jump target',True)
   self.proofs.append({'kind':'thunk-target','rva':'0x%08X'%rva,'target':'0x%08X'%target})
  frame={'index':index,'rva':rva,**span};self.code_frames.append(frame);mark=len(self.unproven)
  try:self.block(loc,rva,size,context,'code',_cb=cb)
  finally:self.code_frames.pop()
  if role in ('initializer','terminator'):self.global_parent(index,rva,row,size,mark)
  if span['inline_tables']:self.proofs.append({'kind':'function-jump-table-extent','rva':'0x%08X'%rva,'code_size':span['code_size'],'comparison_size':size,'tables':[r['rva'] for r in span['inline_tables']]})
  if fold:self.proofs.append({**fold,'rva':'0x%08X'%rva})
  if unmapped_fold:self.unproven.append(unmapped_fold)
 def _single_local(self,index,sec,section):
  # Neighboring definitions in a shared section can move independently as
  # the file is rebuilt. Only a standalone select-any data contribution
  # fixes the local's offset and full initialized extent by itself.
  if self.obj.comdat.get(sec)!=2 or section['name'] not in ('.rdata','.data','.bss'):return False
  if self._data_owners is None:
   owners={}
   for i,s in enumerate(self.obj.symbols):
    k=s.get('section',0)
    if k<=0 or not s.get('name'):continue
    if s.get('storage')==3 and s.get('aux') and s['name']==self.obj.sections[k-1]['name']:continue
    owners[k]=i if k not in owners else None
   self._data_owners=owners
  return self._data_owners.get(sec)==index
 def _record_local(self,index,rva):
  # Width is a COFF fact. An address is usable only while its binding is
  # live and firm. In particular, neither a rollback nor a hint reserves it.
  sym=self.obj.symbols[index];sec=sym['section']
  if sec<=0 or sym.get('storage')!=3:return
  section=self.obj.sections[sec-1]
  if section['name'] not in ('.bss','.data') or not section['characteristics']&0x80000000:return
  if not self._single_local(index,sec,section):return
  size=self._extent(index)
  if size<=0:return
  self._local_sizes[index]=size
  key=index,rva
  self._local_depth[key]=min(len(self.code_frames),self._local_depth.get(key,65))
 def _storage_overlaps(self,placements):
  if len(self._local_sizes)<2:return
  spans=sorted({(a,a+self._local_sizes[i],i) for i,a in placements if i in self._local_sizes})
  for k,(a,end,i) in enumerate(spans):
   for j in range(k+1,len(spans)):
    b,_,other=spans[j]
    if b>=end:break
    if self.obj.symbols[i]['name']==self.obj.symbols[other]['name']:continue
    yield i,a,other,b
 def storage_conflicts(self,placements):
  """Retain a deterministic witness for each disputed contribution in a report."""
  hits={}
  for i,a,other,b in self._storage_overlaps(placements):
   hits.setdefault(i,(a,other,b))
   hits.setdefault(other,(b,i,a))
  return hits
 def _check_local_storage(self):
  if not self._local_depth:return
  # Wait for the entire walk. The order of a call and a load must not
  # decide whether a callee's disagreement is charged to the caller.
  # Check all pairs. A larger callee span may overlap both direct loads.
  firm=((i,a) for i,a in self.bindings.items() if i not in self.soft)
  dependency=None
  for i,a,j,b in self._storage_overlaps(firm):
   why='overlapping writable locals: %s at 0x%X and %s at 0x%X'%(self.obj.symbols[i]['name'],a,self.obj.symbols[j]['name'],b)
   if self._local_depth.get((i,a),2)<=1 and self._local_depth.get((j,b),2)<=1:self.fail(why,True)
   dependency=why
  if dependency:self.fail('dependency: callee '+dependency)
 def local_referrers(self,parent,rva):
  """Only the enclosing function, its children and its registered terminators may refer to a local."""
  allowed={parent}
  allowed.update(self.children.get(parent,()))
  for a in self.children.get(rva,()):
   row=self.rows[a]
   if row.get('role')=='terminator' and self.terminator_registrar(row)==parent:allowed.add(a)
  return allowed
 def terminator_registrar(self,row):
  """The mapped code row that registers this terminator with atexit, from map evidence, or None."""
  m=_ATEXIT_REG.search((row or {}).get('evidence') or '')
  if not m:return None
  reg=int(m.group(1),16)
  return reg if reg in self.rows else None
 def global_parent(self,index,rva,row,size,mark):
  """An initializer or terminator is placed by position (.CRT$XCU slot or atexit operand) and has no name to prove.
  What ties it to the object it constructs or destroys is the global the map gives as its parent: a non-code relocation
  in its own body, compared above, must be bound to that global's address (store target, constructor `this`, or
  destructor `this`). The binding comes from reference(), so the global's own identity is proven too; an unproven
  reference binds nothing and the row stays unproven with that reason."""
  if not row.get('parent'):self.fail('initializer/terminator has no global parent in the map')
  parent=int(row['parent'],16)
  syms=self.obj.symbols;bindings=self.bindings
  for _off,typ,j in self.obj.relocs(self.obj.loc(index),size):
   if typ==0:continue
   name=syms[j]['name']
   if bindings.get(j)==parent and not self.code_loc(j):
    self.proofs.append({'kind':'global-parent','rva':'0x%08X'%rva,'role':row['role'],'global':'0x%08X'%parent,'name':name});return
   for k in self._defined_indices(name):
    if bindings.get(k)==parent and not self.code_loc(k):
     self.proofs.append({'kind':'global-parent','rva':'0x%08X'%rva,'role':row['role'],'global':'0x%08X'%parent,'name':name});return
  why='initializer/terminator global-parent write association is not proven: no reference in its body is bound to 0x%X'%parent
  if len(self.unproven)>mark:self.unproven.append(why)
  else:self.fail(why)
 def block(self,loc,rva,size,parent=None,kind='data',*,_cb=None,_tb=None,_rels=None,_bytes_only=False):
  key=(loc,rva,size,parent,kind)
  cached_notes=None if _bytes_only else self.done.get(key)
  if cached_notes is not None:
   if cached_notes:self.unproven.extend(cached_notes)
   return
  if key in self.active:return
  self.nodes+=1
  if self._seen is not None:
   self._seen.add(key)
   if len(self._seen)>_MAX_BLOCKS or self.nodes+self.batch_nodes>_MAX_VISITS:raise _BatchLimit
  if (self._seen is None and self.nodes>_MAX_BLOCKS) or len(self.active)>64:self.fail('comparison graph exceeds resource bound')
  self.active.add(key)
  try:
   cb=self.obj.bytes(loc,size) if _cb is None else _cb
   tb=self.pe.read(rva,size) if _tb is None else _tb
   rels=self.obj.relocs(loc,size) if _rels is None else _rels
   if len(cb)!=size or len(tb)!=size:self.fail('incomplete relocation comparison extent',True)
   active_rels=[];prev_start=-4;prev_end=0;mask=None;has_neg=False
   for off,typ,index in rels:
    if typ==0:continue
    if typ not in (6,7,20):self.fail('unsupported i386 relocation type %d'%typ)
    if off+4>size:self.fail('relocation operand crosses compared extent',True)
    if mask is None:
     if off>=prev_end:
      prev_start=off;prev_end=off+4
     elif off>=0 and off+4>prev_start:
      self.fail('overlapping relocation operands',True)
     else:
      mask=bytearray(size)
      for p_off,_,_ in active_rels:mask[p_off:p_off+4]=b'\1\1\1\1'
      if off<0:has_neg=True
      if any(mask[off:off+4]):self.fail('overlapping relocation operands',True)
      mask[off:off+4]=b'\1\1\1\1'
    else:
     if off<0:has_neg=True
     if any(mask[off:off+4]):self.fail('overlapping relocation operands',True)
     mask[off:off+4]=b'\1\1\1\1'
    active_rels.append((off,typ,index))
   if not active_rels:
    diff=cb!=tb
   elif has_neg:
    diff=any(a!=b and not mask[i] for i,(a,b) in enumerate(zip(cb,tb)))
   elif len(active_rels)*4==size:
    diff=False
   else:
    mv_cb=memoryview(cb);mv_tb=memoryview(tb);pos=0;diff=False
    if mask is None:
     for off,_,_ in active_rels:
      if pos<off and mv_cb[pos:off]!=mv_tb[pos:off]:diff=True;break
      pos=off+4
    else:
     for off in sorted(o for o,_,_ in active_rels):
      if pos<off and mv_cb[pos:off]!=mv_tb[pos:off]:diff=True;break
      pos=off+4
    if not diff and pos<size and mv_cb[pos:size]!=mv_tb[pos:size]:diff=True
   if diff:
    # A callee compiled in this unit that does not match yet leaves the reference unproven, not wrong.
    dependency=(kind=='code' or _bytes_only) and len(self.code_frames)>1
    self.fail(('dependency: callee ' if dependency else '')+'%s bytes differ at retail 0x%X'%(kind,rva),not dependency)
   if _bytes_only:
    # An initialized pointer table may consist entirely of relocated words.
    # Inspect direct string targets too, without binding a proposed address.
    if kind=='parent-local':
     for off,typ,index in active_rels:
      if typ!=6 or off<0:continue
      sym=self.obj.symbols[index]
      if sym['section']<=0 or not sym['name'].startswith(('??_C@','$SG')):continue
      target=(_U(tb,off)[0]-self.pe.base-_U(cb,off)[0])&MASK
      length=self._extent(index)
      if length<=0:continue
      if not self.in_image(target):
       dep=len(self.code_frames)>1
       self.fail(('dependency: callee ' if dep else '')+'literal outside retail image at 0x%X'%target,not dep)
      try:self.block(self.obj.loc(index),target,length,parent,'literal',_bytes_only=True)
      except ValueError:continue  # Unreadable content cannot establish a mismatch.
    return
   mark=len(self.unproven);absolute={};conflict=None
   for off,typ,index in active_rels:
    addend=_U(cb,off)[0];operand=_U(tb,off)[0]
    try:self.reference(index,typ,addend,operand,rva+off,cb,off,parent,kind)
    except Unverified as exc:self.unproven.append(str(exc))
    # One i386 DIR32 symbol in one code block has one linked address.
    # Even if its identity is unknown, two sites must agree after subtracting
    # their own addends. Leave established target errors to reference().
    if typ==6 and kind=='code' and off>=0:
     address=(operand-addend)&MASK
     if absolute.setdefault(index,address)!=address and conflict is None:
      conflict='inconsistent relocation binding for %s: DIR32 operands disagree in code at 0x%X'%(self.obj.symbols[index]['name'],rva)
   if not conflict:
    # An unresolved site need not bind anything. A later reference in
    # this walk (e.g. a registered destructor) can still establish the
    # same static's address. Compare only after walking all the sites.
    for index,address in absolute.items():
     if index not in self.bindings or index in self.soft:continue
     sym=self.obj.symbols[index];sec=sym['section']
     if (sec>0 and sym.get('storage')==3 and address!=(self.pe.base+self.bindings[index])&MASK
         and self._single_local(index,sec,self.obj.sections[sec-1])):
      conflict='inconsistent relocation binding for %s: DIR32 disagrees with a bound local at 0x%X'%(sym['name'],rva)
      break
   if conflict:
    if len(self.code_frames)<=1:self.fail(conflict,True)
    self.unproven.insert(mark,'dependency: callee '+conflict)
   self.done[key]=self.unproven[mark:];self.proofs.append({'kind':kind,'rva':'0x%08X'%rva,'size':size,'compiled_section':loc[0],'compiled_offset':loc[1]})
  finally:self.active.remove(key)
 def local_label(self,index,target,addend,parent,container):
  """A $L label (catch block, continuation) in the .text section of exactly one real compiled function is
  that function's code: proven when retail's operand is the function's retail address plus the label's offset, inside
  its row. The function's retail address is the code frame comparing it, else the EH parent whose COFF root it is. A
  catch block (a $L code symbol) must also be named by retail's FuncInfo-catch-action record for that parent."""
  s=self.obj.symbols[index];sec=s['section']
  if not s['name'].startswith('$L') or sec<=0 or self.obj.sections[sec-1]['name']!='.text':return False
  funcs=self._section_func_index()[1].get(sec)
  if not funcs or len(funcs)!=1 or funcs[0]>s['value']:return False
  base=funcs[0];frva=fsize=None
  for frame in reversed(self.code_frames):
   if self.obj.symbols[frame['index']]['section']==sec:frva,fsize=frame['rva'],frame['size'];break
  if frva is None and parent is not None:
   if self._root(sec)!=self.parent_root(parent):return False
   frva,fsize=parent,self._function_span(parent)['size']
  if frva is None:return False
  offset=((s['value']+addend)&MASK)-base
  if not 0<=offset<fsize:self.fail('local label %s lies outside its function row 0x%X'%(s['name'],frva),True)
  expected=(frva+offset)&MASK
  if target!=expected:self.fail('local label %s target 0x%X, expected 0x%X'%(s['name'],target,expected),True)
  catch=bool(s.get('type',0)&32)
  if catch and not any(int(r['parent'],16)==frva and r.get('kind')=='FuncInfo-catch-action' for r in self._eh_parents.get('0x%08X'%expected,())):
   self.fail('catch block %s at 0x%X has no retail FuncInfo-catch-action record for 0x%X'%(s['name'],expected,frva))
  self.bind(index,(frva+s['value']-base)&MASK)
  self.proofs.append({'kind':'catch-block' if catch else 'local-label','name':s['name'],'rva':'0x%08X'%expected,'function':'0x%08X'%frva,'offset':offset,'container':container})
  return True
 def switch_reference(self,index,target,addend,parent):
  symbol=self.obj.symbols[index]
  if parent is None or not self.code_frames:return False
  if symbol.get('storage')!=3 or symbol.get('type',0)&32 or symbol['section']<=0:return False
  sname=symbol['name'];is_local=sname.startswith('$L')
  if not (is_local or sname==self.obj.sections[symbol['section']-1]['name']):return False
  if not any(frame['rva']==parent and frame['tables'] for frame in self.code_frames):return False
  # $L compiler labels are scoped to this COFF function, not global map identities.
  known=() if is_local else self.names.get(sname,())
  if known and any(self.rows[a]['role']!='jumptable' or self.rows[a].get('parent')!='0x%08X'%parent for a in known):return False
  if any(c.get('proven') for c in self.named.get(sname,{}).get('candidates',())):return False
  for frame in reversed(self.code_frames):
   if frame['rva']!=parent or not frame['tables']:continue
   root=self.obj.symbols[frame['index']]
   if symbol['section']!=root['section']:continue
   offset=((symbol['value']+addend)&MASK)-root['value']
   if not 0<=offset<frame['size']:continue
   expected=(frame['rva']+offset)&MASK
   if known and ((expected-addend)&MASK) not in known:self.fail('wrong mapped jump-table identity',True)
   if target!=expected:self.fail('switch-local target differs: 0x%X expected 0x%X'%(target,expected),True)
   self.bind(index,(frame['rva']+symbol['value']-root['value'])&MASK)
   self.proofs.append({'kind':'switch-local-reference','name':sname,'rva':'0x%08X'%target,'parent':'0x%08X'%parent,'offset':offset});return True
  return False
 def reference(self,index,typ,addend,operand,place,body,off,parent,container):
  s=self.obj.symbols[index];name=s['name'];sec=s['section']
  if sec==0:
   definitions=self._defined_indices(name)
   if definitions:
    if len(definitions)!=1:self.fail('multiple compiled definitions of '+name)
    return self.reference(definitions[0],typ,addend,operand,place,body,off,parent,container)
  if index in self.obj.weak:
   preferred_known=bool(self.names.get(name)) or any(c.get('proven') for c in self.named.get(name,{}).get('candidates',()))
   if not preferred_known:
    default,policy=self.obj.weak[index];target=self.obj.symbols[default]
    # VC7.1 emits a library-search weak vector-dtor reference with a scalar-dtor default.
    # Only a retail-identified vtable slot supplies selection evidence; ordinary weak references stay unknown.
    if policy!=2 or container!='vtable-slots' or not name.startswith('??_E') or target['name']!='??_G'+name[4:]:self.fail('weak external selection has no verified retail vtable/default contract: '+name)
    if default==index:self.fail('cyclic COFF weak external',True)
    self.proofs.append({'kind':'coff-deleting-dtor-default','preferred':name,'default':target['name'],'slot_rva':'0x%08X'%place,'search_policy':policy})
    return self.reference(default,typ,addend,operand,place,body,off,parent,container)
  if name=='__except_list':
   # The x86 linker absolute is VA zero. It is valid only as an FS segment operand, never generic data.
   fs=(off>=2 and body[off-2:off] in (b'\x64\xa1',b'\x64\xa3')) or (off>=3 and body[off-3]==0x64 and body[off-2] in (0x8b,0x89) and body[off-1]&0xc7==5)
   if typ!=6 or addend!=0 or operand!=0 or not fs:self.fail('__except_list requires an exact fs:[0] MOV operand',True)
   self.proofs.append({'kind':'special','name':name,'place':'0x%08X'%place});return
  if name in ('___ImageBase','__ImageBase'):
   if typ!=6 or operand!=(self.pe.base+addend)&MASK:self.fail('wrong __ImageBase operand',True)
   return
  if sec==-1:
   expected=(s['value']+addend)&MASK
   if typ not in (6,7) or operand!=expected:self.fail('absolute COFF symbol value differs: '+name,True)
   return
  target=(operand-self.pe.base if typ==6 else operand if typ==7 else place+4+operand)&MASK
  rva=(target-addend)&MASK
  # An immediate outside the image cannot identify a referenced address.
  if not (self.in_image(target) or self.in_image(rva)):self.fail('retail operand at 0x%X is outside the image (0x%X): '%(place,operand)+name,True)
  if sec>0 and parent is not None and self.code_frames and s.get('storage')==3 and not (s.get('type',0)&32):
   if self.switch_reference(index,target,addend,parent):return
  if sec>0 and name.startswith('$L') and self.local_label(index,target,addend,parent,container):return
  if name.startswith('??_7'):
   self.vtable(index,rva,parent);return
  if sec>0 and name.startswith('$L') and self.code_loc(index):self.code(index,rva,parent);return
  if sec>0 and name.startswith('$T') and self.obj.sections[sec-1]['name'].startswith('.xdata') and container=='code':self.funcinfo(index,rva,parent);return
  # _$E<n> is numbered per object: every object's _$E2 shares the name. It never binds by name; a defined one is
  # bound below by retail's operand at this site (code()), and an undefined one cannot occur.
  if sec<=0 and name.startswith('__imp_'):
   alias=self.import_alias_slots().get(rva,False)
   if alias is None:
    # Competing thunks obscure which spelling the slot represents, but
    # cannot change the DLL's alias class into an unrelated import.
    imp=self.pe.imports[rva];want=pe_import_name(name)
    if want!=imp['name'] and want not in IMPORT_ALIASES.get((imp['dll'].lower(),imp['name']),()):
     self.fail('import slot 0x%X is %s!%s or an alias; compiled %s'%(rva,imp['dll'],imp['name'],name),True)
    self.fail('import slot 0x%X: the map\'s import thunks through it name different imports'%rva)
   if alias and alias.get('single'):
    want=pe_import_name(name)
    if want!=alias['own'] and want in alias['names']:
     self.bind(index,rva)
     self.proofs.append({'kind':'pe-import-alias','name':name,'rva':'0x%08X'%rva,'import':alias['import'],'thunk':None,'thunk_name':None,'class':sorted(alias['names'])});return
    alias=False                                       # its own name, or another import: the import-directory rule decides
   if alias:
    if pe_import_name(name)!=alias['name']:
     self.fail('import slot 0x%X is the %s alias slot (map import thunk 0x%08X %s jumps through it; retail names it %s); compiled %s'%(rva,alias['name'],alias['thunk'],alias['thunk_name'],alias['import'],name),True)
    self.bind(index,rva)
    self.proofs.append({'kind':'pe-import-alias','name':name,'rva':'0x%08X'%rva,'import':alias['import'],'thunk':'0x%08X'%alias['thunk'],'thunk_name':alias['thunk_name']});return
  local_name=_is_compiler_local(name)
  if local_name:
   choices=();proven=();candidates=()
  else:
   entry=self.named.get(name)
   raw_cands=entry.get('candidates') if entry else None
   if not raw_cands:
    choices=self.names.get(name) or ();proven=();candidates=()
   else:
    static=sec>0 and s.get('storage')==3
    nkey=(name,static);cached=self._named_cache.get(nkey)
    if cached is None:
     if any(v.get('scope') or v.get('evidence_class')=='R' for v in raw_cands):
      candidates=[v for v in raw_cands if self.candidate_applies(v,s)]
     else:
      candidates=raw_cands
     proven=[v for v in candidates if v.get('proven')]
     map_choices=self.names.get(name)
     if proven:
      c_set=set(map_choices) if map_choices else set()
      c_set.update(int(v['rva'],16) for v in proven)
      choices=frozenset(c_set)
     else:
      choices=map_choices or ()
     cached=(choices,proven,candidates);self._named_cache[nkey]=cached
    else:
     choices,proven,candidates=cached
  if choices:
   if rva not in choices:self.fail('wrong named target '+name+': 0x%X expected %s'%(rva,','.join(hex(x) for x in sorted(choices))),True)
   if len(choices)!=1:
    duplicate_import=bool(proven) and all(v['kind'] in ('iat','runtime-import-thunk') and v.get('import_identity') for v in proven) and len({v['import_identity'] for v in proven})==1 and not self.names.get(name)
    if not duplicate_import:self.fail('ambiguous name identity '+name)
   self.bind(index,rva)
   if sec>0:
    if self.code_loc(index):self.code(index,rva,parent)
    else:
     self._record_local(index,rva)
     n=self._extent(index)
     if n>0:self.named_data(index,rva,n,parent,name)
   if not proven:evidence='map-row'
   elif len(proven)==1:evidence=proven[0]['evidence_class'] or 'map-row'
   else:evidence=','.join(sorted({v['evidence_class'] for v in proven})) or 'map-row'
   self.proofs.append({'kind':'named','name':name,'rva':'0x%08X'%rva,'evidence':evidence});return
  if sec<=0 and name.startswith('__imp_'):
   # The retail PE's own import directory names every IAT slot (DLL and function): an import is proven when the slot
   # retail's operand points at carries the compiled declaration's name, and wrong when it carries another import.
   slot=getattr(self.pe,'imports',{}).get(rva)
   if slot is not None and slot.get('name'):
    if slot['name']==pe_import_name(name):
     self.bind(index,rva);self.proofs.append({'kind':'pe-import-directory','name':name,'rva':'0x%08X'%rva,'import':'%s!%s'%(slot['dll'],slot['name'])});return
    self.fail('import slot 0x%X is %s!%s; compiled %s'%(rva,slot['dll'],slot['name'],name),True)
  if sec<=0:
   self.fail('unproven external '+name+': '+ ('; '.join(v.get('why','hypothesis only') for v in candidates) if candidates else 'no mapped/import/reference-proven identity'))
  if self.code_loc(index):
   # Local funclets and code emitted under placeholder map names are checked by identity and associative parent.
   self.code(index,rva,parent);return
  loc=self.obj.loc(index);section=self.obj.sections[sec-1]
  if section['name'].startswith('.xdata') and name.startswith('$T') and container=='code':
   self.funcinfo(index,rva,parent);return
  literal=name.startswith(('??_C@','__real@','__xmm@','$SG','??_R0'))
  n=None
  if literal:
   # A literal has initialized contents: retail's operand never points into a section's zero-filled tail (.bss),
   # however equal the bytes look there (s04 2026-11-17: INI's "" bound to a 1-byte .bss object at 0x009DF5B8).
   n=self._extent(index);extent=n if n>1 else 1;target_section=self.pe.section(rva,extent)
   if 'raw_size' in target_section and rva+extent>target_section['rva']+target_section['raw_size']:
    self.fail('literal %s bound to zero-filled (uninitialized) retail data at 0x%X'%(name,rva),True)
  local_readonly=s.get('storage')==3 and not section['characteristics']&0x80000000
  local_static=parent is not None and any(an and an in name for an in self.rows.get(parent,{}).get('accepted_names',()))
  readonly=not section['characteristics']&0x80000000 and not section['characteristics']&32
  content_readonly=False
  if readonly and not (literal or local_readonly or local_static):
   if n is None:n=self._extent(index)
   target_section=self.pe.section(rva,n)
   flags=target_section['flags']
   if flags&0x20000020:self.fail('read-only content target is executable: '+name,True)
   # Retail game.dat's .rdata carries the write flag (0xC0000040); only another writable section is mutable data.
   if flags&0x80000000 and target_section.get('name')!='.rdata':self.fail('read-only content target is writable: '+name,True)
   content_readonly=True
  if not (literal or local_readonly or local_static or content_readonly):self.fail('named data has no proven identity: '+name)
  if local_static:
   # A parent-encoded compiler local must have only that parent's references (including its funclets and any
   # atexit terminator the parent registers for this local).
   # A DIR32 places the section after subtracting the addend and the
   # symbol's offset. Do not assume the pointer itself is aligned.
   single=(container=='code' and typ==6 and off>=0 and s.get('storage')==3 and
           not literal and self._single_local(index,sec,section))
   align=(section['characteristics']>>20)&15
   if single and 2<=align<=14 and (self.pe.base+rva-s['value'])&((1<<(align-1))-1):
    dep=len(self.code_frames)>1
    self.fail(('dependency: callee ' if dep else '')+'inconsistent relocation binding for %s: DIR32 implies a misaligned local section at 0x%X'%(name,place),not dep)
   item=self.data_items.get(rva)
   allowed=self.local_referrers(parent,rva)
   refs=set(int(x,16) for x in _HEX_RVA.findall(item.get('referenced_by_rvas',''))) if item else set()
   if not refs or not refs<=allowed:
    # The absence of a referrer cannot prove a target wrong. A disagreement
    # in the initialized bytes outside relocation fields can. Inspect these
    # bytes without adding bindings, cached blocks or proofs.
    if single and section['name'] in ('.rdata','.data') and section['characteristics']&0x40:
     length=self._extent(index)
     if length>0:self.block(loc,rva,length,parent,'parent-local',_bytes_only=True)
    self.fail('mutable local has no exclusive parent-reference evidence: '+name)
   self._record_local(index,rva)
  self.bind(index,rva)
  if n is None:n=self._extent(index)
  if n<=0:self.fail('anonymous data has no bounded compiled extent: '+name)
  self.block(loc,rva,n,parent,'literal' if literal else 'parent-local' if local_static else 'anonymous-data')
  if content_readonly:self.proofs.append({'kind':'content-proven-readonly','name':name,'rva':'0x%08X'%rva,'size':n,'identity':'content/reference binding; spelling not established'})
  if self._typed_tables:
   rva_hex='0x%08X'%rva;tt=self._typed_tables.get(rva_hex)
   if tt is not None:self.proofs.append({'kind':'binary-parser-table','rva':rva_hex,'types':tt})
 def require_retail_code(self,rva,context):
  ranges=self._pe_section_ranges()
  if ranges is not False:
   for lo,hi,flags in ranges:
    if lo<=rva<hi:
     if not flags&32:self.fail(context+' points at non-code retail memory',True)
     return
   raise ValueError('retail range outside image: 0x%X+1'%rva)
  if not self.pe.section(rva,1)['flags']&32:self.fail(context+' points at non-code retail memory',True)
 def require_code_pointer(self,index,context):
  sym=self.obj.symbols[index]
  if sym['section']>0:
   if not self.code_loc(index):self.fail(context+' points at a non-code COFF section',True)
  elif sym['section']==0:
   if not sym.get('type',0)&32:self.fail(context+' unresolved target is not a function symbol',True)
  else:self.fail(context+' points at an absolute/data symbol',True)
 def vtable(self,index,rva,parent):
  s=self.obj.symbols[index];name=s['name'];candidates=self.tables.get(name,[])
  if candidates:
   vt=self._vtable_cache.get(name)
   if vt is None:
    by_rva={}
    for v in candidates:
     a=int(v['rva'],16)
     if a not in by_rva:by_rva[a]=v
    vt=(frozenset(by_rva),by_rva);self._vtable_cache[name]=vt
   allowed,by_rva=vt
  else:
   allowed=();by_rva=None
  if candidates and rva not in allowed:self.fail('wrong vtable target '+name+' at 0x%X'%rva,True)
  # By content when the map does not bind this name to exactly one table (no entry: often identical tables the
  # linker folded under another class's name; several entries): retail's table at the operand's address is
  # compared slot by slot with the compiled one, every slot target through the same resolver. Its length is the
  # one listed for that address. Reject a size mismatch so a constructor cannot
  # receive credit without accounting for all of its vtable slots.
  # Only where the map leaves the listed extent open (open_length) is a length it allows unproven: the compiled
  # slots are still compared against retail's, and a wrong slot is wrong.
  content=not candidates or len(allowed)!=1
  if content:
   sizes=self.table_sizes.get(rva,set())
   if len(sizes)!=1:self.fail(('vtable has no unambiguous class mapping: ' if not candidates else 'multiple class vtable locations need primary/secondary identity: ')+name)
  if s['section']<=0:self.fail('compiled vtable is undefined; cannot check its slots: '+name)
  listed=next(iter(sizes))*4 if content else int(by_rva[rva]['slots'])*4
  size=listed;open_note=None;compiled=self._extent(index)
  if compiled!=listed:
   why=('vtable length %d differs from the retail table listed at 0x%X (%d slots): %s'%(compiled//4,rva,listed//4,name) if content else
        'vtable slot count differs for %s (compiled %d, listed %d at 0x%X)'%(name,compiled//4,listed//4,rva))
   if compiled%4 or not self.open_length(rva,compiled//4):self.fail(why,True)
   open_note=why+'; the map leaves this extent open (%s)'%self.table_open[rva][0];size=compiled
  loc=self.obj.loc(index);rel=self.obj.relocs(loc,size)
  by_offset={}
  for o,t,j in rel:
   if t==0:continue
   if o in by_offset:by_offset[o]=None
   else:by_offset[o]=(t,j)
  tb=None
  if size>0:
   try:tb=self.pe.read(rva,size)
   except ValueError:tb=None
  pe_base=self.pe.base
  for offset in range(0,size,4):
   entry=by_offset.get(offset)
   if entry is None or entry[0]!=6:self.fail('vtable slot has no exact DIR32 function relocation',True)
   self.require_code_pointer(entry[1],'vtable slot')
   word=_U(tb,offset)[0] if tb is not None else _U(self.pe.read(rva+offset,4),0)[0]
   self.require_retail_code(word-pe_base,'vtable slot')
  self.bind(index,rva)
  try:self.block(loc,rva,size,parent,'vtable-slots',_tb=tb,_rels=rel)
  except Mismatch as exc:
   if '[vtable ' in str(exc):raise                    # already named by an inner table
   # Name the table and slot: the work lists turn this into 'declare the override retail has in slot k'.
   raise Mismatch('%s [vtable %s at 0x%X slot %s]'%(exc,name,rva,self.slot_of(loc,rva,size,str(exc))))
  if content:self.proofs.append({'kind':'vtable-content','rva':'0x%08X'%rva,'compiled':name,'slots':size//4,'listed_as':sorted(self.table_names.get(rva,()))})
  if open_note:self.fail(open_note)          # slots compared and equal; the length itself stays unproven
 def slot_of(self,loc,rva,size,why):
  """The slot index a vtable mismatch refers to (by the compiled target name and retail address it names), or '?'."""
  m=_SLOT_WRONG_NAMED.match(why)
  if m:compiled,retail=m.group(1),int(m.group(2),16)
  else:
   m=_SLOT_IDENTITY.match(why)
   if not m:return '?'
   compiled,retail=m.group(2),int(m.group(1),16)
  syms=self.obj.symbols;pe_base=self.pe.base
  for off,typ,j in self.obj.relocs(loc,size):
   if typ and syms[j]['name']==compiled and (_U(self.pe.read(rva+off,4),0)[0]-pe_base)&MASK==retail:return str(off//4)
  return '?'
 def funcinfo(self,index,rva,parent):
  if parent is None:self.fail('FuncInfo has no identified parent')
  loc=self.obj.loc(index)
  if self._root(loc[0])!=self.folded_frame_root(parent):self.fail('FuncInfo belongs to a different COFF parent',True)
  cb=self.obj.bytes(loc,28);tb=self.pe.read(rva,28)
  if _U(cb,0)[0]!=0x19930520 or _U(tb,0)[0]!=0x19930520:self.fail('wrong/unsupported VC7.1 FuncInfo magic',True)
  for off in (0,4,12,20):
   if _U(cb,off)[0]!=_U(tb,off)[0]:self.fail('FuncInfo field 0x%X differs'%off,True)
  states,tries,ips=_U(cb,4)[0],_U(cb,12)[0],_U(cb,20)[0]
  if states>4096 or tries>512 or ips>4096:self.fail('FuncInfo count exceeds structural bound')
  self.bind(index,rva)
  rel_by_off={}
  for o,k,j in self.obj.relocs(loc,28):
   if k!=0:rel_by_off.setdefault(o,[]).append((o,k,j))
  for off,count,width,kind in ((8,states,8,'unwind-map'),(16,tries,20,'try-map'),(24,ips,8,'ip-state-map')):
   reloc=rel_by_off.get(off,())
   if not count:
    if reloc or _U(cb,off)[0]!=_U(tb,off)[0]:self.fail('non-null pointer for empty FuncInfo map at 0x%X'%off,True)
    continue
   if len(reloc)!=1 or reloc[0][1]!=6:self.fail('FuncInfo map pointer has no exact DIR32 relocation')
   target=_U(tb,off)[0]-self.pe.base
   if target<0:self.fail('FuncInfo map pointer outside image',True)
   self.table(reloc[0][2],_U(cb,off)[0],target,count,width,kind,parent)
  self.proofs.append({'kind':'funcinfo','rva':'0x%08X'%rva,'states':states,'try_blocks':tries,'parent':'0x%08X'%parent})
 def table(self,index,addend,rva,count,width,kind,parent):
  self.bind(index,rva-addend);loc=self.obj.loc(index,addend)
  if self._root(loc[0])!=self.folded_frame_root(parent):self.fail(kind+' belongs to wrong COFF parent',True)
  total=count*width
  if kind in ('unwind-map','handler-array'):
   all_rel=self.obj.relocs(loc,total) if count>0 else []
   tb=None
   if total>0:
    try:tb=self.pe.read(rva,total)
    except ValueError:tb=None
   by_entry={}
   for o,t,j in all_rel:
    if t!=0:
     k,local_o=divmod(o,width)
     by_entry.setdefault(k,[]).append((local_o,t,j))
   codeoff=4 if kind=='unwind-map' else 12;pe_base=self.pe.base
   for k in sorted(by_entry):
    base_off=k*width
    for off,typ,target in by_entry[k]:
     if off==codeoff:
      if typ!=6:self.fail(kind+' action must use DIR32',True)
      self.require_code_pointer(target,kind+' action')
      word=_U(tb,base_off+codeoff)[0] if tb is not None else _U(self.pe.read(rva+base_off+codeoff,4),0)[0]
      self.require_retail_code(word-pe_base,kind+' action')
     elif not (kind=='handler-array' and off==4 and typ==6):self.fail(kind+' has a relocation in a scalar field',True)
   self.block(loc,rva,total,parent,kind,_tb=tb,_rels=all_rel if count>0 else None);return
  if kind!='try-map':self.block(loc,rva,total,parent,kind);return
  if count<=0:return
  all_rel=self.obj.relocs(loc,total)
  by_entry={}
  for o,t,j in all_rel:
   if t!=0:
    k,local_o=divmod(o,20)
    by_entry.setdefault(k,[]).append((local_o,t,j))
  try:all_cb=self.obj.bytes(loc,total)
  except ValueError:all_cb=None
  try:all_tb=self.pe.read(rva,total)
  except ValueError:all_tb=None
  pe_base=self.pe.base
  for k in range(count):
   base_off=k*20
   cb=all_cb[base_off:base_off+20] if all_cb is not None else self.obj.bytes((loc[0],loc[1]+base_off),20)
   tb=all_tb[base_off:base_off+20] if all_tb is not None else self.pe.read(rva+base_off,20)
   if cb[:16]!=tb[:16]:self.fail('try-block state/count fields differ',True)
   catches=_U(cb,12)[0]
   if catches>512:self.fail('handler array count exceeds bound')
   rel=by_entry.get(k,())
   if catches:
    if len(rel)!=1 or rel[0][:2]!=(16,6):self.fail('handler array pointer relocation invalid')
    self.table(rel[0][2],_U(cb,16)[0],_U(tb,16)[0]-pe_base,catches,16,'handler-array',parent)
   elif rel or cb[16:]!=tb[16:]:self.fail('empty try block has different handler pointer',True)
 def verify(self,index,rva,parent=None,kind='code',size=None):
  if self.exhausted:return {'status':'UNVERIFIED_RELOCATION','why':'unit comparison graph exceeds resource bound','proofs':[]}
  start=len(self.proofs);mark=len(self.unproven);cached=len(self.done);mark_log=len(self._bind_log)
  nodes=self.nodes
  self._local_depth.clear()
  self._tx_depth+=1
  try:
   if kind=='code':self.code(index,rva,parent)
   elif kind=='fold-member':self.code(index,rva,parent,member=True)
   elif kind=='funcinfo':self.funcinfo(index,rva,parent)
   elif kind=='vtable':self.vtable(index,rva,parent)
   else:self.block(self.obj.loc(index),rva,size or self._extent(index),parent,kind)
   self._check_local_storage()
   notes=self.unproven[mark:];del self.unproven[mark:]
   if notes:
    self.discard_blocks(cached)
    # Keep new hints for extras. Restore earlier hints and never soften a proven binding.
    self._soften_bindings(mark_log)
    return {'status':'UNVERIFIED_RELOCATION','why':notes[0]+('' if len(notes)==1 else ' (+%d more unproven)'%(len(notes)-1)),'unproven':notes[:20],'proofs':self.proofs[start:]}
   return {'status':'MATCH','proofs':self.proofs[start:]}
  except (Unverified,Mismatch,ValueError,struct.error,KeyError,IndexError) as exc:
   del self.unproven[mark:]
   self.discard_blocks(cached)
   self._rollback_bindings(mark_log)
   if self._seen is None:self.nodes=nodes
   return {'status':'WRONG_RELOCATION' if isinstance(exc,Mismatch) else 'UNVERIFIED_RELOCATION','why':str(exc),'proofs':self.proofs[start:]}
  finally:
   self._tx_depth-=1
   if not self._tx_depth:self._bind_log.clear()

 def verify_batch(self,items):
  """Check the roots of one object independently before reconciling their linked addresses."""
  items=list(items)
  if self.bindings or self.nodes or self.done or self.batch_nodes or self.exhausted:raise ValueError('batch requires a fresh resolver')
  checks={};complete={};by_symbol={};provisional={};hints={}
  # Bound distinct blocks across all walks, including the extras. Replaying
  # shared callees independently also has a separate total visit limit.
  self._seen=set()
  try:
   for index,rva,parent in items:
    self.bindings.clear();self.soft.clear();self.done.clear();self.proofs.clear()
    check=checks[rva]=self.verify(index,rva,parent)
    if check['status']=='MATCH':
     proof={i:a for i,a in self.bindings.items() if i not in self.soft}
     complete[rva]=proof
     for i,a in proof.items():by_symbol.setdefault(i,{}).setdefault(a,[]).append(rva)
    elif self.soft:
     provisional[rva]={i:self.bindings[i] for i in self.soft}
    for i in self.soft:hints.setdefault(i,set()).add(self.bindings[i])
  except _BatchLimit:
   # No partially reconciled state or credit depends on which root reached the limit.
   self.exhausted=True
   return {r:{'status':'UNVERIFIED_RELOCATION','hold':'limit','proofs':[],
              'why':'unit comparison graph exceeds resource bound'} for _,r,_ in items}
  finally:
   self.batch_nodes=self.nodes
   self.nodes=0
   self.bindings.clear();self.soft.clear();self.done.clear();self.proofs.clear();self.unproven.clear()
  # A COFF symbol can have only one linked address. Two complete incompatible
  # walks place both roots on hold. Neither tells us which source row is wrong.
  self.conflicts={i for i,values in by_symbol.items() if len(values)>1}
  overlaps=self.storage_conflicts((i,a) for i,values in by_symbol.items() for a in values)
  self.conflicts.update(overlaps)
  disputed={}
  for rva,proof in complete.items():
   both=proof.keys() & self.conflicts
   if both:disputed[rva]=min(both)
   self.bindings.update((i,a) for i,a in proof.items() if i not in self.conflicts)
  # A provisional claim cannot override or disqualify a complete proof.
  for rva,deps in provisional.items():
   bad=[i for i,a in deps.items() if i in self.bindings and self.bindings[i]!=a]
   if bad:disputed[rva]=min(bad)
  # A shared symbol may have many callers. Construct its bounded evidence once.
  reports={}
  for i in set(disputed.values()):
   name=self.obj.symbols[i]['name']
   targets=[]
   for a,roots in sorted(by_symbol[i].items())[:8]:
    sources=sorted(roots)
    target='0x%08X'%a
    kinds=sorted({p['kind'] for p in checks[sources[0]]['proofs']
                  if p.get('rva')==target and (p.get('name')==name or p['kind'] in ('code','literal','parent-local','anonymous-data'))})
    targets.append(dict(rva=target,roots=['0x%08X'%r for r in sources[:8]],count=len(sources),kinds=kinds))
   reports[i]=dict(symbol=name,targets=targets,count=len(by_symbol[i]))
   if i in overlaps:
    a,j,b=overlaps[i];roots=sorted(by_symbol[j][b])
    reports[i]['overlap']=dict(rva='0x%08X'%a,size=self._local_sizes[i],other=self.obj.symbols[j]['name'],
       other_rva='0x%08X'%b,other_size=self._local_sizes[j],roots=['0x%08X'%r for r in roots[:8]],count=len(roots))
  for rva,i in disputed.items():
   check=checks[rva];name=reports[i]['symbol']
   claim=complete[rva][i] if rva in complete else provisional[rva][i]
   why=('overlapping writable locals across roots: %s and %s'%(name,reports[i]['overlap']['other']) if i in overlaps
        else 'inconsistent relocation binding for %s across roots of this object'%name)
   if 'why' in check:why=check['why']+'; '+why
   check.update(status='UNVERIFIED_RELOCATION',hold='binding',why=why,
                conflict=dict(reports[i],claim='0x%08X'%claim,complete=rva in complete))
  self.extra_hints=hints
  for i,values in hints.items():
   if len(values)==1 and i not in self.bindings and i not in self.conflicts:
    self.bindings[i]=next(iter(values));self.soft.add(i)
  return checks

 def verify_extra(self,index,rva,kind='code'):
  """Propose a binding only after the full walk succeeds and classification accepts it."""
  if self.proposals is None or self._tx_depth:raise ValueError('extra verification outside classification')
  self._tx_depth+=1
  try:
   check=self.verify(index,rva,kind=kind)
   if check['status']=='MATCH':
    self.proposals[index]={i:self.bindings[i] for i,_,_ in self._bind_log if i not in self.soft}
   elif check['status']=='UNVERIFIED_RELOCATION':
    for i,_,_ in self._bind_log:
     if i in self.soft:self.extra_hints.setdefault(i,set()).add(self.bindings[i])
   return check
  except _BatchLimit:
   self.exhausted=True
   return {'status':'UNVERIFIED_RELOCATION','why':'unit comparison graph exceeds resource bound','proofs':[]}
  finally:
   self._rollback_bindings(0)
   self.done.clear();self.proofs.clear();self._tx_depth-=1
