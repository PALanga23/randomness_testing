"""Educational, standard-library implementations of 11 NIST SP 800-22-style tests.

These are compact approximations for learning. They are not a validated NIST STS
implementation. Input is a string/iterable containing only 0 and 1.
"""
import math
from collections import Counter

ALPHA = 0.01

def _bits(s):
    if isinstance(s, str):
        s = "".join(s.split())
    else:
        s = "".join(str(x) for x in s)
    if not s or any(c not in "01" for c in s):
        raise ValueError("Bitstream must contain only 0 and 1 and cannot be empty.")
    return s

def _gammaincc(a, x):
    """Regularized upper incomplete gamma Q(a,x), Numerical Recipes algorithms."""
    if a <= 0 or x < 0:
        raise ValueError("Invalid incomplete-gamma arguments")
    if x == 0:
        return 1.0
    gln = math.lgamma(a)
    eps, tiny, itmax = 3e-14, 1e-300, 10000
    if x < a + 1:
        ap = a
        term = total = 1.0 / a
        for _ in range(itmax):
            ap += 1
            term *= x / ap
            total += term
            if abs(term) < abs(total) * eps:
                break
        p = total * math.exp(-x + a * math.log(x) - gln)
        return max(0.0, min(1.0, 1.0 - p))
    b = x + 1.0 - a
    c = 1.0 / tiny
    d = 1.0 / max(b, tiny)
    h = d
    for i in range(1, itmax + 1):
        an = -i * (i - a)
        b += 2.0
        d = an * d + b
        if abs(d) < tiny: d = tiny
        c = b + an / c
        if abs(c) < tiny: c = tiny
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break
    return max(0.0, min(1.0, math.exp(-x + a * math.log(x) - gln) * h))

def _result(name, p, details, n):
    p = max(0.0, min(1.0, float(p)))
    return {
        "name": name, "p_value": p,
        "status": "PASS" if p >= ALPHA else "FAIL",
        "alpha": ALPHA, "n": n, "details": details
    }

def _not_run(name, n, reason):
    return {"name": name, "p_value": None, "status": "NOT RUN",
            "alpha": ALPHA, "n": n, "details": reason}

def frequency(bits):
    s = _bits(bits); n = len(s)
    if n < 100: return _not_run("Frequency (Monobit)", n, "Requires at least 100 bits.")
    total = sum(1 if b == "1" else -1 for b in s)
    sobs = abs(total) / math.sqrt(n)
    p = math.erfc(sobs / math.sqrt(2))
    return _result("Frequency (Monobit)", p, f"ones={s.count('1')}, zeros={s.count('0')}, S_obs={sobs:.6g}", n)

def runs(bits):
    s = _bits(bits); n = len(s)
    pi = s.count("1") / n
    if n < 100: return _not_run("Runs", n, "Requires at least 100 bits.")
    tau = 2 / math.sqrt(n)
    if abs(pi - 0.5) >= tau:
        return _not_run("Runs", n, f"Precondition failed: |pi-0.5|={abs(pi-.5):.6g} >= {tau:.6g}.")
    v = 1 + sum(s[i] != s[i-1] for i in range(1, n))
    denom = 2 * math.sqrt(2*n) * pi * (1-pi)
    p = math.erfc(abs(v - 2*n*pi*(1-pi)) / denom)
    return _result("Runs", p, f"runs={v}, proportion_ones={pi:.6g}", n)

