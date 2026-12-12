# lift.py: ca65 subset to portable C with explicit CPU state (see runtime.h).
# usage: lift.py ASM_PATH OUT_C BANK ENTRY[,ENTRY2,...]
# Each ENTRY label starts a new C function (forward-declared up top).
# - fall-through between entries becomes a tail call (asm PC advances).
# - jsr LABEL becomes a C call (decls same-file, TU order cross-file).
# - jmp LABEL: goto (same function) or tail call (another entry).
# - branches: goto (same function, incl. self top), call+return (entry).
# Unknown ops and outside-region targets fail fast.
import re
import sys
HEX = '0123456789ABCDEFabcdef'
def strip_sz(t):
    u = t.strip()
    if len(u) >= 2 and u[1] == ':' and u[0] in 'aAzZfF':
        return u[2:], u[0].lower()
    return u, None
def force_abs_arg(a):
    t = a.strip()
    if t.startswith('('):
        j = t.find(')')
        inner = t[1:j] if j > 0 else t[1:]
        inner, _ = strip_sz(inner)
        # check original inner prefix
        ii = (t[1:j] if j > 0 else t[1:]).strip()
        return len(ii) >= 2 and ii[1] == ':' and ii[0] in 'aA'
    tt, _ = strip_sz(t)
    # recompute from raw: prefix before strip
    u = t.strip()
    return len(u) >= 2 and u[1] == ':' and u[0] in 'aA'
def base_of(t):
    t = t.strip()
    t, _ = strip_sz(t)
    if t.startswith('entry_'):
        t = t[6:]
    if t.startswith('$'):
        return '0x' + t[1:]
    if len(t) == 5 and t[0] == 'L' and all(c in HEX for c in t[1:]):
        return '0x' + t[1:]
    if len(t) == 4 and all(c in HEX for c in t):
        return '0x' + t
    assert t.isdigit(), 'bad address term: ' + t
    return str(int(t))
def addr_of(tok):
    tok = tok.strip()
    parts = re.split('([+-])', tok)
    if len(parts) == 1:
        return base_of(tok)
    out = []
    for i, q in enumerate(parts):
        if i % 2 == 1:
            assert q in ('+', '-'), 'bad op: ' + tok
            out.append(' ' + q + ' ')
        else:
            out.append(base_of(q))
    return '(' + ''.join(out) + ')'
def split_mem(arg):
    arg = arg.strip()
    if arg.startswith('('):
        j = arg.find(')')
        assert j > 0, 'bad indirect: ' + arg
        inner = arg[1:j].strip()
        slow = inner.lower()
        if slow.endswith(',x') or slow.endswith(',y'):
            ix = 'X' if slow.endswith(',x') else 'Y'
            assert ix == 'X', 'inner indirect Y unsupported: ' + arg
            return ('indx', addr_of(inner[:-2]), 'X')
        sfx = arg[j+1:].strip()
        assert sfx in (',y', ',x'), 'bad indirect suffix: ' + arg
        return ('ind', addr_of(inner), 'Y' if sfx == ',y' else 'X')
    low = arg.lower()
    if low.endswith(',x'):
        return ('idx', addr_of(arg[:-2]), 'X')
    if low.endswith(',y'):
        return ('idx', addr_of(arg[:-2]), 'Y')
    return ('dir', addr_of(arg), None)
def rd_of(arg):
    kind, base, idx = split_mem(arg)
    if kind == 'indx':
        assert idx == 'X', 'bad indx reg: ' + arg
        return 'RD((uint16_t)(RD((uint16_t)((%s + X) & 0xFF)) | ((uint16_t)RD((uint16_t)(((%s + X) + 1) & 0xFF)) << 8)))' % (base, base)
    if kind == 'ind':
        if idx == 'Y':
            return 'RD((uint16_t)(_cycpp + Y))'
        return 'RD((uint16_t)(RD(%s) | ((uint16_t)RD((uint16_t)((%s + 1) & 0xFF)) << 8)) + %s)' % (base, base, idx)
    if idx is not None:
        return 'RD((uint16_t)(%s + %s))' % (base, idx)
    return 'RD(%s)' % base
def wr_of(arg, val):
    kind, base, idx = split_mem(arg)
    if kind == 'indx':
        assert idx == 'X', 'bad indx reg: ' + arg
        return 'WR((uint16_t)(RD((uint16_t)((%s + X) & 0xFF)) | ((uint16_t)RD((uint16_t)(((%s + X) + 1) & 0xFF)) << 8)), %s);' % (base, base, val)
    if kind == 'ind':
        return 'WR((uint16_t)(RD(%s) | ((uint16_t)RD((uint16_t)((%s + 1) & 0xFF)) << 8)) + %s, %s);' % (base, base, idx, val)
    if idx is not None:
        return 'WR((uint16_t)(%s + %s), %s);' % (base, idx, val)
    return 'WR(%s, %s);' % (base, val)
def imm_of(arg):
    arg = arg.strip()
    assert arg[0:2] == '#$', arg
    return '0x' + arg[2:]
BR = {
    'bne': '(!(P & 0x02))',
    'beq': '((P & 0x02))',
    'bcc': '(!(P & 0x01))',
    'bcs': '((P & 0x01))',
    'bpl': '(!(P & 0x80))',
    'bmi': '((P & 0x80))',
    'bvs': '((P & 0x40))',
    'bvc': '(!(P & 0x40))',
}
def labnum(nm):
    t = nm.strip()
    if t.startswith('entry_'): t = t[6:]
    elif t.startswith('L'): t = t[1:]
    else: raise AssertionError('bad label for addr: ' + nm)
    assert len(t) == 4 and all(c in HEX for c in t), 'bad label for addr: ' + nm
    return int(t, 16)
def num_of_term(t):
    t = t.strip()
    t, _ = strip_sz(t)
    if t.startswith('entry_'): t = t[6:]
    elif t.startswith('L') and len(t) > 1 and all(c in HEX for c in t[1:]): t = t[1:]
    if t.startswith('$'): return int(t[1:], 16)
    if t.startswith('0x') or t.startswith('0X'): return int(t, 16)
    if len(t) == 4 and all(c in HEX for c in t): return int(t, 16)
    if t.isdigit(): return int(t)
    return None
def num_of_expr(e):
    parts = re.split('([+-])', e.strip())
    v = None
    sgn = 1
    for q in parts:
        if q == '' or q.strip() == '': continue
        if q == '+': sgn = 1; continue
        if q == '-': sgn = -1; continue
        n = num_of_term(q)
        if n is None: return None
        v = n if v is None else v + sgn * n
        sgn = 1
    return v
def mem_mode(arg):
    a = arg.strip()
    if a.startswith('#'): return (True, None, None, None)
    if a == 'a': return (False, 'acc', None, None)
    if a.startswith('('):
        j = a.find(')')
        assert j > 0, 'bad indirect: ' + arg
        inner = a[1:j].strip()
        slow = inner.lower()
        if slow.endswith(',x') or slow.endswith(',y'):
            ix = 'X' if slow.endswith(',x') else 'Y'
            assert ix == 'X', 'inner indirect Y unsupported: ' + arg
            return (False, 'indx', 'X', num_of_expr(inner[:-2]))
        sfx = a[j+1:].strip()
        assert sfx in (',y', ',x'), 'bad indirect suffix: ' + arg
        return (False, 'ind', 'Y' if sfx == ',y' else 'X', num_of_expr(inner))
    low = a.lower()
    if low.endswith(',x'): return (False, 'idx', 'X', num_of_expr(a[:-2]))
    if low.endswith(',y'): return (False, 'idx', 'Y', num_of_expr(a[:-2]))
    return (False, 'dir', None, num_of_expr(a))
