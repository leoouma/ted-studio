"""Core read/write logic for PES 2021 team export files (.ted).

Format notes (PES 2021, 14820 bytes):
  bytes 48..80  sha256 of the body; the body (from byte 80) is XOR-masked with
                that hash rotated by 5 (teditor mask, t=5).
  team 80 (name +104, short +174, stadium +178), coach 668,
  player assignment 756 (ids +4, shirt numbers +164), tactics 1040
  (player orders +484, set-piece takers +524..533), players 2328 x 312 bytes.
"""
import csv
import hashlib
import os
import re

TED_SIZE = 14820
X0 = 80
TEAM, COACH, PA, TAC, UNI, PL, PLEN = 80, 668, 756, 1040, 1668, 2328, 312
MAX_PLAYERS = 40
POS = ['GK', 'CB', 'LB', 'RB', 'DMF', 'CMF', 'LMF', 'RMF', 'AMF', 'LWF', 'RWF', 'SS', 'CF']
POSG = {'GK': 'G', 'CB': 'D', 'LB': 'D', 'RB': 'D', 'DMF': 'M', 'CMF': 'M', 'LMF': 'M', 'RMF': 'M',
        'AMF': 'M', 'LWF': 'F', 'RWF': 'F', 'SS': 'F', 'CF': 'F'}
GROUP_NAMES = {'G': 'GK', 'D': 'DEF', 'M': 'MID', 'F': 'FWD'}
CYC = {'G': ['GK'], 'D': ['CB', 'CB', 'RB', 'LB'], 'M': ['CMF', 'DMF', 'AMF', 'RMF', 'LMF'],
       'F': ['CF', 'LWF', 'RWF', 'SS']}
FIRST_NEW_ID = 0x8000000B

# 7-bit stats: (name, byte offset in player record, bit offset)
STATS = [('attackingProwess', 12, 16), ('ballControl', 12, 23), ('tightPossession', 16, 0),
         ('lowPass', 16, 7), ('loftedPass', 16, 14), ('finishing', 16, 21), ('placeKicking', 20, 0),
         ('curl', 20, 7), ('speed', 20, 14), ('acceleration', 20, 21), ('jump', 24, 0),
         ('physicalContact', 24, 7), ('balance', 24, 14), ('stamina', 24, 21), ('ballWinning', 28, 0),
         ('aggression', 28, 7), ('gkAwareness', 28, 14), ('gkCatching', 28, 21), ('gkReach', 32, 0),
         ('defensiveProwess', 36, 0), ('gkClearing', 36, 7), ('headingAbility', 36, 14),
         ('dribbling', 40, 0), ('gkReflexes', 44, 6), ('kickingPower', 44, 13)]
SD = {k: (o, b) for k, o, b in STATS}
GKS = {'gkAwareness', 'gkCatching', 'gkReach', 'gkClearing', 'gkReflexes'}
REL = {'GK': ['gkAwareness', 'gkCatching', 'gkReach', 'gkClearing', 'gkReflexes'],
       'CB': ['defensiveProwess', 'ballWinning', 'headingAbility', 'jump', 'physicalContact', 'aggression', 'speed', 'lowPass'],
       'FB': ['defensiveProwess', 'ballWinning', 'speed', 'acceleration', 'stamina', 'lowPass', 'loftedPass', 'ballControl'],
       'CM': ['lowPass', 'loftedPass', 'ballControl', 'tightPossession', 'ballWinning', 'defensiveProwess', 'stamina', 'attackingProwess'],
       'WM': ['ballControl', 'dribbling', 'tightPossession', 'lowPass', 'speed', 'acceleration', 'attackingProwess', 'finishing', 'curl'],
       'CF': ['attackingProwess', 'finishing', 'ballControl', 'dribbling', 'speed', 'acceleration', 'kickingPower', 'headingAbility', 'physicalContact']}
