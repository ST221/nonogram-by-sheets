# Nonogram with given cells.
# The whole grid is two integers: cells that may still be filled, cells that may still be empty,
# 32 bits a line. sweep() settles every row (or every column) at once: all placements of the j-th
# blocks of all lines slide together. A 32 by 32 bit transpose turns rows into columns.
# When lines alone do not finish the grid, SEARCH takes over: peek() tries every open cell of a line
# both ways in one integer, and the search branches where both answers settle many cells (p and q of
# them, 1/p + 1/q least), first with the answer that settles fewer, which is the likelier one.
import os

HOPS = [1, 2, 4, 8, 16]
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
    steps = []
    idle = (1 << 32 * len(clues)) - 1
    one = idle // 0xffffffff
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
    longest = max(sum(clues, [0]))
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
        line = lines[i][0]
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


def gains(lines, free, gap):
    """How many cells of its line a cell settles, one string for all lines. Each line has two bytes
    a cell: when it is filled, when it is empty; zeros for settled cells."""
    n = 4 * len(lines)
    size = lines[0][0][0]
    out = []
    # the lowest bit of each copy, and in every second copy the bit of its cell
    one = (1 << 64 * size) // 0xffffffff
    d = (1 << 65 * size) // 0x1ffffffffffffffff
    for (line, m), a, z in zip(lines, memoryview(free.to_bytes(n, 'little')).cast('I'), memoryview(gap.to_bytes(n, 'little')).cast('I')):
        key = a << 26 | z
        if key not in m:
            x = 0
            if a & z:
                # one copy of the line for each cell and answer
                g = (z | 1 << size) * one
                f = a * one
                fill, empty = settle(line, f & ~(d << 32), g & ~d, one)
                x = (fill ^ empty) & f & g
                # the bits of every 32-bit copy added up in its lowest byte
                x -= x >> 1 & FIVES
                x = (x & THREES) + (x >> 2 & THREES)
                x = x + (x >> 4) & NIBBLES
                x += x >> 16
                x += x >> 8
            m[key] = x.to_bytes(8 * size, 'little')[::4]
        out.append(m[key])
    return b''.join(out)


# 127 - 126 // x, so that the sum of two is large where 1/p + 1/q is small
NEAR = b'\0\1@U`fjmpqstuvvwxxxyyyzzzz{{{{{{|||||||||||}}}}}}}}}}}}}}}}}}}}}'.ljust(256, b'~')


def search(nr, nc, clues, rows, cols, free, gap, f, g):
    """Goes on from settled rows (free, gap) and the same as columns (f, g)."""
    stack = []
    looks = x = 0
    root = free, gap, f, g, 0
    wide, tall = [[((n, ks, max(ks, default=0), HOPS[:(n - sum(ks) - len(ks) + 1).bit_length()]), {}) for ks in part]
                  for n, part in ((nc, clues[:nr]), (nr, clues[nr:]))]
    while 1:
        while 1:
            # x and y: cells changed since the rows, or the columns, were last settled
            a, z = touch(rows, wide, free, gap, x)
            free = a
            gap = z
            if not a | z:
                break
            c, d = turn(a, z)
            f, g = touch(cols, tall, c, d, c ^ f | d ^ g)
            if f == c and g == d:
                break
            free, gap = turn(f, g)
            if not f | g:
                break
            x = free ^ a | gap ^ z
        if free | gap:
            if not free & gap:
                return free
            looks += 1
            if looks == 601:
                exec(PLAIN, globals())
                x = plain(nr, rows, cols, wide, tall, [root])
                if x:
                    return x
            # the cell to branch on: two bytes a cell, gains when filled and when empty
            n = 2 * nr * nc
            down = memoryview(gains(tall, f, g)).cast('H')
            y = (int.from_bytes(gains(wide, free, gap), 'little') + int.from_bytes(
                b''.join([down[i::nr].tobytes() for i in range(nr)]), 'little')).to_bytes(n, 'little')
            p = int.from_bytes(y.translate(NEAR), 'little')
            t = (p + (p >> 8)).to_bytes(n, 'little')[::2]
            i = t.index(max(t))
            b = 1 << i + i // nc * (32 - nc)
            # first the answer that settles fewer cells
            stack += [(free ^ b, gap, f, g, b), (free, gap ^ b, f, g, b)][::y[2 * i] <= y[2 * i + 1] or -1]
        free, gap, f, g, x = stack.pop()
'''

# A very few puzzles send search() astray for good. Then this starts from its first state again, in the
# order of the plainest solver: the row with the fewest open cells, its first open cell, filled first.
# That order can get lost too, so it has a limit, and then search() goes on where it stood.
PLAIN = r'''
def plain(nr, rows, cols, wide, tall, stack):
    for _ in range(4000):
        free, gap, f, g, x = stack.pop()
        while 1:
            a, z = touch(rows, wide, free, gap, x)
            free = a
            gap = z
            if not a | z:
                break
            c, d = turn(a, z)
            f, g = touch(cols, tall, c, d, c ^ f | d ^ g)
            if f == c and g == d:
                break
            free, gap = turn(f, g)
            if not f | g:
                break
            x = free ^ a | gap ^ z
        if free | gap:
            x = free & gap
            if not x:
                return free
            i = 32 * min([(k.bit_count(), i) for i, k in enumerate(memoryview(x.to_bytes(4 * nr, 'little')).cast('I')) if k])[1]
            b = x >> i & 0xffffffff
            b = (b & -b) << i
            stack += (free ^ b, gap, f, g, b), (free, gap ^ b, f, g, b)
'''


if __name__ == '__main__':
    name = os.listdir('/input')[0]
    rows = open('/input/' + name, 'rb', 0).read().split(b'\n')
    nr, nc = map(int, rows[0].split())
    n = nr + nc + 1
    clues = [[int(t) for t in w.split() if t != b'0'] for w in rows[1:n]]
    given = rows[n:n + nr]
    rows = plan(nc, clues[:nr])
    cols = plan(nr, clues[nr:])
    text = b''.join([row.ljust(32) for row in given])[::-1]
    # may a cell be filled, may it be empty
    free, gap = [int(text.translate(bytes.maketrans(b' .#?', x)), 2) for x in (b'0011', b'0101')]
    while 1:
        a, z = sweep(rows, free, gap)
        c, d = turn(a, z)
        f, g = sweep(cols, c, d)
        free, gap = turn(f, g)
        if free == a and gap == z:
            break
    if free & gap:
        # lines alone do not finish the grid
        exec(SEARCH)
        free = search(nr, nc, clues, rows, cols, free, gap, f, g)
    # a leading 1 keeps the zeros of the last row
    cells = bin(free | 1 << 32 * nr)[:2:-1].replace('0', '.').replace('1', '#')
    open('/output/' + name[:-3] + '.out', 'wb', 0).write(
        ''.join([cells[i:i + nc] + '\n' for i in range(0, 32 * nr, 32)]).encode())
    os._exit(0)
