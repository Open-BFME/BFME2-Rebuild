"""Count explicit stand-in constructs on lexed source."""

from collections import Counter
import posixpath
import re

from definitions import definitions, function_heads, member_declarator


RULES = (
    'void_pointer', 'reinterpret_cast', 'c_pointer_cast', 'this_arithmetic',
    'cast_call_result', 'com_slot_dispatch', 'explicit_specialization', 'foreign_method',
    # Tier-A ratchets. Each counts one disguise of a stand-in that the original kinds miss.
    'member_address_arithmetic', 'reference_cast', 'template_cast_wrapper', 'cast_wrapper_macro',
    'pointer_pun_union', 'two_step_slot_dispatch', 'fieldparse_literal_offset', 'enum_literal_cast',
)
# Counted for the debt score only, never a G4 finding: a static_cast or const_cast to a pointer or reference
# is how a legitimate downcast is written, so blocking it would refuse real recoveries.
SCORING_KINDS = ('named_pointer_cast',)
FIXES = {
    'void_pointer': 'Declare the pointee type shown by the function and its callers.',
    'reinterpret_cast': 'Use the declared object or pointee type directly.',
    'c_pointer_cast': 'Use the declared pointer type directly and correct the signature where needed.',
    'this_arithmetic': 'Access the typed member or base directly through this.',
    'cast_call_result': 'Declare the callee return type so its caller can use it without a cast.',
    'com_slot_dispatch': 'Call the method through its declared interface, such as device->SetRenderState(state, value).',
    'explicit_specialization': 'Write the general template definition and let the compiler instantiate it; '
                               'add a specialization only with retail or reference evidence for one.',
    'foreign_method': "Define the method with its class: in the class's own header or matching source file, "
                      'not in the source file of an unrelated class.',
    'member_address_arithmetic': 'Name the member the offset reaches instead of adding to the address of another; '
                                 'an element address such as &m_items[i] is fine.',
    'reference_cast': 'Declare the object with its real type instead of reinterpreting it through a reference cast.',
    'template_cast_wrapper': 'Use the declared type directly; a template that only casts hides the stand-in.',
    'cast_wrapper_macro': 'Use the declared type directly; a macro that casts hides the stand-in.',
    'pointer_pun_union': 'Declare the member with one real type instead of overlaying a pointer and an integer.',
    'two_step_slot_dispatch': 'Call the method through its declared interface instead of indexing a vtable '
                              'read into a local.',
    'fieldparse_literal_offset': 'Write the member offset as offsetof(Class, m_member) on a public member, '
                                 'or keep the existing entry unchanged.',
    'enum_literal_cast': 'Use the enumerator that has this value instead of casting the number.',
}
# Function specializations with reference evidence (Issue #2796). Zero Hour specializes exactly this member, in
# WWLib/hashtemplate.h and WW3D2/meshmdl.cpp and stripoptimizer.cpp; its primary template is the hashing hook a key
# type opts into. Every other function specialization in the Zero Hour tree is a class one, which is not counted.
REFERENCE_SPECIALIZATIONS = frozenset({'HashTemplateKeyClass::Get_Hash_Value'})
CLASS_KEYS = {'class', 'struct', 'union'}
# Classes with reference evidence for methods outside their own files (Issue #2795): Zero Hour itself defines
# methods of each of these in a source file unrelated to the file that defines the class, such as the INI
# parse...Definition hooks in each subsystem, AIStateMachine states in AIStates.cpp and MapObject in
# WorldHeightMap.cpp. test_gate regenerates this list from the reference tree.
REFERENCE_SPLIT_CLASSES = frozenset({
    'AIAttackAreaState', 'AIAttackFireWeaponState', 'AIAttackSquadState', 'AIAttackState', 'AIDeadState',
    'AIEnterState', 'AIFaceState', 'AIFollowWaypointPathState', 'AIGuardRetaliateState', 'AIHuntState',
    'AIIdleState', 'AIStateMachine', 'AITunnelNetworkGuardState', 'AIWanderState', 'ArmorTemplateSet',
    'AttackStateMachine', 'AudioEventInfo', 'BaseRegenerateUpdate', 'BaseRegenerateUpdateModuleData',
    'CachedFileInputStream', 'ControlBar', 'CustomMatchPreferences', 'FontDesc', 'GameClientRandomVariable',
    'GameLogicRandomVariable', 'GameSpyInfo', 'GameSpyMiscPreferences', 'INI', 'IgnorePreferences',
    'LANPreferences', 'LadderPreferences', 'MapObject', 'NeutronBlastBehavior', 'OptionPreferences',
    'OverallStats', 'PickAndPlayInfo', 'ProfileId', 'QuickMatchPreferences', 'RankPoints', 'UpgradeMuxData',
    'XferDeepCRC',
})
# A common spelling this long relates two file stems, as pathfinder_cell.cpp and PathfindCell.h.
RELATED_PREFIX = 8