LOAD_OPS = set(['lda', 'ldx', 'ldy', 'and', 'eor', 'ora', 'adc', 'sbc', 'cmp'])
LOAD_SWAP_OPS = LOAD_OPS | set(['bit', 'cpx', 'cpy'])
STORE_OPS = set(['sta', 'stx', 'sty'])
RMW_OPS = set(['dec', 'inc', 'asl', 'lsr', 'rol', 'ror'])
# Unofficial 6502x ops (da65 --cpu 6502x). Cycle/mode behavior matches the
# official counterparts, so they join the existing sets (codegen below keys
# off explicit op names and is unaffected).
UNO_RMW = set(['slo', 'rla', 'sre', 'rra', 'dcp', 'isc', 'isb'])
RMW_OPS |= UNO_RMW
LOAD_OPS |= set(['lax', 'las'])
STORE_OPS |= set(['sax'])
LOAD_SWAP_OPS |= set(['lax']) | UNO_RMW
IMP2 = set(['tax', 'tay', 'txa', 'tya', 'tsx', 'txs', 'inx', 'dex', 'iny', 'dey', 'clc', 'sec', 'cli', 'sei', 'cld', 'sed', 'clv', 'nop'])
_KNOWN_CYC = LOAD_OPS | STORE_OPS | RMW_OPS | IMP2 | set(['cpx', 'cpy', 'bit', 'pha', 'php', 'pla', 'plp']) | set(['axs', 'sbx', 'shx', 'shy', 'alr'])
def cyc_pre(op, arg):
    if op in BR or op in ('jsr', 'jmp', 'rts', 'rti'):
        return []
    if op in IMP2 and not (op == 'nop' and arg.strip() not in ('', 'a')):
        return ['cycles += 2;']
    if op in ('pha', 'php'):
        return ['cycles += 3;']
    if op in ('pla', 'plp'):
        return ['cycles += 4;']
    if op not in _KNOWN_CYC:
        return []
    if op in RMW_OPS and arg.strip() == 'a':
        return ['cycles += 2;']
    is_imm, kind, idx, num = mem_mode(arg)
    if is_imm:
        return ['cycles += 2;']
    if kind == 'indx':
        assert idx == 'X' and (op in LOAD_OPS or op in STORE_OPS or op in UNO_RMW or op in ('lax', 'sax')), 'bad indx op: ' + op + ' ' + arg
        return ['cycles += 6;']
    if num is None:
        if kind == 'dir':
            return ['cycles += %d;' % (5 if op in RMW_OPS else 3)]
        if kind == 'idx':
            if op in LOAD_OPS:
                return ['cycles += 4;']
            return ['cycles += %d;' % (6 if op in RMW_OPS else 4)]
        if kind == 'ind':
            if idx == 'X':
                return ['cycles += 6;']
            if op in STORE_OPS:
                return ['cycles += 6;']
            return ['cycles += 5;']
        raise AssertionError('bad mode: ' + op + ' ' + arg)
    zp = num < 0x100
    if force_abs_arg(arg):
        zp = False
    if kind == 'dir':
        if op in RMW_OPS:
            return ['cycles += %d;' % (5 if zp else 6)]
        return ['cycles += %d;' % (3 if zp else 4)]
    if kind == 'idx':
        if op in LOAD_OPS:
            if zp and (idx == 'X' or op in ('ldx', 'stx', 'lax')):
                return ['cycles += 4;']
            return ['cycles += 4 + ((((0x%X + %s) & 0xFF00) != 0x%X) ? 1 : 0);' % (num, idx, num & 0xFF00)]
        if op in STORE_OPS:
            if op == 'sta' and idx == 'Y':
                return ['cycles += 5;']
            return ['cycles += %d;' % (4 if zp else 5)]
        if op in RMW_OPS:
            return ['cycles += %d;' % (6 if zp else 7)]
        if op in ('shx', 'shy'):
            return ['cycles += 5;']
        raise AssertionError('bad indexed op: ' + op + ' ' + arg)
    if kind == 'ind':
        if idx == 'X':
            return ['cycles += 6;']
        if op in STORE_OPS:
            return ['cycles += 6;']
        if op in UNO_RMW:
            return ['{ _cycpp = (uint16_t)(RD(0x%X) | ((uint16_t)RD((uint16_t)(((0x%X) + 1) & 0xFF)) << 8)); }' % (num, num),
                    'cycles += 8;']
        assert op in LOAD_OPS, 'bad (zp),y op: ' + op
        return ['{ _cycpp = (uint16_t)(RD(0x%X) | ((uint16_t)RD((uint16_t)(((0x%X) + 1) & 0xFF)) << 8)); }' % (num, num),
                'cycles += 5 + ((((_cycpp + Y) & 0xFF00) != (_cycpp & 0xFF00)) ? 1 : 0);']
    raise AssertionError('bad mode: ' + op + ' ' + arg)
def op_len(op, arg):
    a = (arg or '').strip()
    if a == '' or a == 'a': return 1
    if a.startswith('#'): return 2
    if op in BR: return 2
    if op in ('jsr', 'jmp'): return 3
    if a.startswith('('): return 2
    low = a.lower()
    base = a[:-2] if (low.endswith(',x') or low.endswith(',y')) else a
    if force_abs_arg(a):
        return 3
    n = num_of_expr(base)
    if n is None: return 2
    if low.endswith(',y') and n < 0x100 and op in ('sta', 'lda', 'cmp', 'and', 'eor', 'ora', 'adc', 'sbc'):
        return 3
    return 2 if n < 0x100 else 3
asm_path, out_path, bank, entry_arg = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
stub_arg = sys.argv[5] if len(sys.argv) > 5 else ''
stubset = set(stub_arg.split(',')) if stub_arg else set()
kilset = set()
entries = entry_arg.split(',')
vec_paths_in = []
amap_paths_in = []
prov_paths_in = []
jtab_paths_in = []
dtab_paths_in = []
unwind_mode_in = []
for _a in sys.argv[6:]:
    if _a.startswith('VEC:'): vec_paths_in.append(_a[4:])
    elif _a.startswith('ADDRMAP:'): amap_paths_in.append(_a[8:])
    elif _a.startswith('PROV:'): prov_paths_in.append(_a[5:])
    elif _a.startswith('JMPTAB:'): jtab_paths_in.append(_a[7:])
    elif _a.startswith('DTAB:'): dtab_paths_in.append(_a[5:])
    elif _a.startswith('UNWIND:'): unwind_mode_in.append(_a[7:])
    elif _a.startswith('XBANK:'): raise AssertionError('XBANK retired; use ADDRMAP')
    elif _a: vec_paths_in.append(_a)
assert len(unwind_mode_in) <= 1, 'one UNWIND mode for now'
unwind_mode = unwind_mode_in[0] if unwind_mode_in else 'off'
assert unwind_mode in ('off', 'log', 'enforce', 'resume'), 'bad UNWIND mode: ' + unwind_mode
assert len(vec_paths_in) <= 1 and len(amap_paths_in) <= 1 and len(prov_paths_in) <= 1 and len(jtab_paths_in) <= 1 and len(dtab_paths_in) <= 1, 'one spec file each for now'
vec_arg = vec_paths_in[0] if vec_paths_in else ''
banknum = int(bank[1:])
vecmap = {}
if vec_arg:
    for _vln in open(vec_arg):
        _p = _vln.split('#', 1)[0].split()
        if not _p:
            continue
        assert len(_p) >= 3, 'bad vec spec line'
        _va, _vb = int(_p[0], 16), int(_p[1])
        assert 0 <= _va <= 0xFFFF and _vb in (0, 1, 2, 3, 4, 5, 6, 7), 'bad vec header'
        vecmap.setdefault(_va, []).extend([(_vb, int(_t, 16)) for _t in _p[2:]])
def vecfn(_va):
    return '%s_vec_%04X' % (bank, _va)
_winlo = 0xC000 if banknum == 7 else 0x8000
_winhi = 0xFFFF if banknum == 7 else 0xBFFF
amap = {}
amap_arg = amap_paths_in[0] if amap_paths_in else ''
if amap_arg:
    for _aln in open(amap_arg):
        _ap = _aln.split('#', 1)[0].split()
        if not _ap:
            continue
        assert len(_ap) == 3, 'bad addrmap spec line'
        _aa, _ab, _an = int(_ap[0], 16), int(_ap[1]), _ap[2]
        assert 0 <= _aa <= 0xFFFF and _ab in (0, 1, 2, 3, 4, 5, 6, 7), 'bad addrmap header'
        assert (_aa, _ab) not in amap, 'dup addrmap addr'
        amap[(_aa, _ab)] = _an
slots = {}
winrefs = set()
jtab_arg = jtab_paths_in[0] if jtab_paths_in else ''
if jtab_arg:
    for _jln in open(jtab_arg):
        _jp = _jln.split('#', 1)[0].split()
        if not _jp:
            continue
        assert len(_jp) == 2, 'bad jmptab spec line'
        _ja, _jb = int(_jp[0], 16), int(_jp[1], 16)
        assert 0 <= _ja <= 0xFFFF and 0 <= _jb <= 0xFFFF, 'bad jmptab header'
        assert _ja not in slots, 'dup jmptab slot'
        slots[_ja] = _jb
