"""Batch build: rebuild every team of a season from a reference season + roster file.

This is the GUI-friendly port of tools/ted_builder/build_all.py (same rules):
  * players found in the reference season keep their ID and record;
  * others reuse IDs freed from the base club, then other freed IDs, then new IDs;
  * squads over 40 are trimmed; ratings follow the per-position targets and
    are shifted so the whole-squad average hits the team OVR, with fixed
    ratings for special players and a league-wide cap for everyone else.
"""
import csv
import glob
import json
import os
import re
import shutil

from .tedcore import (Ted, Player, POS, POSG, CYC, MAX_PLAYERS, FIRST_NEW_ID, read_roster,
                      dedupe_and_trim, assign_numbers, rating_plan, norm_tokens, wstr, wbits, TEAM)


def apply_extras(p, r):
    """Optional roster columns: Age, Height, Weight, Nationality, Foot."""
    from . import fields
    for k, setter in (('age', 'age'), ('height', 'height'), ('weight', 'weight')):
        if r.get(k):
            try:
                setattr(p, setter, int(float(r[k])))
            except ValueError:
                pass
    if r.get('nat'):
        cid = fields.country_id(r['nat'])
        if cid:
            fields.put(p, 'country', cid)
    if r.get('foot'):
        f = r['foot'].strip().lower()[:1]
        if f in ('l', 'r', 'i', 'd'):
            fields.put(p, 'strongerFoot', 1 if f in ('l', 'i') else 0)


def _parts(n):
    return [p for p in re.sub(r'"[^"]*"', '', n.upper()).replace('-', ' ').split() if p]


def smart_shirt_name(name, names):
    """Leo's rule: nickname in quotes; else unique last name; else unique first; else unique middle; else F.LAST."""
    nick = re.findall(r'"([^"]+)"', name)
    if nick:
        return nick[0].upper()
    me = _parts(name)
    others = [set(_parts(o)) for o in names if o.upper().strip() != name]
    uniq = lambda p: all(p not in o for o in others)
    full = name.replace('"', '').split()
    last = full[-1].upper()
    if uniq(me[-1]):
        return last
    if uniq(me[0]):
        return full[0].upper()
    for p in me[1:-1]:
        if uniq(p):
            return p
    return me[0][0] + '.' + last