WORD = r'[^\W\d]\w*'
QUALIFIED = rf'{WORD}(?:\s*::\s*{WORD})*'
TYPE = rf'(?:::)?\s*{QUALIFIED}(?:\s*<[^;{{}}()]*?>)?(?:\s+{QUALIFIED})*'
C_TARGET = re.compile(
    rf'(?P<type>{TYPE})(?P<tail>(?:\s*[*&](?:\s*(?:const|volatile)\b)*)*)\s*$'
)
QUALIFIER = r'(?:const|volatile|__restrict|__restrict__)'
VOID_DECL = re.compile(
    rf'\bvoid\s*(?:{QUALIFIER}\b\s*)*\*\s*(?:{QUALIFIER}\b\s*)*'
    rf'(?:[*&]\s*(?:{QUALIFIER}\b\s*)*)*(?={WORD}\b|[,)>]|\[|\(\s*\*)'
)
FUNDAMENTAL_CAST = {
    'char', 'wchar_t', 'char8_t', 'char16_t', 'char32_t', 'int', 'signed',
    'unsigned', 'short', 'long', 'bool', 'float', 'double', '__int8', '__int16',
    '__int32', '__int64',
}
FLOATING_TARGETS = {("float",), ("double",), ("long", "double")}
NAMED_CAST = {'reinterpret_cast', 'static_cast', 'const_cast', 'dynamic_cast'}
# A named cast is an expression, not a call: static_cast<A *>(static_cast<B *>(p)) casts no call result
# (call_end reads a leading named cast as a primary expression; one is never part of a callee name).
NOT_CALL = {'sizeof', '__alignof', 'alignof', 'alignas', 'decltype', 'typeid', 'noexcept',
            'return', 'if', 'while', 'switch', 'case', 'for', 'static_assert',
            'delete', 'new', 'throw', 'catch'} | NAMED_CAST
BYTE_TYPES = {'char', 'int8_t', 'uint8_t', 'BYTE', 'Byte', '__int8', 'byte'}
ARITHMETIC = {'+', '-', '++', '--', '+=', '-=', '['}
WORD_LEFT = {'return', 'throw', 'case', 'co_return', 'co_yield'}
NO_OPERAND = {')', ']', '[', '}', '{', ';', ',', ':', '=', 'const', 'volatile', 'noexcept'}
UNARY_CONTEXT = {'(', '[', '=', ',', ';', '{', '}', '?', ':', '!', '~',
                 '*', '+', '-'} | WORD_LEFT
# Byte-buffer views (Issue #2788): a pointer declared to bytes, e.g. the locked vertex buffer in
# unsigned char *vb = (unsigned char *)lock.Get_Formatted_Vertex_Array();
BYTE_POINTEE = r'(?:const\s+)?(?:unsigned\s+char|signed\s+char|char|BYTE|Byte|UnsignedByte|uint8_t)'
BYTE_POINTER_DECL = re.compile(
    rf'\b(?P<type>{BYTE_POINTEE}\s*\*)\s*(?:const\s+)?(?P<name>{WORD})\s*(?=[=;,)])'
)
BARE_DECL = re.compile(r'(?:(?:const|volatile|static)\s+)*'
                       rf'{QUALIFIED}(?:\s+{QUALIFIED})*\s*[*&]*\s*({WORD})$')
# Integer types a functional cast of `this` can name, DWORD(this) + 4.
INTEGER_FUNCTIONAL = FUNDAMENTAL_CAST | {
    'DWORD', 'UINT', 'ULONG', 'LONG', 'INT', 'uintptr_t', 'intptr_t', 'size_t', 'ptrdiff_t', 'UINT_PTR',
    'DWORD_PTR', 'INT_PTR', 'LONG_PTR', 'ULONG_PTR', 'UnsignedInt', 'Int', 'Int32', 'UnsignedInt32',
}
# Scalar integer members that a pointer member of the same union is punned with.
PUN_INTEGERS = INTEGER_FUNCTIONAL - {'char', 'wchar_t', 'char8_t', 'char16_t', 'char32_t', 'bool', '__int8'}
MACRO_CONSTANT = re.compile(r'[A-Z][A-Z0-9_]*[A-Z0-9]')


def group_ends(values):
    """Match balanced parentheses once for all the recognizers."""
    stack, ends = [], {}
    for i, value in enumerate(values):
        if value == '(':
            stack.append(i)
        elif value == ')' and stack:
            ends[stack.pop()] = i
    return ends


def named_target_end(values, index):
    if values[index+1:index+2] != ('<',):
        return None
    depth = 0
    for i in range(index+1, len(values)):
        value = values[i]
        if value == '<':
            depth += 1
        elif value in ('>', '>>'):
            depth -= len(value)
            if depth == 0:
                return i
            if depth < 0:
                break
        elif value in (';', '{', '}'):
            break
    return None


def c_target(source, index, close):
    values = source.ordered
    before = values[index-1] if index else ''
    if (before.isidentifier() and before not in WORD_LEFT
        or before in ('::', '.', '->', ')', ']')
        or close+1 == len(values) or values[close+1] in NO_OPERAND):
        return None
    if close - index > 100:
        return None
    start, end = source.tokens[index].offset+1, source.tokens[close].offset
    target = source.code[start:end].strip()
    simple = C_TARGET.fullmatch(target)
    if simple:
        return '*' in simple['tail']
    # C++ declarator forms such as (void (__cdecl *)(int))handler.
    function = re.fullmatch(
        rf'{TYPE}\s*\(\s*(?:(?:__cdecl|__stdcall|__fastcall|__thiscall)\s*)?'
        r'\*+\s*\)\s*(?:\([^;{}]*\)|\[[^;{}]*\])', target
    )
    return True if function else None


