"""Minimal ISO/IEC 18004 QR code SVG generator (Byte mode, EC Level L, Versions 1-5)."""

_VERSIONS = (
    # (version, size, data_codewords, ec_codewords, alignment_centers)
    (1, 21, 19, 7, ()),
    (2, 25, 34, 10, (6, 18)),
    (3, 29, 55, 15, (6, 22)),
    (4, 33, 80, 20, (6, 26)),
    (5, 37, 108, 26, (6, 30)),
)

_EXP = [0] * 512
_LOG = [0] * 256
_v = 1
for _i in range(255):
    _EXP[_i] = _v
    _LOG[_v] = _i
    _v <<= 1
    if _v & 0x100:
        _v ^= 0x11D
for _i in range(255, 512):
    _EXP[_i] = _EXP[_i - 255]


def _gf_mul(a, b):
    return 0 if a == 0 or b == 0 else _EXP[_LOG[a] + _LOG[b]]


def _rs_encode(data, ec_len):
    gen = [1]
    for i in range(ec_len):
        root = _EXP[i]
        nxt = [0] * (len(gen) + 1)
        for j, c in enumerate(gen):
            nxt[j] ^= c
            nxt[j + 1] ^= _gf_mul(c, root)
        gen = nxt
    rem = list(data) + [0] * ec_len
    for i in range(len(data)):
        coef = rem[i]
        if coef:
            for j in range(1, len(gen)):
                rem[i + j] ^= _gf_mul(gen[j], coef)
    return rem[len(data):]


def _format_bits(mask):
    # EC level L = 01 (binary)
    data = (0b01 << 3) | mask
    rem = data << 10
    for i in range(4, -1, -1):
        if rem & (1 << (i + 10)):
            rem ^= 0x537 << i
    return ((data << 10) | rem) ^ 0x5412


def _place_format(grid, n, bits):
    # Around top-left finder
    for i in range(6):
        bit = (bits >> (14 - i)) & 1
        grid[8][i] = bit
        grid[n - 1 - i][8] = bit
    grid[8][7] = (bits >> 8) & 1
    grid[n - 7][8] = (bits >> 8) & 1
    grid[8][8] = (bits >> 7) & 1
    grid[8][n - 8] = (bits >> 7) & 1
    grid[7][8] = (bits >> 6) & 1
    grid[8][n - 7] = (bits >> 6) & 1
    for i in range(6):
        bit = (bits >> (5 - i)) & 1
        grid[5 - i][8] = bit
        grid[8][n - 6 + i] = bit