RG = {'GK': 'GK', 'CB': 'CB', 'LB': 'FB', 'RB': 'FB', 'DMF': 'CM', 'CMF': 'CM', 'LMF': 'WM', 'RMF': 'WM',
      'AMF': 'WM', 'LWF': 'WM', 'RWF': 'WM', 'SS': 'CF', 'CF': 'CF'}
PORD = ['GK', 'CB', 'LB', 'RB', 'DMF', 'CMF', 'LMF', 'RMF', 'AMF']
PEXT = {'RWF': 0, 'LWF': 20, 'SS': 2, 'CF': 4}
SPREAD = [0, 3, -3, 2, -2, 4, -4, 1, -1]


# ---------------------------------------------------------------- low level
def _rot(k, t):
    return k[16 + t:32] + k[0:16 + t]


def _py_unmask(b, t=5):
    key = _rot(b[48:80], t)
    body = bytes(c ^ key[i % 32] for i, c in enumerate(b[X0:]))
    return b[:48] + bytes(32) + body


def _py_mask(b, t=5):
    b = bytes(b[:48]) + bytes(32) + bytes(b[X0:])
    h = hashlib.sha256(b[X0:]).digest()
    key = _rot(h, t)
    body = bytes(c ^ key[i % 32] for i, c in enumerate(b[X0:]))
    return b[:48] + h + body


# Rust speed-up (tedstudio/native/tedfast.pyd); pure Python is used when it is missing.
try:
    from .native import tedfast as _fast
    NATIVE = 'Rust tedfast %s' % _fast.__version__
except Exception:  # pragma: no cover - depends on platform
    _fast = None
    NATIVE = None


def unmask(b, t=5):
    if _fast and t == 5:
        return _fast.unmask(bytes(b))
    return _py_unmask(b, t)


def mask(b, t=5):
    if _fast and t == 5:
        return _fast.mask(bytes(b))
    return _py_mask(b, t)


def rbits(buf, byte, bit, n):
    byte += bit // 8
    bit %= 8
    v = int.from_bytes(buf[byte:byte + 8], 'little')
    return (v >> bit) & ((1 << n) - 1)


def wbits(buf, byte, bit, n, val):
    byte += bit // 8
    bit %= 8
    nb = (bit + n + 7) // 8
    v = int.from_bytes(buf[byte:byte + nb], 'little')
    m = ((1 << n) - 1) << bit
    v = (v & ~m) | ((val << bit) & m)
    buf[byte:byte + nb] = v.to_bytes(nb, 'little')


def rstr(buf, off, n):
    return bytes(buf[off:off + n]).split(b'\0')[0].decode('utf8', 'replace')


def wstr(buf, off, n, s):
    e = s.encode('utf8')[:n - 1]
    buf[off:off + n] = e + bytes(n - len(e))


def norm_tokens(s):
    return re.sub(r'[^A-Z ]', '', s.upper().replace("'", '')).split()