def call_end(source, starts, start, limit):
    """Recognize a direct call operand. Parenthesized compound values are excluded."""
    values = source.ordered
    wrappers = []
    while start < limit and values[start] == '(':
        close = starts.get(start)
        if close is None or close >= limit:
            return None
        wrappers.append(close)
        limit = close
        start += 1
    if values[start:start+1] == ('::',):
        start += 1
    if start < limit and values[start] in NAMED_CAST:
        # A named cast is a primary expression: it is a call only if a postfix call follows it.
        target_end = named_target_end(values, start)
        if target_end is None or values[target_end+1:target_end+2] != ('(',):
            return None
        end = starts.get(target_end+1)
        if end is None or end >= limit:
            return None
        return postfix_call_end(source, starts, end, limit, wrappers, False)
    has_name = False
    while start < limit:
        token = source.tokens[start]
        if token.kind != 'word' or token.value in NOT_CALL:
            return None
        has_name = True
        start += 1
        if values[start:start+1] == ('<',):
            close = named_target_end(values, start-1)
            if close is None or close >= limit:
                return None
            start = close + 1
        if values[start:start+1] not in (('::',), ('.',), ('->',)):
            break
        start += 1
    if not has_name or start >= limit or values[start] != '(':
        return None
    end = starts.get(start)
    if end is None or end >= limit:
        return None
    return postfix_call_end(source, starts, end, limit, wrappers, True)


def postfix_call_end(source, starts, end, limit, wrappers, is_call):
    """END closes a primary expression (IS_CALL: a call). The operand is a call when its postfix chain ends in one."""
    values = source.ordered
    # A postfix chain can include calls that return callable values or
    # receivers for another member call. Only a call at its end qualifies.
    while end+1 < limit:
        op = values[end+1]
        if op == '(' and end+1 in starts:
            end = starts[end+1]
            is_call = True
        elif op in ('.', '->') and end+2 < limit and source.tokens[end+2].kind == 'word':
            end += 2
            is_call = False
        elif op in ('[', '++', '--'):
            return None
        else:
            break
    if not is_call or end >= limit:
        return None
    for close in reversed(wrappers):
        if close != end + 1:
            return None
        end = close
    return end


def byte_pointers(source):
    """{name: {offset of the declared name: its declared byte-pointer type, spaces removed}}."""
    found = {}
    for item in BYTE_POINTER_DECL.finditer(source.code):
        found.setdefault(item['name'], {})[item.start('name')] = re.sub(r'\s+', '', item['type'])
    return found


def byte_view(source, bytes_at, index, end, close):
    """reinterpret_cast<T *>(bytes + offset): T is a pointer to a non-void type, BYTES is a byte pointer declared
    earlier in the file, and OFFSET is computed at run time (no numeric literal). This is the typed view at a runtime
    offset into a raw buffer, such as a vertex field at its FVF offset; a typed member or signature cannot replace
    it. A literal offset, a void or non-pointer target, or any other operand still counts, and so does an offset
    spelled as a constant (sizeof, an upper-case macro) or a buffer that is the object itself (this)."""
    target = source.ordered[index+2:end]
    if not target or target[-1] != '*' or target.count('*') != 1 or 'void' in target:
        return False
    operand = source.tokens[end+2:close]
    if len(operand) < 3 or operand[0].kind != 'word' or operand[1].value != '+':
        return False
    declared = [at for at in bytes_at.get(operand[0].value, ()) if at < operand[0].offset]
    if not declared or this_based(source, max(declared)):
        return False
    return all(t.kind in ('word', 'operator') and t.value not in ('(', ')', ',', '?', '=', 'this', 'sizeof')
               and not (t.kind == 'word' and MACRO_CONSTANT.fullmatch(t.value))
               for t in operand[2:])


def this_based(source, offset):
    """Whether the declaration whose name is at OFFSET initializes the pointer from this."""
    stop = source.code.find(';', offset)
    return re.search(r'\bthis\b', source.code[offset:stop if stop >= 0 else len(source.code)]) is not None


def viewed_buffers(source, groups, bytes_at):
    """Names of byte pointers that some byte_view in the file uses as its base."""
    values = source.ordered
    found = set()
    for index, word in enumerate(values):
        if word == 'reinterpret_cast':
            end = named_target_end(values, index)
            close = groups.get(end+1) if end is not None and values[end+1:end+2] == ('(',) else None
            if close is not None and byte_view(source, bytes_at, index, end, close):
                found.add(values[end+2])
    return found


def byte_buffer_init(source, bytes_at, viewed, index, close):
    """unsigned char *vb = (unsigned char *)lock.Get_Formatted_Vertex_Array(); the C cast to a byte pointer is the
    whole initializer of a byte-pointer declaration of the same type, and VB is the base of a byte_view. Viewing any
    object as bytes is defined, and the typed views taken from VB are limited by byte_view. A byte pointer that no
    view uses (a C malloc result, say) still counts its cast."""
    values = source.ordered
    if index < 2 or values[index-1] != '=' or values[index-2] not in viewed:
        return False
    declared = bytes_at.get(values[index-2], {}).get(source.tokens[index-2].offset)
    if declared is None or values[close+1:close+2] == ('(',) or values[close+1:close+2] == ('this',):
        return False
    # The rest of the initializer is one operand (a name or a postfix call chain): no arithmetic on the bytes.
    end = close + 1
    depth = 0
    while end < len(values) and not (depth == 0 and values[end] in (';', ',')):
        if depth == 0 and values[end] not in ('(', '.', '->', '::') and source.tokens[end].kind != 'word':
            return False
        depth += values[end] in ('(', '[', '{')
        depth -= values[end] in (')', ']', '}')
        if depth < 0:
            return False
        end += 1
    return ''.join(values[index+1:close]) == declared and end < len(values) and end > close + 1


def void_round_trip(source, groups, end, close):
    """static_cast<T *>(static_cast<void *>(e)) or static_cast<T *>((void *)e): the inner cast spans the whole
    operand and targets (const) void *."""
    values = source.ordered
    inner = end + 2
    if values[inner:inner+1] == ('(',):
        return c_void_operand(values, groups, inner, close - 1)
    if values[inner:inner+1] != ('static_cast',):
        return False
    inner_end = named_target_end(values, inner)
    if inner_end is None or values[inner_end+1:inner_end+2] != ('(',) or groups.get(inner_end+1) != close-1:
        return False
    return [v for v in values[inner+2:inner_end] if v not in ('const', 'volatile')] == ['void', '*']