def load_config(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def save_config(cfg, path):
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(cfg, f, indent=2)


def team_filename(folder, suffix):
    return folder.lower().replace(' ', '').replace("'", '') + suffix + '.ted'


def _first_ted(folder):
    fs = sorted(glob.glob(os.path.join(folder, '*.ted')))
    return fs[0] if fs else None


def reference_index(ref_folder):
    """[(pid, team, name, path, slot, folder)] in a stable, OS-independent order."""
    files = []
    for d in os.listdir(ref_folder):
        full = os.path.join(ref_folder, d)
        if os.path.isdir(full):
            for f in os.listdir(full):
                if f.lower().endswith('.ted'):
                    files.append((d, f))
    files.sort()
    out, teds = [], {}
    for d, f in files:
        p = os.path.join(ref_folder, d, f)
        t = Ted.load(p)
        teds[p] = t
        for slot, pl in enumerate(t.players):
            out.append((pl.pid, t.name, pl.name, p, slot, d))
    return out, teds


def build_season(cfg, root, log=print, out_override=None, only=None):
    """Build all teams. Returns (report rows, registry rows). only: optional set of team folders to write."""
    R = lambda p: p if os.path.isabs(p) else os.path.join(root, p)
    ref = R(cfg['reference_folder'])
    out_dir = out_override or R(cfg['output_folder'])
    suffix = cfg.get('suffix', '')
    special = {k.upper(): v for k, v in cfg.get('special_players', {}).items()}
    cap = cfg.get('league_cap') or 99
    manual = {k.upper(): v for k, v in cfg.get('manual_ids', {}).items()}
    manual_team = {k.upper(): v for k, v in cfg.get('manual_team_ids', {}).items()}
    real = {k.upper(): v for k, v in cfg.get('real_details', {}).items()}
    mids = set(manual.values()) | {v[1] for v in manual_team.values()}
    teams = cfg['teams']

    log('Reading reference season: %s' % ref)
    allp, ref_teds = reference_index(ref)
    byid = {a[0]: a for a in allp}
    log('  %d players in %d reference teams' % (len(allp), len(ref_teds)))

    roster_rows = read_roster(R(cfg['roster']))
    log('Roster: %d rows from %s' % (len(roster_rows), os.path.basename(cfg['roster'])))
    rosters = {}
    for t in teams:
        rows = [r for r in roster_rows if r['team'] == t['folder']]
        if not rows:
            raise RuntimeError('No roster rows for team "%s" (check the Team Name column).' % t['folder'])
        rows, dropped = dedupe_and_trim(rows)
        if dropped:
            log('  %s: trimmed to %d (dropped %s)' % (t['folder'], MAX_PLAYERS, ', '.join(dropped)))
        rosters[t['folder']] = rows

    # ---- match roster players to reference players (unique full-name matches only)
    cands = {}
    for t in teams:
        for r in rosters[t['folder']]:
            n = r['name'].upper().strip()
            tk = norm_tokens(n)
            if n in manual:
                cands[(t['folder'], n)] = [manual[n]]
                continue
            if n in manual_team and manual_team[n][0] == t['folder']:
                cands[(t['folder'], n)] = [manual_team[n][1]]
                continue
            cands[(t['folder'], n)] = [a[0] for a in allp if a[0] not in mids and
                                       len(tk) > 1 and tk[0] in norm_tokens(a[2]) and tk[-1] in norm_tokens(a[2])]
    cnt = {}
    for h in cands.values():
        for pid in h:
            cnt[pid] = cnt.get(pid, 0) + 1
    used, matched = {}, {}
    for k, h in cands.items():
        h = [p for p in h if cnt[p] == 1]
        if len(h) == 1 and h[0] not in used:
            matched[k] = h[0]
            used[h[0]] = k
    pool = [a[0] for a in allp if a[0] not in used]
    pool_by_team = {}
    for a in allp:
        if a[0] not in used:
            pool_by_team.setdefault(a[5], []).append(a[0])
    nextnew = max([FIRST_NEW_ID - 1] + [p for p in byid if p >= 0x80000000]) + 1
    log('Matched %d returning players to their reference IDs' % len(matched))

    report, registry, reg_ids = [], [], set()
    faces_on = cfg.get('unique_faces', False)
    if faces_on:
        from . import fields
        kept_faces = {fields.face_blob(ref_teds[byid[pid][3]].players[byid[pid][4]]) for pid in used}
        donors = [d for d in fields.donors_from(ref_teds.values()) if d[1] not in kept_faces]
        season_faces = set(kept_faces)
        log('Faces: %d spare reference faces for new players' % len(donors))
    for t in teams:
        folder, base = t['folder'], t['base']
        bf = _first_ted(os.path.join(ref, base))
        if not bf:
            raise RuntimeError('No .ted found in reference folder "%s"' % base)
        team = Ted.load(bf)
        rows = rosters[folder]
        tgt = {'G': t['gk'], 'D': t['def'], 'M': t['mid'], 'F': t['fwd']}
        own = pool_by_team.get(base, [])
        tp = {}
        for p in team.players:
            tp.setdefault(POSG[p.pos], p.rec)
        nums = assign_numbers(rows)
        groups = [r['group'] for r in rows]
        spec = {i: special[r['name'].upper().strip()] for i, r in enumerate(rows) if r['name'].upper().strip() in special}
        targets = rating_plan(groups, tgt, t.get('ovr'), spec, cap)
        cyc = {g: 0 for g in 'GDMF'}
        players, ovs = [], []
        for i, r in enumerate(rows):
            name, g = r['name'].upper().strip(), r['group']
            key = (folder, name)
            if key in matched:
                pid = matched[key]
                a = byid[pid]
                p = ref_teds[a[3]].players[a[4]].copy()
                if POSG[p.pos] == g:
                    pos, clear = p.pos, False
                else:
                    pos, clear = CYC[g][cyc[g] % len(CYC[g])], True
                    cyc[g] += 1
                src = 'kept 2021 player' if '2021' in cfg['reference_folder'] else 'kept reference player'
            else:
                pid = None
                if own:
                    pid = own.pop(0)
                elif pool:
                    while pool and pid is None:
                        c = pool.pop(0)
                        if c not in reg_ids:
                            pid = c
                if pid is None or pid in reg_ids:
                    pid = nextnew
                    nextnew += 1
                    src = 'new ID'
                else:
                    src = 'reused ID of %s (%s)' % (byid[pid][2].strip(), byid[pid][1].strip())
                p = Player(tp.get(g) or tp['M'])
                pos = r['pos'] if r.get('pos') and POSG[r['pos']] == g else CYC[g][cyc[g] % len(CYC[g])]
                if not (r.get('pos') and POSG[r['pos']] == g):
                    cyc[g] += 1
                clear = True
            if pid in pool:
                pool.remove(pid)
            if name in real and real[name].get('pos') and real[name]['pos'] != pos:
                pos, clear = real[name]['pos'], True
            p.pid = pid
            p.name = name
            if cfg.get('shirt_names', 'smart') == 'smart':
                p.shirt_name = smart_shirt_name(name, [x['name'] for x in rows])
                p.nt_shirt_name = name.replace('"', '').split()[-1]
            else:
                p.shirt_name = name.split()[-1]
            p.set_pos(pos, clear)
            if name in real:
                d = real[name]
                if d.get('height'):
                    p.rec[10] = int(d['height'])
                if d.get('age'):
                    p.age = int(d['age'])
                if d.get('country'):
                    wbits(p.rec, 8, 0, 16, int(d['country']))
            p.number = nums[i]
            p.extra = 0
            apply_extras(p, r)
            ov = p.set_rating(targets[i])
            players.append(p)
            ovs.append(ov)
            registry.append((folder, pid, name, pos, nums[i], ov, src))
            reg_ids.add(pid)
        if faces_on:
            new_idx = [i for i, x in enumerate(registry[-len(players):]) if not x[6].startswith('kept')]
            fields.give_faces(players, donors, avoid=season_faces, seed=folder, targets=new_idx)
        team.players = players
        team._n0 = MAX_PLAYERS       # clear every unused slot
        if t.get('name'):
            wstr(team.u, TEAM + 104, 70, t['name'])
            wstr(team.u, TEAM + 174, 4, t.get('short') or t['name'][:3])
            wbits(team.u, TEAM + 23, 6, 1, 1)
        data = team.to_bytes(auto_lineup=True, ratings=ovs)
        fn = team_filename(folder, suffix)
        if only is None or folder in only:
            os.makedirs(os.path.join(out_dir, folder), exist_ok=True)
            with open(os.path.join(out_dir, folder, fn), 'wb') as f:
                f.write(data)
        avg = lambda g: round(sum(o for o, p in zip(ovs, players) if p.group == g) /
                              max(1, sum(1 for p in players if p.group == g)), 1)
        row = dict(team=folder, file=fn, team_id=team.team_id, name=team.name, players=len(players),
                   gk=avg('G'), df=avg('D'), mf=avg('M'), fw=avg('F'), ovr=round(sum(ovs) / len(ovs), 1),
                   kept=sum(1 for x in registry if x[0] == folder and x[6].startswith('kept')),
                   new=sum(1 for x in registry if x[0] == folder and x[6] == 'new ID'))
        report.append(row)
        log('  %-18s %2d players  OVR %.1f  (GK %.1f DEF %.1f MID %.1f FWD %.1f)  -> %s' % (
            folder, row['players'], row['ovr'], row['gk'], row['df'], row['mf'], row['fw'], fn))

    ids = [x[1] for x in registry]
    assert len(ids) == len(set(ids)), 'duplicate player IDs'
    reg_name = cfg.get('registry')
    if reg_name:
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, reg_name), 'w', newline='') as f:
            w = csv.writer(f)
            w.writerow(['team', 'player_id', 'player', 'position', 'shirt', 'rating', 'id_source'])
            w.writerows(registry)
        log('ID registry written: %s' % reg_name)
    if cfg.get('copy_ceds'):
        for c in glob.glob(os.path.join(ref, '*.ced')):
            b = os.path.basename(c)[:-4].rstrip('0123456789') + suffix + '.ced'
            dst = os.path.join(out_dir, b)
            if not os.path.exists(dst):
                shutil.copyfile(c, dst)
                log('Copied competition file %s' % b)
    log('Done: %d teams, %d players.' % (len(report), len(registry)))
    return report, registry


