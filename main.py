# Nonogram with given cells.
# The whole grid is two integers: cells that may still be filled, cells that may still be empty,
# 32 bits a line. sweep() settles every row (or every column) at once: all placements of the j-th
# blocks of all lines slide together. A 32 by 32 bit transpose turns rows into columns.
# When lines alone do not finish the grid, SEARCH takes over: peek() tries every open cell of a line
# both ways in one integer, and the search branches where both answers settle many cells (the smaller
# count weighs most), first with the answer that settles fewer, which is the likelier one.
import os

HOPS = [1, 2, 4, 8, 16]
# digits of the given cells: may it be filled, may it be empty
FREE = b'1' * 46 + b'0' + b'1' * 209
GAP = b'1' * 35 + b'0' + b'1' * 220
MARK = b'.' * 49 + b'#' * 207

TURN = []
w = 0xffffffff
g = (1 << 1024) - 1
for h in 16, 8, 4, 2, 1:
    w ^= w << h & 0xffffffff
    g ^= g << 32 * h & (1 << 1024) - 1
    # lines whose number lacks bit h, places in the line whose number has it; twice, for two sheets
    TURN.append((31 * h, (g & (w ^ 0xffffffff) * ((1 << 1024) // 0xffffffff)) * (1 << 1024 | 1)))


def turn(x, y):
    """Rows into columns, for two sheets together."""
    x |= y << 1024
    for h, m in TURN:
        t = (x ^ x >> h) & m
        x ^= t ^ t << h
    y = x >> 1024
    return x ^ y << 1024, y


def plan(size, clues):
    """Everything sweep() needs about one direction: blocks grouped by place in line and length."""
    count = len(clues)
    one = sum(1 << 32 * i for i in range(count))
    steps = []
    idle = (1 << 32 * count) - 1
    slack = 0
    for i, ks in enumerate(clues):
        lane = 0xffffffff << 32 * i
        # no block moves further than the room its line leaves
        slack = max(slack, size - sum(ks) - len(ks) + 1)
        for j, k in enumerate(ks):
            if j == len(steps):
                steps.append([{}, idle])
            s = steps[j]
            s[0][k] = s[0].get(k, 0) | lane
            s[1] ^= lane
    longest = max(map(max, filter(None, clues)), default=0)
    return one, one << size + 1, one << size, [(list(g.items()), idle) for g, idle in steps], longest, HOPS[:slack.bit_length()]


def sweep(way, free, gap):
    one, top, post, steps, longest, hops = way
    gap |= post
    starts = [0]
    r = free
    for k in range(1, longest + 1):
        starts.append(r & gap >> k)
        r &= free >> k
    at = ((one & gap) + gap ^ gap) | one
    seen = []
    for groups, idle in steps:
        g = 0
        row = []
        for k, m in groups:
            s = at & starts[k] & m
            row.append((k, s))
            g |= s << k + 1
        seen.append((row, idle, at))
        at = ((g & gap) + gap ^ gap) | g | at & idle
    if at & top != top:
        return 0, 0
    flood = []
    q = gap
    for h in hops:
        flood.append((h, q))
        q &= q >> h
    b = top
    for h, q in flood:
        b |= b >> h & q
    empty = at & b
    ends = [0] * (longest + 1)
    for row, idle, at in reversed(seen):
        g = b & idle
        for k, s in row:
            s &= b >> k + 1
            ends[k] |= s
            g |= s
        b = g
        for h, q in flood:
            b |= b >> h & q
        empty |= at & b
    a = fill = 0
    for k in range(longest, 0, -1):
        a |= ends[k]
        fill = fill << 1 | a
    # a place in `at` from which the rest still fits has an empty cell just before it
    return fill, empty >> 1 & gap ^ post


# Every run compiles its source again, and many grids never need the search: it waits as text.
SEARCH = r'''
def settle(line, free, gap, one):
    """New (free, gap) for each copy of one line; `one` has the lowest bit of each copy."""
    n, ks, longest, hops = line
    starts = [0]
    r = free
    for k in range(1, longest + 1):
        starts.append(k in ks and r & gap >> k)
        r &= free >> k
    at = ((one & gap) + gap ^ gap) | one
    seen = []
    for k in ks:
        s = at & starts[k]
        seen.append((k, s, at))
        g = s << k + 1
        at = ((g & gap) + gap ^ gap) | g
    b = at & one << n + 1
    flood = []
    q = gap
    for h in hops:
        if not q:
            break
        flood.append((h, q))
        q &= q >> h
    for h, q in flood:
        b |= b >> h & q
    empty = at & b
    fill = 0
    for k, s, at in reversed(seen):
        s &= b >> k + 1
        b = s
        if k == 1:
            fill |= s
        elif k == 2:
            fill |= s | s << 1
        else:
            k -= 1
            h = 1
            while h < k:
                s |= s << h
                k -= h
                h += h
            fill |= s | s << k
        for h, q in flood:
            b |= b >> h & q
        empty |= at & b
    return fill, empty >> 1 & gap


def touch(way, lines, free, gap, x):
    """What sweep() gives when only the lines that hold a bit of x changed since the last one."""
    todo = []
    while x:
        if len(todo) == 4:
            return sweep(way, free, gap)
        i = x.bit_length() - 1 >> 5
        todo.append(i)
        x &= (1 << 32 * i) - 1
    for i in todo:
        line = lines[i]
        i *= 32
        a = free >> i & 0xffffffff
        z = gap >> i & 0xffffffff
        n = 1 << line[0]
        fill, empty = settle(line, a, z | n, 1)
        empty &= n - 1
        if not fill | empty:
            return 0, 0
        free ^= (a ^ fill) << i
        gap ^= (z ^ empty) << i
    return free, gap


ALL = (1 << 1600) - 1
FIVES = ALL // 3
THREES = ALL // 5
NIBBLES = ALL // 17


def peek(line, free, gap, copies):
    """How many cells of the line cell i settles when it is filled (byte i) or empty (byte n + i)."""
    n = line[0]
    one, d = copies
    g = (gap | 1 << n) * one
    f = free * one
    fill, empty = settle(line, f & ~(d << 32 * n), g & ~d, one)
    x = (fill ^ empty) & f & g
    # the bits of every 32-bit copy added up in its lowest byte
    x -= x >> 1 & FIVES
    x = (x & THREES) + (x >> 2 & THREES)
    x = x + (x >> 4) & NIBBLES
    x += x >> 16
    x += x >> 8
    return x.to_bytes(8 * n, 'little')[::4]


def gains(lines, table, free, gap, copies, none):
    """peek() of every line of a sheet; zeros for a settled line and for settled cells."""
    n = 4 * len(lines)
    out = []
    for line, m, a, z in zip(lines, table, memoryview(free.to_bytes(n, 'little')).cast('I'), memoryview(gap.to_bytes(n, 'little')).cast('I')):
        if a & z:
            key = a << 26 | z
            if key not in m:
                m[key] = peek(line, a, z, copies)
            out.append(m[key])
        else:
            out.append(none)
    return out


HIGH = (1 << 5000) // 255 << 7
# 21.7 * log(x), so that p * q * min(p, q) becomes a sum of bytes
LOG = b'\x00\x00\x0f\x18\x1e#\x27*-024689;<=?@ABCDEFGHHIJKKLMMNNOOPQQRRSSTTTU'.ljust(256)


def choose(rows, cols, nr, nc):
    """The cell to branch on, and whether filled settles no more than empty does."""
    size = nr * nc
    cols = b''.join(cols)
    # a byte a cell: first all gains when filled, then all when empty
    x = int.from_bytes(b''.join([t[:nc] for t in rows] + [t[nc:] for t in rows]), 'little') + int.from_bytes(
        b''.join([cols[i::2 * nr] for i in range(2 * nr)]), 'little')
    y = x.to_bytes(2 * size, 'little')
    q = x >> 8 * size
    p = x ^ q << 8 * size
    m = (p | HIGH) - q & HIGH
    m = p ^ (p ^ q) & m - (m >> 7)  # the smaller of each two
    y += (m & (1 << 8 * size) - 1).to_bytes(size, 'little')
    t = y.translate(LOG)
    t = sum([int.from_bytes(t[i * size:(i + 1) * size], 'little') for i in range(3)]).to_bytes(size, 'little')
    b = t.index(max(t))
    i, j = divmod(b, nc)
    return 32 * i + j, y[b] <= y[size + b]


def search(nr, nc, clues, rows, cols, free, gap, f, g):
    """Goes on from settled rows (free, gap) and the same as columns (f, g)."""
    stack = []
    nodes = x = 0
    wide, tall = [[(n, ks, max(ks, default=0), HOPS[:(n - sum(ks) - len(ks) + 1).bit_length()]) for ks in part]
                  for n, part in ((nc, clues[:nr]), (nr, clues[nr:]))]
    wide_table = [{} for _ in wide]
    tall_table = [{} for _ in tall]
    wide_copies = (1 << 64 * nc) // 0xffffffff, (1 << 33 * nc) // 0x1ffffffff
    tall_copies = (1 << 64 * nr) // 0xffffffff, (1 << 33 * nr) // 0x1ffffffff
    while 1:
        while 1:
            # x and y: cells changed since the rows, or the columns, were last settled
            a, z = touch(rows, wide, free, gap, x)
            free = a
            gap = z
            if not a | z:
                break
            c, d = turn(a, z)
            y = c ^ f | d ^ g
            if not y:
                break
            f, g = touch(cols, tall, c, d, y)
            if f == c and g == d:
                break
            if not f | g:
                free = gap = 0
                break
            free, gap = turn(f, g)
            x = free ^ a | gap ^ z
        if free | gap:
            if not free & gap:
                return free, nodes
            nodes += 1
            cell, up = choose(gains(wide, wide_table, free, gap, wide_copies, bytes(2 * nc)),
                              gains(tall, tall_table, f, g, tall_copies, bytes(2 * nr)), nr, nc)
            x = b = 1 << cell
            if up:
                stack.append((free ^ b, gap, f, g, b))
                gap ^= b
            else:
                stack.append((free, gap ^ b, f, g, b))
                free ^= b
        else:
            free, gap, f, g, x = stack.pop()
'''


def solve(nr, nc, clues, given):
    rows = plan(nc, clues[:nr])
    cols = plan(nr, clues[nr:])
    free, gap = [int(b''.join([row[::-1].translate(t).rjust(32, b'0') for row in reversed(given)]), 2) for t in (FREE, GAP)]
    nodes = 0
    while 1:
        a, z = sweep(rows, free, gap)
        c, d = turn(a, z)
        f, g = sweep(cols, c, d)
        free, gap = turn(f, g)
        if free == a and gap == z:
            break
    if free & gap:
        # lines alone do not finish the grid
        if 'search' not in globals():
            exec(SEARCH, globals())
        free, nodes = search(nr, nc, clues, rows, cols, free, gap, f, g)
    return list(memoryview(free.to_bytes(4 * nr, 'little')).cast('I')), nodes


def main():
    name = [x for x in os.listdir('/input') if x.endswith('.in')][0]
    with open('/input/' + name, 'rb') as h:
        rows = h.read().split(b'\n')
    nr, nc = map(int, rows[0].split())
    clues = [[int(t) for t in w.split() if t != b'0'] for w in rows[1:1 + nr + nc]]
    ans, _ = solve(nr, nc, clues, rows[1 + nr + nc:1 + nr + nc + nr])
    with open('/output/' + name[:-3] + '.out', 'wb') as h:
        h.write(b''.join([f'{v:0{nc}b}'[::-1].encode().translate(MARK) + b'\n' for v in ans]))
    os._exit(0)


if __name__ == '__main__':
    main()