def c_void_operand(values, groups, start, last):
    """Whether a C cast to (const) void * starts at START and ends before LAST: (void *)e."""
    inner = groups.get(start)
    if values[start:start+1] != ('(',) or inner is None or inner >= last:
        return False
    return [v for v in values[start+1:inner] if v not in ('const', 'volatile')] == ['void', '*']


def reference_target(source, index, close):
    """Whether the C cast at INDEX..CLOSE targets a non-const reference: (T &)x."""
    start, end = source.tokens[index].offset + 1, source.tokens[close].offset
    simple = C_TARGET.fullmatch(source.code[start:end].strip())
    if not simple or '&' not in simple['tail'] or '*' in simple['tail']:
        return False
    return 'const' not in re.findall(rf'{WORD}', simple['type'] + simple['tail'])


def casts(source, groups, positions):
    values = source.ordered
    c_casts, named_casts, type_targets = {}, {}, []
    bytes_at = byte_pointers(source)
    viewed = viewed_buffers(source, groups, bytes_at)
    for index, word in enumerate(values):
        line = source.tokens[index].line
        if word in NAMED_CAST:
            end = named_target_end(values, index)
            call = end is not None and values[end+1:end+2] == ('(',)
            close = groups.get(end+1) if call else None
            if word == 'reinterpret_cast' and not (close is not None and byte_view(source, bytes_at, index, end, close)):
                positions['reinterpret_cast'].append(line)
            elif word == 'static_cast' and close is not None and void_round_trip(source, groups, end, close):
                # A pointer conversion through void * is a reinterpret_cast spelled with two static_casts.
                positions['reinterpret_cast'].append(line)
            if not call:
                continue
            if close is not None:
                named_casts[end+1] = index
                type_targets.append((source.tokens[index+1].stop, source.tokens[end].stop))
                if (values[index+2:end] not in FLOATING_TARGETS
                        and call_end(source, groups, end+2, close) == close-1):
                    positions['cast_call_result'].append(line)
        elif word == '(' and index in groups:
            close = groups[index]
            target = c_target(source, index, close)
            if target is None:
                continue
            c_casts[close] = index
            type_targets.append((source.tokens[index].stop, source.tokens[close].stop))
            if target is False and reference_target(source, index, close):
                positions['reference_cast'].append(line)
            if byte_buffer_init(source, bytes_at, viewed, index, close):
                continue
            if target:
                positions['c_pointer_cast'].append(line)
                if c_void_operand(values, groups, close + 1, len(values)):
                    # (T *)(void *)e is a reinterpret_cast spelled with two C casts.
                    positions['reinterpret_cast'].append(line)
            if (values[index+1:close] not in FLOATING_TARGETS
                    and call_end(source, groups, close+1, len(values)) is not None):
                positions['cast_call_result'].append(line)
        elif (word in FUNDAMENTAL_CAST and (word,) not in FLOATING_TARGETS
              and values[index+1:index+2] == ('(',)
              and values[max(0,index-1):index] not in (('operator',), ('::',), ('.',), ('->',))):
            close = groups.get(index+1)
            if close is not None and call_end(source, groups, index+2, close) == close-1:
                positions['cast_call_result'].append(line)
    return c_casts, named_casts, sorted(type_targets)


def around_pointer(values, groups, c_casts, named_casts, index, end=None):
    """Return the extent of a this/alias expression (INDEX..END), including enclosing casts and functional
    integer casts such as DWORD(this)."""
    start = index
    end = index if end is None else end
    while start:
        left = start - 1
        if left in c_casts:
            start = c_casts[left]
            continue
        if values[left] != '(' or groups.get(left) != end + 1:
            break
        if (left not in named_casts and left and left-1 not in c_casts and values[left-1] in INTEGER_FUNCTIONAL
                and (left < 2 or values[left-2] not in ('.', '->', '::'))):
            start, end = left - 1, end + 1
            continue
        if left not in named_casts and left and left-1 not in c_casts and (
            values[left-1].isidentifier() and values[left-1] not in WORD_LEFT
            or values[left-1] in (')', ']', '>', '>>')
        ):
            break
        start = named_casts.get(left, left)
        end += 1
    return start, end


def is_unary(values, i):
    if i == 0:
        return True
    return values[i-1] in UNARY_CONTEXT