# ---------------------------------------------------------------- player
class Player:
    """One 312-byte player record plus its shirt number."""

    def __init__(self, rec, number=0, extra=0):
        self.rec = bytearray(rec)
        self.number = number
        self.extra = extra          # per-slot byte at PA+244 (kept as found)
        self.note = ''

    # identity
    @property
    def pid(self):
        return rbits(self.rec, 0, 0, 32)

    @pid.setter
    def pid(self, v):
        wbits(self.rec, 0, 0, 32, v)
        wbits(self.rec, 240, 0, 32, v)

    @property
    def name(self):
        return rstr(self.rec, 54, 61)

    @name.setter
    def name(self, v):
        wstr(self.rec, 54, 61, v)
        wbits(self.rec, 28, 31, 1, 1)

    @property
    def shirt_name(self):
        return rstr(self.rec, 115, 61)

    @shirt_name.setter
    def shirt_name(self, v):
        wstr(self.rec, 115, 61, v)
        wstr(self.rec, 176, 61, v)

    @property
    def nt_shirt_name(self):
        return rstr(self.rec, 176, 61)

    @nt_shirt_name.setter
    def nt_shirt_name(self, v):
        wstr(self.rec, 176, 61, v)

    # profile
    @property
    def pos(self):
        i = rbits(self.rec, 32, 13, 4)
        return POS[i] if i < len(POS) else 'CMF'

    def set_pos(self, pos, clear=True):
        wbits(self.rec, 32, 13, 4, POS.index(pos))
        if clear:
            for i in range(9):
                wbits(self.rec, 40, 13 + 2 * i, 2, 0)
            for b in PEXT.values():
                wbits(self.rec, 44, b, 2, 0)
        if pos in PORD:
            wbits(self.rec, 40, 13 + 2 * PORD.index(pos), 2, 2)
        else:
            wbits(self.rec, 44, PEXT[pos], 2, 2)

    @property
    def group(self):
        return POSG[self.pos]

    @property
    def age(self):
        return rbits(self.rec, 32, 7, 6)

    @age.setter
    def age(self, v):
        wbits(self.rec, 32, 7, 6, max(15, min(50, int(v))))

    @property
    def height(self):
        return self.rec[10]

    @height.setter
    def height(self, v):
        self.rec[10] = max(140, min(210, int(v)))

    @property
    def weight(self):
        return self.rec[11]

    @weight.setter
    def weight(self, v):
        self.rec[11] = max(40, min(150, int(v)))

    @property
    def nationality(self):
        return rbits(self.rec, 8, 0, 16)

    # ratings
    def stat(self, k):
        o, b = SD[k]
        return rbits(self.rec, o, b, 7)

    @property
    def rating(self):
        rel = REL[RG[self.pos]]
        return sum(self.stat(k) for k in rel) / len(rel)

    def set_rating(self, target):
        """Shift all field (or all GK) stats so the position-relevant average hits target."""
        gk = self.pos == 'GK'
        for _ in range(6):
            d = round(target - self.rating)
            if d == 0:
                break
            for k, (o, b) in SD.items():
                if gk != (k in GKS):
                    continue
                v = rbits(self.rec, o, b, 7)
                wbits(self.rec, o, b, 7, max(40, min(99, v + d)))
        return round(self.rating, 1)

    def copy(self):
        p = Player(self.rec, self.number, self.extra)
        p.note = self.note
        return p