dtab = {}
dtab_arg = dtab_paths_in[0] if dtab_paths_in else ''
if dtab_arg:
    for _dln in open(dtab_arg):
        _dp = _dln.split('#', 1)[0].split()
        if not _dp:
            continue
        assert len(_dp) >= 4 and (len(_dp) - 3) % 2 == 0, 'bad dtab line'
        _dsb, _dss, _dtag = int(_dp[0]), int(_dp[1], 16), _dp[2]
        assert _dtag in ('D385', 'D382'), 'bad dtab tag'
        _dtg = []
        for _dqi in range(3, len(_dp), 2):
            _dtg.append((int(_dp[_dqi]), int(_dp[_dqi + 1], 16)))
        assert (_dss, _dsb) not in dtab, 'dup dtab site'
        dtab[(_dss, _dsb)] = (_dtag, _dtg)
prov = set()
prov_arg = prov_paths_in[0] if prov_paths_in else ''
if prov_arg:
    for _pln in open(prov_arg):
        _pp = _pln.split('#', 1)[0].split()
        if not _pp:
            continue
        assert len(_pp) == 2, 'bad prov spec line'
        assert _pp[1] in ('0', '1', '2', '3', '4', '5', '6', '7'), 'bad prov bank'
        prov.add((_pp[0], int(_pp[1])))
def labaddr_opt(lbl):
    t = lbl.strip()
    if t.startswith('entry_'): t = t[6:]
    elif t.startswith('L'): t = t[1:]
    else: return None
    if len(t) != 4: return None
    if not all(c in HEX for c in t): return None
    return int(t, 16)
def xresolve(lbl, allow_win=False):
    a = labaddr_opt(lbl)
    if a is None: return None
    if a in slots: a = slots[a]
    if allow_win and 0x8000 <= a < 0xC000:
        # Window addr: the live window bank can differ from the static bank
        # (functions switch MMC mid-body, e.g. NG LBF98 via LC02A), so always
        # dispatch on the runtime swbank. Covers single- and multi-provider.
        hits = [(b, n) for ((aa, b), n) in amap.items() if aa == a]
        if not hits: return None
        winrefs.add(a)
        return ('win', a)
    if (a, banknum) in amap: return None
    if banknum != 7 and 0x8000 <= a < 0xC000 and (a, banknum) not in amap:
        return None
    hits = [(b, n) for ((aa, b), n) in amap.items() if aa == a]
    if not hits: return None
    if len(hits)>1:
        pref=[h for h in hits if h[1].startswith('entry_')]
        if len(pref)==1:
            return pref[0]
    if allow_win and banknum == 7 and 0x8000 <= a < 0xC000 and len(hits) > 1 and all(b != 7 for (b, n) in hits):
        winrefs.add(a)
        return ('win', a)
    assert len(hits) == 1, 'ambiguous addrmap addr: ' + lbl
    return hits[0]
    return hits[0]
KILGAP = set(['$02','$12','$22','$32','$42','$52','$62','$72','$92','$B2','$D2','$F2','$27'])
DOPGAP = set(['$14','$34'])
DOP2GAP = set(['$80','$82','$89','$C2','$E2'])
IMP2GAP = set(['$1A','$3A','$5A','$7A','$DA','$FA'])
DOPZPGAP = set(['$04','$44','$64'])
DOPZXGAP = set(['$14','$34','$54','$74','$D4','$F4'])
DOPIGAP = set(['$80','$82','$89','$C2','$E2'])
SBCBGAP = set(['$EB'])
TOPABSGAP = set(['$0C'])
TOPIXGAP = set(['$1C','$3C','$5C','$7C','$DC','$FC'])
_GAPCYC = {'imp':2,'dopzp':3,'dopzx':4,'dopi':2,'top':4,'topx':4}
TRAMPOLINE_TAILCALLS = set([(7, 0xC5BB), (0, 0x9E7E)]) # L9E7E eats return via PLA/PLA + JMP-ind: noreturn consuming trampoline like C5BB
# C5BB data-return sites: (lift banknum, JSR site) -> continuation C symbol.
# Caller pushes a 2-byte data address, JSRs the consuming trampoline; the
# target subtree RTSes to the data address (ROM stack), so the lift must
# continue there (not noreturn-tailcall). b3 $81BC pushes data for $81E4
# (LDX#0, JMP DD2A - the slot-0 installer).
TRAMPOLINE_DATARET = {(3, 0x81C7): 'b3_entry_81E4'}
# D4DD stair-mount unwind (bank7 D4DD: STA 03D8/PLA x4/JSR C183/RTS). HW pops the
# two outstanding JSR rets (8782->D428, LD450->D470) plus two below, then RTS
# lands 3 levels above 8782, skipping the crouch-store. Lift emulates via
# S-mismatch early-return at the two outstanding JSR sites; D4DD models the
# final RTS pop with an extra S+=2 (total S+=6: PLA x4 + RTS).
# D109 take unwind (D11B PLA PLA RTS): HW pops CFA7 ret and RTS-lands in NMI chain,
# skipping CFAA tail incl STA 2C=2, so 2C=0A survives to take+1 NMI which dispatches
# D075 (clears 51, sets 8F). Lift C-returned into CFA7, double-popped, ran the
# spurious tail (2C 0A->02, park). Proven: tracer runs E789-CFF8-C578 only on D075
# frames, never on take frames. Same S-mismatch mechanism as D4DD.
UNWIND_S_CHECK = {"b7_entry_D428", "b7_entry_D470", "b7_entry_D136", "b7_entry_D15B"}
# All cross-function `F(); return;` emissions below are noreturn continuations
# by construction (6502 JMP / branch-to-entry / consuming-trampoline tailcall).
# Force real tail calls so the C stack stays flat: plain `F(); return;` relies
# on the backend TCO heuristic, which clang declines on this TU (verified:
# bank-3 8062->809C stays a plain call at -O1 and -O2, and the wasm build
# dies with stack overflow ~5000 walls in). musttail fails loudly if ever
# invalid. JSR fallthrough sites (call + continue) are deliberately untouched.
def _tail(callee):
    return '__attribute__((musttail)) return %s();' % callee  # consuming trampolines: PLA/PLA eats return as data ptr + JMP-ind; every jsr to one is a noreturn tailcall
# TWEAK-FLAGS: (bank, pc) of redux-tuned immediates -> (op, runtime global, base value).
# E1A2/EEF4 are LDA #imm (operands E1A3/EEF5); E3D7 is LDX #imm (operand E3D8).
TWEAK_IMM = {(7, 0xE1A2): ('lda', 'tw_knock', '0x01'), (7, 0xEEF4): ('lda', 'tw_drift', '0x00'), (7, 0xE3D7): ('ldx', 'tw_wrap', '0x10')}
def _gapkind(vals):
    _v = [v.upper() for v in vals]
    if len(_v) == 1 and _v[0] in KILGAP: return 'kil'
    if len(_v) == 1 and _v[0] in DOPGAP: return 'dop'
    if len(_v) == 1 and _v[0] in DOP2GAP: return 'dop2'
    if len(_v) == 1 and _v[0] in IMP2GAP: return 'imp'
    if len(_v) == 2 and _v[0] in DOPZPGAP: return 'dopzp'
    if len(_v) == 2 and _v[0] in DOPZXGAP: return 'dopzx'
    if len(_v) == 2 and _v[0] in DOPIGAP: return 'dopi'
    if len(_v) == 2 and _v[0] in SBCBGAP: return 'sbcb'
    if len(_v) == 3 and _v[0] in TOPABSGAP: return 'top'
    if len(_v) == 3 and _v[0] in TOPIXGAP: return 'topx'
    return 'bad'
def vectgt(_vb, _t):
    if _winlo <= _t <= _winhi:
        _hit = amap.get((_t, banknum))
        if _hit is not None:
            return '%s_%s' % (bank, _hit)
        return '%s_L%04X' % (bank, _t)
    _hit = amap.get((_t, _vb))
    if _hit is not None:
        return 'b%d_%s' % (_vb, _hit)
    return 'b%d_L%04X' % (_vb, _t)

lines = open(asm_path).read().split(chr(10))
src_order = []
all_labels = set()
self_tgt = set()
refd = set()
vecsites = set()
xcross = set()
pre_cur = None
_kpcur = None
for _rkil in lines:
    _ks = _rkil.strip()
    if _ks.startswith('; gap'):
        _kgv = [_v.upper() for _v in _ks.split()[3:]]
        if _gapkind(_kgv) == 'kil':
            assert _kpcur is not None, 'kil gap outside entry'
            _kn0 = '%s_KIL' % _kpcur
            assert _kn0 not in kilset, 'two KIL gaps in entry ' + _kpcur
            kilset.add(_kn0)
        continue
    _kl = _rkil.split(';')[0]
    if not _kl.strip(): continue
    _kt = _kl.strip()
    if _rkil and _rkil[0] != ' ' and _rkil[0] != chr(9) and ':' in _kt:
        _knm = _kt.split(':', 1)[0].strip()
        if _knm in entries: _kpcur = _knm