def this_offsets(source, groups, c_casts, named_casts):
    """Recognize direct arithmetic and simple local byte-pointer aliases."""
    values = source.ordered
    # Every positive alias chain starts at a literal receiver token.
    if 'this' not in values or ARITHMETIC.isdisjoint(values):
        return []
    aliases = [{}]
    emit = set()
    statement = 0
    for i, value in enumerate(values):
        if value == '{':
            aliases.append({})
            statement = i + 1
        elif value == '}' and len(aliases) > 1:
            aliases.pop()
            statement = i + 1
        elif value == ';':
            if any(aliases) and i - statement <= 50 and statement < i:
                first, last = source.tokens[statement], source.tokens[i]
                match = BARE_DECL.fullmatch(source.code[first.offset:last.offset].strip())
                if match and match[1] in values[statement:i] and visible_alias(aliases, match[1]):
                    if values[statement] not in WORD_LEFT:
                        aliases[-1][match[1]] = False
            statement = i + 1
        elif value == '=' and i and values[i-1].isidentifier():
            end = i + 1
            while end < len(values) and values[end] not in (';', '{', '}'):
                end += 1
            rhs = values[i+1:end]
            start = i - 1
            while start and values[start-1] not in (';', '{', '}', '('):
                start -= 1
            lhs = values[start:i]
            name = values[i-1]
            byte_pointer = bool(
                '*' in lhs and BYTE_TYPES.intersection(lhs)
                or '*' in rhs and BYTE_TYPES.intersection(rhs)
                or 'auto' in lhs and any(visible_alias(aliases, a) for a in rhs)
                or len(lhs) == 1 and visible_alias(aliases, name)
            )
            if byte_pointer and lhs and not any(x in lhs for x in ('.', '->')):
                derived = derived_rhs(values, groups, c_casts, named_casts, aliases, i+1, end)
                if len(lhs) > 1:
                    aliases[-1][name] = derived
                else:
                    scope = next((scope for scope in reversed(aliases) if name in scope), aliases[-1])
                    scope[name] = derived
            elif len(lhs) > 1:
                aliases[-1][name] = False
        elif value == 'this' or visible_alias(aliases, value):
            if i and values[i-1] in ('.', '->', '::'):
                continue
            start, end = around_pointer(values, groups, c_casts, named_casts, i)
            left, right = start - 1, end + 1
            if left >= 0 and values[left] in ('*', '&') and is_unary(values, left):
                continue
            if right < len(values) and values[right] in ARITHMETIC:
                emit.add(right)
            if left >= 0 and values[left] in ('++', '--'):
                emit.add(left)
            if (left >= 0 and values[left] == '+' and not is_unary(values, left)
                and values[right:right+1] not in (('[',), ('.',), ('->',), ('(',))):
                emit.add(left)
    return sorted(emit)


def visible_alias(scopes, name):
    for scope in reversed(scopes):
        if name in scope:
            return scope[name]
    return False


def derived_rhs(values, groups, c_casts, named_casts, aliases, begin, end):
    for i in range(begin, end):
        if values[i] != 'this' and not visible_alias(aliases, values[i]):
            continue
        left, right = around_pointer(values, groups, c_casts, named_casts, i)
        if left == begin and (right+1 == end or values[right+1] in ('+', '-')):
            return True
    return False


def cast_levels(values, groups, start):
    """Pointer levels of the cast that starts at START: (T **)x or xxx_cast<T **>(x). None if no cast starts there."""
    if values[start:start+1] == ('(',):
        close = groups.get(start)
        target = values[start+1:close] if close is not None else ()
    elif values[start:start+1] and values[start] in NAMED_CAST:
        end = named_target_end(values, start)
        target = values[start+2:end] if end is not None else ()
    else:
        return None
    target = [v for v in target if v not in ('const', 'volatile')]
    levels = 0
    while levels < len(target) and target[-1-levels] == '*':
        levels += 1
    if not target or levels == len(target):
        return None
    if not (target[0].isidentifier() or target[0] == '::'):
        return None
    return levels


def slot_dispatches(source, groups):
    """Hand-rolled COM vtable calls (Issue #2798): a pointer read through a cast and indexed by a constant slot,
    ((*(SetRenderStateFn **)device)[57])(device, state, value), and any read through a cast to a pointer to a
    pointer to a pointer, *(void ***)device, the vtable fetch of the same call written in two steps.
    Returns the token index of each dereference once."""
    values = source.ordered
    opens = {close: start for start, close in groups.items()}
    found = set()
    for i, value in enumerate(values):
        if value != '*' or not is_unary(values, i):
            continue
        levels = cast_levels(values, groups, i+1)
        if levels is None:
            continue
        if levels >= 3:
            found.add(i)
            continue
        if levels < 2 or i == 0 or values[i-1] != '(':
            continue
        close = groups.get(i-1)
        if (close is None or values[close+1:close+2] != ('[',) or close+3 >= len(values)
                or source.tokens[close+2].kind != 'number' or values[close+3] != ']'):
            continue
        # The slot is called, perhaps after wrapping parentheses or a cast to a function pointer.
        after = close + 4
        while after < len(values) and values[after] == ')' and after in opens:
            after += 1
        if values[after:after+1] == ('(',):
            found.add(i)
    return sorted(found)


def specialized_name(values, start):
    """The declarator name after `template <>`, template arguments removed: A<int>::f( reads A::f."""
    parts, depth, i = [], 0, start
    while i < len(values):
        value = values[i]
        if value == '<':
            depth += 1
        elif value in ('>', '>>'):
            depth -= len(value)
        elif depth == 0 and value in ('(', ';', '{', '=') and not (parts and parts[-1] == 'operator'):
            break
        elif depth == 0:
            parts.append(value)
        i += 1
    # The declarator id is the trailing name::name::...: an operator or destructor ends it with its own spelling.
    if 'operator' in parts:
        end = len(parts) - parts[::-1].index('operator') - 1
        name, i = ['operator' + ''.join(parts[end+1:])], end - 1
    elif parts and parts[-1].isidentifier():
        name, i = [parts[-1]], len(parts) - 2
        if i >= 0 and parts[i] == '~':
            name[0], i = '~' + name[0], i - 1
    else:
        return ''
    while i >= 1 and parts[i] == '::' and parts[i-1].isidentifier():
        name.append(parts[i-1])
        i -= 2
    return '::'.join(reversed(name))


