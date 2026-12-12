"""Read-only per-snapshot indexes, shared by forked file workers. No proof decisions."""
import re
from bisect import bisect_left
_ANON=re.compile(r"\?A0x[0-9A-Fa-f]{8}")
_MAP=None;_MAP_INDEX=None;_SYMBOLS=None;_SYMBOL_INDEX=None

def _add_ambiguous(index,name,address,ambiguous):
 # Only names spanning multiple rows need a mutable set. Freeze each once, even for many aliases.
 addresses=index[name]
 if isinstance(addresses,frozenset):
  addresses=index[name]=set(addresses)
  ambiguous.append((index,name))
 addresses.add(address)

def map_index(document):
 global _MAP,_MAP_INDEX
 if _MAP is document:return _MAP_INDEX
 # Resolve duplicate RVAs before indexing: last row wins at the first occurrence's position.
 rows={int(row['rva'],16):row for row in document['rows']}
 names={};accepted={};ambiguous=[];empty_names=frozenset()
 sections={};ordered=True;previous=-1;need_normal=False
 by_object={};objects={};tables={};starts={};children={};import_thunks=[]
 for address,row in rows.items():
  parent=row.get('parent')
  parent_address=int(parent,16) if parent else None
  if parent_address is not None:children.setdefault(parent_address,set()).add(address)
  role=row.get('role')
  if role=='import_thunk':import_thunks.append((address,row))
  section=row.get('section')
  if section not in starts:
   starts[section]=[];sections[section]=[]
  starts[section].append(address)
  sections[section].append(row)
  if address<previous:ordered=False
  previous=address
  if role=='jumptable' and parent_address is not None:tables.setdefault(parent_address,[]).append(row)
  aliases=row['accepted_names']
  accepted[address]=frozenset(aliases) or empty_names
  obj=row.get('object')
  if obj not in by_object:by_object[obj]=[]
  by_object[obj].append(row)
  if not accepted[address]:continue
  # Preserve the first appearance of each spelling.
  # All first sightings on this row can share one immutable address set.
  singleton=frozenset((address,))
  for name in aliases:
   if names.setdefault(name,singleton) is not singleton:_add_ambiguous(names,name,address,ambiguous)
   if not isinstance(name,str):raise TypeError('A ledger alias must be a string.')
   if '?A0x' in name:need_normal=True
 for index,name in ambiguous:index[name]=frozenset(index[name])
 # Normalization only merges entries. A separate mapping keeps exact
 # spellings independent even when the ledger has no anonymous namespaces.
 if need_normal:
  normal={};collisions={}
  for name,addresses in names.items():
   key=_ANON.sub('?A0xHASH',name)
   if key not in normal:normal[key]=addresses
   else:
    if key not in collisions:collisions[key]=set(normal[key])
    collisions[key].update(addresses)
  for key,addresses in collisions.items():normal[key]=frozenset(addresses)
 else:
  normal=names.copy()
 # The ledger normally arrives in RVA order. Preserve the original row
 # order of children, jump tables and imports even on unsorted inputs.
 if not ordered:
  for group in starts.values():group.sort()
  sections={section:[rows[a] for a in group] for section,group in starts.items()}
  for group in by_object.values():group.sort(key=lambda row:int(row['rva'],16))
 for obj in document.get('objects',[]):objects.setdefault(obj.get('tu'),[]).append(obj)
 index={'children':children,'import_thunks':import_thunks,'starts':starts,'tables':tables,'sections':sections,'rows':rows,'names':names,'normalized_names':normal,'accepted_names':accepted,'by_object':by_object,'objects':objects}
 _MAP_INDEX=index;_MAP=document;return index

def symbol_index(document):
 global _SYMBOLS,_SYMBOL_INDEX
 if _SYMBOLS is document:return _SYMBOL_INDEX
 tables=document.get('vtables',{})
 # Retail vtables by address (any name): their listed slot counts and names, for the content proof in vtable().
 table_sizes={};table_names={}
 for tname,listed in tables.items():
  for v in listed:
   try:a=int(v['rva'],16);n=int(v['slots'])
   except (KeyError,TypeError,ValueError):continue
   table_sizes.setdefault(a,set()).add(n);table_names.setdefault(a,set()).add(tname)
 # Listed extents the map itself leaves open (batch8): '?:deleting-dtor at slot N (an unreferenced table may abut)'
 # (the table may end after slot N), and an end 'at next vtable X' where the map lists no table at X (the claimed end
 # is unsupported; retail's run of code pointers bounds the table). Every other listed length is exact.
 table_open={}
 for tname,listed in tables.items():
  for v in listed:
   try:a=int(v['rva'],16);n=int(v['slots'])
   except (KeyError,TypeError,ValueError):continue
   evidence=v.get('evidence') or ''
   abut=re.search(r'\?:deleting-dtor at slot (\d+) \(an unreferenced table may abut\)',evidence)
   ends=[int(x,16) for x in re.findall(r'X:ends at next vtable (0x[0-9A-Fa-f]+)',evidence)]
   if abut:table_open[a]=('abut',int(abut.group(1))+1,n)
   elif ends and any(x not in table_sizes for x in ends):table_open[a]=('unsupported end',None,n)
 index={'table_sizes':table_sizes,'table_names':table_names,'table_open':table_open,'data_items':{int(r['rva'],16):r for r in document.get('data_items',[])}}
 _SYMBOL_INDEX=index;_SYMBOLS=document;return index

def function_span(document,address):
 index=map_index(document);row=index['rows'][address];end=address+row['size'];code_size=row['size'];used=[];problems=[]
 if address not in index['tables']:
  return {'size':code_size,'code_size':code_size,'tables':[],'inline_tables':used,'problems':problems}
 tables=sorted(index['tables'][address],key=lambda r:int(r['rva'],16))
 for table in tables:
  if table.get('object')!=row.get('object'):problems.append('jump table '+table['rva']+' belongs to a different object');continue
  if table.get('section')!=row.get('section'):continue
  start=int(table['rva'],16)
  if start<end:problems.append('jump table '+table['rva']+' overlaps its mapped code extent');continue
  cursor=end
  section=row.get('section')
  group=index['sections'][section]
  for position in range(bisect_left(index['starts'][section],cursor),len(group)):
   gap=group[position]
   lo=index['starts'][section][position]
   if lo<cursor:continue
   if lo>=start:break
   if lo!=cursor or gap['role']!='padding':break
   cursor=lo+gap['size']
  if cursor!=start:problems.append('unproven gap before jump table '+table['rva']);continue
  end=start+table['size'];used.append(table)
 return {'size':end-address,'code_size':code_size,'tables':tables,'inline_tables':used,'problems':problems}