# ---------------------------------------------------------------- single-team tools
def retarget(team, targets, ovr=None, cap=None, fixed=None, keep_spread=True):
    """Re-rate a loaded team. targets: {'G','D','M','F'} averages (None keeps a group as is).
    fixed: {player index: rating}. keep_spread keeps each player's gap to his group average."""
    pl = team.players
    fixed = fixed or {}
    cur = [p.rating for p in pl]
    avg = team.averages()
    if keep_spread:
        base = [None if i in fixed else
                (cur[i] - avg[p.group] + targets[p.group]) if targets.get(p.group) is not None else cur[i]
                for i, p in enumerate(pl)]
    else:
        plan = rating_plan([p.group for p in pl], {g: (targets.get(g) if targets.get(g) is not None else avg[g]) for g in 'GDMF'})
        base = [None if i in fixed else plan[i] for i in range(len(pl))]
    cap = cap or 99
    adj = 0.0
    if ovr and pl:
        for _ in range(30):
            vals = [fixed[i] if b is None else min(b + adj, cap) for i, b in enumerate(base)]
            m = sum(vals) / len(vals)
            if abs(m - ovr) < 0.05:
                break
            adj += ovr - m
    out = []
    for i, p in enumerate(pl):
        t = fixed[i] if base[i] is None else min(base[i] + adj, cap)
        out.append(p.set_rating(t))
    return out