def specializations(source):
    """Explicit specializations of function templates and of members of class templates (Issue #2796):
    template <> void StringBase<char>::set(const char *). A class specialization (template <> struct hash<K>)
    and a member with reference evidence are not counted; neither is an explicit instantiation (template void f<int>()).
    Yields token indexes."""
    values = source.ordered
    start = 0
    for i, value in enumerate(values):
        if i < start or value != 'template' or values[i+1:i+3] != ('<', '>'):
            continue
        start = i + 3
        while values[start:start+3] == ('template', '<', '>'):
            start += 3
        if values[start:start+1] and values[start] in CLASS_KEYS:
            continue
        if specialized_name(values, start) in REFERENCE_SPECIALIZATIONS:
            continue
        yield i


def counts(source, *, void_exempt=(), first_party=True):
    """FIRST_PARTY is false for vendored code (STLport, zlib, Lua, the GameSpy SDK): its own specializations and COM
    idioms are upstream source, so the two first-party rules leave it out of the count."""
    positions = {key: [] for key in RULES}
    groups = group_ends(source.ordered)
    c_casts, named_casts, type_targets = casts(source, groups, positions)
    target_index = 0
    for item in VOID_DECL.finditer(source.code):
        if item.start() in void_exempt:
            continue
        left = source.code[max(0, item.start()-160):item.start()]
        if re.search(r'\b(?:sizeof|alignof|__alignof)\s*\(?\s*$', left):
            continue
        while target_index < len(type_targets) and type_targets[target_index][1] <= item.start():
            target_index += 1
        if target_index < len(type_targets) and type_targets[target_index][0] <= item.start():
            continue
        positions['void_pointer'].append(source.line(item.start()))
    positions['this_arithmetic'] = [source.tokens[i].line
                                    for i in this_offsets(source, groups, c_casts, named_casts)]
    positions['member_address_arithmetic'] = [
        source.tokens[i].line for i in member_address_arithmetic(source, groups, c_casts, named_casts)]
    positions['template_cast_wrapper'] = [source.tokens[i].line for i in template_cast_wrappers(source, groups)]
    positions['cast_wrapper_macro'] = [source.tokens[i].line for i in cast_wrapper_macros(source, groups)]
    positions['pointer_pun_union'] = [source.tokens[i].line for i in pointer_pun_unions(source)]
    positions['fieldparse_literal_offset'] = fieldparse_literal_offsets(source)
    if first_party:
        positions['com_slot_dispatch'] = [source.tokens[i].line for i in slot_dispatches(source, groups)]
        positions['two_step_slot_dispatch'] = [source.tokens[i].line for i in two_step_dispatches(source, groups)]
        positions['explicit_specialization'] = [source.tokens[i].line for i in specializations(source)]
    return positions


def named_pointer_casts(source):
    """Lines of each static_cast or const_cast whose target is a pointer or reference (SCORING_KINDS only)."""
    values = source.ordered
    found = []
    for i, value in enumerate(values):
        if value in ('static_cast', 'const_cast'):
            end = named_target_end(values, i)
            if end is not None and values[end-1] in ('*', '&', '&&'):
                found.append(source.tokens[i].line)
    return found


def member_address_arithmetic(source, groups, c_casts, named_casts):
    """&obj.m_x + 8, (char *)&m_x + 4, ((char *)&m_x)[4]: an offset from the address of a member, which names
    nothing. An element address (&m_items[i]) and a call (&f()) are not counted. Yields token indexes."""
    values = source.ordered
    if '&' not in values:
        return []
    found = []
    for i, value in enumerate(values):
        if value != '&' or not (is_unary(values, i) or i - 1 in c_casts) or i + 1 >= len(values):
            continue
        j, member = i + 1, False
        while j < len(values) and source.tokens[j].kind == 'word' and values[j] != 'this':
            member = member or values[j].startswith('m_')
            j += 1
            if values[j:j+1] and values[j] in ('.', '->', '::'):
                member = member or values[j] != '::'
                j += 1
                continue
            break
        if j == i + 1 or not member or values[j-1] in ('.', '->', '::'):
            continue
        if values[j:j+1] in (('[',), ('(',)):
            continue
        start, end = around_pointer(values, groups, c_casts, named_casts, i, j - 1)
        right = end + 1
        if right >= len(values):
            continue
        if values[right] in ('+', '-', '+=', '-=') or (values[right] == '[' and start < i):
            found.append(right)
    return found


def template_parameters(values, start):
    """(names, index after the closing >) of the template parameter list at START (the 'template' token)."""
    end = named_target_end(values, start)
    if end is None:
        return (), None
    names = tuple(values[k+1] for k in range(start+2, end)
                  if values[k] in ('class', 'typename') and values[k+1:k+2] and values[k+1].isidentifier())
    return names, end + 1


def template_cast_wrappers(source, groups):
    """template <class T> T *as(void *p) { return (T *)p; }: a function template that takes a pointer or reference
    and whose whole body returns it cast to a pointer or reference to a template parameter, a reinterpret_cast
    under another name. Yields the token index of each 'template'."""
    values = source.ordered
    found = []
    for i, value in enumerate(values):
        if value != 'template' or values[i+1:i+2] != ('<',):
            continue
        names, cursor = template_parameters(values, i)
        if not names or cursor is None:
            continue
        has_call = takes_pointer = False
        while cursor < len(values) and values[cursor] not in ('{', ';', '}'):
            if values[cursor] == '(':
                has_call = True
                close = groups.get(cursor, cursor)
                takes_pointer = takes_pointer or '*' in values[cursor:close] or '&' in values[cursor:close]
                cursor = close
            cursor += 1
        if not has_call or not takes_pointer or values[cursor:cursor+1] != ('{',):
            continue
        close = matching_brace(values, cursor)
        if close is None:
            continue
        body = values[cursor+1:close]
        if len(body) < 4 or body[0] != 'return' or body[-1] != ';' or body.count(';') != 1:
            continue
        if body[1] in NAMED_CAST:
            target_end = named_target_end(values, cursor + 2)
            target = values[cursor+4:target_end] if target_end is not None else ()
        elif body[1] == '(' or body[1:3] == ('*', '('):
            opening = cursor + 2 if body[1] == '(' else cursor + 3
            closing = groups.get(opening)
            target = values[opening+1:closing] if closing is not None else ()
        else:
            continue
        if target and ('*' in target or '&' in target) and set(names) & set(target):
            found.append(i)
    return found