# ---------------------------------------------------------------- team
class Ted:
    def __init__(self, raw, path=None):
        raw = bytes(raw)
        if len(raw) != TED_SIZE:
            raise ValueError('Not a PES 2021 .ted file (size %d, expected %d bytes)' % (len(raw), TED_SIZE))
        self.path = path
        self.u = bytearray(unmask(raw))
        self.players = []
        self._n0 = 0                 # slots in use when loaded (empty slots past this are left untouched)
        for s in range(MAX_PLAYERS):
            o = PL + s * PLEN
            rec = self.u[o:o + PLEN]
            if rbits(rec, 0, 0, 32) == 0 and not bytes(rec).strip(b'\0'):
                continue
            self.players.append(Player(rec, rbits(self.u, PA + 164 + 2 * s, 0, 16), self.u[PA + 244 + s]))
            self._n0 = s + 1
        self.dirty = False

    @classmethod
    def load(cls, path):
        with open(path, 'rb') as f:
            return cls(f.read(), path)

    # team fields
    team_id = property(lambda s: rbits(s.u, TEAM, 0, 32))
    coach_id = property(lambda s: rbits(s.u, COACH, 0, 32))
    coach_name = property(lambda s: rstr(s.u, COACH + 9, 46))
    stadium = property(lambda s: rstr(s.u, TEAM + 178, 120))

    @property
    def name(self):
        return rstr(self.u, TEAM + 104, 70)

    @name.setter
    def name(self, v):
        if v != self.name:
            wstr(self.u, TEAM + 104, 70, v)
            wbits(self.u, TEAM + 23, 6, 1, 1)

    @property
    def short(self):
        return rstr(self.u, TEAM + 174, 4)

    @short.setter
    def short(self, v):
        if v != self.short:
            wstr(self.u, TEAM + 174, 4, v)
            wbits(self.u, TEAM + 23, 6, 1, 1)

    @property
    def formation(self):
        return [POS[x] if x < len(POS) else 'CMF' for x in self.u[TAC + 4:TAC + 15]]

    # summaries
    def averages(self):
        out = {}
        for g in 'GDMF':
            r = [p.rating for p in self.players if p.group == g]
            out[g] = (sum(r) / len(r)) if r else 0.0
        allr = [p.rating for p in self.players]
        out['OVR'] = (sum(allr) / len(allr)) if allr else 0.0
        return out

    def template_for(self, group):
        for p in self.players:
            if p.group == group:
                return p
        return self.players[0] if self.players else None

    # lineup
    def auto_lineup(self):
        """Best-fit players into preset formation; returns slot order list (len 40, 255 padded)."""
        pl = self.players
        taken, orders = set(), []
        for fp in self.formation:
            free = [i for i in range(len(pl)) if i not in taken]
            if not free:
                break
            best = sorted(free, key=lambda i: (pl[i].pos != fp, POSG[pl[i].pos] != POSG[fp], -pl[i].rating))[0]
            taken.add(best)
            orders.append(best)
        orders += [i for i in range(len(pl)) if i not in taken]
        return orders + [255] * (MAX_PLAYERS - len(orders))

    def starting_xi(self):
        o = list(self.u[TAC + 484:TAC + 495])
        return [i for i in o if i < len(self.players)]

    def apply_lineup(self, ratings=None):
        pl = self.players
        if not pl:
            return
        rt = ratings or [p.rating for p in pl]
        taken, orders = set(), []
        for fp in self.formation:
            free = [i for i in range(len(pl)) if i not in taken]
            if not free:
                break
            best = sorted(free, key=lambda i: (pl[i].pos != fp, POSG[pl[i].pos] != POSG[fp], -rt[i]))[0]
            taken.add(best)
            orders.append(best)
        orders += [i for i in range(len(pl)) if i not in taken]
        orders += [255] * (MAX_PLAYERS - len(orders))
        self.u[TAC + 484:TAC + 524] = bytes(orders)
        xi = [i for i in orders[:11] if i != 255]
        att = sorted([i for i in xi if pl[i].group in 'MF'], key=lambda i: -rt[i]) or xi
        fwd = sorted([i for i in xi if pl[i].group == 'F'], key=lambda i: -rt[i]) or att
        cap = (sorted([i for i in xi if pl[i].group != 'G'], key=lambda i: -rt[i]) or xi)[0]
        a0 = att[0]
        a1 = att[1] if len(att) > 1 else a0
        self.u[TAC + 524:TAC + 534] = bytes([a0, a1, a0, a1, a0, fwd[0], fwd[0], a0, 255, cap])

    def keep_lineup_valid(self):
        """When not auto-picking: drop stale indices and append missing players."""
        n = len(self.players)
        cur = list(self.u[TAC + 484:TAC + 524])
        if sorted(cur[:n]) != list(range(n)):
            o = [i for i in cur if i < n]
            o = list(dict.fromkeys(o)) + [i for i in range(n) if i not in o]
            self.u[TAC + 484:TAC + 524] = bytes(o + [255] * (MAX_PLAYERS - len(o)))
        tk = [i if (i < n or i == 255) else 0 for i in self.u[TAC + 524:TAC + 534]]
        self.u[TAC + 524:TAC + 534] = bytes(tk)

    # output
    def to_bytes(self, auto_lineup=True, ratings=None):
        if len(self.players) > MAX_PLAYERS:
            raise ValueError('A team can hold at most %d players' % MAX_PLAYERS)
        u = self.u
        for s in range(MAX_PLAYERS):
            o = PL + s * PLEN
            p = self.players[s] if s < len(self.players) else None
            if p is None and s >= self._n0:
                continue
            u[o:o + PLEN] = p.rec if p else bytes(PLEN)
            wbits(u, PA + 4 + 4 * s, 0, 32, p.pid if p else 0)
            wbits(u, PA + 164 + 2 * s, 0, 16, p.number if p else 0)
            u[PA + 244 + s] = p.extra if p else 0
        if auto_lineup:
            self.apply_lineup(ratings)
        else:
            self.keep_lineup_valid()
        out = mask(bytes(u))
        assert len(out) == TED_SIZE and unmask(out) == bytes(u)
        return out

    def save(self, path=None, auto_lineup=True):
        path = path or self.path
        data = self.to_bytes(auto_lineup)
        tmp = path + '.tmp'
        with open(tmp, 'wb') as f:
            f.write(data)
        os.replace(tmp, path)
        self.path = path
        self.dirty = False
        self._n0 = len(self.players)
        return path