def rebuild_team(team, rows, targets, ovr=None, cap=None, special=None, ref_players=(), taken_ids=(),
                 next_id=FIRST_NEW_ID):
    """Replace a loaded team's squad with roster rows.
    ref_players: Player objects (current squad first, then reference season) used to keep IDs/records of
    returning players. taken_ids: IDs used by other teams that must not be reused.
    Returns (dropped names, list of (name, source))."""
    special = {k.upper(): v for k, v in (special or {}).items()}
    taken = set(taken_ids)
    rows, dropped = dedupe_and_trim(rows)
    refs, seen = [], set()
    for p in ref_players:
        if p.pid and p.pid not in seen and p.pid not in taken:
            seen.add(p.pid)
            refs.append(p)
    hits = []
    for r in rows:
        tk = norm_tokens(r['name'])
        hits.append([p for p in refs if len(tk) > 1 and tk[0] in norm_tokens(p.name) and tk[-1] in norm_tokens(p.name)])
    cnt = {}
    for h in hits:
        for p in h:
            cnt[p.pid] = cnt.get(p.pid, 0) + 1
    match, used = {}, set()
    for i, h in enumerate(hits):
        h = [p for p in h if cnt[p.pid] == 1]
        if len(h) == 1 and h[0].pid not in used:
            match[i] = h[0]
            used.add(h[0].pid)
    freed = [p.pid for p in team.players if p.pid not in used and p.pid not in taken]
    tp = {}
    for p in team.players:
        tp.setdefault(p.group, p.rec)
    if not tp:
        raise RuntimeError('The team has no players to use as templates.')
    nums = assign_numbers(rows)
    spec = {i: special[r['name'].upper().strip()] for i, r in enumerate(rows) if r['name'].upper().strip() in special}
    plan = rating_plan([r['group'] for r in rows], targets, ovr, spec, cap)
    cyc = {g: 0 for g in 'GDMF'}
    out, log, nid = [], [], next_id
    allocated = set(used) | taken
    for i, r in enumerate(rows):
        name, g = r['name'].upper().strip(), r['group']
        if i in match:
            p = match[i].copy()
            src = 'kept ID %d' % p.pid
            pos, clear = (p.pos, False) if p.group == g else (CYC[g][cyc[g] % len(CYC[g])], True)
            if clear:
                cyc[g] += 1
        else:
            p = Player(tp.get(g) or tp.get('M') or next(iter(tp.values())))
            if freed:
                p.pid = freed.pop(0)
                src = 'reused freed ID %d' % p.pid
            else:
                while nid in allocated:
                    nid += 1
                p.pid = nid
                src = 'new ID %d' % nid
                nid += 1
            if r.get('pos') and POSG.get(r['pos']) == g:
                pos = r['pos']
            else:
                pos = CYC[g][cyc[g] % len(CYC[g])]
                cyc[g] += 1
            clear = True
        allocated.add(p.pid)
        p.pid = p.pid
        p.name = name
        p.shirt_name = name.split()[-1]
        p.set_pos(pos, clear)
        p.number = nums[i]
        p.extra = 0
        apply_extras(p, r)
        p.set_rating(plan[i])
        p.note = src
        out.append(p)
        log.append((name, src))
    team.players = out
    team._n0 = MAX_PLAYERS
    team.dirty = True
    return dropped, log