def matching_brace(values, start):
    depth = 0
    for k in range(start, len(values)):
        if values[k] == '{':
            depth += 1
        elif values[k] == '}':
            depth -= 1
            if depth == 0:
                return k
    return None


def cast_wrapper_macros(source, groups):
    """A function-like #define whose replacement casts to a pointer: #define AS_FOO(p) ((Foo *)(p)).
    Yields the token index of each '#'."""
    values = source.ordered
    found = []
    for start, end in source.directives():
        if values[start+1:start+2] != ('define',) or end - start < 5 or values[start+3] != '(':
            continue
        if source.tokens[start+2].stop != source.tokens[start+3].offset:
            continue  # an object-like macro whose replacement starts with (
        params_close = next((k for k in range(start+3, end) if values[k] == ')'), None)
        if params_close is None:
            continue
        params = set(values[start+4:params_close]) - {','}
        for k in range(params_close + 1, end):
            target = None
            if values[k] in ('static_cast', 'const_cast', 'reinterpret_cast'):
                target_end = named_target_end(values, k)
                if target_end is not None and values[target_end-1] in ('*', '&'):
                    target = values[k+2:target_end]
            elif values[k] == '(' and groups.get(k) is not None and groups[k] < end and c_target(source, k, groups[k]):
                target = values[k+1:groups[k]]
            # A cast to a type the caller names, DEBUG_ALLOC(type, n), is a generic allocator, not a wrapper.
            if target is not None and not params.intersection(target):
                found.append(start)
                break
    return found


def union_members(values, body, stop):
    """(declared types, pointer flag, array flag) of the plain member statements of a union body."""
    statement, members = [], []
    k = body + 1
    while k < stop:
        value = values[k]
        if value == '{':
            close = matching_brace(values, k)
            if close is None:
                return []
            statement = []
            k = close + 1
            while k < stop and values[k] != ';':
                k += 1
        elif value == ';':
            if statement and statement[0] not in ('typedef', 'static', 'friend', 'using', 'enum'):
                if '(' not in statement:
                    members.append((statement, '*' in statement or '&' in statement, '[' in statement))
            statement = []
        else:
            statement.append(value)
        k += 1
    return members


def pointer_pun_unions(source):
    """union { Foo *p; unsigned int bits; }: a pointer member overlaid with a scalar integer member. Yields the
    token index of each 'union'."""
    values = source.ordered
    if 'union' not in values:
        return []
    found = []
    for i, value in enumerate(values):
        if value != 'union':
            continue
        body = i + 1
        while body < len(values) and values[body] not in ('{', ';', '(', ')', ',', '=', '>'):
            body += 1
        if values[body:body+1] != ('{',):
            continue
        close = matching_brace(values, body)
        if close is None:
            continue
        members = union_members(values, body, close)
        pointer = any(is_pointer and not array for _, is_pointer, array in members)
        scalar = any(not is_pointer and not array and PUN_INTEGERS.intersection(words)
                     for words, is_pointer, array in members)
        if pointer and scalar:
            found.append(i)
    return found


def two_step_dispatches(source, groups):
    """vtbl = *(Fn **)device; ... vtbl[57](device, ...): the vtable read into a local and indexed by a constant
    slot later (Issue #2798's two-step form). Yields the token index of each slot call."""
    values = source.ordered
    if '[' not in values:
        return []
    tables = set()
    for i, value in enumerate(values):
        if value == '=' and i and source.tokens[i-1].kind == 'word' and values[i+1:i+2] == ('*',):
            if cast_levels(values, groups, i + 2) == 2:
                tables.add(values[i-1])
    if not tables:
        return []
    opens = {close: start for start, close in groups.items()}
    found = []
    for i, value in enumerate(values):
        if value not in tables or values[i+1:i+2] != ('[',) or (i and values[i-1] in ('.', '->', '::')):
            continue
        if i + 3 >= len(values) or source.tokens[i+2].kind != 'number' or values[i+3] != ']':
            continue
        after = i + 4
        while after < len(values) and values[after] == ')' and after in opens:
            after += 1
        if values[after:after+1] == ('(',):
            found.append(i)
    return found


def fieldparse_literal_offsets(source):
    """Lines of FieldParse entries whose offset field is a bare non-zero number, a named constant or other
    arithmetic (not 0, offsetof(C, m) or an INT * sizeof(T) stride). Scoped to FieldParse table initializers."""
    if 'FieldParse' not in source.ordered:
        return []
    import debt_inventory  # Deferred: debt_inventory imports this module.
    lines = []
    for table in debt_inventory.fieldparse_tables('', source):
        for line, offset, _ in table.entries:
            if debt_inventory.classify_offset(offset) in ('bare', 'arithmetic'):
                lines.append(line)
    return lines


def named_unit(path):
    """A first-party source unit with a real file name, the scope of foreign_method (Issue #2795).
    Units still named after an address (src/unk/) and headers are not checked; the caller leaves out vendored code."""
    return path.startswith('src/') and path.endswith('.cpp') and not path.startswith('src/unk/')