for raw2 in lines:
    ln2 = raw2.split(';')[0]
    if not ln2.strip():
        continue
    s2 = ln2.strip()
    if ln2[0] != ' ' and ln2[0] != chr(9) and ':' in s2:
        nm, rr = s2.split(':', 1)
        nm = nm.strip()
        all_labels.add(nm)
        if nm in entries:
            pre_cur = nm
            if nm not in src_order:
                src_order.append(nm)
        s2 = rr.strip()
        if not s2:
            continue
    p2 = s2.split(None, 1)
    if len(p2) == 2 and p2[0] == 'jmp' and p2[1].strip().startswith('('):
        _vi = p2[1].strip()
        assert _vi.endswith(')'), 'bad jmp indirect: ' + _vi
        vecsites.add(int(base_of(_vi[1:-1].strip()), 16))
    elif len(p2) == 2 and (p2[0] in BR or p2[0] in ('jsr', 'jmp')):
        if len(p2) == 2 and p2[0] in BR or (len(p2) == 2 and p2[0] == 'jmp'):
            refd.add(p2[1].strip())
        _xr = xresolve(p2[1].strip(), allow_win=(p2[0] in ('jsr', 'jmp')))
        if _xr is not None:
            if _xr[0] == 'win':
                for ((aa, b), n) in amap.items():
                    if aa == _xr[1]:
                        xcross.add((b, n))
            else:
                xcross.add(_xr)
        if p2[1].strip() == pre_cur and pre_cur is not None:
            self_tgt.add(pre_cur)
out = []
out.append('#include "runtime.h"')
for e in entries:
    out.append('static void %s_%s(void);' % (bank, e))
for e in sorted(stubset - set(entries)):
    _xse = xresolve(e, allow_win=True)
    if _xse is None or (_xse[0] == 'win'):
        if _xse is None:
            out.append('static void %s_%s(void);' % (bank, e))
for _kn3 in sorted(kilset):
    out.append('static void %s_%s(void);' % (bank, _kn3))
for (_tb, _tn) in sorted(xcross):
    out.append('static void b%d_%s(void);' % (_tb, _tn))
for _wa in sorted(winrefs):
    out.append('static void win_L%04X(void);' % _wa)
for _va in sorted(vecsites):
    assert _va in vecmap, 'vec site without targets: %04X' % _va
    out.append('static void %s(void);' % vecfn(_va))
_vtdecl = set()
for _va in sorted(vecsites):
    for (_vb, _t) in vecmap[_va]:
        _vtdecl.add(vectgt(_vb, _t))
for _dkey in sorted(dtab):
    _dss, _dsb = _dkey
    if _dsb != banknum:
        continue
    for (_dtb, _dt) in dtab[_dkey][1]:
        _vtdecl.add(vectgt(_dtb, _dt))
for _n in sorted(_vtdecl):
    out.append('static void %s(void);' % _n)
