# gen_bank.py: slice one bank's .s into kept groups, pick entries, lift one TU.
# usage: gen_bank.py ASM_S INFO BANKNUM OUT_SNIP OUT_C EXCL [EXCL ...]
# EXCL form: LO-HI hex (e.g. FDA5-FDAF). Kept = Code ranges minus EXCL.
# Groups are label-delimited; a group is dropped if it hits EXCL.
# Entries = jsr/jmp-abs targets + first label of each kept range run.
import os, sys, subprocess, re
LIFT_PY = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lift.py')
s_path, info_path, banknum, snip_path, out_c = sys.argv[1:6]
banknum = int(banknum)
excl = []
vec_paths = []
ovl_paths = []
amap_paths = []
prov_paths = []
jtab_paths = []
dtab_paths = []
unwind_args = []
for e in sys.argv[6:]:
    if e.startswith('VEC:'):
        vec_paths.append(e[4:])
    elif e.startswith('ADDRMAP:'):
        amap_paths.append(e[8:])
    elif e.startswith('PROV:'):
        prov_paths.append(e[5:])
    elif e.startswith('JMPTAB:'):
        jtab_paths.append(e[7:])
    elif e.startswith('DTAB:'):
        dtab_paths.append(e[5:])
    elif e.startswith('UNWIND:'):
        unwind_args.append(e)
    elif e.startswith("OVL:"):
        ovl_paths.append(e[4:])
    else:
        a, b = e.split('-')
        excl.append((int(a, 16), int(b, 16)))
base = 0xC000 if banknum == 7 else 0x8000
ovl_names = []
for _op in ovl_paths:
    for _oln in open(_op):
        _os = _oln.strip()
        if _os and _os[0] != " " and _os[0] != chr(9) and chr(58) in _os:
            _onm = _os.split(chr(58), 1)[0].strip()
            if _onm not in ovl_names and _onm.startswith("entry_"):
                ovl_names.append(_onm)
ranges = []
for ln in open(info_path):
    if 'TYPE Code' not in ln or 'RANGE' not in ln: continue
    a = [int(x.split(';')[0], 16) for x in ln.split('$')[1:3]]
    if a[1] >= base: ranges.append((max(a[0], base), a[1]))
ranges.sort()
def in_code(a):
    return any(lo <= a <= hi for lo, hi in ranges)
def labaddr(nm):
    t = nm
    if t.startswith('entry_'): t = t[6:]
    elif t.startswith('L'): t = t[1:]
    else: raise AssertionError('bad label: ' + nm)
    assert len(t) == 4, 'bad label: ' + nm
    return int(t, 16)
def islab(ln):
    return ln and ln[0] not in (' ', chr(9), ';', '.') and ':' in ln.strip()
raw = open(s_path).read().splitlines()
# CV2: split 'LABEL: .directive ...' lines so label+directive on one line
# becomes a label group followed by a gap-convertible directive line.
raw2 = []
for _rl0 in raw:
    _s0 = _rl0.split(';', 1)[0]
    if _rl0 and _rl0[0] not in (' ', chr(9)) and ':' in _s0:
        _hnm, _hrs = _s0.split(':', 1)
        if _hrs.strip().startswith('.'):
            raw2.append(_hnm.strip() + ':')
            _cmt = (';' + _rl0.split(';', 1)[1]) if ';' in _rl0 else ''
            raw2.append('        ' + _hrs.strip() + _cmt)
            continue
    raw2.append(_rl0)
raw = raw2
_vecline_tgts = set()
for _vp in vec_paths:
    for _vln in open(_vp):
        _vp2 = _vln.split('#', 1)[0].split()
        if len(_vp2) >= 3 and int(_vp2[1]) == banknum:
            for _tt in _vp2[2:]:
                _vecline_tgts.add(int(_tt, 16))
groups = []
cur = None
for ln in raw:
    if ':=' in ln.split(';', 1)[0]:
        _anm = ln.split(':=', 1)[0].strip()
        try:
            _aad = labaddr(_anm)
        except AssertionError:
            _aad = None
        if _aad is not None and _aad in _vecline_tgts:
            assert all(_g[1] != _aad for _g in groups), 'alias vec addr already grouped'
            print('alias promoted: ' + _anm)
            cur = [_anm, _aad, [_anm + ':']]
            groups.append(cur)
            continue
        print('alias skipped: ' + ln.strip()[:40])
        continue
    if islab(ln):
        nm = ln.strip().split(':', 1)[0].strip()
        cur = [nm, labaddr(nm), [ln]]
        groups.append(cur)
    elif cur is not None and ln.strip() and not ln.strip().startswith(';'):
        st = ln.strip()
        if st.startswith('.'):
            print('directive dropped in %s: %s' % (cur[0], st[:40]))
            if st.startswith('.byte'):
                sc = ln.split(';', 1)[0].strip()
                assert '"' not in sc and "'" not in sc, 'string directive: ' + sc[:40]
                _gv0 = [t.strip().upper() for t in sc.split(None, 1)[1].split(',')]
                cur[2].append('; gap %d %s' % (len(_gv0), ' '.join(_gv0)))
                continue
            if st.startswith('.word'):
                sc = ln.split(';', 1)[0].strip()
                _gw0 = [t.strip().upper() for t in sc.split(None, 1)[1].split(',')]
                cur[2].append('; gap %d %s' % (2 * len(_gw0), ' '.join(_gw0)))
                continue
            assert st.startswith('.code') or st.startswith('.segment'), 'unsupported directive: ' + st[:40]
            continue
        cur[2].append(ln)