# ---------------------------------------------------------------- validation
def validate(ted, season_ids=None, min_players=18):
    """Return list of (level, message). level: 'error' | 'warn' | 'ok'."""
    issues = []
    pl = ted.players
    if len(pl) > MAX_PLAYERS:
        issues.append(('error', '%d players: the limit is %d.' % (len(pl), MAX_PLAYERS)))
    if len(pl) < min_players:
        issues.append(('warn', 'Only %d players; PES squads usually need at least %d.' % (len(pl), min_players)))
    seen = {}
    for p in pl:
        if not 1 <= p.number <= 99:
            issues.append(('error', '%s has shirt number %d (must be 1-99).' % (p.name, p.number)))
        seen.setdefault(p.number, []).append(p.name)
    for n, names in seen.items():
        if len(names) > 1:
            issues.append(('error', 'Shirt #%d is used by %s.' % (n, ', '.join(names))))
    ids = {}
    for p in pl:
        if p.pid == 0:
            issues.append(('error', '%s has player ID 0.' % p.name))
        ids.setdefault(p.pid, []).append(p.name)
    for i, names in ids.items():
        if len(names) > 1:
            issues.append(('error', 'Player ID %d is shared by %s.' % (i, ', '.join(names))))
    if season_ids:
        for p in pl:
            other = [t for t in season_ids.get(p.pid, []) if os.path.normcase(t) != os.path.normcase(ted.path or '')]
            if other:
                issues.append(('error', 'ID %d (%s) is also used in %s.' % (p.pid, p.name, ', '.join(os.path.basename(t) for t in other))))
    gks = sum(1 for p in pl if p.group == 'G')
    if gks < 2:
        issues.append(('warn', 'Only %d goalkeeper(s); 2 or more recommended.' % gks))
    for p in pl:
        if not p.name.strip():
            issues.append(('error', 'A player in slot %d has no name.' % (pl.index(p) + 1)))
        if not p.shirt_name.strip():
            issues.append(('warn', '%s has no shirt name.' % p.name))
    for g in 'DMF':
        if not any(p.group == g for p in pl):
            issues.append(('warn', 'No %s players.' % GROUP_NAMES[g]))
    if not issues:
        issues.append(('ok', 'No problems found. %d players, ready to save.' % len(pl)))
    return issues


def scan_ids(folder):
    """Map player id -> [ted paths] for every .ted under folder."""
    if _fast:
        return {k: [os.path.normpath(p) for p in v] for k, v in _fast.scan_ids(folder).items()}
    out = {}
    for root, _, files in os.walk(folder):
        for f in files:
            if f.lower().endswith('.ted'):
                p = os.path.join(root, f)
                try:
                    t = Ted.load(p)
                except Exception:
                    continue
                for pl in t.players:
                    out.setdefault(pl.pid, []).append(p)
    return out


def next_new_id(*folders):
    hi = FIRST_NEW_ID - 1
    for fo in folders:
        if fo and os.path.isdir(fo):
            for pid in scan_ids(fo):
                if pid >= 0x80000000:
                    hi = max(hi, pid)
    return hi + 1