cur = None
found = set()
_dop_skip = False
_dop2_skip = False
_dead = False
last_op = None
cur_addr = None
fn_sites = []
_dtab_armed = False
_dtab_gap_site = None
_dtab_gap_words = []
dtab_consumed = {}
for raw in lines:
    _rs = raw.strip()
    _ln0 = raw.split(';')[0]
    if _dead:
        if not _ln0.strip(): continue
        _st0 = _ln0.strip()
        if raw[0] != ' ' and raw[0] != chr(9) and ':' in _st0:
            _dnm = _st0.split(':', 1)[0].strip()
            if _dnm in entries:
                _dead = False
            else:
                assert _dnm not in refd, 'refd label in dead KIL tail: ' + _dnm
                continue
        else:
            continue
    if _dop2_skip:
        _dop2_skip = False
        _r2 = raw.strip()
        if _r2.startswith('; gap'):
            _dt = _r2.split()
            assert len(_dt) == 4 and _dt[2] == '1', 'dop2 operand not 1-byte gap: ' + raw.strip()
            cur_addr += 1
            continue
        _d2 = raw.split(';')[0].strip()
        _hadlab = False
        if raw and raw[0] not in (' ', chr(9)) and ':' in _d2:
            _dlab2, _drest2 = [x.strip() for x in _d2.split(':', 1)]
            assert _dlab2 not in entries, 'entry label as dop2 operand: ' + _dlab2
            if _dlab2 in refd:
                out.append('%s_%s:;' % (bank, _dlab2))
            _d2 = _drest2
            _hadlab = True
        if not _d2:
            if _hadlab:
                cur_addr += 1
                continue
            _dop2_skip = True
            continue
        _dp2 = _d2.split(None, 1)
        if len(_dp2) == 1 and _dp2[0] in ('tax','tay','txa','tya','tsx','txs','inx','dex','iny','dey','pha','php','pla','plp','clc','sec','cli','sei','cld','sed','clv','nop'):
            cur_addr += 1
            continue
        out.append('{ __builtin_trap(); return; }')
        last_op = 'jmp'
        cur_addr += 1
        _dead = True
        continue
    if _dop_skip:
        assert raw.strip(), 'dop operand missing (blank line)'
        _dln = raw.split(';')[0]
        _ds0 = _dln.strip()
        if raw[0] != ' ' and raw[0] != chr(9) and ':' in _ds0:
            _dlab, _drest = [x.strip() for x in _ds0.split(':', 1)]
            assert _dlab not in entries, 'entry label as dop operand: ' + _dlab
            if _dlab in refd:
                out.append('%s_%s:;' % (bank, _dlab))
            _ds0 = _drest
        assert _ds0, 'dop operand missing after label'
        _dp = _ds0.split(None, 1)
        assert len(_dp) == 1, 'dop operand not implied: ' + _ds0
        assert _dp[0] in ('tax','tay','txa','tya','tsx','txs','inx','dex','iny','dey','pha','php','pla','plp','clc','sec','cli','sei','cld','sed','clv','nop'), 'bad dop operand: ' + _ds0
        cur_addr += 1
        _dop_skip = False
        continue
    if _rs.startswith('; gap'):
        assert cur_addr is not None, 'gap before any address'
        assert not _dop_skip, 'gap inside dop fuse'
        _gtoks = _rs.split()
        _gn = int(_gtoks[2])
        _gvals = [_v.upper() for _v in _gtoks[3:]]
        assert len(_gvals) == _gn, 'gap count/value mismatch: ' + _rs
        _gk = _gapkind(_gvals)
        if _gk == 'kil':
            _kn2 = '%s_KIL' % cur
            assert _kn2 in kilset, 'kil stub not predeclared: ' + _kn2
            out.append('{ ' + _tail('%s_%s' % (bank, _kn2)) + ' }')
            last_op = 'jmp'
            cur_addr += _gn
            _dead = True
            continue
        elif _gk == 'dop':
            assert _gvals[0] in ('$14', '$34'), 'unsupported DOP: ' + _rs
            out.append('cycles += 4;')
            cur_addr += _gn
            _dop_skip = True
            last_op = 'nop'
            continue
        elif last_op in ('jmp', 'rts', 'rti'):
            if _dtab_armed and _dtab_gap_site is not None:
                for _dgvi in range(0, len(_gvals) - 1, 2):
                    _dtab_gap_words.append(int(_gvals[_dgvi + 1][1:] + _gvals[_dgvi][1:], 16))
            cur_addr += _gn
            continue
        elif _gk == 'dop2':
            assert not _dop_skip and not _dop2_skip, 'gap inside dop fuse'
            out.append('cycles += 2;')
            cur_addr += _gn
            _dop2_skip = True
            last_op = 'nop'
            continue
        elif _gk in _GAPCYC:
            out.append('cycles += %d;' % _GAPCYC[_gk])
            cur_addr += _gn
            last_op = 'nop'
            continue
        elif _gk == 'sbcb':
            out.append('{ uint8_t _m = 0x%s; uint16_t _r = (uint16_t)A - _m - ((P & 1) ? 0 : 1); uint8_t _R = (uint8_t)_r; P = (uint8_t)((P & 0x3C) | ((_R == 0) ? 0x02 : 0) | (_R & 0x80) | ((_r & 0x100) ? 0 : 0x01) | ((((A ^ _m) & (A ^ _R)) & 0x80) ? 0x40 : 0)); A = _R; }' % _gvals[1][1:])
            out.append('cycles += 2;')
            cur_addr += _gn
            last_op = 'nop'
            continue
        else:
            print('UNHANDLED_GAP %s %s %04X %s' % (bank, cur, cur_addr, _rs))
            out.append('{ __builtin_trap(); return; }')
            last_op = 'jmp'
            cur_addr += _gn
            _dead = True
            continue
    ln = raw.split(';')[0]
    if not ln.strip():
        continue
    s = ln.strip()
    if _dtab_armed and not _rs.startswith('; gap'):
        dtab_consumed[_dtab_gap_site] = list(_dtab_gap_words)
        _dtab_armed = False
        _dtab_gap_site = None
        _dtab_gap_words = []
    if ln[0] != ' ' and ln[0] != chr(9) and ':' in s:
        name, rest = s.split(':', 1)
        name = name.strip()
        try:
            cur_addr = labnum(name)
        except AssertionError:
            cur_addr = None
        if name in entries:
            if cur is not None:
                if last_op not in ('rts', 'rti', 'jmp'):
                    assert cur != src_order[-1], 'unterminated entry: ' + cur
                    nx = src_order[src_order.index(cur) + 1]
                    if fn_sites and unwind_mode == 'resume' and last_op == 'jsr':
                        out[fn_sites[-1]] = out[fn_sites[-1]].replace('/*UW_NEXT*/', '%s_%s' % (bank, nx))
                    fn_sites = []
                    out.append('%s_%s();' % (bank, nx))
                    out.append('return;')
                out.append('}')
            _dead = False
            last_op = None
            out.append('static void __attribute__((used)) %s_%s(void) {' % (bank, name))
            if name in self_tgt:
                out.append('%s_%s_top:;' % (bank, name))
            try:
                _npc_entry = labnum(name)
            except AssertionError:
                _npc_entry = None
            if _npc_entry is not None:
                out.append('nmi_pc = 0x%04X;' % _npc_entry)
            out.append('nmi_poll("%s_%s");' % (bank, name))
            cur = name
            fn_sites = []
            found.add(name)
        else:
            assert cur is not None, 'label outside entry: ' + s
            if name in refd:
                out.append('%s_%s:;' % (bank, name))
        s = rest.strip()
        if not s:
            continue
    assert cur is not None, 'code outside entry: ' + s
    if _dtab_armed:
        dtab_consumed[_dtab_gap_site] = list(_dtab_gap_words)
        _dtab_armed = False
        _dtab_gap_site = None
        _dtab_gap_words = []
    parts = s.split(None, 1)
    last_op = parts[0]
    op = parts[0]
    arg = parts[1].strip() if len(parts) > 1 else ''
    _cls = cyc_pre(op, arg)
    _body0 = len(out)
    if op == 'ldx' and arg.startswith('#'):
        _tw = TWEAK_IMM.get((banknum, cur_addr if cur_addr is not None else -1))
        if _tw is not None and _tw[0] == 'ldx':
            assert imm_of(arg) == _tw[2], 'tweak base drift'
            out.append('X = %s; setZN(X);' % _tw[1])
        else:
            out.append('X = %s; setZN(X);' % imm_of(arg))
    elif op == 'ldx':
        out.append('X = %s; setZN(X);' % rd_of(arg))
    elif op == 'ldy' and arg.startswith('#'):
        out.append('Y = %s; setZN(Y);' % imm_of(arg))
    elif op == 'ldy':
        out.append('Y = %s; setZN(Y);' % rd_of(arg))
    elif op == 'lda' and arg.startswith('#'):
        _tw = TWEAK_IMM.get((banknum, cur_addr if cur_addr is not None else -1))
        if _tw is not None and _tw[0] == 'lda':
            assert imm_of(arg) == _tw[2], 'tweak base drift'
            out.append('A = %s; setZN(A);' % _tw[1])
        else:
            out.append('A = %s; setZN(A);' % imm_of(arg))
    elif op == 'lda':
        out.append('A = %s; setZN(A);' % rd_of(arg))
    elif op == 'inx':
        out.append('X = (uint8_t)(X + 1); setZN(X);')
    elif op == 'dex':
        out.append('X = (uint8_t)(X - 1); setZN(X);')
    elif op == 'iny':
        out.append('Y = (uint8_t)(Y + 1); setZN(Y);')
    elif op == 'dey':
        out.append('Y = (uint8_t)(Y - 1); setZN(Y);')
    elif op == 'tax':
        out.append('X = A; setZN(X);')
    elif op == 'txa':
        out.append('A = X; setZN(A);')
    elif op == 'tay':
        out.append('Y = A; setZN(Y);')
    elif op == 'tya':
        out.append('A = Y; setZN(A);')
    elif op == 'tsx':
        out.append('X = S; setZN(X);')
    elif op == 'txs':
        out.append('S = X;')
    elif op == 'pha':
        out.append('stk[S] = A; S = (uint8_t)(S - 1);')
    elif op == 'plp':
        out.append('S = (uint8_t)(S + 1); P = (uint8_t)(stk[S] | 0x30);')
    elif op == 'php':
        out.append('stk[S] = (uint8_t)(P | 0x30); S = (uint8_t)(S - 1);')
    elif op == 'pla':
        out.append('S = (uint8_t)(S + 1); A = stk[S]; setZN(A);')
    elif op == 'sec':
        out.append('P = (uint8_t)(P | 0x01);')
    elif op == 'clc':
        out.append('P = (uint8_t)(P & 0xFE);')
    elif op == 'sei':
        out.append('P = (uint8_t)(P | 0x04);')
    elif op == 'cli':
        out.append('P = (uint8_t)(P & 0xFB);')
    elif op == 'cld':
        out.append('P = (uint8_t)(P & 0xF7);')
    elif op == 'sed':
        out.append('P = (uint8_t)(P | 0x08);')
    elif op == 'clv':
        out.append('P = (uint8_t)(P & 0xBF);')
    elif op == 'stx':
        out.append(wr_of(arg, 'X'))
    elif op == 'sty':
        out.append(wr_of(arg, 'Y'))
    elif op == 'sta':
        out.append(wr_of(arg, 'A'))
    elif op == 'and':
        out.append('{ uint8_t _m = %s; A = (uint8_t)(A & _m); setZN(A); }' % (imm_of(arg) if arg.startswith('#') else rd_of(arg)))
    elif op == 'alr' and arg.startswith('#'):
        out.append('{ uint8_t _m = %s; uint8_t _t = (uint8_t)(A & _m); P = (uint8_t)((P & 0xFE) | (_t & 1)); A = (uint8_t)(_t >> 1); setZN(A); }' % imm_of(arg))
    elif op == 'eor':
        out.append('{ uint8_t _m = %s; A = (uint8_t)(A ^ _m); setZN(A); }' % (imm_of(arg) if arg.startswith('#') else rd_of(arg)))
    elif op == 'ora':
        out.append('{ uint8_t _m = %s; A = (uint8_t)(A | _m); setZN(A); }' % (imm_of(arg) if arg.startswith('#') else rd_of(arg)))
    elif op == 'rol' and arg == 'a':
        out.append('{ uint8_t _c = (uint8_t)(P & 1); P = (uint8_t)((P & 0xFE) | (A >> 7)); A = (uint8_t)((A << 1) | _c); setZN(A); }')
    elif op == 'ror' and arg == 'a':
        out.append('{ uint8_t _c = (uint8_t)((P & 1) << 7); P = (uint8_t)((P & 0xFE) | (A & 1)); A = (uint8_t)(_c | (A >> 1)); setZN(A); }')
    elif op == 'rol':
        out.append('{ uint8_t _v = %s; uint8_t _c = (uint8_t)(P & 1); P = (uint8_t)((P & 0xFE) | (_v >> 7)); _v = (uint8_t)((_v << 1) | _c); %s setZN(_v); }' % (rd_of(arg), wr_of(arg, '_v')))
    elif op == 'ror':
        out.append('{ uint8_t _v = %s; uint8_t _c = (uint8_t)((P & 1) << 7); P = (uint8_t)((P & 0xFE) | (_v & 1)); _v = (uint8_t)(_c | (_v >> 1)); %s setZN(_v); }' % (rd_of(arg), wr_of(arg, '_v')))
    elif op == 'asl' and arg == 'a':
        out.append('P = (uint8_t)((P & 0x7C) | ((A & 0x80) ? 1 : 0)); A = (uint8_t)(A << 1); setZN(A);')
    elif op == 'lsr' and arg == 'a':
        out.append('P = (uint8_t)((P & 0x7C) | (A & 1)); A = (uint8_t)(A >> 1); setZN(A);')
    elif op == 'asl':
        out.append('{ uint8_t _v = %s; P = (uint8_t)((P & 0xFE) | (_v >> 7)); _v = (uint8_t)(_v << 1); %s setZN(_v); }' % (rd_of(arg), wr_of(arg, '_v')))
    elif op == 'lsr':
        out.append('{ uint8_t _v = %s; P = (uint8_t)((P & 0xFE) | (_v & 1)); _v = (uint8_t)(_v >> 1); %s setZN(_v); }' % (rd_of(arg), wr_of(arg, '_v')))
    elif op == 'dec':
        out.append('{ uint8_t _v = (uint8_t)(%s - 1); %s setZN(_v); }' % (rd_of(arg), wr_of(arg, '_v')))
    elif op == 'inc':
        out.append('{ uint8_t _v = (uint8_t)(%s + 1); %s setZN(_v); }' % (rd_of(arg), wr_of(arg, '_v')))
    elif op == 'bit':
        out.append('{ uint8_t _m = %s; P = (uint8_t)((P & 0x3D) | (_m & 0xC0) | (((A & _m) == 0) ? 0x02 : 0)); }' % rd_of(arg))
    elif op == 'adc':
        out.append('{ uint8_t _m = %s; uint16_t _r = (uint16_t)A + _m + (P & 1); uint8_t _R = (uint8_t)_r; P = (uint8_t)((P & 0x3C) | (_R == 0 ? 0x02 : 0) | (_R & 0x80) | ((_r & 0x100) ? 0x01 : 0) | ((((A ^ _R) & (_m ^ _R)) & 0x80) ? 0x40 : 0)); A = _R; }' % (imm_of(arg) if arg.startswith('#') else rd_of(arg)))
    elif op == 'sbc':
        out.append('{ uint8_t _m = %s; uint16_t _r = (uint16_t)A - _m - ((P & 1) ? 0 : 1); uint8_t _R = (uint8_t)_r; P = (uint8_t)((P & 0x3C) | (_R == 0 ? 0x02 : 0) | (_R & 0x80) | ((_r & 0x100) ? 0 : 0x01) | ((((A ^ _m) & (A ^ _R)) & 0x80) ? 0x40 : 0)); A = _R; }' % (imm_of(arg) if arg.startswith('#') else rd_of(arg)))
    elif op == 'cmp':
        out.append('{ uint8_t _m = %s; uint8_t _r = (uint8_t)(A - _m); P = (uint8_t)((P & 0x7C) | (A >= _m ? 1 : 0) | (_r == 0 ? 2 : 0) | (_r & 0x80)); }' % (imm_of(arg) if arg.startswith('#') else rd_of(arg)))
    elif op == 'cpx':
        out.append('{ uint8_t _m = %s; uint8_t _r = (uint8_t)(X - _m); P = (uint8_t)((P & 0x7C) | (X >= _m ? 1 : 0) | (_r == 0 ? 2 : 0) | (_r & 0x80)); }' % (imm_of(arg) if arg.startswith('#') else rd_of(arg)))
    elif op == 'cpy':
        out.append('{ uint8_t _m = %s; uint8_t _r = (uint8_t)(Y - _m); P = (uint8_t)((P & 0x7C) | (Y >= _m ? 1 : 0) | (_r == 0 ? 2 : 0) | (_r & 0x80)); }' % (imm_of(arg) if arg.startswith('#') else rd_of(arg)))
    elif op == 'slo':
        out.append('{ uint8_t _v = %s; P = (uint8_t)((P & 0xFE) | (_v >> 7)); _v = (uint8_t)(_v << 1); %s A = (uint8_t)(A | _v); setZN(A); }' % (rd_of(arg), wr_of(arg, '_v')))
    elif op == 'rla':
        out.append('{ uint8_t _v = %s; uint8_t _c = (uint8_t)(P & 1); P = (uint8_t)((P & 0xFE) | (_v >> 7)); _v = (uint8_t)((_v << 1) | _c); %s A = (uint8_t)(A & _v); setZN(A); }' % (rd_of(arg), wr_of(arg, '_v')))
    elif op == 'sre':
        out.append('{ uint8_t _v = %s; P = (uint8_t)((P & 0xFE) | (_v & 1)); _v = (uint8_t)(_v >> 1); %s A = (uint8_t)(A ^ _v); setZN(A); }' % (rd_of(arg), wr_of(arg, '_v')))
    elif op == 'rra':
        out.append('{ uint8_t _v = %s; uint8_t _rc = (uint8_t)(P & 1); P = (uint8_t)((P & 0xFE) | (_v & 1)); _v = (uint8_t)((_rc << 7) | (_v >> 1)); %s uint16_t _r = (uint16_t)A + _v + (P & 1); uint8_t _R = (uint8_t)_r; P = (uint8_t)((P & 0x3C) | (_R == 0 ? 0x02 : 0) | (_R & 0x80) | ((_r & 0x100) ? 0x01 : 0) | ((((A ^ _R) & (_v ^ _R)) & 0x80) ? 0x40 : 0)); A = _R; }' % (rd_of(arg), wr_of(arg, '_v')))
    elif op == 'dcp':
        out.append('{ uint8_t _v = (uint8_t)(%s - 1); %s uint8_t _m = _v; uint8_t _r = (uint8_t)(A - _m); P = (uint8_t)((P & 0x7C) | (A >= _m ? 1 : 0) | (_r == 0 ? 2 : 0) | (_r & 0x80)); }' % (rd_of(arg), wr_of(arg, '_v')))
    elif op in ('isc', 'isb'):
        out.append('{ uint8_t _v = (uint8_t)(%s + 1); %s uint8_t _m = _v; uint16_t _r = (uint16_t)A - _m - ((P & 1) ? 0 : 1); uint8_t _R = (uint8_t)_r; P = (uint8_t)((P & 0x3C) | (_R == 0 ? 0x02 : 0) | (_R & 0x80) | ((_r & 0x100) ? 0 : 0x01) | ((((A ^ _m) & (A ^ _R)) & 0x80) ? 0x40 : 0)); A = _R; }' % (rd_of(arg), wr_of(arg, '_v')))
    elif op == 'sax':
        out.append(wr_of(arg, '(uint8_t)(A & X)'))
    elif op == 'lax':
        out.append('A = X = %s; setZN(A);' % (imm_of(arg) if arg.startswith('#') else rd_of(arg)))
    elif op in ('axs', 'sbx'):
        out.append('{ uint8_t _t = (uint8_t)(A & X); uint8_t _r = (uint8_t)(_t - %s); P = (uint8_t)((P & 0x7C) | (_t >= %s ? 1 : 0) | (_r == 0 ? 2 : 0) | (_r & 0x80)); X = _r; }' % (imm_of(arg), imm_of(arg)))
    elif op == 'las':
        out.append('{ uint8_t _m = %s; S = (uint8_t)(S & _m); A = X = S; setZN(A); }' % rd_of(arg))
    elif op in ('shx', 'shy'):
        # UNSTABLE-bus store, emulator-standard formula (Mesen):
        # M = REG & ((H+1) & 0xFF), H = operand high byte. No flags.
        _shb = arg.strip()
        _shl = _shb.lower()
        _shs = _shb[:-2].strip() if (_shl.endswith(',x') or _shl.endswith(',y')) else _shb
        assert not _shs.startswith('('), 'unstable indirect unsupported: ' + arg
        _shn = num_of_expr(_shs)
        assert _shn is not None, 'unstable addr not numeric: ' + arg
        _shm = ((_shn >> 8) + 1) & 0xFF
        out.append(wr_of(arg, '((uint8_t)(%s & 0x%02X))' % ('X' if op == 'shx' else 'Y', _shm)))
    elif op in BR:
        cond = BR[op]
        _tgt = num_of_expr(arg)
        _px = 0
        if cur_addr is not None and _tgt is not None:
            _px = 1 if ((cur_addr + 2) & 0xFF00) != (_tgt & 0xFF00) else 0  # HW compares (PC+2) page, not opcode page (branch at XXFF)
        out.append('cycles += 2;')
        _tcyc = 'cycles += %d;' % (1 + _px)
        _xr = xresolve(arg)
        if _xr is not None:
            out.append(('if (%s) { %s ' + _tail('b%d_%s' % (_xr[0], _xr[1])) + ' }') % (cond, _tcyc))
        elif arg == cur:
            try:
                _npc_branch_top = labnum(cur)
            except AssertionError:
                _npc_branch_top = None
            if _npc_branch_top is not None:
                out.append('nmi_pc = 0x%04X;' % _npc_branch_top)
            out.append('if (%s) { %s nmi_poll("%s_%s"); goto %s_%s_top; }' % (cond, _tcyc, bank, cur, bank, cur))
        elif arg in entries or arg in stubset:
            out.append(('if (%s) { %s ' + _tail('%s_%s' % (bank, arg)) + ' }') % (cond, _tcyc))
        else:
            assert arg in all_labels, 'branch target outside lifted regions: ' + arg
            try:
                _npc_branch_label = labnum(arg)
            except AssertionError:
                _npc_branch_label = None
            if _npc_branch_label is not None:
                out.append('nmi_pc = 0x%04X;' % _npc_branch_label)
            out.append('if (%s) { %s nmi_poll("%s_%s"); goto %s_%s; }' % (cond, _tcyc, bank, cur, bank, arg))
    elif op == 'jsr':
        assert arg and arg[0] not in ('$', '#'), 'jsr needs a label target: ' + arg
        _xr = xresolve(arg, allow_win=True)
        if _xr is not None:
            if _xr[0] == 'win':
                _callee = 'win_L%04X' % _xr[1]
            else:
                _callee = 'b%d_%s' % (_xr[0], _xr[1])
        else:
            _callee = '%s_%s' % (bank, arg)
        _caller = '%s_%s' % (bank, cur)
        _a0 = labaddr_opt(arg)
        if _a0 in (0xD385, 0xD382) and cur_addr is not None:
            _dkey = (cur_addr, banknum)
            assert _dkey in dtab, 'dtab site without targets: %04X' % cur_addr
            _dtag, _dtgts = dtab[_dkey]
            out.append('nmi_poll("%s");' % _caller)
            out.append('cycles += 6;')
            if _dtag == 'D382':
                out.append('{ uint8_t _i = RD(0x073D);')
            else:
                out.append('{ uint8_t _i = A;')
            out.append('uint16_t _t = (uint16_t)(RD((uint16_t)(0x%04X + (uint16_t)_i * 2)) | ((uint16_t)RD((uint16_t)(0x%04X + (uint16_t)_i * 2)) << 8));' % (cur_addr + 3, cur_addr + 4))
            out.append('nmi_pc = _t;')
            out.append('switch (_t) {')
            for (_dtb, _dt) in _dtgts:
                out.append(('case 0x%04X: ' + _tail(vectgt(_dtb, _dt))) % _dt)
            out.append('default: __builtin_trap();')
            out.append('} }')
            out.append('nmi_poll("%s");' % _caller)
            last_op = 'jmp'
            _dtab_armed = True
            _dtab_gap_site = _dkey
            _dtab_gap_words = []
            cur_addr += 3
            continue
        _jsrcyc = 'cycles += 9; /* SLOT-JSR: JSR6+JMP3 */' if (_a0 is not None and _a0 in slots and _xr is not None) else 'cycles += 6;'
        # HW: 6502 JSR pushes PCH then PCL of (PC+2). Wrap-safe two pushes.
        try:
            _ret = (cur_addr + 2) & 0xFFFF if cur_addr is not None else None
        except AssertionError:
            _ret = None
        if _ret is not None:
            _jsrpush = ['stk[S] = 0x%02X; S = (uint8_t)(S - 1);' % ((_ret >> 8) & 0xFF), 'stk[S] = 0x%02X; S = (uint8_t)(S - 1);' % (_ret & 0xFF)]
        else:
            _jsrpush = ['S = (uint8_t)(S - 2);']

        # Data-return trampoline site (TRAMPOLINE_DATARET): regular call
        # (the target subtree unwinds back to us in C, mirroring the ROM
        # data-return), pop the data address it consumed, tail-jump to it.
        _dret = TRAMPOLINE_DATARET.get((banknum, cur_addr)) if cur_addr is not None else None
        if _dret is not None:
            out.append('nmi_poll("%s");' % _caller)
            out.append(_jsrcyc)
            for _l in _jsrpush: out.append(_l)
            out.append(_callee + '();')
            out.append('S = (uint8_t)(S + 2);')
            out.append('__attribute__((musttail)) return %s();' % _dret)
            last_op = 'jmp'
            if cur_addr is not None:
                try:
                    cur_addr += op_len(op, arg)
                except AssertionError:
                    cur_addr = None
            continue
        # Consuming-trampoline tailcall (NG BFB3/L8312 protocol and twins in
        # banks 5/6: callee eats its return address as a data pointer via
        # PLA/PLA + JMP-ind; HW never returns to this site, and the chain's
        # final RTS pops OUR caller's return, which our caller balances with
        # its own S+=2). Push (for the PLA to eat), call, return.
        if ((7 if (_a0 is not None and _a0 >= 0xC000) else banknum), _a0) in TRAMPOLINE_TAILCALLS:
            out.append('nmi_poll("%s");' % _caller)
            out.append(_jsrcyc)
            for _l in _jsrpush: out.append(_l)
            out.append(_tail(_callee))
            last_op = 'jmp'
            if cur_addr is not None:
                try:
                    cur_addr += op_len(op, arg)
                except AssertionError:
                    cur_addr = None
            continue

        if unwind_mode == 'off':
            out.append('nmi_poll("%s");' % _caller)
            out.append(_jsrcyc)
            for _l in _jsrpush: out.append(_l)
            # UNWIND-SITE (NG 84D7 gate fix): the sound gate JSR hands control
            # to an indirect vector (JMP (F6)) whose 84D7 handler eats its
            # return address (PLA/PLA + RTS) to exit the 82CD note loop and
            # continue at OUR caller. A plain call/return would spuriously
            # execute the gate fallthrough (BPL/82DB/82E2) and voice slots.
            # NOTE: scoped to win_L837A only. A general S-mismatch check on
            # every JSR site is semantically identical for balanced callees
            # but perturbs clang TCO on this TU and overflows the wasm stack
            # (ng-skip), so it stays narrow until continuations go musttail.
            if _callee == 'win_L837A' or _callee in UNWIND_S_CHECK:
                out.append('{ uint8_t _uw_s = S; ' + _callee + '(); if (S != _uw_s) return; }')
            else:
                out.append(_callee + '();')
            out.append('S = (uint8_t)(S + 2);')
            if _caller == 'b7_entry_D4DD' and _callee == 'b7_entry_C183':
                out.append('S = (uint8_t)(S + 2); /* D4DD unwind: HW RTS pops 8723-caller ret */')
            if cur_addr is not None:
                try:
                    _npc_succ = (cur_addr + op_len(op, arg)) & 0xFFFF
                except AssertionError:
                    _npc_succ = None
                if _npc_succ is not None:
                    out.append('nmi_pc = 0x%04X;' % _npc_succ)
            out.append('nmi_poll("%s");' % _caller)
        elif unwind_mode == 'log':
            out.append('nmi_poll("%s");' % _caller)
            out.append(_jsrcyc)
            for _l in _jsrpush: out.append(_l)
            out.append('{ uint8_t _uw_s = S; ' + _callee + '(); if (S != _uw_s) fprintf(stderr, ' + chr(34) + 'UNWIND caller=%s callee=%s S=%02X want=%02X' + chr(92) + 'n' + chr(34) + ', ' + chr(34) + _caller + chr(34) + ', ' + chr(34) + _callee + chr(34) + ', S, _uw_s); }')
            out.append('S = (uint8_t)(S + 2);')
            if cur_addr is not None:
                try:
                    _npc_succ = (cur_addr + op_len(op, arg)) & 0xFFFF
                except AssertionError:
                    _npc_succ = None
                if _npc_succ is not None:
                    out.append('nmi_pc = 0x%04X;' % _npc_succ)
            out.append('nmi_poll("%s");' % _caller)
        elif unwind_mode in ('enforce', 'resume'):
            _rec = ('uw_caller = "' + _caller + '"; uw_callee = "' + _callee + '"; ') if unwind_mode == 'resume' else ''
            out.append('nmi_poll("%s");' % _caller)
            out.append(_jsrcyc)
            for _l in _jsrpush: out.append(_l)
            if unwind_mode == 'resume':
                fn_sites.append(len(out))
                out.append('{ uint8_t _uw_s = S; ' + _callee + '(); if (S != _uw_s && !uw_abort) { uw_abort = 1; ' + _rec + 'fprintf(stderr, ' + chr(34) + 'UNWIND-ESCAPE caller=%s callee=%s S=%02X want=%02X' + chr(92) + 'n' + chr(34) + ', ' + chr(34) + _caller + chr(34) + ', ' + chr(34) + _callee + chr(34) + ', S, _uw_s); } if (uw_abort && !(uw_local_fn && uw_local_fn(uw_caller, uw_callee, "/*UW_NEXT*/"))) return; }')
            else:
                out.append('{ uint8_t _uw_s = S; ' + _callee + '(); if (S != _uw_s && !uw_abort) { uw_abort = 1; ' + _rec + 'fprintf(stderr, ' + chr(34) + 'UNWIND-ESCAPE caller=%s callee=%s S=%02X want=%02X' + chr(92) + 'n' + chr(34) + ', ' + chr(34) + _caller + chr(34) + ', ' + chr(34) + _callee + chr(34) + ', S, _uw_s); } if (uw_abort) return; }')
            out.append('S = (uint8_t)(S + 2);')
            if cur_addr is not None:
                try:
                    _npc_succ = (cur_addr + op_len(op, arg)) & 0xFFFF
                except AssertionError:
                    _npc_succ = None
                if _npc_succ is not None:
                    out.append('nmi_pc = 0x%04X;' % _npc_succ)
            out.append('nmi_poll("%s");' % _caller)
    elif op == 'jmp' and arg.startswith('('):
        assert arg.endswith(')'), 'bad jmp indirect: ' + arg
        out.append('nmi_poll("%s_%s");' % (bank, cur))
        out.append('cycles += 5;')
        out.append(_tail(vecfn(int(base_of(arg[1:-1].strip()), 16))))
    elif op == 'jmp':
        assert arg and arg[0] not in ('$', '#', '('), 'jmp needs a plain label target: ' + arg
        _xr = xresolve(arg, allow_win=True)
        if _xr is not None:
            out.append('nmi_poll("%s_%s");' % (bank, cur))
            out.append('cycles += 3;')
            if _xr[0] == 'win':
                out.append(_tail('win_L%04X' % _xr[1]))
            else:
                out.append(_tail('b%d_%s' % (_xr[0], _xr[1])))
        elif arg == cur:
            out.append('nmi_poll("%s_%s");' % (bank, cur))
            out.append('cycles += 3;')
            out.append('goto %s_%s_top;' % (bank, cur))
        elif arg in entries or arg in stubset:
            out.append('nmi_poll("%s_%s");' % (bank, cur))
            out.append('cycles += 3;')
            out.append(_tail('%s_%s' % (bank, arg)))
        else:
            assert arg in all_labels, 'jmp target outside lifted regions: ' + arg
            out.append('nmi_poll("%s_%s");' % (bank, cur))
            out.append('cycles += 3;')
            out.append('goto %s_%s;' % (bank, arg))
    elif op == 'rts':
        out.append('cycles += 6;')
        out.append('return;')
    elif op == 'rti':
        out.append('cycles += 6;')
        out.append('S = (uint8_t)(S + 3);')
        out.append('return;')
    elif op == 'brk':
        out.append('cycles += 7;')
        out.append('{ __builtin_trap(); return; }')
        last_op = 'jmp'
    elif op == 'nop':
        out.append(';')
    else:
        raise AssertionError('unsupported op: ' + s)
    _body = out[_body0:]
    del out[_body0:]
    if op in LOAD_SWAP_OPS and not arg.startswith('#'):
        _fetch = [c for c in _cls if '_cycpp =' in c]
        _rest = [c for c in _cls if '_cycpp =' not in c]
        out.extend(_fetch)
        out.extend(_body)
        out.extend(_rest)
        if cur_addr is not None:
            try:
                _npc_succ = (cur_addr + op_len(op, arg)) & 0xFFFF
            except AssertionError:
                _npc_succ = None
            if _npc_succ is not None:
                out.append('nmi_pc = 0x%04X;' % _npc_succ)
        out.append('nmi_poll("%s_%s");' % (bank, cur))
    else:
        out.extend(_body)
        out.extend(_cls)
        if cur_addr is not None:
            try:
                _npc_succ = (cur_addr + op_len(op, arg)) & 0xFFFF
            except AssertionError:
                _npc_succ = None
            if _npc_succ is not None:
                out.append('nmi_pc = 0x%04X;' % _npc_succ)
        out.append('nmi_poll("%s_%s");' % (bank, cur))
    if cur_addr is not None:
        try:
            cur_addr += op_len(op, arg)
        except AssertionError:
            cur_addr = None
