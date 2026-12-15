"""Definition discovery adapted from land_gate9.py's duplicate-class check.

Scope filtering follows global_class_defs: inspect declarations at file scope
and under linkage specifications, but skip bodies. Extend the same approach
to named namespace scopes, unions, enums and explicit object declarators.
"""

from dataclasses import dataclass, replace
import re

from cpp import matching


# land_gate9.DUPCLASS_DEF's declaration-head grammar. The caller supplies a
# complete lexed head, and confirms a following open brace.
CLASS_HEAD = re.compile(
    r'^(?:template\s*<.*?>\s*)?(?:(?:friend|export|typedef)\s+)?'
    r'(?P<kind>class|struct|union|enum)\s+'
    r'(?:(?:class|struct)\s+)?(?:_{1,2}declspec\s*\((?:[^()]|\([^()]*\))*\)\s*)*'
    r'(?P<name>[^\W\d]\w*(?:\s*::\s*[^\W\d]\w*)*)'
    r'(?P<args>\s*<.*>)?\s*(?:final\s*)?'
    r'(?::(?!:)[^;{}]*)?$'
)
NAMESPACE = re.compile(r'^(?:inline\s+)?namespace(?:\s+([^\W\d]\w*(?:\s*::\s*[^\W\d]\w*)*))?$')
LINKAGE = re.compile(r'^extern\s+"C(?:\+\+)?"$')
# typedef enum { ... } Name; -- the anonymous form CLASS_HEAD cannot name.
TYPEDEF_ENUM = re.compile(r'^typedef\s+enum$')
IDENT = re.compile(r'^[^\W\d]\w*$')
NON_OBJECT = {'using', 'typedef', 'static_assert', 'template', 'class', 'struct',
              'union', 'enum', 'concept', 'namespace', 'asm', '__asm', '_asm',
              'module', 'import', 'return', 'friend'}
NOT_NAMES = NON_OBJECT | {'void', 'extern', 'const', 'volatile', 'signed', 'unsigned',
                          'char', 'short', 'int', 'long', 'float', 'double', 'bool',
                          'static', 'inline', 'register', 'mutable', '__int8', '__int16',
                          '__int32', '__int64', 'wchar_t', 'constexpr', 'thread_local'}
# MSVC keywords in their single- and double-underscore spellings. None of them names a declaration.
NOT_NAMES |= {'__declspec', '_declspec', '_asm', '_assume', '__assume', '_inline', '__inline',
              '_forceinline', '__forceinline', '_single_inheritance', '__single_inheritance',
              '_multiple_inheritance', '__multiple_inheritance', '_virtual_inheritance',
              '__virtual_inheritance', '_stdcall', '__stdcall', '_cdecl', '__cdecl', '_fastcall',
              '__fastcall', '_thiscall', '__thiscall', '_int8', '_int16', '_int32', '_int64', '_based',
              '__based', '_alignof', '__alignof', '_try', '__try', '_except', '__except', '_finally',
              '__finally', '_leave', '__leave', '_uuidof', '__uuidof', '__noop', '__super',
              '__interface', '__restrict', '__unaligned'}
DECLSPECS = ('__declspec', '_declspec')


@dataclass(frozen=True, slots=True)
class Definition:
    kind: str
    name: str
    line: int
    internal: bool = False
    # The aliased type of an 'alias' definition, typedef Coord3D C3; reads C3 -> Coord3D.
    target: str = ''


POINTER_DECLARATORS = {"*", "&", "&&"}


def shared_type_prefix(prefix):
    """Keep declaration specifiers shared by the following comma declarators."""
    return prefix[:next((i for i, word in enumerate(prefix) if word in POINTER_DECLARATORS), len(prefix))]