# ---------------------------------------------------------------- nationality update
def _nk(s):
    from .tedcore import norm_tokens
    return ' '.join(norm_tokens(s or ''))


def team_rows(rows, ted, folder='', cfg=None):
    """Roster rows that belong to this team: by team or folder name first, then the config's base club, then loosely."""
    keys = {_nk(ted.name), _nk(folder)} - {''}
    base = set()
    for t in (cfg or {}).get('teams', []):
        if {_nk(t.get('folder')), _nk(t.get('name'))} & keys:
            keys |= {_nk(t.get('folder')), _nk(t.get('name'))} - {''}
            base |= {_nk(t.get('base'))} - {''}
    for ks in (keys, base):
        out = [r for r in rows if _nk(r.get('team')) in ks]
        if out:
            return out
    generic = {'FC', 'SC', 'UNITED', 'UTD', 'CITY', 'STARS', 'YOUTH', 'AFC', 'THE'}
    sig = [x for x in (set(k.split()) - generic for k in keys) if x]
    out = []
    for r in rows:
        rt = set(_nk(r.get('team')).split()) - generic
        if rt and any(rt <= x or x <= rt for x in sig):
            out.append(r)
    return out


def match_player(p, rows):
    """Best roster row for a player: same full name, else same tokens, else 2+ shared tokens."""
    pn = _nk(p.name)
    pt = set(pn.split())
    best, score = None, 0
    for r in rows:
        rn = _nk(r.get('name'))
        if rn == pn:
            return r
        rt = set(rn.split())
        s = 100 if rt == pt else len(rt & pt) * 10 - len(rt ^ pt)
        if (rt == pt or len(rt & pt) >= 2) and s > score:
            best, score = r, s
    return best


def update_nationalities(ted, rows):
    """Set each player's nationality from matching rows. Returns (changed, matched, unknown_codes, unmatched)."""
    from . import fields
    changed = matched = 0
    unknown, unmatched = set(), []
    for p in ted.players:
        r = match_player(p, rows)
        if not r:
            unmatched.append(p.name)
            continue
        matched += 1
        code = (r.get('nat') or '').strip()
        if not code:
            continue
        cid = fields.country_id(code)
        if not cid:
            unknown.add(code)
            continue
        if fields.get(p, 'country') != cid:
            fields.put(p, 'country', cid)
            changed += 1
    return changed, matched, sorted(unknown), unmatched