if cur is not None:
    if last_op not in ('rts', 'rti', 'jmp'):
        assert cur != src_order[-1], 'unterminated final entry: ' + cur
        nx = src_order[src_order.index(cur) + 1]
        if fn_sites and unwind_mode == 'resume' and last_op == 'jsr':
            out[fn_sites[-1]] = out[fn_sites[-1]].replace('/*UW_NEXT*/', '%s_%s' % (bank, nx))
        fn_sites = []
        out.append('%s_%s();' % (bank, nx))
        out.append('return;')
    out.append('}')
for st in sorted(stubset):
    if xresolve(st, allow_win=True) is None:
        out.append('static void %s_%s(void) { __builtin_trap(); }' % (bank, st))
for _kn4 in sorted(kilset):
    out.append('static void %s_%s(void) { __builtin_trap(); }' % (bank, _kn4))
for (_tb, _tn) in sorted(xcross):
    if (_tn, _tb) not in prov:
        out.append('static void b%d_%s(void) { __builtin_trap(); }' % (_tb, _tn))
_vtdef = set()
for _va in sorted(vecsites):
    for (_vb, _t) in vecmap[_va]:
        _vtdef.add(vectgt(_vb, _t))
for _dkey in sorted(dtab):
    _dss, _dsb = _dkey
    if _dsb != banknum:
        continue
    for (_dtb, _dt) in dtab[_dkey][1]:
        _vtdef.add(vectgt(_dtb, _dt))