def defined_objects(tokens, namespace, is_c):
    """Yield explicit namespace-scope variable names, including C tentative definitions."""
    values = [t.value for t in tokens]
    if not values or values[0] in NON_OBJECT:
        return
    if len(values) >= 2 and values[0] == 'extern' and values[1] in ('"C"', '"C++"'):
        tokens, values = tokens[2:], values[2:]
    boundaries = [0]
    first = 0
    in_initializer = False
    template_depth = 0
    initializer = []
    while first < len(values):
        value = values[first]
        if value == ',' and not template_depth:
            boundaries.append(first + 1)
            initializer.append(in_initializer)
            in_initializer = False
        elif value in ('=', '{') and not template_depth:
            in_initializer = True
        elif value == '<' and not in_initializer:
            template_depth += 1
        elif value in ('>', '>>') and template_depth:
            template_depth = max(0, template_depth - len(value))
        if value in ('(', '[', '{'):
            close = matching(values, first)
            if close is None:
                return
            first = close
        first += 1
    boundaries.append(len(values) + 1)
    initializer.append(in_initializer)

    common = []
    for index, (start, stop) in enumerate(zip(boundaries, boundaries[1:])):
        part = values[start:stop-1]
        part_tokens = tokens[start:stop-1]
        if not part:
            continue
        declaration = []
        pos = depth = 0
        while pos < len(part):
            value = part[pos]
            if value in ('=', '{', '[') and not depth:
                break
            if value == '(':
                if part[pos-1:pos] and part[pos-1] in ('__declspec', '_declspec', 'alignas', '__attribute__'):
                    declaration.pop()
                    end = matching(part, pos)
                    if end is None:
                        break
                    pos = end + 1
                    continue
                # A pointer-to-function declaration has the object name
                # inside (*name), unlike a function declaration or call.
                end = matching(part, pos)
                inner = part[pos+1:end] if end is not None else []
                if inner and inner[0] in ('*', '&'):
                    declaration.extend(range(pos+1, end))
                    break
                # Parenthesized direct initialization with a manifest expression.
                # All other T f(...) forms are left to the compiler.
                if end is not None and inner and (
                    part_tokens[pos+1].kind in ('literal', 'number')
                    or inner[0] in ('true', 'false', 'nullptr', '&')
                ):
                    break
                if index == 0 and declaration:
                    common = shared_type_prefix([part[i] for i in declaration[:-1]])
                declaration = []
                break
            if value == '<':
                depth += 1
            elif value in ('>', '>>') and depth:
                depth = max(0, depth - len(value))
            elif not depth:
                declaration.append(pos)
            pos += 1

        if not declaration:
            continue
        last = declaration[-1]
        name = part[last]
        if not IDENT.fullmatch(name) or name in NOT_NAMES:
            continue
        name_start = last
        while (name_start >= 2 and part[name_start-1] == '::'
               and IDENT.fullmatch(part[name_start-2])):
            name_start -= 2
        if index == 0 and name_start == 0:
            continue
        spelling = ''.join(part[name_start:last+1])
        prefix = [part[i] for i in declaration if i < name_start]
        if index == 0:
            common = shared_type_prefix(prefix)
        else:
            prefix = common + prefix
        if 'extern' in prefix and not initializer[index]:
            continue
        is_internal = (
            'static' in values[:boundaries[1]-1] and '::' not in spelling
            or '@anonymous' in namespace
        )
        pointer = max((i for i, word in enumerate(prefix) if word in POINTER_DECLARATORS), default=-1)
        if not is_c and 'const' in prefix[pointer+1:] and 'extern' not in prefix and '::' not in spelling:
            is_internal = True
        yield Definition('global', '::'.join((*namespace, spelling)), part_tokens[last].line, is_internal)


