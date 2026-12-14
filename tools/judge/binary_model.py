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