def _fft_real(values):
    """In-place iterative radix-2 FFT; returns complex spectrum."""
    n = len(values)
    a = [complex(x, 0) for x in values]
    j = 0
    for i in range(1, n):
        bit = n >> 1
        while j & bit:
            j ^= bit; bit >>= 1
        j ^= bit
        if i < j: a[i], a[j] = a[j], a[i]
    length = 2
    while length <= n:
        angle = -2 * math.pi / length
        wlen = complex(math.cos(angle), math.sin(angle))
        for i in range(0, n, length):
            w = 1+0j
            for k in range(i, i + length//2):
                u, v = a[k], a[k+length//2] * w
                a[k], a[k+length//2] = u+v, u-v
                w *= wlen
        length *= 2
    return a

def dft(bits):
    s = _bits(bits); n = len(s)
    if n < 100: return _not_run("DFT Spectral", n, "Requires at least 100 bits.")
    m = 1 << (n.bit_length()-1)
    x = [1 if b == "1" else -1 for b in s[:m]]
    spectrum = _fft_real(x)
    mags = [abs(z) for z in spectrum[:m//2]]
    threshold = math.sqrt(math.log(1/0.05) * m)
    observed = sum(v < threshold for v in mags)
    expected = 0.95 * (m//2)
    variance = (m//2) * 0.95 * 0.05 / 4
    d = (observed - expected) / math.sqrt(variance)
    p = math.erfc(abs(d) / math.sqrt(2))
    return _result("DFT Spectral", p, f"FFT bits={m} (largest power of two used), peaks below threshold={observed}/{m//2}, threshold={threshold:.4g}", n)

def _berlekamp_massey(seq):
    n = len(seq); c = [0]*n; b = [0]*n
    c[0] = b[0] = 1
    L, m = 0, -1
    for N in range(n):
        d = seq[N]
        for i in range(1, L+1): d ^= c[i] & seq[N-i]
        if d:
            t = c[:]
            shift = N-m
            for j in range(n-shift):
                if b[j]: c[j+shift] ^= 1
            if L <= N//2:
                L = N+1-L; m = N; b = t
    return L

def linear_complexity(bits, block_size=500):
    s = _bits(bits); n = len(s); M = block_size
    blocks = [s[i:i+M] for i in range(0, n-M+1, M)]
    if M < 2 or len(blocks) < 2:
        return _not_run("Linear Complexity", n, f"Requires at least two complete blocks of {M} bits.")
    values = [_berlekamp_massey([int(c) for c in block]) for block in blocks]
    mean = M/2 + (9 + (-1)**(M+1))/36 - (M/3 + 2/9)/(2**M)
    # NIST seven-bin approximation, with theoretical variance scaling.
    transformed = [(-1)**M * (v - mean) + 2/9 for v in values]
    bins = [-math.inf, -2.5, -1.5, -0.5, 0.5, 1.5, 2.5, math.inf]
    probs = [0.010417, 0.03125, 0.125, 0.5, 0.25, 0.0625, 0.020833]
    counts = [sum(1 for x in transformed if bins[i] <= x < bins[i+1]) for i in range(7)]
    chi = sum((counts[i]-len(values)*probs[i])**2/(len(values)*probs[i]) for i in range(7))
    p = _gammaincc(3, chi/2)
    return _result("Linear Complexity", p, f"block_size={M}, blocks={len(values)}, mean_L={sum(values)/len(values):.3f}, expected_L≈{mean:.3f}", n)

def _pattern_counts(s, m):
    n = len(s); ext = s + s[:m-1]
    c = Counter(ext[i:i+m] for i in range(n))
    return c

def serial(bits, m=2):
    s = _bits(bits); n = len(s)
    if n < max(100, 2**m): return _not_run("Serial", n, "Insufficient bits for selected pattern length.")
    def psi(mm):
        counts = _pattern_counts(s, mm)
        return (2**mm / n) * sum(v*v for v in counts.values()) - n
    p1 = _gammaincc(2**(m-2), max(0, (psi(m)-psi(m-1))/2))
    p2 = _gammaincc(2**(m-3), max(0, (psi(m)-2*psi(m-1)+psi(m-2))/2)) if m >= 3 else None
    details = f"pattern_length={m}, psi_m={psi(m):.5g}, p1={p1:.6g}"
    if p2 is not None: details += f", p2={p2:.6g}"
    return _result("Serial", min(p1, p2) if p2 is not None else p1, details, n)

def _rank(matrix):
    a = [row[:] for row in matrix]; rows=len(a); cols=len(a[0]); r=0
    for col in range(cols):
        pivot = next((i for i in range(r, rows) if a[i][col]), None)
        if pivot is None: continue
        a[r], a[pivot] = a[pivot], a[r]
        for i in range(rows):
            if i != r and a[i][col]:
                a[i] = [x ^ y for x,y in zip(a[i],a[r])]
        r += 1
        if r == rows: break
    return r

def matrix_rank(bits, rows=32, cols=32):
    s = _bits(bits); n=len(s); size=rows*cols; count=n//size
    if count < 2: return _not_run("Random Binary Matrix", n, f"Requires at least two {rows}x{cols} matrices.")
    ranks=[]
    for k in range(count):
        chunk=s[k*size:(k+1)*size]
        mat=[[int(x) for x in chunk[i*cols:(i+1)*cols]] for i in range(rows)]
        ranks.append(_rank(mat))
    full=sum(r==min(rows,cols) for r in ranks)
    near=sum(r==min(rows,cols)-1 for r in ranks)
    other=count-full-near
    probs=[0.2888,0.5776,0.1336]
    obs=[full,near,other]
    chi=sum((o-count*p)**2/(count*p) for o,p in zip(obs,probs))
    p=_gammaincc(1,chi/2)
    return _result("Random Binary Matrix",p,f"matrices={count}, full_rank={full}, rank_minus_one={near}, lower_rank={other}",n)

def overlapping_template(bits, template="000000001", block_size=1032):
    s=_bits(bits); n=len(s); m=len(template); M=block_size
    N=n//M
    if N < 5: return _not_run("Overlapping Template",n,f"Requires at least 5 complete blocks of {M} bits.")
    counts=[]
    for k in range(N):
        block=s[k*M:(k+1)*M]
        counts.append(sum(block[i:i+m]==template for i in range(M-m+1)))
    # Educational Poisson-bin approximation; not the exact NIST five-category model.
    lam=(M-m+1)/(2**m)
    variance=max(lam,1e-12)
    chi=sum((v-lam)**2/variance for v in counts)
    p=_gammaincc(max(1,N/2),chi/2)
    return _result("Overlapping Template Matching",p,f"template={template}, block_size={M}, blocks={N}, mean_occurrences={sum(counts)/N:.4g}, expected≈{lam:.4g}",n)

def maurers_universal(bits, L=7, Q=128):
    s=_bits(bits); n=len(s)
    K=n//L-Q
    if K < 100: return _not_run("Maurer's Universal",n,f"Insufficient data: need at least Q+100 complete {L}-bit blocks.")
    table=[0]*(2**L); blocks=[int(s[i*L:(i+1)*L],2) for i in range(Q+K)]
    for i in range(Q): table[blocks[i]]=i+1
    total=0.0
    for i in range(Q,Q+K):
        word=blocks[i]; distance=(i+1)-table[word]
        total += math.log2(distance)
        table[word]=i+1
    fn=total/K
    expected={6:5.2177052,7:6.1962507,8:7.1836656,9:8.1764248,10:9.1723243,11:10.170032,12:11.168765,13:12.168070,14:13.167693,15:14.167488,16:15.167379}
    variance={6:2.954,7:3.125,8:3.238,9:3.311,10:3.356,11:3.384,12:3.401,13:3.410,14:3.416,15:3.419,16:3.421}
    if L not in expected: return _not_run("Maurer's Universal",n,"This compact implementation supports L=6 through L=16.")
    c=0.7-0.8/L+(4+32/L)*(K**(-3/L))/15
    sigma=c*math.sqrt(variance[L]/K)
    p=math.erfc(abs(fn-expected[L])/(math.sqrt(2)*sigma))
    return _result("Maurer's Universal",p,f"L={L}, initialization_blocks={Q}, test_blocks={K}, fn={fn:.6g}, expected={expected[L]:.6g}",n)

def approximate_entropy(bits, m=2):
    s=_bits(bits); n=len(s)
    if n < 100: return _not_run("Approximate Entropy",n,"Requires at least 100 bits.")
    def phi(mm):
        counts=_pattern_counts(s,mm)
        return sum((v/n)*math.log(v/n) for v in counts.values())
    apen=phi(m)-phi(m+1)
    chi=2*n*(math.log(2)-apen)
    p=_gammaincc(2**(m-1),max(0,chi/2))
    return _result("Approximate Entropy",p,f"m={m}, ApEn={apen:.6g}, chi_squared={chi:.6g}",n)

def cumulative_sums(bits):
    s=_bits(bits); n=len(s)
    if n < 100: return _not_run("Cumulative Sums",n,"Requires at least 100 bits.")
    walk=0; z=0
    for b in s:
        walk += 1 if b=="1" else -1
        z=max(z,abs(walk))
    def phi(x): return 0.5*math.erfc(-x/math.sqrt(2))
    terms1=[phi((4*k+1)*z/math.sqrt(n))-phi((4*k-1)*z/math.sqrt(n)) for k in range((-n//z+1)//4, (n//z-1)//4+1)] if z else []
    terms2=[phi((4*k+3)*z/math.sqrt(n))-phi((4*k+1)*z/math.sqrt(n)) for k in range((-n//z-3)//4, (n//z-1)//4+1)] if z else []
    p1=max(0,min(1,1-sum(terms1)))
    p2=max(0,min(1,1-sum(terms2)))
    return _result("Cumulative Sums",min(p1,p2),f"maximum_abs_cumulative_sum={z}, final_sum={walk}, forward_and_reverse p-values={p1:.6g},{p2:.6g}",n)

def random_excursions(bits):
    s=_bits(bits); n=len(s)
    walk=0; positions=[0]
    for b in s:
        walk += 1 if b=="1" else -1
        positions.append(walk)
    cycles=sum(1 for x in positions[1:] if x==0)
    if cycles < 500: return _not_run("Random Excursions",n,f"Requires at least 500 zero-return cycles; found {cycles}.")
    states=(-4,-3,-2,-1,1,2,3,4)
    pvals=[]
    for state in states:
        visits=[]
        count=0
        for x in positions[1:]:
            if x==state: count+=1
            if x==0:
                visits.append(count); count=0
        probs={1:0.5,2:0.25,3:0.125,4:0.0625,5:0.03125,0:0.03125}
        observed=Counter(visits)
        chi=sum((observed[j]-cycles*probs[j])**2/(cycles*probs[j]) for j in range(6))
        pvals.append(_gammaincc(2.5,chi/2))
    p=min(pvals)
    return _result("Random Excursions",p,f"zero-return cycles={cycles}; state p-values="+", ".join(f"{v:.4g}" for v in pvals),n)

TESTS = {
    "frequency": frequency, "frequency (monobit)": frequency, "monobit": frequency,
    "runs": runs, "runs test": runs,
    "dft": dft, "discrete fourier transform spectral test": dft, "discrete fourier transform spectral": dft,
    "linear complexity": linear_complexity, "serial": serial, "serial test": serial,
    "random binary matrix": matrix_rank, "matrix rank": matrix_rank,
    "overlapping/template matching": overlapping_template, "overlapping template matching test": overlapping_template,
    "overlapping/periodic template matching test": overlapping_template, "template matching": overlapping_template,
    "maurer's universal statistical test": maurers_universal, "maurer's universal": maurers_universal, "maurers universal": maurers_universal,
    "approximate entropy": approximate_entropy, "approximate entropy test": approximate_entropy,
    "cumulative sum": cumulative_sums, "cumulative sum test": cumulative_sums, "cumulative sums": cumulative_sums,
    "random excursions": random_excursions, "random excursions test": random_excursions,
}

def run_test(bitstream, test_name):
    """Run the named test against the supplied stream and return a result dict."""
    key=" ".join(str(test_name).lower().replace("’","'").split())
    if key not in TESTS:
        # GUI labels often append the word "Test" to the canonical name.
        key=key.removesuffix(" test").rstrip(" .")
    if key not in TESTS:
        raise ValueError(f"Unsupported test: {test_name}")
    return TESTS[key](_bits(bitstream))

def format_result(result):
    p=result["p_value"]
    ptext="not calculated" if p is None else f'{p:.8g}'
    return (f'{result["name"]}: {result["status"]}\n'
            f'p-value: {ptext} (alpha={result["alpha"]})\n'
            f'bits analyzed: {result["n"]:,}\n'
            f'{result["details"]}\n'
            'Educational approximation; not an official NIST STS result.')