def walk_definitions(source, is_c=False, include_functions=False, include_internal=False, operators=False,
                     aliases=False, heads=False):
    """Find explicit definitions by scope, without expanding macros or includes.

    ALIASES also yields 'alias' definitions for class typedefs. HEADS, with INCLUDE_FUNCTIONS, yields
    (namespace, head), line for every function body instead, named or not."""
    skip = {i for start, end in source.directives() for i in range(start, end)}
    tokens = [t for i, t in enumerate(source.tokens) if i not in skip]
    values = [t.value for t in tokens]
    namespace, scopes = (), []
    start = i = 0
    while i < len(values):
        value = values[i]
        if value in ('(', '['):
            close = matching(values, i)
            if close is not None:
                i = close
        elif value == '{':
            head = ' '.join(values[start:i])
            ns = NAMESPACE.fullmatch(head)
            cls = CLASS_HEAD.fullmatch(head)
            if ns or LINKAGE.fullmatch(head):
                scopes.append(namespace)
                if ns:
                    name = re.sub(r'\s+', '', ns[1]) if ns[1] else '@anonymous'
                    namespace = (*namespace, name)
                start = i + 1
            elif cls or TYPEDEF_ENUM.fullmatch(head):
                if cls:
                    name = re.sub(r'\s+', '', cls['name'])
                    args = re.sub(r'\s+', '', cls['args'] or '')
                    if not include_functions:
                        yield Definition('type', '::'.join((*namespace, name + args)),
                                         tokens[start].line, '@anonymous' in namespace)
                end = matching(values, i)
                if end is None:
                    return
                if (not include_functions and values[start] == 'typedef' and '@anonymous' not in namespace
                        and (not cls or cls['kind'] == 'enum')):
                    # typedef enum [Tag] { ... } Name; names the enum type Name at this scope.
                    tag = re.sub(r'\s+', '', cls['name']) if cls else None
                    for name in typedef_names(values, end + 1):
                        if name != tag:
                            yield Definition('type', '::'.join((*namespace, name)), tokens[start].line, False)
                i = end
                # Handle a tagged type with a namespace-scope object declarator.
                if (values[start] != 'typedef' and i+1 < len(values)
                    and (IDENT.fullmatch(values[i+1]) or values[i+1] in ('*', '&'))):
                    start = i
                    tokens[start] = replace(tokens[start], value="int", kind="word")
                    values[start] = 'int'
                else:
                    start = i + 1
            else:
                close = matching(values, i)
                if close is None:
                    return
                # Initializer braces belong to the object declaration. A
                # function body is skipped and resets the statement boundary.
                locator = function_locator(values, start, i, namespace, operators=operators)
                if heads:
                    if locator is not None or function_body(values, start, i):
                        yield (namespace, tuple(values[start:i])), tokens[start].line
                        start = close + 1
                elif locator is not None:
                    if include_functions and (
                        include_internal or ('static' not in values[start:i] and '@anonymous' not in namespace)
                    ):
                        yield (locator, tuple(values[start:close+1])), tokens[start].line
                    start = close + 1
                elif function_body(values, start, i):
                    # A body this walk does not name, such as an operator, still ends its
                    # statement. Keeping START would hide every later definition up to the next `;`.
                    start = close + 1
                i = close
        elif value == ';':
            if not include_functions:
                yield from defined_objects(tokens[start:i], namespace, is_c)
                if aliases:
                    yield from class_alias(tokens[start:i], namespace)
            start = i + 1
        elif value == '}':
            if scopes:
                namespace = scopes.pop()
            start = i + 1
        i += 1



def typedef_names(values, first):
    """The plain declarator names of a typedef from FIRST to its `;`: A in `A, *PA;`. Pointer, array and
    function declarators are left out."""
    names, part = [], []
    for value in values[first:]:
        if value in (',', ';'):
            if len(part) == 1 and IDENT.fullmatch(part[0]) and part[0] not in NOT_NAMES:
                names.append(part[0])
            if value == ';':
                return names
            part = []
        elif value in ('{', '}'):
            return []
        else:
            part.append(value)
    return []


def function_locator(values, start, end, namespace, *, operators=False):
    """Locate explicit top-level function declarators, chiefly engine methods.

    OPERATORS also names operator functions, A::operator+=, which are otherwise left unnamed."""
    for opening in range(start, end):
        value = values[opening]
        if operators and value == 'operator':
            name_end = opening + 1
            if values[name_end:name_end+2] == ['(', ')']:
                name_end += 2
            while name_end < end and values[name_end] != '(':
                name_end += 1
            if name_end >= end or name_end == opening + 1:
                return None
            spelling = ' '.join(values[opening:name_end])
            name_start = opening
            while (name_start >= start + 2 and values[name_start-1] == '::'
                   and IDENT.fullmatch(values[name_start-2])):
                name_start -= 2
            return '::'.join((*namespace, *values[name_start:opening:2], spelling))
        if value == '=':
            return None
        if value != '(':
            continue
        if opening <= start:
            return None
        name_end = opening-1
        name = values[name_end]
        if name in ('__declspec', '_declspec', '__attribute__', 'alignas', '__attribute'):
            return None
        if not IDENT.fullmatch(name) or name in NOT_NAMES:
            return None
        name_start = name_end
        if name_start > start and values[name_start-1] == '~':
            name_start -= 1
        while (name_start >= start + 2 and values[name_start-1] == '::'
               and IDENT.fullmatch(values[name_start-2])):
            name_start -= 2
        if name_start == start and not ('::' in values[name_start:opening]):
            return None
        return '::'.join((*namespace, ''.join(values[name_start:opening])))
    return None