# ---------------------------------------------------------------- rosters
POS_ALIASES = {'goalkeepers': 'G', 'goalkeeper': 'G', 'gk': 'G', 'g': 'G', 'keeper': 'G',
               'defenders': 'D', 'defender': 'D', 'def': 'D', 'd': 'D', 'cb': 'D', 'lb': 'D', 'rb': 'D',
               'midfielders': 'M', 'midfielder': 'M', 'mid': 'M', 'm': 'M', 'dmf': 'M', 'cmf': 'M',
               'amf': 'M', 'lmf': 'M', 'rmf': 'M', 'forwards': 'F', 'forward': 'F', 'fwd': 'F', 'f': 'F',
               'cf': 'F', 'ss': 'F', 'lwf': 'F', 'rwf': 'F', 'striker': 'F', 'winger': 'F'}
COLS = {'team': ['team name', 'team', 'club', 'club name'],
        'name': ['player name', 'name', 'player', 'full name'],
        'pos': ['position', 'pos', 'role'],
        'num': ['jersey', 'number', 'no', 'no.', 'shirt', 'shirt number', 'kit number'],
        'age': ['age', 'edad'],
        'height': ['height', 'height (cm)', 'altura'],
        'weight': ['weight', 'weight (kg)', 'peso'],
        'nat': ['nationality', 'nation', 'country', 'nat', 'nacionalidad'],
        'foot': ['foot', 'stronger foot', 'preferred foot', 'pie']}


def _pick(header, key):
    low = {h.strip().lower(): h for h in header if h}
    for a in COLS[key]:
        if a in low:
            return low[a]
    return None


def read_roster(path):
    """Read CSV or XLSX roster -> list of dicts(team, name, group, pos, num). Team defaults to the file name."""
    ext = os.path.splitext(path)[1].lower()
    rows = []
    multi_sheet = False
    if ext in ('.xlsx', '.xlsm'):
        try:
            import openpyxl
        except ImportError:
            raise RuntimeError('Reading Excel files needs openpyxl (pip install openpyxl), or save the sheet as CSV.')
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        multi_sheet = len(wb.worksheets) > 1
        for ws in wb.worksheets:
            it = ws.iter_rows(values_only=True)
            header = [str(h) if h is not None else '' for h in next(it, [])]
            for r in it:
                rows.append(({header[i]: ('' if v is None else str(v)) for i, v in enumerate(r) if i < len(header)}, header, ws.title))
    else:
        with open(path, newline='', encoding='utf-8-sig') as f:
            rd = csv.DictReader(f)
            header = rd.fieldnames or []
            for r in rd:
                rows.append((r, header, None))
    stem = os.path.splitext(os.path.basename(path))[0]
    out = []
    for r, header, sheet in rows:
        cn, cp, cj, ct = _pick(header, 'name'), _pick(header, 'pos'), _pick(header, 'num'), _pick(header, 'team')
        if not cn:
            raise RuntimeError('No player name column found (expected "Player Name").')
        name = (r.get(cn) or '').strip()
        if not name:
            continue
        praw = (r.get(cp) or '').strip() if cp else ''
        pos = praw.upper() if praw.upper() in POS else None
        g = POSG[pos] if pos else POS_ALIASES.get(praw.lower(), 'M')
        try:
            num = int(float(r.get(cj) or 0)) if cj else 0
        except ValueError:
            num = 0
        if ct:
            team = (r.get(ct) or '').strip()
        elif sheet and multi_sheet:
            team = sheet
        else:
            team = stem
        extra = {}
        for k in ('age', 'height', 'weight', 'nat', 'foot'):
            c = _pick(header, k)
            v = (r.get(c) or '').strip() if c else ''
            if v:
                extra[k] = v
        out.append(dict(team=team, name=name, group=g, pos=pos, num=num, **extra))
    return out


def dedupe_and_trim(rows, cap=MAX_PLAYERS):
    """Drop duplicate names; trim to cap from over-full position groups (port of the original builder)."""
    seen = set()
    rows = [r for r in rows if not (r['name'].strip().upper() in seen or seen.add(r['name'].strip().upper()))]
    dropped = []
    jn = lambda r: r['num'] if 0 < r['num'] else 0
    while len(rows) > cap:
        cnt = {}
        for r in rows:
            cnt[r['group']] = cnt.get(r['group'], 0) + 1
        cand = [r for r in rows if cnt[r['group']] > (3 if r['group'] == 'G' else 5)]
        if any(jn(r) == 0 for r in cand):
            victim = [r for r in cand if jn(r) == 0][-1]
        else:
            victim = sorted(cand, key=lambda r: (jn(r) != 0 and jn(r) < 100, jn(r)))[-1]
        rows.remove(victim)
        dropped.append(victim['name'])
    return rows, dropped


