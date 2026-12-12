"""Bounded PE/COFF readers for relocation proof. No writes or reference-tree materialisation."""
import struct,hashlib
from bisect import bisect_left,bisect_right
from operator import itemgetter
from pathlib import Path
U=lambda b,o=0:struct.unpack_from('<I',b,o)[0]
_symbol_value=itemgetter('value')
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
  payload=self.data[s['raw']+off:s['raw']+off+raw]
  if len(payload)!=raw:raise ValueError('truncated retail section')
  return payload+bytes(n-raw)
 def cstring(self,rva):
  out=bytearray()
  for i in range(65536):
   c=self.read(rva+i,1)
   if c==b'\0':return bytes(out)
   out+=c
  raise ValueError('unterminated retail string')
class InvalidCompilerObject(ValueError):
 """The compiler artifact cannot support a bounded code comparison."""

class COFF:
 def __init__(self,path,build):
  self.path=Path(path);self.data,self.sections,self.symbols=build._object_layout(str(path));self.names={};self.assoc={};self.comdat={};self.weak={};table=U(self.data,8)
  self._relocation_offsets={}
  for sec in self.sections:
   raw=sec['raw_pointer'];rel=sec['reloc_pointer']
   # Only uninitialized storage may have a nonzero extent without file bytes.
   if sec['raw_size'] and (raw+sec['raw_size']>len(self.data) if raw else not self.zero_fill(sec)):
    kind='code' if sec['characteristics']&32 else 'data'
    raise InvalidCompilerObject('truncated COFF '+kind+' section')
   if sec['reloc_count'] and (not rel or rel+10*sec['reloc_count']>len(self.data)):
    raise InvalidCompilerObject('truncated COFF relocation table')
  for i,s in enumerate(self.symbols):
   if s.get('name'):self.names.setdefault(s['name'],[]).append(i)
   if s.get('storage')==105 and s.get('aux')==1:
    weak=self.data[table+(i+1)*18:table+(i+2)*18];self.weak[i]=(U(weak),U(weak,4))
   if s.get('aux') and s.get('section',0)>0 and s['name']==self.sections[s['section']-1]['name']:
    aux=self.data[table+(i+1)*18:table+(i+2)*18]
    if len(aux)==18:
     self.comdat[s['section']]=aux[14]
     if aux[14]==5:self.assoc[s['section']]=struct.unpack_from('<h',aux,12)[0]
 def root(self,section):
  seen=set()
  while section in self.assoc:
   if section in seen:raise ValueError('cyclic associative COMDAT')
   seen.add(section);section=self.assoc[section]
  return section
 def index(self,name):
  found=[i for i in self.names.get(name,[]) if self.symbols[i]['section']>0]
  if len(found)!=1:raise ValueError('ambiguous/undefined COFF symbol '+name)
  return found[0]
 def loc(self,index,add=0):
  s=self.symbols[index]
  if s['section']<=0:raise ValueError('undefined COFF symbol '+s['name'])
  return s['section'],s['value']+add
 @staticmethod
 def zero_fill(s):
  return s['characteristics']&0xe0==0x80
 def bytes(self,loc,n):
  sec,off=loc
  if not 1<=sec<=len(self.sections):raise InvalidCompilerObject('invalid COFF section number')
  s=self.sections[sec-1]
  if off<0 or n<0 or off+n>s['raw_size']:raise ValueError('COFF extent exceeds section')
  if not s['raw_pointer'] and self.zero_fill(s):return bytes(n)
  data=self.data[s['raw_pointer']+off:s['raw_pointer']+off+n]
  if (n and not s['raw_pointer']) or len(data)!=n:raise InvalidCompilerObject('truncated COFF section read')
  return data
 def relocs(self,loc,n):
  sec,start=loc;s=self.sections[sec-1];out=[]
  lo,hi=0,s['reloc_count']
  # Only index large tables queried by subrange. Duplicate offsets and
  # unsorted input must keep their original COFF order for proof and errors.
  if hi>=32 and (start or n<s['raw_size']):
   if sec not in self._relocation_offsets:
    offsets=[U(self.data,s['reloc_pointer']+10*k) for k in range(hi)]
    ordered=all(offsets[k-1]<=offsets[k] for k in range(1,hi))
    self._relocation_offsets[sec]=offsets if ordered else None
   offsets=self._relocation_offsets[sec]
   if offsets is not None:
    lo=bisect_left(offsets,start);hi=bisect_left(offsets,start+n,lo)
  for k in range(lo,hi):
   off,index,kind=struct.unpack_from('<IIH',self.data,s['reloc_pointer']+10*k)
   if start<=off<start+n:out.append((off-start,kind,index))
  return out
 def extent(self,index,code=False):
  s=self.symbols[index];sec=self.sections[s['section']-1];end=sec['raw_size']
  # Sort a separate index, never the symbol table used for pairing and relocations.
  by_section=getattr(self,'_symbols_by_section',None)
  if by_section is None:
   by_section={}
   for sym in self.symbols:
    if sym.get('name'):by_section.setdefault(sym['section'],[]).append(sym)
   for group in by_section.values():group.sort(key=_symbol_value)
   self._symbols_by_section=by_section
  group=by_section.get(s['section'],())
  # Skip all aliases at the start. Data and code have different end markers.
  for i in range(bisect_right(group,s['value'],key=_symbol_value),len(group)):
   x=group[i]
   if code and (not x.get('type',0)&32 or (self.catch_label(x) and not s['name'].startswith('$L'))):continue
   end=x['value'];break
  return end-s['value']
 def body(self,name,detail=False):
  i=self.index(name);s=self.symbols[i];n=self.extent(i,code=True);loc=self.loc(i);rels=self.relocs(loc,n)
  for offset,kind,sym in rels:
   if kind and sym>=len(self.symbols):raise InvalidCompilerObject('unknown COFF relocation symbol')
   if kind in (6,7,20) and offset+4>n:raise InvalidCompilerObject('truncated COFF relocation operand')
  basic=(self.bytes(loc,n),[(o,k,self.symbols[j]['name']) for o,k,j in rels])
  return basic+({'section':loc[0],'value':loc[1],'symbols':self.symbols,'section_size':self.sections[loc[0]-1]['raw_size'],'reloc_symbols':[j for o,k,j in rels]},) if detail else basic
 def code_symbols(self):
  return list(dict.fromkeys(s['name'] for s in self.symbols if s.get('section',0)>0 and self.sections[s['section']-1]['characteristics']&32 and s.get('type',0)&32 and s.get('storage') in (2,3) and not s['name'].startswith('.') and not self.catch_label(s)))
 def catch_label(self,s):
  """gen5 b10_2: a $L symbol of a plain .text section that also defines a real function at a lower offset: a catch block
  or local label of that function, compared as part of it (MSVC 7.1; unwind funclets live in .text$x)."""
  if not s.get('name','').startswith('$L') or s.get('section',0)<=0 or self.sections[s['section']-1]['name']!='.text':return False
  first=getattr(self,'_first_function',None)
  if first is None:
   first=self._first_function={}
   for x in self.symbols:
    if x.get('name') and x.get('section',0)>0 and x.get('type',0)&32 and not x['name'].startswith(('$L','.')):
     first[x['section']]=min(first.get(x['section'],x['value']),x['value'])
  return s['section'] in first and first[s['section']]<=s['value']