def class_alias(tokens, namespace):
    """'alias' definitions for plain class typedefs, including multi-declarator forms such as
    typedef [const] [class] ns::Coord3D C3, (Point);. Pointer, template and function typedefs
    name no class whose methods could be defined through them."""
    values = [t.value for t in tokens]
    if len(values) < 3 or values[0] != 'typedef':
        return
    i = 1
    while i < len(values) and values[i] in ('const', 'volatile'):
        i += 1
    if i < len(values) and values[i] in ('class', 'struct', 'union'):
        i += 1
    if i < len(values) and values[i] == '::':
        i += 1
    if i >= len(values) or not IDENT.fullmatch(values[i]) or values[i] in NOT_NAMES:
        return
    target = [values[i]]
    i += 1
    while i + 1 < len(values) and values[i] == '::' and IDENT.fullmatch(values[i + 1]) and values[i + 1] not in NOT_NAMES:
        target.extend(('::', values[i + 1]))
        i += 2
    while i < len(values) and values[i] in ('const', 'volatile'):
        i += 1
    if i >= len(values):
        return
    # Split declarator list on top-level commas; each plain identifier (optionally parenthesized) is an alias.
    target_name = ''.join(target)
    decl_start = i
    depth = 0
    for pos in range(i, len(values) + 1):
        at_end = pos == len(values)
        val = None if at_end else values[pos]
        if not at_end:
            if val in ('(', '[', '<'):
                depth += 1
                continue
            if val in (')', ']', '>'):
                depth -= 1
                continue
        if at_end or (val == ',' and depth == 0):
            seg = values[decl_start:pos]
            seg_toks = tokens[decl_start:pos]
            while len(seg) >= 2 and seg[0] == '(' and matching(seg, 0) == len(seg) - 1:
                seg = seg[1:-1]
                seg_toks = seg_toks[1:-1]
            if len(seg) == 1 and IDENT.fullmatch(seg[0]) and seg[0] not in NOT_NAMES:
                yield Definition('alias', '::'.join((*namespace, seg[0])), seg_toks[0].line,
                                 '@anonymous' in namespace, target_name)
            decl_start = pos + 1


# What may follow a declarator's parameter list. Anything else, RET(void) Coord3D::f() or
# RET(float) (Coord3D::width)(), was a macro argument list rather than a function parameter list.
DECLARATOR_TAIL = {None, 'const', 'volatile', 'throw', ')', '['}


def qualified_name(head, first, leaf):
    """Extend the name LEAF, which starts at FIRST, by the A::B:: qualifiers before it: (parts, start)."""
    parts = [leaf]
    while first >= 2 and head[first-1] == '::' and IDENT.fullmatch(head[first-2]):
        parts.insert(0, head[first-2])
        first -= 2
    return parts, first


def plain_name(head, end):
    """The (parts, start) of the qualified plain name, A::f or A::~A, that ends just before END, or None."""
    last = end - 1
    if last < 0 or not IDENT.fullmatch(head[last]) or head[last] in NOT_NAMES:
        return None
    if last > 0 and head[last-1] == '~':
        return qualified_name(head, last - 1, '~' + head[last])
    return qualified_name(head, last, head[last])


def _unwrap_declarator_name(inner):
    """Extract qualified name parts from a parenthesized declarator body like ((Coord3D::size)) or (*Coord3D::f())."""
    inner = list(inner)
    while inner:
        if inner[0] == '(' and matching(inner, 0) == len(inner) - 1:
            inner = inner[1:-1]
            continue
        if inner[0] in ('*', '&', 'const', 'volatile', '__cdecl', '__stdcall', '__thiscall', '__fastcall'):
            inner = inner[1:]
            continue
        break
    if not inner:
        return None
    found = plain_name(inner, len(inner))
    if found is not None and found[1] == 0:
        return found[0]
    if 'operator' in inner:
        op_idx = inner.index('operator')
        if '(' not in inner[:op_idx]:
            parts, start = qualified_name(inner, op_idx, ' '.join(inner[op_idx:]))
            if start == 0:
                return parts
    if '(' in inner:
        return member_declarator(inner)
    return None


def member_declarator(head):
    """The parts of the function name a definition head declares, such as ['Coord3D', 'length'], or None.

    The declarator is the first name whose parameter list is not followed by more declaration, so a
    function-like macro before it, RET(void) Coord3D::f() or RET(float) (Coord3D::width)(), is passed over.
    Parenthesized declarators, void ((Coord3D::f))() or void (*Coord3D::f())(int), name their inner function."""
    head = list(head)
    depth = 0
    for i, value in enumerate(head):
        # A constructor initializer list starts at the first top-level `:`.
        if value in ('(', '['):
            depth += 1
        elif value in (')', ']'):
            depth -= 1
        elif value == ':' and not depth:
            head = head[:i]
            break
    i = 0
    while i < len(head):
        name = None
        if head[i] == 'operator':
            # operator() takes its parameter list after the operator's own parentheses.
            opening = i + 3 if head[i+1:i+3] == ['(', ')'] else i + 1
            opening = next((j for j in range(opening, len(head)) if head[j] == '('), None)
            if opening is None:
                return None
            name = qualified_name(head, i, ' '.join(head[i:opening]))
            i = opening
        elif head[i] != '(':
            i += 1
            continue
        close = matching(head, i)
        if close is None:
            return None
        following = head[close+1] if close + 1 < len(head) else None
        if following == '(':
            next_close = matching(head, close + 1)
            next_after = head[next_close + 1] if (next_close is not None and next_close + 1 < len(head)) else None
            unwrapped = _unwrap_declarator_name(head[i+1:close])
            if unwrapped is not None and next_after != '(':
                return unwrapped
        found = name or plain_name(head, i)
        if found is not None and (len(found[0]) > 1 or following in DECLARATOR_TAIL):
            return found[0]
        i = close + 1
    return None