def assign_numbers(rows):
    used, nums = set(), []
    for r in rows:
        n = r['num']
        nums.append(n if 0 < n < 100 and n not in used else None)
        used.add(n)
    for i, n in enumerate(nums):
        if n is None:
            k = 1
            while k in used:
                k += 1
            nums[i] = k
            used.add(k)
    return nums


def rating_plan(groups, targets, ovr=None, special=None, cap=None):
    """Per-player target ratings: group target + spread, shifted so the squad average hits ovr.
    groups: list of 'G'/'D'/'M'/'F'; special: {index: fixed rating}."""
    special = special or {}
    tg, gj = [], {g: 0 for g in 'GDMF'}
    for i, g in enumerate(groups):
        if i in special:
            tg.append(None)
        else:
            tg.append(targets[g] + SPREAD[gj[g] % len(SPREAD)])
            gj[g] += 1
    cap = cap if cap else 99
    adj = 0.0
    if ovr:
        for _ in range(30):
            vals = [special[i] if t is None else min(t + adj, cap) for i, t in enumerate(tg)]
            m = sum(vals) / len(vals)
            if abs(m - ovr) < 0.05:
                break
            adj += ovr - m
    return [special[i] if t is None else min(t + adj, cap) for i, t in enumerate(tg)]


def parse_pasted(text, team=''):
    """Squad pasted as text. Either a table with a header row (tab, comma or semicolon separated),
    or one player per line such as "10 John Doe CF 24" (number, name, position, age; all but name optional)."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not lines:
        return []
    for sep in ('\t', ';', ','):
        if sep in lines[0] and _pick([h.strip() for h in lines[0].split(sep)], 'name'):
            import io
            rows = list(csv.DictReader(io.StringIO('\n'.join(lines)), delimiter=sep))
            header = [h.strip() for h in rows[0].keys()] if rows else []
            tmp = []
            for r in rows:
                r = {(k or '').strip(): v for k, v in r.items()}
                tmp.append(r)
            out = []
            for r in tmp:
                cn, cp, cj = _pick(header, 'name'), _pick(header, 'pos'), _pick(header, 'num')
                name = (r.get(cn) or '').strip()
                if not name:
                    continue
                praw = (r.get(cp) or '').strip() if cp else ''
                pos = praw.upper() if praw.upper() in POS else None
                try:
                    num = int(float(r.get(cj) or 0)) if cj else 0
                except ValueError:
                    num = 0
                d = dict(team=team, name=name, group=POSG[pos] if pos else POS_ALIASES.get(praw.lower(), 'M'),
                         pos=pos, num=num)
                for k in ('age', 'height', 'weight', 'nat', 'foot'):
                    c = _pick(header, k)
                    if c and (r.get(c) or '').strip():
                        d[k] = r[c].strip()
                out.append(d)
            return out
    out = []
    for ln in lines:
        toks = ln.replace(',', ' ').split()
        num = 0
        if toks and toks[0].rstrip('.').isdigit():
            num = int(toks.pop(0).rstrip('.'))
        age = None
        if toks and toks[-1].isdigit():
            age = toks.pop()
        pos, g = None, None
        if toks and (toks[-1].upper() in POS or toks[-1].lower() in POS_ALIASES):
            t = toks.pop()
            pos = t.upper() if t.upper() in POS else None
            g = POSG[pos] if pos else POS_ALIASES[t.lower()]
        name = ' '.join(toks).strip()
        if not name:
            continue
        d = dict(team=team, name=name, group=g or 'M', pos=pos, num=num)
        if age:
            d['age'] = age
        out.append(d)
    return out
