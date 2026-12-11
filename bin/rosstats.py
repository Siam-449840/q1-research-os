"""Statistical-reporting consistency checker (statcheck-style), stdlib only.

Finds APA-style results such as ``t(23) = 2.45, p = .021``, ``F(2, 57) = 4.1, p < .05``,
``χ2(1) = 3.84, p = .05``, ``r(40) = .31, p = .045`` or ``z = 1.96, p = .05``, recomputes the
two-tailed p-value from the test statistic and degrees of freedom, and reports inconsistencies.
Rounding of the reported statistic and p-value is allowed for.
"""

from __future__ import annotations

import math
import re
from fractions import Fraction
from typing import List, NamedTuple, Optional, Tuple

_EPS = 3e-14
_MAX_ITER = 300

RESULT_RE = re.compile(
    r"(?P<test>\bt|\bF|χ2|χ²|\bchi2|\bchi-square|\br|\bz)\s*"
    r"(?:\(\s*(?P<df1>[-−]?\d+(?:\.\d+)?)\s*(?:,\s*(?P<df2>[-−]?\d+(?:\.\d+)?))?"
    r"\s*(?:,\s*N\s*=\s*[\d,]+)?\s*\))?\s*"  # APA 7: χ²(1, N = 90)
    r"=\s*(?P<stat>[-−]?\d*\.?\d+)\s*,\s*p\s*(?P<cmp>[<>=≤≥])\s*"
    r"(?P<p>(?:\d*\.\d+|\d+)(?:\s*(?:[eE]|[×x]\s*10\s*\^?)\s*[-−]?\d+|\s*[×x]\s*10[⁻⁺]?[⁰¹²³⁴⁵⁶⁷⁸⁹]+)?)"
    r"(?!\d|\.\d)",  # p = 1.2e-5, 3.4 × 10^-5, 3.4×10⁻⁵  # p = 1.2e-5, 3.4 × 10^-5
    re.I,
)
_SUPERSCRIPT = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺", "0123456789-+")
_SCI_P_RE = re.compile(r"(?P<m>\d*\.?\d+)\s*(?:[eE]|[×x]\s*10\s*\^?)\s*(?P<e>[-−]?\d+)")


def parse_p(tok: str) -> Tuple[float, int]:
    """Reported p as (value, decimals used for rounding tolerance); '1.2e-5' and '3.4 × 10^-5' are scientific."""
    m = _SCI_P_RE.fullmatch(tok.strip().translate(_SUPERSCRIPT))
    if m:
        exp = int(m.group("e").replace("−", "-"))
        mant_dec = len(m.group("m").split(".")[1]) if "." in m.group("m") else 0
        return float(m.group("m")) * 10.0 ** exp, max(mant_dec - exp, 0)
    return float(tok), (len(tok.split(".")[1]) if "." in tok else 0)


class StatResult(NamedTuple):
    line: int
    text: str
    reported: str
    computed_low: float
    computed_high: float
    consistent: bool
    decision_error: bool
    problem: str = ""  # an impossible value (negative F or chi2, |r| >= 1, df <= 0, p = 0, p > 1)


def _betacf(a: float, b: float, x: float) -> float:
    """Continued fraction for the incomplete beta function (Lentz)."""
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > 1e-300 else 1e-300)
    h = d
    for m in range(1, _MAX_ITER + 1):
        m2 = 2 * m
        for aa in (m * (b - m) * x / ((qam + m2) * (a + m2)), -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))):
            d = 1.0 + aa * d
            d = 1.0 / (d if abs(d) > 1e-300 else 1e-300)
            c = 1.0 + aa / c
            c = c if abs(c) > 1e-300 else 1e-300
            h *= d * c
        if abs(d * c - 1.0) < _EPS:
            break
    return h


def betainc(a: float, b: float, x: float) -> float:
    """Regularized incomplete beta I_x(a, b)."""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    ln_front = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log1p(-x)
    if x < (a + 1.0) / (a + b + 2.0):
        return math.exp(ln_front) * _betacf(a, b, x) / a
    return 1.0 - math.exp(ln_front) * _betacf(b, a, 1.0 - x) / b


