# Nonogram with given cells.
# A line is a pair of masks: cells that may still be filled, cells that may still be empty.
# settle() slides all placements of a block at once inside one integer; the same code settles
# many copies of a line side by side (32 bits a copy), which peek() uses to try every cell of a
# line both ways in one go. The search branches where both answers settle the most cells.
import os

WIDE = [sum(1 << 32 * i for i in range(2 * n)) for n in range(27)]
DIAG = [sum(1 << 33 * i for i in range(n)) for n in range(27)]


def settle(line, free, gap, one):
    """New (free, gap) for each copy of the line; `one` has the lowest bit of each copy."""
    n, ks, longest, hops = line
    starts = [0]
    r = free
    for k in range(1, longest + 1):
        starts.append(r & gap >> k)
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
        flood.append((h, q))
        q &= q >> h
    for h, q in flood:
        b |= b >> h & q
    empty = at & b >> 1
    fill = 0
    for k, s, at in reversed(seen):
        s &= b >> k + 1
        empty |= s << k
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
        empty |= at & b >> 1
    return fill, empty & gap


def peek(line, free, gap):
    """Cells left open in the line when cell i is filled (entry i) or empty (entry n + i)."""
    n = line[0]
    one = WIDE[n]
    d = DIAG[n]
    g = gap * one
    f = free * one
    fill, empty = settle(line, f & ~(d << 32 * n), g & ~d, one)
    return list(map(int.bit_count, memoryview((fill & empty).to_bytes(8 * n, 'little')).cast('I')))


def solve(nr, nc, clues, given):
    n = nr + nc
    lines = []
    for x, ks in enumerate(clues):
        size = nc if x < nr else nr
        slack = size - sum(ks) - len(ks) + 1 if ks else size
        hops = [1]
        while sum(hops) < slack + 1:
            hops.append(hops[-1] * 2)
        lines.append((size, ks, max(ks, default=0), hops))
    fr = [(1 << w[0]) - 1 for w in lines]
    gp = [(2 << w[0]) - 1 for w in lines]
    for i, row in enumerate(given):
        for j, ch in enumerate(row):
            if ch == 35:
                gp[i] ^= 1 << j
                gp[nr + j] ^= 1 << i
            elif ch == 46:
                fr[i] ^= 1 << j
                fr[nr + j] ^= 1 << i
    memo = [{} for _ in range(n)]
    table = [{} for _ in range(n)]
    todo = (1 << n) - 1
    stack = []
    nodes = 0
    while 1:
        while todo:
            b = todo & -todo
            todo ^= b
            x = b.bit_length() - 1
            a = fr[x]
            z = gp[x]
            key = a << 27 | z
            m = memo[x]
            if key in m:
                a2, z2 = m[key]
            else:
                a2, z2 = m[key] = settle(lines[x], a, z, 1)
            if not z2:
                break
            if x < nr:
                o = nr
                me = 1 << x
            else:
                o = 0
                me = 1 << x - nr
            d = a2 ^ a
            if d:
                fr[x] = a2
                while d:
                    b = d & -d
                    d ^= b
                    y = b.bit_length() - 1 + o
                    fr[y] ^= me
                    todo |= 1 << y
            d = z2 ^ z
            if d:
                gp[x] = z2
                while d:
                    b = d & -d
                    d ^= b
                    y = b.bit_length() - 1 + o
                    gp[y] ^= me
                    todo |= 1 << y
        else:
            cols = []
            for x in range(nr, n):
                a = fr[x]
                z = gp[x]
                if a & z:
                    key = a << 27 | z
                    m = table[x]
                    if key not in m:
                        m[key] = peek(lines[x], a, z)
                    cols.append((m[key], (a & z).bit_count()))
                else:
                    cols.append(0)
            best = 0
            for i in range(nr):
                a = fr[i]
                z = gp[i]
                d = a & z
                if d:
                    key = a << 27 | z
                    m = table[i]
                    if key not in m:
                        m[key] = peek(lines[i], a, z)
                    t = m[key]
                    u = d.bit_count()
                    while d:
                        b = d & -d
                        d ^= b
                        j = b.bit_length() - 1
                        w, v = cols[j]
                        v += u
                        p = v - t[j] - w[i]
                        q = v - t[nc + j] - w[nr + i]
                        s = p * q
                        if s > best:
                            best = s
                            r = i
                            c = j
                            up = p >= q
            if not best:
                return [v & ~z for v, z in zip(fr[:nr], gp)], nodes
            nodes += 1
            b = 1 << c
            y = nr + c
            stack.append((fr[:], gp[:], r, y, b, up))
            if up:
                gp[r] ^= b
                gp[y] ^= 1 << r
            else:
                fr[r] ^= b
                fr[y] ^= 1 << r
            todo = 1 << r | 1 << y
            continue
        fr, gp, r, y, b, up = stack.pop()
        if up:
            fr[r] ^= b
            fr[y] ^= 1 << r
        else:
            gp[r] ^= b
            gp[y] ^= 1 << r
        todo = 1 << r | 1 << y


def main():
    name = [x for x in os.listdir('/input') if x.endswith('.in')][0]
    with open('/input/' + name, 'rb') as h:
        rows = h.read().split(b'\n')
    nr, nc = map(int, rows[0].split())
    clues = [[int(t) for t in w.split() if t != b'0'] for w in rows[1:1 + nr + nc]]
    ans, _ = solve(nr, nc, clues, rows[1 + nr + nc:1 + nr + nc + nr])
    with open('/output/' + name[:-3] + '.out', 'wb') as h:
        h.write(b''.join(bytes(35 if v >> j & 1 else 46 for j in range(nc)) + b'\n' for v in ans))
    os._exit(0)


if __name__ == '__main__':
    main()