_defined = set(['%s_%s' % (bank, _e) for _e in entries] + ['%s_%s' % (bank, _s) for _s in stubset])
for _n in sorted(_vtdef - _defined):
    _pb, _pl = int(_n[1]), _n.split('_', 1)[1]
    assert _n[0] == 'b' and _pb in (0, 1, 2, 3, 4, 5, 6, 7), 'bad vec def name: ' + _n
    if (_pl, _pb) not in prov:
        out.append('static void %s(void) { __builtin_trap(); }' % _n)
for _wa in sorted(winrefs):
    # win_ defs are emitted per bank but all banks concatenate into one TU.
    out.append('#ifndef WIN_L%04X_DEF' % _wa)
    out.append('#define WIN_L%04X_DEF 1' % _wa)
    out.append('static void win_L%04X(void) {' % _wa)
    out.append('uint8_t _wb = (uint8_t)((swbank - prg[0]) >> 14);')
    out.append('switch (_wb) {')
    for (_tbb, _tnn) in sorted((b, n) for ((aa, b), n) in amap.items() if aa == _wa):
        out.append(('case 0x%X: ' + _tail('b%d_%s' % (_tbb, _tnn))) % _tbb)
    out.append('default: __builtin_trap();')
    out.append('}')
    out.append('}')
    out.append('#endif')