def gammaincc(s: float, x: float) -> float:
    """Regularized upper incomplete gamma Q(s, x)."""
    if x <= 0.0:
        return 1.0
    if x < s + 1.0:  # series for P, then Q = 1 - P
        term = total = 1.0 / s
        n = s
        for _ in range(_MAX_ITER):
            n += 1.0
            term *= x / n
            total += term
            if abs(term) < abs(total) * _EPS:
                break
        return 1.0 - total * math.exp(-x + s * math.log(x) - math.lgamma(s))
    b, c, d = x + 1.0 - s, 1e300, 1.0 / (x + 1.0 - s)
    h = d
    for i in range(1, _MAX_ITER + 1):
        an = -i * (i - s)
        b += 2.0
        d = an * d + b
        d = 1.0 / (d if abs(d) > 1e-300 else 1e-300)
        c = b + an / c
        c = c if abs(c) > 1e-300 else 1e-300
        h *= d * c
        if abs(d * c - 1.0) < _EPS:
            break
    return math.exp(-x + s * math.log(x) - math.lgamma(s)) * h


def p_value(test: str, stat: float, df1: Optional[float], df2: Optional[float]) -> Optional[float]:
    """Two-tailed p for t, r, z; upper tail for F and chi-square."""
    t = test.lower()
    if t == "z":
        return math.erfc(abs(stat) / math.sqrt(2.0))
    if t == "r":
        if df1 is None or df1 <= 0 or abs(stat) >= 1.0:
            return None
        t, stat = "t", stat * math.sqrt(df1 / (1.0 - stat * stat))
    if t == "t":
        if df1 is None or df1 <= 0:
            return None
        return betainc(df1 / 2.0, 0.5, df1 / (df1 + stat * stat))
    if t == "f":
        if df1 is None or df2 is None or df1 <= 0 or df2 <= 0 or stat < 0:
            return None
        return betainc(df2 / 2.0, df1 / 2.0, df2 / (df2 + df1 * stat))
    if df1 is None or df1 <= 0 or stat < 0:  # chi-square family
        return None
    return gammaincc(df1 / 2.0, stat / 2.0)


def _p_range(test: str, stat_tok: str, df1: Optional[float], df2: Optional[float]) -> Optional[Tuple[float, float]]:
    stat = float(stat_tok.replace("−", "-"))
    half = 0.5 * 10 ** -(len(stat_tok.split(".")[1]) if "." in stat_tok else 0)
    lo_stat, hi_stat = abs(stat) - half, abs(stat) + half
    if test.lower() == "r":
        hi_stat = min(hi_stat, 0.999999)
    ps = [p_value(test, max(v, 0.0), df1, df2) for v in (lo_stat, hi_stat)]
    if any(p is None for p in ps):
        return None
    return min(ps), max(ps)


def _consistent(cmp: str, p_tok: str, lo: float, hi: float) -> bool:
    reported, dec = parse_p(p_tok)
    tol = 0.5 * 10 ** -dec
    if cmp in "<≤":
        return lo < reported + 1e-12
    if cmp in ">≥":
        return hi > reported - 1e-12
    return lo - tol <= reported <= hi + tol


def _impossible(test: str, stat: float, df1: Optional[float], df2: Optional[float], cmp: str, p_tok: str) -> str:
    t = test.lower()
    if t in {"f", "chi2", "chi-square"} and stat < 0:
        return f"{test} cannot be negative ({stat})"
    if t == "r" and abs(stat) >= 1.0:
        return f"|r| must be below 1 ({stat})"
    if any(d is not None and d <= 0 for d in (df1, df2)):
        return "degrees of freedom must be positive"
    p, _ = parse_p(p_tok)
    if p > 1.0:
        return f"p cannot exceed 1 ({p_tok})"
    if cmp in "=" and p == 0.0:
        return f"p = {p_tok} is impossible (report p < .001)"
    return ""