def stem_key(name):
    """A file stem or class name compared case- and punctuation-insensitively: pathfinder_cell reads pathfindercell."""
    return re.sub(r'[\W_]+', '', posixpath.splitext(posixpath.basename(name))[0].lower())


def related(a, b):
    """Whether two stem keys name one subject: equal, one a prefix of the other, or a long common prefix."""
    if not a or not b:
        return False
    if a.startswith(b) or b.startswith(a):
        return True
    return len(posixpath.commonprefix((a, b))) >= RELATED_PREFIX


def resolve_alias(qualifiers, namespace, aliases):
    """QUALIFIERS with a leading class typedef replaced by its type: C3::f reads Coord3D::f after
    typedef Coord3D C3;. ALIASES maps a typedef's qualified name to its type."""
    for _ in range(8):
        first = qualifiers[0]
        target = next((aliases[name] for count in range(len(namespace), -1, -1)
                       if (name := '::'.join((*namespace[:count], first))) in aliases), None)
        if target is None or target.split('::')[-1] == first:
            break
        qualifiers = (*target.split('::'), *qualifiers[1:])
    return qualifiers


def member_definitions(source, aliases=None):
    """Out-of-line member function definitions as (owners, line). OWNERS lists every name the qualifier can denote,
    innermost first: void ns::A::B::f() in namespace m reads ('ns::A::B', 'm::ns::A::B', 'ns::A', 'm::ns::A', ...).
    A qualifier that ALIASES names as a class typedef is read as its type. Template definitions are left out;
    explicit_specialization counts specializations."""
    found = []
    for (namespace, head), line in function_heads(source):
        if head[:1] == ('template',):
            continue
        parts = member_declarator(head)
        if parts is None or len(parts) < 2:
            continue
        qualifiers = resolve_alias(tuple(parts[:-1]), namespace, aliases or {})
        owners = []
        for count in range(len(qualifiers), 0, -1):
            owners.append('::'.join(qualifiers[:count]))
            if namespace:
                owners.append('::'.join((*namespace, *qualifiers[:count])))
        found.append((tuple(owners), line))
    return found


def first_qualifiers(members):
    """The names a lookup needs to resolve class typedefs among MEMBERS: each qualifier's leading name."""
    return {owners[-1].split('::')[-1] for owners, _ in members}


def local_types(source):
    """Names of the types SOURCE defines itself, without template arguments."""
    return {d.name.split('<')[0] for d in definitions(source) if d.kind == 'type'}


def changed_owners(old, new):
    """Owner tuples whose definition count differs between two member_definitions lists. Only these can change
    the foreign_method count, so only these need a tree lookup."""
    before = Counter(owners for owners, _ in old)
    after = Counter(owners for owners, _ in new)
    return {owners for owners in before.keys() | after.keys() if before[owners] != after[owners]}


def at_home(owners, path, local, evidence):
    """Whether a member definition in the named unit PATH is at home without a tree lookup (Issue #2795): PATH
    defines the class (LOCAL), the class name relates to PATH's stem, Zero Hour defines the class's methods in a
    source with PATH's stem (EVIDENCE), or the class is one of REFERENCE_SPLIT_CLASSES."""
    leaves = {owner.rsplit('::', 1)[-1] for owner in owners}
    if local.intersection(owners) or leaves & REFERENCE_SPLIT_CLASSES or leaves & evidence:
        return True
    unit = stem_key(path)
    return any(related(stem_key(leaf), unit) for leaf in leaves)


def defined_elsewhere(owners, path, defined_in):
    """Whether the class is defined only in files whose stems are unrelated to PATH's. DEFINED_IN(name) returns
    the paths that define a type of that name in the base tree; a qualifier no file defines as a type
    (a namespace, an undeclared class) is not counted."""
    unit = stem_key(path)
    homes = set().union(*(defined_in(owner) for owner in owners)) - {path}
    return bool(homes) and not any(related(stem_key(home), unit) for home in homes)


def foreign_owner(owners, path, local, defined_in, evidence):
    """Whether a member definition in the named unit PATH belongs to a class whose home is elsewhere."""
    return not at_home(owners, path, local, evidence) and defined_elsewhere(owners, path, defined_in)


def ledger_homed(owners, path, ledger_units):
    """Whether the ledger places the class in PATH (Issue #2795): BFME II classes without a file of their own,
    such as AptPlayerStatus in AptObjectivesMenu.cpp. LEDGER_UNITS(name) counts the class's owned rows per
    unit. PATH must own at least two of them and a strict majority, and no other unit whose stem relates to the
    class may own any. A header method compiled out of line once, Matrix3D::preMul in W3DScriptedModelDraw.cpp
    or RealRange in UnicodeString.cpp, owns too few rows to move its class."""
    for leaf in {owner.rsplit('::', 1)[-1] for owner in owners}:
        units = ledger_units(leaf)
        here, total = units.get(path, 0), sum(units.values())
        if here < 2 or 2 * here <= total:
            continue
        name = stem_key(leaf)
        if not any(count and unit != path and related(stem_key(unit), name) for unit, count in units.items()):
            return True
    return False


def unsettled_members(source, members, path, changed, evidence):
    """The member_definitions MEMBERS of SOURCE whose owners are in CHANGED and not at_home: the only ones
    that need a tree lookup."""
    members = [(owners, line) for owners, line in members if owners in changed]
    if not members:
        return []
    local = local_types(source)
    return [(owners, line) for owners, line in members if not at_home(owners, path, local, evidence)]