for _va in sorted(vecsites):
    out.append('static void %s(void) {' % vecfn(_va))
    out.append('uint16_t _v = (uint16_t)(RD(0x%04X) | ((uint16_t)RD(0x%04X) << 8));' % (_va, (_va + 1) & 0xFFFF))
    out.append('switch (_v) {')
    _seen = set()
    for (_vb, _t) in sorted(vecmap[_va]):
        assert _t not in _seen, 'vec target value under two banks: %04X' % _t
        _seen.add(_t)
        out.append('case 0x%04X: __attribute__((musttail)) return %s(); break;' % (_t, vectgt(_vb, _t)))
    out.append('default: { printf("VECUNK %s _v=%04X wall=%llu\\n", __func__, (unsigned)_v, (unsigned long long)wall_no); __builtin_trap(); }')
    out.append('}')
    out.append('}')
for _dcs in sorted(dtab_consumed):
    print('dtab %04X bank%d: %d table words consumed' % (_dcs[0], _dcs[1], len(dtab_consumed[_dcs])))
missing = [e for e in entries if e not in found and e not in stubset]
assert not missing, 'entry labels not found: ' + ','.join(missing)
assert not _dop_skip, 'dangling dop fuse at end'
assert not _dop2_skip, 'dangling dop2 fuse at end'
open(out_path, 'w').write(chr(10).join(out) + chr(10))
print('lifted ' + entry_arg + ' -> ' + out_path)