_MASKS = (
    lambda r, c: (r + c) % 2 == 0,
    lambda r, c: r % 2 == 0,
    lambda r, c: c % 3 == 0,
    lambda r, c: (r + c) % 3 == 0,
    lambda r, c: (r // 2 + c // 3) % 2 == 0,
    lambda r, c: (r * c) % 2 + (r * c) % 3 == 0,
    lambda r, c: ((r * c) % 2 + (r * c) % 3) % 2 == 0,
    lambda r, c: ((r + c) % 2 + (r * c) % 3) % 2 == 0,
)


def _penalty(grid, n):
    score = 0
    for line_iter in (
        (grid[r] for r in range(n)),
        ([grid[r][c] for r in range(n)] for c in range(n)),
    ):
        for line in line_iter:
            run = 1
            for i in range(1, n):
                if line[i] == line[i - 1]:
                    run += 1
                    if run == 5:
                        score += 3
                    elif run > 5:
                        score += 1
                else:
                    run = 1
    for r in range(n - 1):
        for c in range(n - 1):
            v = grid[r][c]
            if v == grid[r][c + 1] == grid[r + 1][c] == grid[r + 1][c + 1]:
                score += 3
    dark = sum(sum(row) for row in grid)
    score += abs(dark * 20 - n * n * 10) // (n * n) * 10
    return score


def make_matrix(text):
    payload = text.encode('utf-8')
    spec = next((v for v in _VERSIONS if len(payload) <= v[2] - 2), None)
    if spec is None:
        return None
    _, n, data_cw, ec_cw, align = spec
    bits = []

    def push(val, width):
        for shift in range(width - 1, -1, -1):
            bits.append((val >> shift) & 1)

    push(0b0100, 4)
    push(len(payload), 8)
    for b in payload:
        push(b, 8)
    cap = data_cw * 8
    for _ in range(min(4, cap - len(bits))):
        bits.append(0)
    while len(bits) % 8:
        bits.append(0)
    codewords = [sum(bits[i + j] << (7 - j) for j in range(8)) for i in range(0, len(bits), 8)]
    pad = (0xEC, 0x11)
    while len(codewords) < data_cw:
        codewords.append(pad[(len(codewords) - len(bits) // 8) & 1])
    full = codewords + _rs_encode(codewords, ec_cw)

    grid = [[0] * n for _ in range(n)]
    fixed = [[False] * n for _ in range(n)]

    def put(r, c, val):
        if 0 <= r < n and 0 <= c < n:
            grid[r][c] = val
            fixed[r][c] = True

    for fr, fc in ((0, 0), (0, n - 7), (n - 7, 0)):
        for dr in range(-1, 8):
            for dc in range(-1, 8):
                inside = 0 <= dr <= 6 and 0 <= dc <= 6
                dark = inside and (max(abs(dr - 3), abs(dc - 3)) in (0, 1, 3))
                put(fr + dr, fc + dc, int(dark))
    for i in range(8, n - 8):
        put(6, i, (i + 1) & 1)
        put(i, 6, (i + 1) & 1)
    for ar in align:
        for ac in align:
            if (ar < 9 and ac < 9) or (ar < 9 and ac >= n - 8) or (ar >= n - 8 and ac < 9):
                continue
            for dr in range(-2, 3):
                for dc in range(-2, 3):
                    put(ar + dr, ac + dc, int(max(abs(dr), abs(dc)) != 1))
    put(n - 8, 8, 1)
    for i in range(9):
        if i != 6:
            fixed[8][i] = fixed[i][8] = True
    for i in range(8):
        fixed[8][n - 1 - i] = True
        fixed[n - 1 - i][8] = True

    stream = [(cw >> s) & 1 for cw in full for s in range(7, -1, -1)]
    idx = 0
    up = True
    col = n - 1
    while col > 0:
        if col == 6:
            col -= 1
        rows = range(n - 1, -1, -1) if up else range(n)
        for r in rows:
            for c in (col, col - 1):
                if not fixed[r][c]:
                    grid[r][c] = stream[idx] if idx < len(stream) else 0
                    idx += 1
        up = not up
        col -= 2

    best_grid = None
    best_score = None
    for m, fn in enumerate(_MASKS):
        cand = [row[:] for row in grid]
        for r in range(n):
            for c in range(n):
                if not fixed[r][c] and fn(r, c):
                    cand[r][c] ^= 1
        _place_format(cand, n, _format_bits(m))
        sc = _penalty(cand, n)
        if best_score is None or sc < best_score:
            best_score = sc
            best_grid = cand
    return best_grid


def to_svg(text, border=4):
    matrix = make_matrix(text)
    if matrix is None:
        return ''
    n = len(matrix)
    size = n + border * 2
    rects = []
    for r, row in enumerate(matrix):
        c = 0
        while c < n:
            if row[c]:
                start = c
                while c < n and row[c]:
                    c += 1
                rects.append(f'<rect x="{start + border}" y="{r + border}" width="{c - start}" height="1"/>')
            else:
                c += 1
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size}" '
        f'width="220" height="220" shape-rendering="crispEdges">'
        f'<rect width="{size}" height="{size}" fill="#fff"/>'
        f'<g fill="#173d31">{"".join(rects)}</g></svg>'
    )
