"""Exact ordered similarity of masked byte sequences.

This is the no-junk, no-autojunk matching-block algorithm. A block must be
longest, then earliest in a, then earliest in b. Argument order matters.
This score only ranks partial matches. Exact matches use independent checks.
"""


def _extension(a, b, i, j):
    """Extra equal bytes after an anchor with one possible alignment."""
    length = min(len(a) - i, len(b) - j)
    if not length or a[i] != b[j]:
        return 0
    if a[i:i + length] == b[j:j + length]:
        return length
    lo, hi = 1, length
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if a[i:i + mid] == b[j:j + mid]:
            lo = mid
        else:
            hi = mid
    return lo


def _scan(a, b, limit):
    """Test the shortest improvement at each position, preserving both ties."""
    # _longest has ruled out a full-length match in the shorter input.
    best_i = best_j = size = i = 0
    n = len(a)
    while i + size < n and size < limit:
        j = b.find(a[i:i + size + 1])
        if j < 0:
            i += 1
            continue
        # An extension may occur later in b. Stay at i until all such
        # alignments are ruled out. The earliest match wins each tie.
        best_i, best_j = i, j
        size += 1
        if size >= 4:
            size += _extension(a, b, i + size, j + size)
    return best_i, best_j, size


def _suffix_match(a, b):
    """Find a longest block in linear time with a suffix automaton.

    Each state contains substrings ending at the same set of positions.
    Clones split a class and retain its first end position. Scan the
    other argument left to right, comparing ties in the original order.
    Build on the shorter input to bound the number of states to twice
    its length. This costs more space per byte than the small bitsets.
    """
    reverse = len(a) < len(b)
    x, y = (a, b) if reverse else (b, a)
    edges, length, link, first = [{}], [0], [-1], [-1]
    last = 0
    for end, byte in enumerate(x):
        p = last
        last = len(edges)
        edges.append({})
        length.append(end + 1)
        first.append(end)
        link.append(0)
        while p >= 0 and byte not in edges[p]:
            edges[p][byte] = last
            p = link[p]
        if p < 0:
            continue
        q = edges[p][byte]
        if length[q] == length[p] + 1:
            link[last] = q
            continue
        clone = len(edges)
        edges.append(edges[q].copy())
        length.append(length[p] + 1)
        first.append(first[q])
        link.append(link[q])
        link[last] = link[q] = clone
        while p >= 0 and edges[p].get(byte) == q:
            edges[p][byte] = clone
            p = link[p]

    p = size = best_i = best_j = best = 0
    for end, byte in enumerate(y):
        while p and byte not in edges[p]:
            p = link[p]
            size = length[p]
        p = edges[p].get(byte, 0)
        size = size + 1 if p else 0
        if size < best or not size:
            continue
        left, right = first[p] + 1 - size, end + 1 - size
        i, j = (left, right) if reverse else (right, left)
        if size > best or (i, j) < (best_i, best_j):
            best_i, best_j, best = i, j, size
    return best_i, best_j, best


def _build_masks(b):
    """Build 256 byte-position bitmasks for b in linear time."""
    m = len(b)
    if m <= 256:
        masks = [0] * 256
        for j, value in enumerate(b):
            masks[value] |= 1 << j
        return masks
    nbytes = (m + 7) >> 3
    bufs = [None] * 256
    for j0 in range(0, m, 8):
        byte_idx = j0 >> 3
        end = j0 + 8
        if end > m:
            end = m
        bit = 1
        for value in b[j0:end]:
            buf = bufs[value]
            if buf is None:
                buf = bytearray(nbytes)
                bufs[value] = buf
            buf[byte_idx] |= bit
            bit <<= 1
    from_bytes = int.from_bytes
    return [from_bytes(buf, "little") if buf is not None else 0 for buf in bufs]


def _anchored(a, b):
    """Accelerate long shared runs, falling back when anchors repeat."""
    best_i = best_j = i = 0
    # Seed the lower bound optimistically. An actual match must beat it.
    size = 31
    while i + size < len(a):
        # Every improvement starting between i and p must include these
        # 16 bytes. Extend their unique alignment in both directions.
        p = i + size + 1 - 16
        seed = a[p:p + 16]
        j = b.find(seed)
        if j >= 0:
            if b.find(seed, j + 1) >= 0:
                return None
            left = min(p - i, j)
            if a[p - left:p] != b[j - left:j]:
                lo, hi = 0, left
                while lo + 1 < hi:
                    mid = (lo + hi) // 2
                    if a[p - mid:p] == b[j - mid:j]:
                        lo = mid
                    else:
                        hi = mid
                left = lo
            length = left + 16 + _extension(a, b, p + 16, j + 16)
            if length > size:
                best_i, best_j, size = p - left, j - left, length
        i = p + 1
        if size == 31 and i >= 64:
            return None
    if size > 31:
        return best_i, best_j, size


def _longest(a, b):
    """Return the first longest common substring as (start_a, start_b, size)."""
    n, m = len(a), len(b)
    limit = min(n, m) - 1
    if n <= m:
        j = b.find(a)
        if j >= 0:
            return 0, j, n
    else:
        i = a.find(b)
        if i >= 0:
            return i, 0, m
    if n + m <= 384:
        return _scan(a, b, limit)
    if min(n, m) >= 128 and m < 65536:
        candidate = _anchored(a, b)
        if candidate:
            return candidate
    if m > 8192:
        return _suffix_match(a, b)

    # For each byte, bit j marks a possible start in b. For adjacent
    # strings x and y, starts(x+y) = starts(x) & (starts(y) >> len(x)).
    masks = _build_masks(b)

    start_a = start_b = size = 0
    front = []
    i = 0
    # The only window worth testing is one byte longer than the best so
    # far. Containment above already ruled out a size of min(n, m).
    while i + size < n and size < limit:
        stop = i + size + 1
        if not front:
            # Build all nonempty suffix masks for a[i:mid] right to left.
            # A missing suffix rules out every window containing it.
            end = mid = stop
            back = 0
            for p in range(mid - 1, i - 1, -1):
                hits = masks[a[p]]
                if front:
                    hits &= front[-1] >> 1
                if not hits:
                    i = p + 1
                    break
                front.append(hits)
            if len(front) <= size:
                continue

        # Reuse those suffixes while adding bytes to a[mid:end]. Even
        # when the best length grows, end only advances.
        while end < stop:
            bits = masks[a[end]]
            back = bits if end == mid else back & (bits >> (end - mid))
            end += 1
            if not back:
                front.clear()
                i = mid + 1
                break
        if not front:
            continue
        hits = front[-1]
        if end > mid:
            hits &= back >> (mid - i)
        if hits:
            size = stop - i
            start_a = i
            start_b = (hits & -hits).bit_length() - 1
            if hits & (hits - 1):
                # Try to extend at this same i before considering later ties.
                continue
            extra = _extension(a, b, stop, start_b + size)
            size += extra
            if extra >= len(front):
                # A long unique extension pays for rebuilding the window.
                front.clear()
                i += 1
                continue
        front.pop()
        i += 1
    return start_a, start_b, size


def matching_bytes(a, b):
    """Sum the ordered matching blocks without retaining individual blocks."""
    total = 0
    pending = [(a, b)]
    while pending:
        x, y = pending.pop()
        i, j, size = _longest(x, y)
        if not size:
            continue
        total += size
        if i and j:
            pending.append((x[:i], y[:j]))
        if i + size < len(x) and j + size < len(y):
            pending.append((x[i + size:], y[j + size:]))
    return total
