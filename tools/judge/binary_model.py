"""Bounded PE/COFF readers for relocation proof. No writes or reference-tree materialisation."""
from bisect import bisect_left, bisect_right
import struct,hashlib
from pathlib import Path
U=lambda b,o=0:struct.unpack_from('<I',b,o)[0]
COFF_SECTION_CEILING=0x7FFF
class PE:
 def __init__(self,path):
  self.path=Path(path);self.data=self.path.read_bytes();self.sha256=hashlib.sha256(self.data).hexdigest();pe=U(self.data,0x3c);opt=pe+24
  if self.data[pe:pe+4]!=b'PE\0\0' or struct.unpack_from('<H',self.data,opt)[0]!=0x10b:raise ValueError('not PE32')
  self.base=U(self.data,opt+28);self.sections=[]
  for i in range(struct.unpack_from('<H',self.data,pe+6)[0]):
   off=opt+struct.unpack_from('<H',self.data,pe+20)[0]+40*i
   self.sections.append({'name':self.data[off:off+8].split(b'\0')[0].decode(),'rva':U(self.data,off+12),'vsize':U(self.data,off+8),'raw_size':U(self.data,off+16),'raw':U(self.data,off+20),'flags':U(self.data,off+36)})
  self.imports={};rva,size=struct.unpack_from('<II',self.data,opt+104)
  if rva:
   for k in range(min(size//20+1,4096)):
    entry=self.read(rva+k*20,20);oft,stamp,chain,name,iat=struct.unpack('<5I',entry)
    if not any((oft,stamp,chain,name,iat)):break
    dll=self.cstring(name).decode('ascii');lookup=oft or iat
    for j in range(65536):
     val=U(self.read(lookup+j*4,4))
     if not val:break
     function=('#%d'%(val&0xffff)) if val&0x80000000 else self.cstring(val+2).decode('ascii')
     self.imports[iat+j*4]={'dll':dll,'name':function}
 def section(self,rva,n=1):
  for s in self.sections:
   if s['rva']<=rva and rva+n<=s['rva']+max(s['vsize'],s['raw_size']):return s
  raise ValueError('retail range outside image: 0x%X+%d'%(rva,n))
 def read(self,rva,n):
  if n<0 or n>16*1024*1024:raise ValueError('unbounded retail read')
  s=self.section(rva,n);off=rva-s['rva'];raw=min(n,max(0,s['raw_size']-off))
  return self.data[s['raw']+off:s['raw']+off+raw]+bytes(n-raw)
 def cstring(self,rva):
  out=bytearray()
  for i in range(65536):
   c=self.read(rva+i,1)
   if c==b'\0':return bytes(out)
   out+=c
  raise ValueError('unterminated retail string')
class COFF:
 def __init__(self,path,build=None,layout=None):
  if build is None:
   import build as _b;build=_b
  self.path=Path(path);self.data,self.sections,self.symbols=layout if layout is not None else build._object_layout(str(path))
  if len(self.sections)>COFF_SECTION_CEILING:
   raise ValueError('COFF object has %d sections (exceeds int16 SectionNumber limit %d)'%(len(self.sections),COFF_SECTION_CEILING))
  self.names={};self._defined_by_name={};self.assoc={};self.comdat={};self.weak={};table=U(self.data,8)
  self._first_function={}
  for i,s in enumerate(self.symbols):
   name=s.get('name')
   sec=s.get('section',0)
   if name:
    self.names.setdefault(name,[]).append(i)
    if sec>0:
     self._defined_by_name.setdefault(name,[]).append(i)
     if s.get('type',0)&32 and not name.startswith(('$L','.')):
      prev=self._first_function.get(sec)
      if prev is None or s['value']<prev:self._first_function[sec]=s['value']
   if s.get('storage')==105 and s.get('aux')==1:
    weak=self.data[table+(i+1)*18:table+(i+2)*18];self.weak[i]=(U(weak),U(weak,4))
   if s.get('aux') and s.get('storage')==3 and s.get('value')==0 and sec>0 and name==self.sections[sec-1]['name']:
    aux=self.data[table+(i+1)*18:table+(i+2)*18]
    if len(aux)==18:
     self.comdat[sec]=aux[14]
     if aux[14]==5:self.assoc[sec]=struct.unpack_from('<H',aux,12)[0]
  # Pre-index per-section sorted symbol offsets for O(log N) extent() queries.
  all_off={};code_off={};code_nocatch_off={}
  for s in self.symbols:
   sec=s.get('section',0);name=s.get('name')
   if sec<=0 or not name:continue
   val=s['value']
   all_off.setdefault(sec,set()).add(val)
   if s.get('type',0)&32:
    code_off.setdefault(sec,set()).add(val)
    if not self.catch_label(s):
     code_nocatch_off.setdefault(sec,set()).add(val)
  self._sec_all_offsets={k:sorted(v) for k,v in all_off.items()}
  self._sec_code_offsets={k:sorted(v) for k,v in code_off.items()}
  self._sec_code_nocatch_offsets={k:sorted(v) for k,v in code_nocatch_off.items()}
  self._sec_relocs={}
 def root(self,section):
  seen=set()
  while section in self.assoc:
   if section in seen:raise ValueError('cyclic associative COMDAT')
   seen.add(section);section=self.assoc[section]
  return section
 def index(self,name):
  found=self._defined_by_name.get(name,())
  if len(found)!=1:raise ValueError('ambiguous/undefined COFF symbol '+name)
  return found[0]
 def loc(self,index,add=0):
  s=self.symbols[index]
  if s['section']<=0:raise ValueError('undefined COFF symbol '+s['name'])
  return s['section'],s['value']+add
 def bytes(self,loc,n):
  sec,off=loc;s=self.sections[sec-1]
  if off<0 or n<0 or off+n>s['raw_size']:raise ValueError('COFF extent exceeds section')
  if s['raw_pointer']==0 and s['characteristics']&0x80:return bytes(n)
  return self.data[s['raw_pointer']+off:s['raw_pointer']+off+n]
 def _section_relocs(self,sec):
  cached=self._sec_relocs.get(sec)
  if cached is not None:return cached
  s=self.sections[sec-1];count=s['reloc_count'];ptr=s['reloc_pointer']
  if count==0:
   cached=((),(),True)
   self._sec_relocs[sec]=cached
   return cached
  entries=[];prev=-1;ordered=True
  unpack=struct.Struct('<IIH').unpack_from
  data=self.data
  for k in range(count):
   off,index,kind=unpack(data,ptr+10*k)
   if off<prev:ordered=False
   prev=off
   entries.append((off,kind,index))
  if ordered:
   offs=[e[0] for e in entries]
   cached=(offs,entries,True)
  else:
   # Preserve original section-table order while indexing by offset when unsorted.
   by_off=sorted(enumerate(entries),key=lambda p:(p[1][0],p[0]))
   offs=[p[1][0] for p in by_off]
   cached=(offs,by_off,False)
  self._sec_relocs[sec]=cached
  return cached
 def relocs(self,loc,n):
  sec,start=loc;end=start+n
  offs,entries,ordered=self._section_relocs(sec)
  if not offs:return []
  # Include any relocation whose operand span [off, off + width) intersects [start, end),
  # catching relocations that start up to 3 bytes before `start` and overwrite its entry bytes.
  lo=bisect_left(offs,max(0,start-3))
  hi=bisect_left(offs,end)
  if lo>=hi:return []
  widths={1:2,2:2,10:2}
  if ordered:
   out=[]
   for off,kind,index in entries[lo:hi]:
    if off<start:
     if kind==0:continue
     if off+widths.get(kind,4)<=start:continue
    out.append((off-start,kind,index))
   return out
  picked=[]
  for orig_idx,(off,kind,index) in entries[lo:hi]:
   if off<start:
    if kind==0:continue
    if off+widths.get(kind,4)<=start:continue
   picked.append((orig_idx,off,kind,index))
  picked.sort(key=lambda p:p[0])
  return [(off-start,kind,index) for _,off,kind,index in picked]
 def extent(self,index,code=False):
  s=self.symbols[index];sec_num=s['section'];sec=self.sections[sec_num-1];end=sec['raw_size'];val=s['value']
  if not code:
   offs=self._sec_all_offsets.get(sec_num)
  elif s['name'].startswith('$L'):
   offs=self._sec_code_offsets.get(sec_num)
  else:
   offs=self._sec_code_nocatch_offsets.get(sec_num)
  if offs:
   pos=bisect_right(offs,val)
   if pos<len(offs):end=offs[pos]
  return end-val
 def body(self,name,detail=False):
  i=self.index(name);s=self.symbols[i];n=self.extent(i,code=True);loc=self.loc(i);rels=self.relocs(loc,n)
  basic=(self.bytes(loc,n),[(o,k,self.symbols[j]['name']) for o,k,j in rels])
  return basic+({'section':loc[0],'value':loc[1],'symbols':self.symbols,'section_size':self.sections[loc[0]-1]['raw_size'],'reloc_symbols':[j for o,k,j in rels]},) if detail else basic
 def code_symbols(self):
  return list(dict.fromkeys(s['name'] for s in self.symbols if s.get('section',0)>0 and self.sections[s['section']-1]['characteristics']&32 and s.get('type',0)&32 and s.get('storage') in (2,3) and not s['name'].startswith('.') and not self.catch_label(s)))
 def catch_label(self,s):
  """a $L symbol of a plain .text section that also defines a real function at a lower offset: a catch block
  or local label of that function, compared as part of it (MSVC 7.1; unwind funclets live in .text$x)."""
  if not s.get('name','').startswith('$L') or s.get('section',0)<=0 or self.sections[s['section']-1]['name']!='.text':return False
  first=self._first_function
  return s['section'] in first and first[s['section']]<=s['value']


# ------------------------------------------------------------------------------------------------------------------
# Whole-object identity (section 3.2) and the unit-anchored object-drift comparator. Standard library only; nothing
# here imports ci/ or tools/gates. The comparator is dormant until a caller passes it a base and a head object.
# ------------------------------------------------------------------------------------------------------------------
import json,re
from dataclasses import dataclass,field

# Pinned character-for-character to ci/progress/card.py PLACEHOLDER_NAME (a unit test compares the patterns).
PLACEHOLDER_NAME = re.compile(
    r"(?i)rva_?(?![0-9a-f]{9,}(?![0-9a-z]))[0-9a-f]{4,8}|bfme|"
    r"vfunc_0x(?![0-9a-f]{9,}(?![0-9a-z]))[0-9a-f]+|(?<![a-z])v?slot_?\d+|"
    r"gen_(?:t_|uw_|dtor_)?(?![0-9a-f]{9,}(?![0-9a-z]))[0-9a-f]{6,8}|"
    r"_0x(?![0-9a-f]{9,}(?![0-9a-z]))[0-9a-f]{2,8}|"
    r"(?<![0-9a-z])(?=[0-9a-f]*\d)[0-9a-f]{8}(?![0-9a-z])|"
    r"_(?=[0-9a-f]*\d)[0-9a-f]{5,8}(?![0-9a-z_])|(?<![a-z0-9])uw_|\$L\d+"
)

def pe_exports(data):
 """Names in a PE32 image's export directory (sorted, unique)."""
 pe=U(data,0x3c)
 if data[pe:pe+4]!=b'PE\0\0':raise ValueError('expected a PE signature')
 nsec,optsz=struct.unpack_from('<H',data,pe+6)[0],struct.unpack_from('<H',data,pe+20)[0];opt=pe+24
 if struct.unpack_from('<H',data,opt)[0]!=0x10b:raise ValueError('expected a 32-bit PE image')
 export_rva=U(data,opt+96);sections=[]
 for k in range(nsec):
  s=opt+optsz+40*k;vsize,va,rawsz,rawptr=struct.unpack_from('<IIII',data,s+8);sections.append((va,max(vsize,rawsz),rawptr))
 def at(rva):
  for va,size,rawptr in sections:
   if va<=rva<va+size:return rawptr+rva-va
  raise ValueError('RVA 0x%x outside the image'%rva)
 if not export_rva:return []
 d=at(export_rva);count,names_rva=U(data,d+24),U(data,d+32);out=set()
 for k in range(count):
  p=at(U(data,at(names_rva)+4*k));out.add(data[p:data.index(b'\0',p)].decode('latin-1'))
 return sorted(out)

def _pe_exports_property(self):
 cached=self.__dict__.get('_exports')
 if cached is None:cached=self.__dict__['_exports']=frozenset(pe_exports(self.data))
 return cached
PE.exports=property(_pe_exports_property)

SCN_LNK_COMDAT=0x1000;SCN_NRELOC_OVFL=0x01000000;SCN_UNINIT=0x80;SCN_CODE=0x20
CLS_EXTERNAL,CLS_STATIC,CLS_LABEL,CLS_FILE,CLS_WEAK=2,3,6,103,105
SUPPORTED_CLASSES=frozenset({CLS_EXTERNAL,CLS_STATIC,CLS_LABEL,CLS_WEAK})
ANON_BYTES=re.compile(rb"\?A0x[0-9a-f]{8}");ANON_TEXT=re.compile(r"\?A0x[0-9a-f]{8}")
COUNTER_LABEL=re.compile(r"^\$[A-Z]+\d+$");STATIC_GUARD=re.compile(r"^\?\$S\d+@")
COUNTER_NAME=re.compile(r"^\$([A-Z]+)\d+$");COMPILER_LOCAL_NAME=re.compile(r"^_?\$E\d+$")
SELECT_ASSOCIATIVE=5;MAX_REFINEMENT_ROUNDS=64
# Compiler-synthesized undefined externals whose presence follows the code of an explained unit.
MARKERS=frozenset({'__fltused','__except_list','___CxxFrameHandler','__EH_prolog'})

class CoffError(ValueError):
 """An object this model cannot read; callers treat it as not identical."""

@dataclass
class ObjSection:
 index:int;name:str;size:int;characteristics:int;raw:bytes;relocations:list
 selection:int=0;associated:int=0;checksum:int=0;aux_relocations:int=0;comdat_symbol:str="";comdat_index:int=None
 @property
 def debug(self):return self.name.startswith('.debug$')

@dataclass
class ObjSymbol:
 index:int;name:str;value:int;section:int;type:int;cls:int;aux:bytes;aux_count:int

@dataclass
class ObjFile:
 machine:int;characteristics:int;sections:list;symbols:dict;order:list=field(default_factory=list)

def _cstr(raw):return raw.split(b'\0',1)[0].decode('latin-1')

def _is_section_symbol(sym,sections):
 return sym.cls==CLS_STATIC and sym.aux_count>=1 and sym.value==0 and 0<sym.section<=len(sections) and sections[sym.section-1].name==sym.name

def parse_object(data):
 """A 32-bit COFF object as ObjFile; CoffError on anything this model does not read."""
 if isinstance(data,ObjFile):return data
 if isinstance(data,(str,Path)):data=Path(data).read_bytes()
 data=bytes(data)
 if len(data)<20:raise CoffError('object is shorter than a COFF header')
 machine,nsec,_stamp,symptr,nsym,optsize,chars=struct.unpack_from('<HHIIIHH',data,0)
 if machine==0 and nsec==0xFFFF:raise CoffError('anonymous or big-object COFF is not supported')
 if optsize:raise CoffError('an object file with an optional header is not supported')
 strtab_at=symptr+18*nsym
 if nsym and not symptr:raise CoffError('symbol table pointer is zero with non-zero symbol count')
 if symptr and strtab_at+4>len(data):raise CoffError('symbol table runs past the end of the object')
 strtab=b''
 if symptr:strtab=data[strtab_at:strtab_at+max(U(data,strtab_at),4)]
 def long_name(offset):
  if offset<4 or offset>=len(strtab):raise CoffError('string table offset %d is out of range'%offset)
  return _cstr(strtab[offset:])
 sections=[]
 for i in range(nsec):
  at=20+40*i
  if at+40>len(data):raise CoffError('section table runs past the end of the object')
  vsize,vaddr,rawsize,rawptr,relptr,lnptr,nrel,nln,schars=struct.unpack_from('<IIIIIIHHI',data,at+8)
  name=_cstr(data[at:at+8])
  if name.startswith('/'):
   try:name=long_name(int(name[1:]))
   except ValueError as exc:raise CoffError('bad long section name %r'%name) from exc
  uninit=bool(schars&SCN_UNINIT) and rawptr==0
  raw=b'' if uninit else data[rawptr:rawptr+rawsize]
  if not uninit and len(raw)!=rawsize:raise CoffError('section %s raw data runs past the end of the object'%name)
  relocs=[];count,first=nrel,0
  if schars&SCN_NRELOC_OVFL and nrel==0xFFFF:
   if relptr+10>len(data):raise CoffError('section %s overflow relocation count is unreadable'%name)
   count=U(data,relptr);first=1
   if count<1:raise CoffError('section %s overflow relocation count %d is invalid'%(name,count))
  for r in range(first,count):
   rat=relptr+10*r
   if rat+10>len(data):raise CoffError('section %s relocations run past the end of the object'%name)
   relocs.append(struct.unpack_from('<IIH',data,rat))
  sections.append(ObjSection(i+1,name,rawsize,schars,raw,relocs))
 symbols,order={},[];i=0
 while i<nsym:
  at=symptr+18*i;raw_name=data[at:at+8]
  value,secnum,stype,scls,naux=struct.unpack_from('<IhHBB',data,at+8)
  name=long_name(U(raw_name,4)) if raw_name[:4]==b'\0\0\0\0' else _cstr(raw_name)
  if i+1+naux>nsym:raise CoffError('symbol %d auxiliary records run past the symbol table'%i)
  symbols[i]=ObjSymbol(i,name,value,secnum,stype,scls,data[at+18:at+18+18*naux],naux);order.append(i);i+=1+naux
 for sym in symbols.values():
  if _is_section_symbol(sym,sections):
   length,nrel,_nln,checksum,number,selection=struct.unpack_from('<IHHIHB',sym.aux,0);sec=sections[sym.section-1]
   if length!=sec.size:raise CoffError('section symbol %s length %d differs from its section size %d'%(sym.name,length,sec.size))
   sec.aux_relocations,sec.checksum,sec.associated,sec.selection=nrel,checksum,number,selection
 for idx in order:
  sym=symbols[idx]
  if 0<sym.section<=nsec:
   sec=sections[sym.section-1]
   if sec.characteristics&SCN_LNK_COMDAT and sec.comdat_index is None and not _is_section_symbol(sym,sections):
    sec.comdat_symbol,sec.comdat_index=sym.name,idx
 return ObjFile(machine,chars,sections,symbols,order)

def _ranks(keys):
 order=sorted(set(map(repr,keys.values())));position={k:i for i,k in enumerate(order)}
 return {index:position[repr(key)] for index,key in keys.items()}

class IdentityForm:
 """Section 3.2 normal form of one object (the same semantics as the local COFF identity oracle; a unit test pins parity)."""
 def __init__(self,coff,ledger_names=frozenset()):
  self.coff=coff;self.ledger_names=frozenset(ledger_names);self.problems=[];self.anon={};self.defined={}
  for sym in coff.symbols.values():
   if sym.section>0 and sym.cls!=CLS_FILE:self.defined.setdefault(sym.section,[]).append(sym)
  for idx in coff.order:
   for tag in ANON_TEXT.findall(coff.symbols[idx].name):
    if tag not in self.anon:self.anon[tag]='?A0x%08x'%len(self.anon)
  self.anon_sections=set();self.raw={}
  for sec in coff.sections:
   if not sec.debug:self.raw[sec.index]=self._normalize_bytes(sec)
  self.ordinal={};self._rank_sections()
  self.sections=[self._section_form(sec) for sec in sorted((s for s in coff.sections if not s.debug),key=lambda s:(self.ordinal[s.index],s.index))]
  self.symbols=sorted(self._symbol_rows(),key=lambda row:tuple(repr(x) for x in row))
  self.ordered=self._ordered_sequences()
 def name(self,text):return ANON_TEXT.sub(lambda m:self._anon_tag(m.group(0)),text)
 def _anon_tag(self,tag):
  if tag not in self.anon:
   self.problems.append('anonymous-namespace tag %s appears outside the symbol table'%tag);self.anon[tag]='?A0x%08x'%len(self.anon)
  return self.anon[tag]
 def _normalize_bytes(self,sec):
  if sec.name.startswith('.data') and ANON_BYTES.search(sec.raw):
   self.anon_sections.add(sec.index)
   return ANON_BYTES.sub(lambda m:self._anon_tag(m.group(0).decode('ascii')).encode('ascii'),sec.raw)
  return sec.raw
 def positional(self,sym):
  if sym.cls not in (CLS_STATIC,CLS_LABEL) or _is_section_symbol(sym,self.coff.sections):return False
  if sym.name=='' or COUNTER_LABEL.match(sym.name):return True
  return sym.cls==CLS_STATIC and bool(STATIC_GUARD.match(sym.name)) and sym.name not in self.ledger_names
 def normalized_name(self,sym):
  text=self.name(sym.name)
  if self.positional(sym):
   text=COUNTER_NAME.sub(lambda m:'$'+m.group(1)+'#',text);return STATIC_GUARD.sub('?$S#@',text)
  return text
 def section_ref(self,number,color=None):
  if number==-1:return 'ABS'
  if number==0:return 'UNDEF'
  if number==-2:return 'DEBUG'
  if number<-2 or number>len(self.coff.sections):
   self.problems.append('symbol refers to section %d, which does not exist'%number);return 'BAD%d'%number
  if self.coff.sections[number-1].debug:return 'DEBUG'
  return (self.ordinal if color is None else color).get(number,-1)
 def target(self,symbol_index,color=None):
  sym=self.coff.symbols.get(symbol_index)
  if sym is None:
   self.problems.append('relocation refers to symbol index %d, which is not a symbol record'%symbol_index);return ('BAD',symbol_index)
  if sym.cls in (CLS_EXTERNAL,CLS_WEAK):return ('E',self.name(sym.name))
  if sym.cls in (CLS_STATIC,CLS_LABEL):
   if sym.section>0:return ('S',self.section_ref(sym.section,color),sym.value,sym.type)
   return ('A',self.normalized_name(sym),self.section_ref(sym.section),sym.value,sym.type)
  self.problems.append('relocation targets unsupported symbol class %d (%s)'%(sym.cls,sym.name));return ('U',sym.cls,sym.name)
 def _comdat_sym(self,sec):return None if sec.comdat_index is None else self.coff.symbols[sec.comdat_index]
 def _content(self,sec):
  if sec.name=='.sxdata':return json.dumps(self._sxdata(sec,None)).encode('utf-8')
  return self.raw[sec.index]
 def _sxdata(self,sec,color):
  raw=sec.raw
  if len(raw)%4:self.problems.append('.sxdata is not a whole number of 4-byte entries')
  out=[]
  for (index,) in struct.iter_unpack('<I',raw[:len(raw)-len(raw)%4]):
   sym=self.coff.symbols.get(index)
   if sym is None:self.problems.append('.sxdata names symbol index %d, which is not a symbol record'%index);out.append(['BAD',index])
   elif self.positional(sym):out.append(list(map(str,self.target(index,color))))
   else:out.append([self.name(sym.name),sym.cls])
  return out
 def _base_key(self,sec):
  defined=sorted(self.normalized_name(s) for s in self.defined.get(sec.index,()))
  externals=sorted({self.target(r[1])[1] for r in sec.relocations if self.coff.symbols.get(r[1]) is not None and self.coff.symbols[r[1]].cls in (CLS_EXTERNAL,CLS_WEAK)})
  comdat=self.normalized_name(self._comdat_sym(sec)) if sec.comdat_index is not None else ''
  return (sec.name,sec.size,sec.characteristics,sec.selection,hashlib.sha256(self._content(sec)).hexdigest(),comdat,tuple(defined),tuple(externals))
 def _rank_sections(self):
  live=[s for s in self.coff.sections if not s.debug];color=_ranks({s.index:self._base_key(s) for s in live})
  incoming={s.index:[] for s in live}
  for s in live:
   for va,sym_index,rtype in s.relocations:
    sym=self.coff.symbols.get(sym_index)
    if sym is not None and sym.cls in (CLS_STATIC,CLS_LABEL) and sym.section in incoming:incoming[sym.section].append((s.index,va,rtype,sym.value))
  for _ in range(MAX_REFINEMENT_ROUNDS):
   refined={}
   for s in live:
    out=sorted(repr((va,rtype,self.target(si,color))) for va,si,rtype in s.relocations)
    inc=sorted(repr((color[src],va,rtype,value)) for src,va,rtype,value in incoming[s.index])
    assoc=color.get(s.associated,-1) if s.selection==SELECT_ASSOCIATIVE else -1
    refined[s.index]=(color[s.index],assoc,tuple(out),tuple(inc))
   new_color=_ranks(refined)
   if len(set(new_color.values()))==len(set(color.values())):color=new_color;break
   color=new_color
  groups={}
  for index,c in color.items():groups.setdefault(c,[]).append(index)
  for tie in (sorted(v) for v in groups.values() if len(v)>1):
   self.problems.append('residual section symmetry after refinement (%s); refusing to pick an order'%', '.join('#%d %s'%(i,self.coff.sections[i-1].name) for i in tie))
  self.ordinal=color
 def _section_form(self,sec):
  relocs=sorted(((va,rtype,self.target(si)) for va,si,rtype in sec.relocations),key=repr)
  checksum=sec.checksum if sec.name!='.sxdata' and sec.selection!=0 and sec.index not in self.anon_sections else None
  assoc=self.ordinal.get(sec.associated,-1) if sec.selection==SELECT_ASSOCIATIVE else None
  return {'ordinal':self.ordinal[sec.index],'name':sec.name,'size':sec.size,'characteristics':sec.characteristics,'selection':sec.selection,
          'associative':assoc,'checksum':checksum,'aux_relocations':sec.aux_relocations if sec.characteristics&SCN_NRELOC_OVFL==0 else None,
          'content':self._sxdata(sec,None) if sec.name=='.sxdata' else self.raw[sec.index],'relocations':relocs,
          'comdat_symbol':self.normalized_name(self._comdat_sym(sec)) if sec.comdat_index is not None else ''}
 def _symbol_rows(self):
  sections=self.coff.sections
  for idx in self.coff.order:
   sym=self.coff.symbols[idx]
   if sym.cls==CLS_FILE:
    if sym.section!=-2:self.problems.append('.file symbol with section %d'%sym.section)
    continue
   if sym.cls not in SUPPORTED_CLASSES:self.problems.append('unsupported symbol class %d for %r'%(sym.cls,sym.name));continue
   if 0<sym.section<=len(sections) and sections[sym.section-1].debug:continue
   section=self.section_ref(sym.section)
   if _is_section_symbol(sym,sections):
    if sym.type!=0:self.problems.append('section symbol %r has type %d'%(sym.name,sym.type))
    continue
   if sym.cls==CLS_WEAK:
    if sym.aux_count!=1:self.problems.append('weak external %r has %d auxiliary records'%(sym.name,sym.aux_count));continue
    tag,search=struct.unpack_from('<II',sym.aux,0)
    tag_id=self.target(tag) if self.coff.symbols.get(tag) is not None else ('BAD',tag)
    yield ('weak',self.name(sym.name),section,sym.value,sym.type,sym.cls,repr(tag_id),search);continue
   if sym.aux_count:self.problems.append('symbol %r (class %d) carries %d auxiliary records this module does not model'%(sym.name,sym.cls,sym.aux_count));continue
   if self.positional(sym):yield ('local','',section,sym.value,sym.type,sym.cls)
   elif sym.section==0 and sym.value>0:yield ('common',self.name(sym.name),section,sym.value,sym.type,sym.cls)
   else:yield ('symbol',self.name(sym.name),section,sym.value,sym.type,sym.cls)
 def _ordered_sequences(self):
  live=[s for s in self.coff.sections if not s.debug]
  crt=[(s.name,self.ordinal[s.index]) for s in live if s.name.startswith('.CRT$')]
  comdat=[self.ordinal[s.index] for s in live if s.characteristics&SCN_LNK_COMDAT];grouped={}
  for s in live:
   if not s.characteristics&SCN_LNK_COMDAT:grouped.setdefault(s.name,[]).append(self.ordinal[s.index])
  return {'crt':crt,'comdat':comdat,'same_name':sorted((n,o) for n,o in grouped.items() if len(o)>1)}

def _multiset_difference(a,b):
 pool={}
 for row in b:pool[row]=pool.get(row,0)+1
 out=[]
 for row in a:
  if pool.get(row,0):pool[row]-=1
  else:out.append(row)
 return out

def identity_reasons(base,head):
 """Reasons two IdentityForms differ (empty when identical)."""
 reasons=['%s: %s'%(side,p) for side,form in (('base',base),('head',head)) for p in form.problems]
 if (base.coff.machine,base.coff.characteristics)!=(head.coff.machine,head.coff.characteristics):reasons.append('COFF header machine or characteristics differ')
 for b,h in zip(base.sections,head.sections):
  if b!=h:reasons.append('section %s (canonical #%d) differs in %s'%(b['name'],b['ordinal'],', '.join(k for k in b if b[k]!=h.get(k))))
 if len(base.sections)!=len(head.sections):reasons.append('section count differs: %d vs %d'%(len(base.sections),len(head.sections)))
 for row in _multiset_difference(base.symbols,head.symbols)[:5]:reasons.append('symbol only in base: %r'%(row,))
 for row in _multiset_difference(head.symbols,base.symbols)[:5]:reasons.append('symbol only in head: %r'%(row,))
 if len(base.symbols)!=len(head.symbols) and not any(r.startswith('symbol only') for r in reasons):reasons.append('symbol count differs')
 for key,what in (('crt','ordered .CRT$ initializer sequence'),('comdat','COMDAT emission order'),('same_name','order of same-named non-COMDAT sections')):
  if base.ordered[key]!=head.ordered[key]:reasons.append(what+' differs')
 return reasons

def compare_objects_identical(base_coff,head_coff,ledger_names=frozenset()):
 """Section 3.2 exact whole-object identity: (identical, reasons). An unreadable object is never identical."""
 try:
  base=IdentityForm(parse_object(base_coff),ledger_names);head=IdentityForm(parse_object(head_coff),ledger_names)
 except (CoffError,struct.error) as exc:
  return False,['unreadable object: %s'%exc]
 reasons=identity_reasons(base,head)
 return not reasons,reasons

# ---------------------------------------------------------------------------------------------- unit decomposition
DRECTVE_TOKEN=re.compile(r'(?:[^\s"]|"[^"]*")+')
VTABLE=re.compile(r'^\?\?_7(.+?)@@6B')
METHOD=re.compile(r'^\?([A-Za-z_$][\w$]*)@(.+?)@@(.+)$')
SPECIAL_METHOD=re.compile(r'^(\?\?(?:1|_G|_E))(.+?)@@(.+)$')

def _vtable_method(sym):
 m=METHOD.match(sym)
 if m:return (m.group(1),m.group(2),m.group(3),False)
 m=SPECIAL_METHOD.match(sym)
 if m:return (m.group(1),m.group(2),m.group(3),True)
 return None

def drectve_tokens(raw):
 return DRECTVE_TOKEN.findall(raw.decode('latin-1','replace'))

class UnitModel:
 """One object split into comparison units, each folding its sections, relocations and defined symbols.

 Units: a COMDAT with its associative (selection 5) sections; a non-COMDAT section span between two defined
 (non-label) symbols; one .sxdata handler entry; the .drectve directive list; an absolute symbol; an undefined
 symbol no relocation names (compiler markers); a common symbol. Relocation targets inside the object are
 (target unit, section within that unit, offset), never a section number or a counter-numbered name."""
 def __init__(self,coff,ledger_names=frozenset(),sigma=None):
  self.coff=parse_object(coff);self.ledger_names=frozenset(ledger_names);self.sigma=sigma or (lambda n:n)
  self.form=IdentityForm(self.coff,ledger_names);self.problems=list(self.form.problems)
  self.units={};self.members={};self.where={};self.lead={};self.sec_units={}
  self._decompose()
 # ---- names
 def name(self,raw):return self.sigma(self.form.name(raw))
 def positional(self,sym):
  return self.form.positional(sym) or (sym.cls==CLS_STATIC and bool(COMPILER_LOCAL_NAME.match(sym.name)))
 def root(self,sec):
  seen=set();s=self.coff.sections[sec-1]
  while s.selection==SELECT_ASSOCIATIVE and 0<s.associated<=len(self.coff.sections):
   if s.index in seen:self.problems.append('cyclic associative section');break
   seen.add(s.index);s=self.coff.sections[s.associated-1]
  return s.index
 def _defined(self,sec):
  table=self.__dict__.get('_by_section')
  if table is None:
   table=self._by_section={}
   for i in self.coff.order:
    sym=self.coff.symbols[i]
    if sym.section>0 and sym.cls!=CLS_FILE and not _is_section_symbol(sym,self.coff.sections):table.setdefault(sym.section,[]).append(sym)
  return table.get(sec,[])
 def _content_key(self,sections_spans):
  h=hashlib.sha256()
  for sec,a,b in sections_spans:
   s=self.coff.sections[sec-1];h.update(s.name.encode()+b'\0'+self.form.raw.get(sec,b'')[a:b]+b'\0%d\0'%(b-a))
   for va,si,rt in sorted(s.relocations):
    if a<=va<b:
     sym=self.coff.symbols.get(si);ext=self.name(sym.name) if sym is not None and sym.cls in (CLS_EXTERNAL,CLS_WEAK) else 'L'
     h.update(('%d:%d:%s;'%(va-a,rt,ext)).encode())
  return h.hexdigest()[:16]
 def _add(self,key,spans):
  n=1
  while '%s#%d'%(key,n) in self.units:n+=1
  key='%s#%d'%(key,n);self.units[key]=None;self.members[key]=spans
  for pos,(sec,a,b) in enumerate(spans):self.where.setdefault(sec,[]).append((a,b,key,pos))
  return key
 def _decompose(self):
  c=self.coff;secs=c.sections;groups={}
  for s in secs:
   if s.debug or s.name in ('.drectve','.sxdata'):continue
   groups.setdefault(self.root(s.index),[]).append(s.index)
  for root,members in sorted(groups.items()):
   r=secs[root-1]
   if r.characteristics&SCN_LNK_COMDAT and r.selection!=SELECT_ASSOCIATIVE:
    order=[root]+sorted((m for m in members if m!=root),key=lambda m:(secs[m-1].name,self.form.raw.get(m,b''),m))
    spans=[(m,0,secs[m-1].size) for m in order]
    sym=c.symbols.get(r.comdat_index) if r.comdat_index is not None else None
    if sym is None or self.positional(sym):key='C|%s|~%s'%(r.name,self._content_key(spans))
    else:key='C|%s|%s'%(r.name,self.name(sym.name))
    self._add(key,spans);continue
   # A non-COMDAT section, split at its defined (non-label) symbols; associatives ride with its first span.
   cuts={}
   for sym in self._defined(root):
    if sym.cls==CLS_LABEL:continue
    cuts.setdefault(sym.value,[]).append(sym)
   offsets=sorted(o for o in cuts if 0<=o<r.size or (o==0 and r.size==0))
   if not offsets or offsets[0]!=0:offsets=[0]+offsets
   extra=[(m,0,secs[m-1].size) for m in members if m!=root]
   for k,start in enumerate(offsets):
    end=offsets[k+1] if k+1<len(offsets) else r.size
    spans=[(root,start,end)]+(extra if k==0 else [])
    named=sorted((s for s in cuts.get(start,()) if not self.positional(s)),key=lambda s:self.name(s.name))
    if named:key='S|%s|%s'%(r.name,self.name(named[0].name))
    elif cuts.get(start):key='S|%s|~%s'%(r.name,self._content_key(spans))
    else:key='S|%s|^%s'%(r.name,self._content_key(spans))
    unit=self._add(key,spans)
    if k==0:self.lead[root]=unit
  self._index_symbols()
  self.drectve=[t for s in secs if s.name=='.drectve' for t in drectve_tokens(s.raw)]
  if any(s.name=='.drectve' for s in secs):self.units['D|.drectve#1']=None;self.members['D|.drectve#1']=[]
  self._sxdata();self._loose_symbols();self._signatures()
 def _index_symbols(self):
  self.unit_of_symbol={};self.defined_name={}
  for idx in self.coff.order:
   sym=self.coff.symbols[idx]
   if sym.section>0 and sym.cls!=CLS_FILE:
    u=self.locate(sym.section,sym.value)
    if u is not None:
     self.unit_of_symbol[idx]=u
     if sym.cls==CLS_EXTERNAL or not self.positional(sym):self.defined_name.setdefault(self.name(sym.name),u)
  self.weak_target={}
  for idx in self.coff.order:
   sym=self.coff.symbols[idx]
   if sym.cls==CLS_WEAK and sym.aux_count>=1:
    tag=U(sym.aux,0);t=self.coff.symbols.get(tag)
    if t is not None:self.weak_target[self.name(sym.name)]=self.name(t.name)
 def span_of(self,sec,value):
  """(unit, member position, span start) holding section SEC at VALUE."""
  entries=self.where.get(sec,())
  if not entries:return None,0,0
  best=None
  for a,b,key,pos in entries:
   if a<=value and (best is None or a>best[0]):best=(a,b,key,pos)
  best=best or entries[0]
  return best[2],best[3],best[0]
 def locate(self,sec,value):return self.span_of(sec,value)[0]
 def resolve(self,name):
  """The unit defining NAME in this object (weak externals through their tag), or None."""
  seen=set()
  while name not in self.defined_name and name in self.weak_target and name not in seen:
   seen.add(name);name=self.weak_target[name]
  return self.defined_name.get(name)
 def target(self,si):
  sym=self.coff.symbols.get(si)
  if sym is None:return ('BAD',si)
  if sym.cls in (CLS_EXTERNAL,CLS_WEAK):return ('E',self.name(sym.name))
  if sym.cls in (CLS_STATIC,CLS_LABEL) and sym.section>0:
   key,pos,start=self.span_of(sym.section,sym.value)
   return ('U',key,self.coff.sections[sym.section-1].name,pos,sym.value-start)
  if sym.cls in (CLS_STATIC,CLS_LABEL):return ('A',self.form.normalized_name(sym),sym.section,sym.value)
  return ('X',sym.cls,self.name(sym.name))
 def target_unit(self,t):
  if t[0]=='U':return t[1]
  if t[0]=='E':return self.resolve(t[1])
  return None
 def _sxdata(self):
  self.sx_owner={};self.sx_sig={};per={}
  for s in self.coff.sections:
   if s.name!='.sxdata':continue
   raw=s.raw
   if len(raw)%4:self.problems.append('.sxdata is not a whole number of 4-byte entries')
   for (index,) in struct.iter_unpack('<I',raw[:len(raw)-len(raw)%4]):
    t=self.target(index);owner=self.target_unit(t)
    base='X|.sxdata|%s'%(owner or repr(t));n=per[base]=per.get(base,0)+1;key='%s#%d'%(base,n)
    self.units[key]=None;self.members[key]=[];self.sx_owner[key]=owner;self.sx_sig[key]=t
 def _loose_symbols(self):
  referenced=set()
  for s in self.coff.sections:
   if s.debug:continue
   for va,si,rt in s.relocations:referenced.add(si)
  for s in self.coff.sections:
   if s.name=='.sxdata':
    for (index,) in struct.iter_unpack('<I',s.raw[:len(s.raw)-len(s.raw)%4]):referenced.add(index)
  weak_tags={U(self.coff.symbols[i].aux,0) for i in self.coff.order if self.coff.symbols[i].cls==CLS_WEAK and self.coff.symbols[i].aux_count}
  self.loose={}
  for idx in self.coff.order:
   sym=self.coff.symbols[idx]
   if sym.cls==CLS_FILE or sym.section>0 or (0<sym.section<=len(self.coff.sections) and self.coff.sections[sym.section-1].debug):continue
   if sym.section==-2:continue
   if sym.cls==CLS_WEAK:
    if idx not in referenced:
     key='W|%s#1'%self.name(sym.name);self.units[key]=None;self.members[key]=[];self.loose[key]=('weak',self.weak_target.get(self.name(sym.name)))
    continue
   if sym.section==-1:
    key='A|%s#1'%self.name(sym.name);self.units[key]=None;self.members[key]=[];self.loose[key]=('abs',sym.value,sym.type,sym.cls);continue
   if sym.section==0 and sym.value>0:
    key='M|%s#1'%self.name(sym.name);self.units[key]=None;self.members[key]=[];self.loose[key]=('common',sym.value,sym.type,sym.cls);continue
   if idx in referenced or idx in weak_tags:continue
   key='Y|%s#1'%self.name(sym.name);self.units[key]=None;self.members[key]=[];self.loose[key]=('undefined',sym.type,sym.cls)
 def _signatures(self):
  c=self.coff;self.refs={k:set() for k in self.units};self.targets={k:[] for k in self.units}
  for key,spans in self.members.items():
   if not spans:continue
   forms=[];rows=[]
   for pos,(sec,a,b) in enumerate(spans):
    s=c.sections[sec-1];comdat=bool(s.characteristics&SCN_LNK_COMDAT)
    checksum=s.checksum if comdat and s.selection!=0 and sec not in self.form.anon_sections else None
    relocs=[]
    for va,si,rt in s.relocations:
     if a<=va<b or (a==b==va):
      t=self.target(si);relocs.append((va-a,rt,t));self.targets[key].append(t)
    relocs.sort(key=repr)
    forms.append((s.name,b-a,s.characteristics,s.selection,checksum,self.form.raw.get(sec,b'')[a:b],tuple(relocs)))
    for sym in self._defined(sec):
     if a<=sym.value<b or (sym.value==a):
      if self.unit_of_symbol.get(sym.index)!=key:continue
      rows.append((pos,sym.value-a,sym.type,sym.cls,'#' if self.positional(sym) else self.name(sym.name)))
   weak=sorted(w for w,t in self.weak_target.items() if t is not None and self.resolve(t)==key)
   self.units[key]=(tuple(forms),tuple(sorted(rows,key=repr)),tuple(weak))
  for key,t in self.sx_sig.items():self.units[key]=('sxdata',t)
  for key,v in self.loose.items():self.units[key]=v
  if 'D|.drectve#1' in self.units:self.units['D|.drectve#1']=('drectve',tuple(sorted(self.drectve)))
  for key,ts in self.targets.items():
   for t in ts:
    u=self.target_unit(t)
    if u is not None and u!=key:self.refs.setdefault(u,set()).add(key)
  for key,owner in self.sx_owner.items():
   if owner is not None:self.refs.setdefault(owner,set()).add(key)
 def kind(self,key):
  spans=self.members.get(key) or []
  if not spans:return None,None
  s=self.coff.sections[spans[0][0]-1]
  return s,bool(s.characteristics&SCN_LNK_COMDAT)
 def comdat_symbol(self,key):
  spans=self.members.get(key) or []
  if not spans:return None
  s=self.coff.sections[spans[0][0]-1]
  return self.coff.symbols.get(s.comdat_index) if s.comdat_index is not None else None

# ------------------------------------------------------------------------------------------------------ sigma (d')
CLASS_SCOPE=re.compile(r'\?[A-Za-z_$][\w$]*@([A-Za-z_][\w]*)@@|\?\?(?:_[0-9A-Z]|[0-9A-Z])([A-Za-z_][\w]*)@@|\?A[UV]([A-Za-z_][\w]*)@@')
def class_pattern(name):
 # The name as a whole mangled component: after a separator, or after a struct/class tag (`PAV`, `?AU`).
 return re.compile(r'(?:(?<![A-Za-z0-9_])|(?<=[A-Z0-9?@$][UV])|(?<=\?\?[0-9A-Z])|(?<=\?\?_[0-9A-Z]))'+re.escape(name)+r'(?=@)')

def _classes(names):
 out=set()
 for n in names:
  for m in CLASS_SCOPE.finditer(n):
   out.add(next(g for g in m.groups() if g))
 return out

class Sigma:
 """A bijective rename: class-name components (Draft -> canonical, struct/class tags folded) and placeholder
 method names (PLACEHOLDER_NAME) to real names. Identity when empty."""
 def __init__(self,classes=None,names=None):
  self.classes=dict(classes or {});self.names=dict(names or {})
  self._subs=[(class_pattern(o),n) for o,n in sorted(self.classes.items(),key=lambda x:-len(x[0]))]
  self._tags=[re.compile(r'(?<=[0-9A-Z?@$])[UV](?='+re.escape(n)+r'@@)') for n in self.classes.values()]
 def __bool__(self):return bool(self.classes or self.names)
 def __call__(self,name):
  name=self.names.get(name,name)
  for pat,new in self._subs:name=pat.sub(new,name)
  return self.tag(name)
 def tag(self,name):
  for pat in self._tags:name=pat.sub('V',name)
  return name
 def data(self,raw):
  """Rename `.?A[UV]Old@@` type-descriptor strings in data bytes and fold their struct/class tag."""
  for o,n in self.classes.items():
   raw=re.sub(rb'\.\?A[UV]'+re.escape(o.encode())+rb'@@',b'.?AV'+n.encode()+b'@@',raw)
   raw=re.sub(rb'\.\?A[UV]'+re.escape(n.encode())+rb'@@',b'.?AV'+n.encode()+b'@@',raw)
  return raw

def _names_of(model):
 out=set(model.defined_name)
 for ts in model.targets.values():
  for t in ts:
   if t[0]=='E':out.add(t[1])
 return out

def derive_sigma(base,head,ledger_names=frozenset(),name_rva=None):
 """The bijective rename that best maps base-only names to head-only names, or an empty Sigma."""
 bn,hn=_names_of(base),_names_of(head);only_b,only_h=bn-hn,hn-bn
 cb,ch=_classes(bn),_classes(hn);gone,new=sorted(cb-ch),sorted(ch-cb);classes={}
 for o in gone:
  best=None
  for n in new:
   if n in classes.values():continue
   pat=class_pattern(o)
   tag=Sigma({o:n}).tag
   score=sum(1 for x in only_b if pat.search(x) and tag(pat.sub(n,x)) in {tag(y) for y in only_h})
   if score and (best is None or score>best[0]):best=(score,n)
  if best and best[1] not in cb:classes[o]=best[1]
 names={};partial=Sigma(classes)
 placeholders=[x for x in only_b if METHOD.match(x) and PLACEHOLDER_NAME.search(METHOD.match(x).group(1))]
 for x in placeholders:
  mx=METHOD.match(partial(x))
  if not mx:continue
  cands=[]
  for y in only_h:
   my=METHOD.match(partial(y))
   if my and not PLACEHOLDER_NAME.search(my.group(1)) and my.group(2)==mx.group(2) and my.group(3)==mx.group(3):cands.append(y)
  if len(cands)!=1 or cands[0] in names.values() or cands[0] in bn:continue
  # A placeholder never renames onto a name the ledger places at another address.
  ra,rb=(name_rva or {}).get(x),(name_rva or {}).get(cands[0])
  if ra is not None and rb is not None and ra!=rb:continue
  names[x]=cands[0]
 return Sigma(classes,names)

# -------------------------------------------------------------------------------------------- the drift comparator
def _tenths(row):
 if not row or row.get('status') in (None,'MISSING','COMPILE_ERROR','UNKNOWN_RVA'):return None
 if row.get('status')=='MATCH':return 1000
 pct=row.get('pct')
 if type(pct) not in (int,float) or pct!=pct:return None
 return int(round(pct*10))

def _rva(value):
 if type(value) is int:return value
 if isinstance(value,str):
  try:return int(value,16)
  except ValueError:return None
 return None

def _row_names(rows):
 out={}
 for row in rows or ():
  r=_rva(row.get('rva'))
  if r is None:continue
  names=out.setdefault(r,set())
  for k in ('symbol','name','old'):
   if isinstance(row.get(k),str):names.add(row[k])
  for n in row.get('accepted_names') or ():
   if isinstance(n,str):names.add(n)
 return out

def _mask_cpp(text):
 """Blank comments, string/char literals and preprocessor lines (preserving newlines) for base-list parsing."""
 out,i,n=list(text),0,len(text);line_start=True
 while i<n:
  c=text[i]
  if line_start and c in ' \t\r':i+=1;continue
  if line_start and c=='#':
   j=i
   while j<n and text[j]!='\n':
    if text[j]=='\\' and text[j+1:j+2]=='\n':j+=2;continue
    if text[j]=='\\' and text[j+1:j+3]=='\r\n':j+=3;continue
    if text.startswith('/*',j):
     end=text.find('*/',j+2);j=n if end<0 else end+2;continue
    if text.startswith('//',j):
     end=text.find('\n',j);j=n if end<0 else end;continue
    if text[j] in '"\'':
     q=text[j];j+=1
     while j<n and text[j]!=q and text[j]!='\n':j+=2 if text[j]=='\\' and j+1<n else 1
     if j<n and text[j]==q:j+=1
     continue
    j+=1
   for k in range(i,j):
    if out[k]!='\n':out[k]=' '
   i,line_start=j,False;continue
  if text.startswith('//',i):
   j=text.find('\n',i);j=n if j<0 else j
   for k in range(i,j):out[k]=' '
   i,line_start=j,False
  elif text.startswith('/*',i):
   j=text.find('*/',i+2);j=n if j<0 else j+2
   for k in range(i,j):
    if out[k]!='\n':out[k]=' '
   i=j
  elif c in '"\'':
   j=i+1
   while j<n and text[j]!=c:j+=2 if text[j]=='\\' else 1
   for k in range(i,min(j+1,n)):
    if out[k]!='\n':out[k]=' '
   i,line_start=j+1,False
  else:
   line_start=(c=='\n');i+=1
 return ''.join(out)

def _split_top_level_commas(text):
 parts,cur,depth=[],[],0
 for ch in text:
  if ch=='<':depth+=1
  elif ch=='>' and depth>0:depth-=1
  if ch==',' and depth==0:parts.append(''.join(cur));cur=[]
  else:cur.append(ch)
 if cur:parts.append(''.join(cur))
 return parts

def _bases_from_headers(head_headers):
 """{class: {direct bases}} from a mapping or from header texts (`class X : public Y, Z {`).
 None means no header inventory was provided; an empty dict {} means 0 headers (returns {}, never None)."""
 if head_headers is None:return None
 if isinstance(head_headers,dict) and head_headers and all(isinstance(v,(set,list,tuple,frozenset)) for v in head_headers.values()):
  return {k:set(v) for k,v in head_headers.items()}
 texts=head_headers.values() if isinstance(head_headers,dict) else head_headers;out={}
 for text in texts:
  cleaned=_mask_cpp(text)
  for m in re.finditer(r'\b(?:class|struct)\s+(?:_{1,2}declspec\s*\((?:[^()]|\([^()]*\))*\)\s*)*([A-Za-z_]\w*)\s*:\s*([^{;]+)\{',cleaned):
   bases=set()
   for part in _split_top_level_commas(m.group(2)):
    words=[w for w in re.findall(r'[A-Za-z_]\w*',part.split('<')[0]) if w not in ('public','protected','private','virtual')]
    if words:bases.add(words[-1])
   out.setdefault(m.group(1),set()).update(bases)
 return out

def _closure(bases,cls):
 seen=set();todo=[cls]
 while todo:
  c=todo.pop()
  for b in bases.get(c,()):
   if b not in seen:seen.add(b);todo.append(b)
 return seen

def compare_object_drift(base_coff,head_coff,*,ledger_rows=(),base_rows=(),head_rows=(),edited_scope=None,head_headers=None):
 """Explain every unit that differs between a base and a head object of one TU.

 Returns {objects_identical, order_only, unexplained_drift_units_ordinary, unexplained_drift_units_strict,
 partial_conditional_rows, sigma, reasons}. Strict clause (a) (a base PARTIAL body that changed is explained only by a
 strictly higher integer-tenths score) is applied before ordinary (a); clauses (b)-(g) are the same in both modes."""
 ledger_by_rva=_row_names(ledger_rows);base_by_rva=_row_names(base_rows);head_by_rva=_row_names(head_rows)
 ledger_names=frozenset(n for names in ledger_by_rva.values() for n in names)
 identical,reasons=compare_objects_identical(base_coff,head_coff,ledger_names)
 try:
  raw_b=UnitModel(base_coff,ledger_names);hm=UnitModel(head_coff,ledger_names)
 except (CoffError,struct.error) as exc:
  return {'objects_identical':False,'order_only':False,'unexplained_drift_units_ordinary':['unreadable object'],
          'unexplained_drift_units_strict':['unreadable object'],'partial_conditional_rows':[],'sigma':{},'reasons':['unreadable object: %s'%exc]}
 pre_rva={}
 for table in (base_by_rva,head_by_rva,ledger_by_rva):
  for r,names in table.items():
   for n in names:pre_rva.setdefault(n,r)
 sigma=derive_sigma(raw_b,hm,ledger_names,pre_rva)
 bm=UnitModel(base_coff,ledger_names,sigma) if sigma else raw_b
 if sigma:hm=UnitModel(head_coff,ledger_names,Sigma(sigma.classes,{}).tag if sigma.classes else None)
 def sig(model,key):
  v=model.units[key]
  if sigma and isinstance(v,tuple) and len(v)==3 and isinstance(v[0],tuple):
   forms=tuple((f[0],len(sigma.data(f[5])) if f[5] else f[1],f[2],f[3],None,sigma.data(f[5]),f[6]) for f in v[0]);return (forms,)+v[1:]
  return v
 bkeys,hkeys=set(bm.units),set(hm.units)
 rows_b={_rva(r.get('rva')):r for r in base_rows or () if _rva(r.get('rva')) is not None}
 rows_h={_rva(r.get('rva')):r for r in head_rows or () if _rva(r.get('rva')) is not None}
 edited=set();edited_names=set()
 for e in edited_scope or ():
  r=_rva(e) if type(e) is int or (isinstance(e,str) and re.fullmatch(r'(?:0x)?[0-9A-Fa-f]{1,8}',e)) else None
  if r is not None:edited.add(r)
  elif isinstance(e,str):edited_names.add(e)
 tu_rvas=set(rows_b)|set(rows_h)
 tu_name_rvas={};global_name_rvas={}
 for table,dest in ((base_by_rva,tu_name_rvas),(head_by_rva,tu_name_rvas),(ledger_by_rva,global_name_rvas)):
  for r,names in table.items():
   for n in names:
    dest.setdefault(n,set()).add(r)
    if sigma:dest.setdefault(sigma(n),set()).add(r)
 def counterpart(old,new):
  if old==new:return False
  for r,names in ledger_by_rva.items():
   olds=names|base_by_rva.get(r,set());news=names|head_by_rva.get(r,set())
   if old in olds|{sigma(x) for x in olds} and new in news:return True
  for r in set(base_by_rva)|set(head_by_rva):
   if old in base_by_rva.get(r,set()) and new in head_by_rva.get(r,set()):return True
  return False
 # Identical, sigma-explained (d') and differing units.
 identical_units=set();d_prime=set();differ=set();added=set();removed=set()
 raw_units=dict(raw_b.units)
 for k in bkeys|hkeys:
  if k in bkeys and k in hkeys:
   if bm.units[k]==hm.units[k] or sig(bm,k)==sig(hm,k):
    if k in raw_units and raw_units[k]==hm.units[k]:identical_units.add(k)
    else:d_prime.add(k)
   else:differ.add(k)
  elif k in hkeys:added.add(k)
  else:removed.add(k)
 drift=differ|added|removed
 order_only=not identical and not drift and not d_prime
 # Referrers over base and head (sigma-mapped base keys).
 refs={}
 for model in (bm,hm):
  for k,rs in model.refs.items():refs.setdefault(k,set()).update(rs)
 head_referenced={t[1] for ts in hm.targets.values() for t in ts if t[0]=='E'}
 def unit_name(model,key):
  sym=model.comdat_symbol(key)
  return model.name(sym.name) if sym is not None else None
 def rva_of(key):
  n=unit_name(hm,key) if key in hkeys else unit_name(bm,key)
  if not n:return None
  tu_hits=tu_name_rvas.get(n)
  if tu_hits:return next(iter(tu_hits)) if len(tu_hits)==1 else None
  gl_hits=global_name_rvas.get(n) or set()
  in_tu=gl_hits&tu_rvas
  if in_tu:return next(iter(in_tu)) if len(in_tu)==1 else None
  return next(iter(gl_hits)) if len(gl_hits)==1 else None
 def is_text(model,key):
  s,comdat=model.kind(key)
  return s is not None and comdat and bool(s.characteristics&SCN_CODE)
 def tu_rvas_of(key):
  if not (is_text(hm,key) if key in hkeys else is_text(bm,key)):return frozenset()
  n=unit_name(hm,key) if key in hkeys else unit_name(bm,key)
  if not n:return frozenset()
  hits=tu_name_rvas.get(n)
  if hits:return frozenset(hits)
  return frozenset((global_name_rvas.get(n) or set())&tu_rvas)
 def is_tu_ledger_text(key):
  return bool(tu_rvas_of(key))
 def ledger_text(key):
  r=rva_of(key)
  return (is_text(hm,key) if key in hkeys else is_text(bm,key)) and r is not None and r in tu_rvas
 def row_triplet(row):
  return (row.get('status'),_tenths(row),row.get('proof')) if row else ('MISSING',None,None)
 # Clause (a), both modes.
 explain_a={'ordinary':set(),'strict':set()};conditional=[]
 for key in sorted(drift):
  if not ledger_text(key):continue
  r=rva_of(key);b,h=rows_b.get(r),rows_h.get(r);bt,ht=_tenths(b),_tenths(h);bs=(b or {}).get('status','MISSING');hs=(h or {}).get('status','MISSING')
  ordinary=row_triplet(b)!=row_triplet(h) or ((r in edited or (unit_name(hm,key) or unit_name(bm,key)) in edited_names) and bs!='MATCH')
  if bs=='PARTIAL':strict=(hs=='MATCH') or (bt is not None and ht is not None and ht>bt) or identical
  else:strict=ordinary
  if ordinary:explain_a['ordinary'].add(key)
  if strict:explain_a['strict'].add(key)
 # Partial conditional rows (every PARTIAL on either side), keyed by (role, numeric rva).
 rva_units={}
 for key in bkeys|hkeys:
  for r in tu_rvas_of(key):rva_units.setdefault(r,set()).add(key)
 for r in sorted(set(rows_b)|set(rows_h)):
  b,h=rows_b.get(r),rows_h.get(r)
  if (b or {}).get('status')!='PARTIAL' and (h or {}).get('status')!='PARTIAL':continue
  units=rva_units.get(r,set());changed=bool(units&drift)
  symbol=(h or {}).get('symbol') or (b or {}).get('symbol')
  conditional.append({'role':(h or b or {}).get('role','owned'),'rva':r,'body_changed':changed,
   'symbol_sha256':hashlib.sha256(symbol.encode('utf-8')).hexdigest() if isinstance(symbol,str) else None,
   'base_status':(b or {}).get('status','MISSING'),'head_status':(h or {}).get('status','MISSING'),
   'base_tenths':_tenths(b),'head_tenths':_tenths(h),'in_edited_scope':r in edited,
   'explained_ordinary':(not changed) or bool(units&explain_a['ordinary']),'explained_strict':(not changed) or bool(units&explain_a['strict'])})
 # Clause (f): .drectve adds only /DEFAULTLIB: entries.
 drectve_ok=set()
 for key in drift:
  if key.startswith('D|'):
   bt_=list(bm.units.get(key,('drectve',()))[1]) if key in bkeys else [];ht_=list(hm.units.get(key,('drectve',()))[1]) if key in hkeys else []
   gone=_multiset_difference(bt_,ht_);more=_multiset_difference(ht_,bt_)
   if not gone and all(re.match(r'(?i)^[/-]defaultlib:',t) for t in more):drectve_ok.add(key)
 # A removed unowned select-any/largest COMDAT whose symbol is still referenced externally in head and lives in the
 # ledger simply moved from an inline header body to its out-of-line defining TU.
 out_of_line=set()
 for key in removed:
  if is_tu_ledger_text(key):continue
  s,comdat=bm.kind(key);un=unit_name(bm,key)
  if s is not None and comdat and s.selection in (2,6) and un in head_referenced and un in ledger_names:out_of_line.add(key)
 markers={k for k in drift if k.startswith('Y|') and k[2:].rsplit('#',1)[0] in MARKERS}
 result={};bases=_bases_from_headers(head_headers)
 for mode in ('ordinary','strict'):
  E=set(d_prime)|explain_a[mode]|drectve_ok|out_of_line
  while True:
   E|=_retargets(bm,hm,differ,E,ledger_names,counterpart,head_referenced,bases,unit_name,d_prime,explain_a[mode])
   K=_candidates(bm,hm,drift-E,added,removed,hkeys,is_tu_ledger_text)
   E|=_greatest_fixed_point(K,E,refs,bm,hm)
   if not _retargets(bm,hm,differ,E,ledger_names,counterpart,head_referenced,bases,unit_name,d_prime,explain_a[mode])-E:break
  left=drift-E
  if left&markers and (E&drift):left-=markers
  result[mode]=sorted(left)
 return {'objects_identical':identical,'order_only':order_only,
         'unexplained_drift_units_ordinary':[] if identical else result['ordinary'],
         'unexplained_drift_units_strict':[] if identical else result['strict'],
         'partial_conditional_rows':conditional,'sigma':{'classes':dict(sigma.classes),'names':dict(sigma.names)},
         'explained_sigma':sorted(d_prime),'reasons':reasons[:16]}

def _reloc_pairs(bm,hm,key):
 """[(old target, new target)] when KEY's base and head forms differ only in relocation targets, else None."""
 b,h=bm.units.get(key),hm.units.get(key)
 if not (isinstance(b,tuple) and isinstance(h,tuple) and len(b)==3 and len(h)==3 and isinstance(b[0],tuple)):return None
 if b[1:]!=h[1:] or len(b[0])!=len(h[0]):return None
 pairs=[]
 for fb,fh in zip(b[0],h[0]):
  if fb[:6]!=fh[:6] or len(fb[6])!=len(fh[6]):return None
  rb=sorted(fb[6],key=lambda r:(r[0],r[1]));rh=sorted(fh[6],key=lambda r:(r[0],r[1]))
  for x,y in zip(rb,rh):
   if x[:2]!=y[:2]:return None
   if x[2]!=y[2]:pairs.append((x[2],y[2]))
 return pairs or None

def _target_name(model,t):
 if t[0]=='E':return t[1]
 if t[0]=='U':
  sym=model.comdat_symbol(t[1])
  return model.name(sym.name) if sym is not None else None
 return None

def _retargets(bm,hm,differ,E,ledger_names,counterpart,head_referenced,bases,unit_name,d_prime=frozenset(),explain_a=frozenset()):
 """Clause (g): guarded 1:1 relocation retargets."""
 def _old_allowed(o):
  if PLACEHOLDER_NAME.search(o):return True
  bu=bm.resolve(o)
  return bu is not None and (bu in d_prime or bu in explain_a)
 out=set()
 for key in differ:
  if key in E:continue
  pairs=_reloc_pairs(bm,hm,key)
  if not pairs:continue
  names=[(_target_name(bm,a),_target_name(hm,b)) for a,b in pairs]
  if any(o is None or n is None for o,n in names):continue
  mapping={}
  if any(mapping.setdefault(o,n)!=n for o,n in names):continue
  if len(set(mapping.values()))!=len(mapping):continue
  name=unit_name(hm,key) or ''
  vt=VTABLE.match(name)
  if vt and key.startswith('C|.rdata|'):
   cls=vt.group(1);cls_leaf=cls.split('@')[0];ok=True
   for o,n in mapping.items():
    mo,mn=_vtable_method(o),_vtable_method(n)
    if not (mo and mn):ok=False;break
    same=mo[0]==mn[0] and mo[2]==mn[2] and mo[1]!=mn[1]
    mn_leaf=mn[1].split('@')[0]
    owner_ok=bases is None or mn[1]==cls or mn_leaf==cls_leaf or mn_leaf in _closure(bases,cls_leaf) or mn[1] in _closure(bases,cls)
    known=n in ledger_names or hm.resolve(n) in E
    if same and owner_ok and known:continue
    if not mo[3] and PLACEHOLDER_NAME.search(mo[0]) and counterpart(o,n):continue
    ok=False;break
   if ok:out.add(key)
   continue
  dt=SPECIAL_METHOD.match(name)
  if dt and dt.group(1)=='??1' and key.startswith('C|.text|'):
   cls=dt.group(2);cls_leaf=cls.split('@')[0];ok=True
   for o,n in mapping.items():
    mo,mn=SPECIAL_METHOD.match(o),SPECIAL_METHOD.match(n)
    if not (mo and mn and mo.group(1)=='??1' and mn.group(1)=='??1' and mo.group(3)==mn.group(3) and mo.group(2)!=mn.group(2)):ok=False;break
    mn_leaf=mn.group(2).split('@')[0]
    owner_ok=bases is None or mn_leaf in _closure(bases,cls_leaf) or mn.group(2) in _closure(bases,cls)
    known=n in ledger_names or hm.resolve(n) in E
    if not (owner_ok and known):ok=False;break
   if ok:out.add(key)
   continue
  if all(o not in head_referenced and hm.resolve(o) is None and _old_allowed(o) and counterpart(o,n) for o,n in mapping.items()):out.add(key)
 return out

def _candidates(bm,hm,pending,added,removed,hkeys,ledger_text):
 """{unit: kind} for the units clauses (b), (c), (c'), (f) may explain."""
 K={}
 for key in pending:
  model=hm if key in hkeys else bm
  if key.startswith('X|.sxdata|'):K[key]='sxdata';continue
  if key.startswith('W|'):K[key]='weak';continue
  s,comdat=model.kind(key)
  if s is None:continue
  if ledger_text(key):continue   # a ledger body is explained by clause (a) or not at all
  if comdat and s.selection in (2,6):K[key]='c';continue
  sym=model.comdat_symbol(key)
  if comdat and s.characteristics&SCN_CODE and (key in added or key in removed) and sym is not None and sym.cls==CLS_STATIC:
   K[key]='c';continue
  if key in added and s.name.startswith('.CRT$X'):K[key]='crt';continue
  if not comdat and not s.characteristics&SCN_CODE:
   if key in added:K[key]='added-data'
   elif key in removed and ('|~' in key or '|^' in key):K[key]='removed-data'
 return K

def _greatest_fixed_point(K,E,refs,bm,hm):
 """Clause (c) and its companions as one greatest fixed point: a candidate stays while its condition holds over
 the explained units plus the surviving candidates."""
 S=set(K)
 while True:
  drop=set()
  for key in S:
   kind=K[key];ok_set=E|S
   if kind=='c':
    ok=all(r in ok_set for r in refs.get(key,()) if r!=key)
   elif kind=='crt':
    ts={hm.target_unit(t) for t in hm.targets.get(key,())}
    ok=bool(ts) and None not in ts and ts<=ok_set
   elif kind=='added-data':
    rs=hm.refs.get(key,set())-{key};ok=bool(rs) and rs<=ok_set
   elif kind=='removed-data':
    rs=bm.refs.get(key,set())-{key};ok=bool(rs) and rs<=ok_set
   elif kind=='sxdata':
    model=hm if key in hm.units else bm;owner=model.sx_owner.get(key);ok=owner is not None and owner in ok_set
   elif kind=='weak':
    model=hm if key in hm.units else bm;t=model.units[key][1] if isinstance(model.units.get(key),tuple) else None
    ok=t is not None and model.resolve(t) in ok_set
   else:ok=False
   if not ok:drop.add(key)
  if not drop:return S
  S-=drop