def check_text(text: str, alpha: float = 0.05) -> List[StatResult]:
    out: List[StatResult] = []
    for ln, line in enumerate(text.splitlines(), 1):
        for m in RESULT_RE.finditer(line):
            test = m.group("test").replace("χ²", "chi2").replace("χ2", "chi2")
            df1 = float(m.group("df1").replace("−", "-")) if m.group("df1") else None
            df2 = float(m.group("df2").replace("−", "-")) if m.group("df2") else None
            problem = _impossible(test, float(m.group("stat").replace("−", "-")), df1, df2, m.group("cmp"), m.group("p"))
            if problem:
                out.append(StatResult(ln, m.group(0), f"p {m.group('cmp')} {m.group('p')}", math.nan, math.nan,
                                      False, False, problem))
                continue
            rng = _p_range(test, m.group("stat"), df1, df2)
            if rng is None:
                continue
            lo, hi = rng
            ok = _consistent(m.group("cmp"), m.group("p"), lo, hi)
            reported_sig = parse_p(m.group("p"))[0] <= alpha if m.group("cmp") in "=<≤" else False
            computed_sig = hi <= alpha
            out.append(StatResult(ln, m.group(0), f"p {m.group('cmp')} {m.group('p')}", lo, hi, ok,
                                  (not ok) and reported_sig != computed_sig))
    return out


# --------------------------------------------------------------------------- Exact-rational reported-stats math [C136, E154]

class MathFinding(NamedTuple):
    line: int
    kind: str
    message: str


_NUM_S = r"(?<![\d.])[-−]?(?:\d+(?:\.\d+)?|\.\d+)"  # APA leading dot (.82) is one number, not "82"
_CI_EST_RE = re.compile(
    rf"(?P<est>{_NUM_S})(?P<pct>%?)\s*(?:,\s*|\(\s*|;\s*)(?:9[059]%\s*)?CI\s*(?:=|:)?\s*"
    rf"(?:\[\s*(?P<lo1>{_NUM_S})%?\s*(?:,|to|–|-)\s*(?P<hi1>{_NUM_S})%?\s*\]"
    rf"|\(\s*(?P<lo2>{_NUM_S})%?\s*(?:,|to|–|-)\s*(?P<hi2>{_NUM_S})%?\s*\)"
    rf"|(?P<lo3>{_NUM_S})%?\s*(?:to|–|-|,)\s*(?P<hi3>{_NUM_S})%?(?=\s*[)\];]))",  # Lancet/NEJM: (95% CI 1.10–2.40)
    re.I,
)
_CI_NON_EST_PREFIX_RE = re.compile(
    r"(?:\bp\s*[=<>≤≥]|\b[Nn]\s*=|\b(?:SE|SD|SEM|s\.e\.|z)\s*[=:]|\b[tF]\s*\([^)]*\)\s*=|"  # an SE or test value is not the estimate
    r"\b(?:Table|Fig(?:ure)?\.?|Section|Model|Study|Year|In)\s*)\s*$", re.I)
_YEAR_4_RE = re.compile(r"^(?:19|20)\d{2}$")
_GRIM_CTX_RE = re.compile(r"\b(?:likert|integer|count|score|points?|scale|rating|items?)\b", re.I)
_GRIM_ITEMS_RE = re.compile(r"\b(?P<items>\d+)[- ]items?\b", re.I)
_GRIM_MULTI_NO_COUNT_RE = re.compile(r"\b(?:multi[- ]item|composite|subscale|averaged\s+across\s+items)\b", re.I)
# continuous quantities that merely contain the words "score" or "scale": GRIM does not apply
_GRIM_CONTINUOUS_RE = re.compile(
    r"\b(?:propensity|z|t|f1|standardi[sz]ed|factor|risk|credit|bmi)[- ]?scores?\b|\blog[- ]?scale\b|\bon\s+a\s+log\b", re.I)
_GRIM_MEAN_RE = re.compile(r"\b(?:M|mean)\s*=\s*(?P<mean>\d+\.\d+)\b")
_N_RE = re.compile(r"\b[Nn]\s*=\s*(?P<n>\d+)\b")
_PER_GROUP_RE = re.compile(r"\b(?:per\s+(?:group|arm|condition|cell|stratum)|each\s+(?:group|arm|condition|cell))\b", re.I)
_DF_TR_RE = re.compile(r"\b(?P<test>[tr])\s*\(\s*(?P<df>\d+(?:\.\d+)?)\s*\)\s*=", re.I)