def group_kind(lns):
    saw_directive = False
    for _ln in lns:
        _s = _ln.split(';', 1)[0]
        if ':' in _ln and _ln[0] not in (' ', chr(9)):
            _s = _s.split(':', 1)[1]
        _s = _s.strip()
        if not _s: continue
        if _s.startswith('.'): saw_directive = True; continue
        return 'code'
    return 'data' if saw_directive else 'alias'
kept = []
for i, (nm, ad, lns) in enumerate(groups):
    if not in_code(ad): continue
    end = groups[i+1][1] if i+1 < len(groups) else ad + 0x4000
    if group_kind(lns) == 'data':
        print('data drop %s (%04X)' % (nm, ad))
        continue
    if any(lo <= end - 1 and hi >= ad for lo, hi in excl):
        print('drop %s (%04X)' % (nm, ad))
        continue
    if nm in ovl_names: continue
    kept.append((nm, ad, lns))
print('kept groups:', len(kept), 'of', len(groups))
_alias_re = re.compile(r'^(\w+)\s*:=\s*\*\s*\+\s*(\d+)\s*(?:;|$)')
_aliases = {}
for _rl in raw:
    _m = _alias_re.match(_rl.strip())
    if _m:
        _aliases[_m.group(1)] = True
_need_trap = set()
for _nm, _ad, _lns in kept:
    for _ln in _lns:
        _code = _ln.split(';')[0]
        if _ln and _ln[0] not in (' ', chr(9)) and ':' in _code:
            _code = _code.split(':', 1)[1]
        _pp = _code.split(None, 1)
        if len(_pp) == 2 and (_pp[0] in ('bne', 'beq', 'bcc', 'bcs', 'bpl', 'bmi', 'bvs', 'bvc', 'jsr', 'jmp')):
            _t = _pp[1].strip()
            if _t in _aliases and _t not in set(_nm2 for _nm2, _ad2, _lns2 in kept) and _t not in ovl_names:
                _need_trap.add(_t)
if _need_trap:
    print('alias-traps:', sorted(_need_trap))
entries = set()
for j, (nm, ad, lns) in enumerate(kept):
    if j == 0 or kept[j-1][0] is None: entries.add(nm)
prev_end = None
for nm, ad, lns in kept:
    entries.add(nm)
tgt = set()
for nm, ad, lns in kept:
    for ln in lns:
        s = ln.split(';')[0].strip()
        if ':' in ln and ln[0] not in (' ', chr(9)):
            s = s.split(':', 1)[1].strip()
            if not s: continue
        p = s.split(None, 1)
        if len(p) == 2 and p[0] in ('jsr',) and p[1].strip()[0] not in ('$', '#'):
            tgt.add(p[1].strip())
        if len(p) == 2 and p[0] in ('bne','beq','bcc','bcs','bpl','bmi'):
            q = p[1].strip()
            if q and q[0] not in ('$', '#'):
                tgt.add(q)
        if len(p) == 2 and p[0] == 'jmp' and p[1].strip()[0] not in ('$', '#', '('):
            tgt.add(p[1].strip())
entries |= (tgt & set(nm for nm, ad, lns in kept))
entries |= _need_trap
entries |= set(ovl_names)
keptnames = set(nm for nm, ad, lns in kept)
stubs = sorted(t for t in tgt if t not in keptnames and t not in ovl_names)
print('stubs:', len(stubs), stubs[:12])
print('entries:', len(entries))
print('vec:', vec_paths)
print('addrmap:', amap_paths)
print('prov:', prov_paths)
print('jmptab:', jtab_paths)
print('dtab:', dtab_paths)
out = []
for _op in ovl_paths:
    for _oln in open(_op):
        out.append(_oln.rstrip(chr(10)))
for nm, ad, lns in kept:
    out.extend(lns)
for _gi in range(len(out) if ovl_names else 0):
    if chr(36)+chr(53)+chr(70)+chr(32)+chr(36)+chr(57)+chr(57)+chr(32)+chr(36)+chr(56)+chr(55)+chr(32)+chr(36)+chr(57)+chr(57) in out[_gi]:
        out[_gi] = chr(32)+chr(32)+chr(32)+chr(32)+chr(32)+chr(32)+chr(32)+chr(32)+chr(106)+chr(109)+chr(112)+chr(32)+chr(32)+chr(32)+chr(32)+chr(32)+chr(101)+chr(110)+chr(116)+chr(114)+chr(121)+chr(95)+chr(57)+chr(56)+chr(70)+chr(68)
for _t in sorted(_need_trap):
    out.append('%s:' % _t)
    out.append('        brk')
open(snip_path, 'w').write(chr(10).join(out) + chr(10))
el = ','.join(sorted(entries))
lift_specs = ['VEC:' + p for p in vec_paths] + ['ADDRMAP:' + p for p in amap_paths] + ['PROV:' + p for p in prov_paths] + ['JMPTAB:' + p for p in jtab_paths] + ['DTAB:' + p for p in dtab_paths] + unwind_args
r = subprocess.run(['python3', LIFT_PY, snip_path, out_c, 'b%d' % banknum, el, ','.join(stubs)] + lift_specs, capture_output=True, text=True)
print('ELN:', len(el.split(','))); print(r.stdout); print(r.stderr)
sys.exit(r.returncode)