def function_body(values, start, end):
    """Whether the brace at END opens a body: its head has a parameter list and is neither an
    initializer (= {...}) nor an unnamed class, struct, union or enum head."""
    if end <= start or values[end-1] == '=' or '(' not in values[start:end]:
        return False
    last = end - 1
    if values[last] == ')':
        opening = next((i for i in range(last-1, start-1, -1)
                        if values[i] == '(' and matching(values, i) == last), None)
        if opening is not None and opening > start and values[opening-1] in DECLSPECS:
            last = opening - 2
    return values[last] not in ('class', 'struct', 'union', 'enum')


def functions(source, *, include_internal=False, operators=False):
    """Yield (identity, lexical body), line for direct function definitions."""
    yield from walk_definitions(source, include_functions=True, include_internal=include_internal,
                                operators=operators)


def function_heads(source):
    """Yield (namespace, head), line for every top-level function body, named or not."""
    yield from walk_definitions(source, include_functions=True, include_internal=True, heads=True)


def definitions(source, *, is_c=False, aliases=False):
    """Yield named types and global objects, and with ALIASES class typedefs as 'alias' definitions."""
    yield from walk_definitions(source, is_c=is_c, aliases=aliases)


TYPE_KEYWORDS = {'class', 'struct', 'union'}
ATTRIBUTE_START = {'__declspec', '_declspec', '__attribute__', '__attribute', 'alignas'}


def type_sites(source):
    """Find class/struct/union definitions at any lexical scope in a source."""
    hidden = {i for start, end in source.directives() for i in range(start, end)}
    tokens = [t for i, t in enumerate(source.tokens) if i not in hidden]
    values = [t.value for t in tokens]
    for index, category in enumerate(values):
        if category not in TYPE_KEYWORDS or (index and values[index-1] == 'enum'):
            continue
        cursor = index+1
        cursor = after_attributes(values, cursor)
        if values[cursor:cursor+1] == ['{']:
            yield tokens[index].line, (category, '')
            continue
        if cursor >= len(tokens) or tokens[cursor].kind != 'word':
            continue
        start = cursor
        cursor += 1
        while (values[cursor:cursor+1] == ['::'] and cursor+1 < len(tokens)
               and tokens[cursor+1].kind == 'word'):
            cursor += 2
        if values[cursor:cursor+1] == ['<']:
            depth = 0
            while cursor < len(values):
                word = values[cursor]
                if word in (';', '{', '}'):
                    break
                if word == '<':
                    depth += 1
                elif word in ('>', '>>'):
                    depth -= len(word)
                cursor += 1
                if not depth:
                    break
        name = ''.join(values[start:cursor])
        cursor = after_attributes(values, cursor)
        if values[cursor:cursor+1] == ['final']:
            cursor += 1
        if values[cursor:cursor+1] == [':']:
            cursor += 1
            if values[cursor:cursor+1] not in (['private'], ['protected'], ['public'], ['virtual']):
                # A named base may follow immediately. A numeric bitfield
                # after an elaborated enum declaration cannot be a base.
                if cursor >= len(tokens) or tokens[cursor].kind != 'word':
                    continue
            while cursor < len(values) and values[cursor] not in ('{', ';', '}'):
                cursor += 1
        if values[cursor:cursor+1] == ['{']:
            yield tokens[index].line, (category, name)


def after_attributes(values, cursor):
    while cursor < len(values):
        start = cursor
        if values[cursor] in ATTRIBUTE_START and values[cursor+1:cursor+2] == ['(']:
            start = cursor+1
        elif values[cursor:cursor+2] != ['[', '[']:
            break
        close = matching(values, start)
        if close is None:
            return len(values)
        cursor = close+1
    return cursor