def grim_possible(mean_str: str, n: int, items: int = 1) -> Optional[bool]:
    """Exact-rational GRIM test (Brown & Heathers 2017): can an integer sum over `n * items`
    observations round to `mean_str` (under either round-half-up or round-half-even)? [C136]"""
    if n <= 0 or items <= 0:
        return None
    s = mean_str.strip().replace("−", "-")
    if "." not in s:
        return True
    dec = len(s.split(".", 1)[1])
    if dec == 0:
        return True
    denom = n * items
    if 10 ** dec <= denom:
        return True  # granularity is at least as fine as reported decimals
    try:
        m = Fraction(s)
    except ValueError:
        return None
    half = Fraction(1, 2 * (10 ** dec))
    lo = (m - half) * denom
    hi = (m + half) * denom
    lo_int = math.ceil(lo)
    hi_int = math.floor(hi)
    return lo_int <= hi_int


def _dec_tol(*tokens: str) -> float:
    decs = [len(t.split(".", 1)[1]) if "." in t else 0 for t in tokens]
    return 0.5 * (10 ** -min(decs)) + 1e-9 if decs else 1e-9


def check_math_consistency(text: str) -> List[MathFinding]:
    """Check reported-statistics internal mathematical consistency: CI containment/order,
    exact-rational GRIM on integer-scale means, and df <= N - 1 / N - 2 plausibility. [C136, E154]"""
    findings: List[MathFinding] = []
    for ln, line in enumerate(text.splitlines(), 1):
        # 1. CI containment and ordering
        for m in _CI_EST_RE.finditer(line):
            est_s = m.group("est").replace("−", "-")
            prefix = line[max(0, m.start() - 24):m.start()]
            if _CI_NON_EST_PREFIX_RE.search(prefix) or (_YEAR_4_RE.match(est_s) and not m.group("pct")):
                continue
            lo_s = (m.group("lo1") or m.group("lo2") or m.group("lo3") or "").replace("−", "-")
            hi_s = (m.group("hi1") or m.group("hi2") or m.group("hi3") or "").replace("−", "-")
            try:
                est, lo, hi = float(est_s), float(lo_s), float(hi_s)
            except ValueError:
                continue
            tol = _dec_tol(est_s, lo_s, hi_s)
            if lo > hi + 1e-12:
                findings.append(MathFinding(
                    ln, "ci_order",
                    f"inverted confidence interval [{lo_s}, {hi_s}] (lower bound exceeds upper bound) [C136, E154]",
                ))
            elif est < lo - tol or est > hi + tol:
                findings.append(MathFinding(
                    ln, "ci_containment",
                    f"point estimate {est_s} lies outside its reported CI [{lo_s}, {hi_s}] [C136, E154]",
                ))

        # 2. Exact-rational GRIM when integer/Likert/count scale + M= and N= co-occur on the same line
        n_matches = [int(nm.group("n")) for nm in _N_RE.finditer(line)]
        if len(n_matches) == 1:
            n_val = n_matches[0]
            if _GRIM_CTX_RE.search(line) and not _GRIM_CONTINUOUS_RE.search(line):
                im = _GRIM_ITEMS_RE.search(line)
                items_n = int(im.group("items")) if im else 1
                if im or not _GRIM_MULTI_NO_COUNT_RE.search(line):
                    for mm in _GRIM_MEAN_RE.finditer(line):
                        ms = mm.group("mean")
                        if grim_possible(ms, n_val, items=items_n) is False:
                            findings.append(MathFinding(
                                ln, "grim",
                                f"GRIM impossibility: integer-scale mean M = {ms} cannot arise from N = {n_val} [C136, E154]",
                            ))
            # 3. df vs N plausibility for t(df) and r(df) (skip per-arm/per-group N)
            if not _PER_GROUP_RE.search(line):
                for dm in _DF_TR_RE.finditer(line):
                    tname = dm.group("test").lower()
                    df_val = float(dm.group("df"))
                    max_df = n_val - 2 if tname == "r" else n_val - 1
                    if n_val >= 3 and df_val > max_df + 1e-9:
                        findings.append(MathFinding(
                            ln, "df_n_mismatch",
                            f"{tname}({dm.group('df')}) exceeds maximum plausible df ({max_df}) for reported N = {n_val} [C136, E154]",
                        ))
    return findings
