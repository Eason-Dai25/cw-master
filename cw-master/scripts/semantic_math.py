"""Bounded, local arithmetic checks. Never evaluate document expressions."""
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP, localcontext
import re

# No arbitrary gap between the count and the claim. Do not pair separate
# paragraphs, data sets, subgroup qualifiers, examples of code or table rows.
INT = r"[0-9]{1,12}"
NUM = r"[0-9]{1,12}(?:\.[0-9]{1,8})?"
START = r"(?<![\w.,+\-/%−])"
ZH_START = r"(?<![0-9.,+\-/%−])"
END = r"(?=\s*(?:$|[。!?！？;]|\.(?![0-9])))"
SEP = r"\s*(?:[.,;:。]|\band\b)\s*"
OUTCOME = r"(?P<event>fail(?:ed|s)?|succeed(?:ed|s)?|pass(?:ed|es)?)"
UNITS = r"(?:trials?|attempts?|runs?|draws?|tests?|cases?|checks?|(?:follow-up )?calls?)"
TOTAL = rf"(?P<n>{INT})"
PART = rf"(?P<k>{INT})"
FEW = rf"{PART}\s+(?:out\s+)?of\s+{TOTAL}"
RATE = (rf"{SEP}(?:(?:its|the|a|so the|giving a|yielding a|for a)\s+)?"
        rf"(?P<rate>success|failure|pass|fail)\s+rate\s*(?:was|is|of|=|:)?\s*(?P<v>{NUM})\s*%{END}")
ZH_RATE = (rf"{SEP}(?:其|则|因此)?(?P<rate>成功|通过|失败)率\s*(?:为|是|等于|=|:)?"
           rf"\s*(?P<v>{NUM})\s*%{END}")
ZH_EVENT = r"(?P<event>失败|成功|通过)"
ZH_TOTAL = rf"{ZH_START}{TOTAL}\s*次(?:试验|尝试|运行|测试|抽样)?\s*(?:中|内|里)?\s*,?\s*(?:其中)?(?:有\s*)?"
RATE_RULES = tuple(re.compile(p, re.I) for p in (
    rf"{START}{OUTCOME}(?:\s+the\s+(?:joint\s+)?test)?(?:\s+in)?\s+{FEW}(?:\s+{UNITS})?{RATE}",
    rf"{START}{OUTCOME}\s+{PART}\s+times\s+in\s+{TOTAL}\s+{UNITS}{RATE}",
    rf"{START}{FEW}\s+{UNITS}\s+{OUTCOME}{RATE}",
    rf"{START}(?:(?:in|of|out of)\s+)?{TOTAL}\s+{UNITS}\s*,\s*{PART}\s+{OUTCOME}{RATE}",
    rf"{START}{TOTAL}\s+{UNITS}\s+had\s+{PART}\s+(?P<event>failures?|success(?:es)?){RATE}",
    rf"{ZH_TOTAL}{ZH_EVENT}\s*{PART}\s*次{ZH_RATE}",
    rf"{ZH_TOTAL}{PART}\s*次{ZH_EVENT}{ZH_RATE}",
))
CHANGE_RULES = tuple(re.compile(p, re.I) for p in (
    rf"\bfrom\s+(?P<a>{NUM})\s*%\s+to\s+(?P<b>{NUM})\s*%{SEP}"
    rf"(?:(?:a|an)\s+)?(?P<direction>increase|rise|decrease|fall|drop)\s+of\s+"
    rf"(?P<v>{NUM})\s*(?P<unit>percentage points?|pp|%){END}",
    rf"(?:从|由)\s*(?P<a>{NUM})\s*%\s*(?P<verb>上升至|下降至|提高到|降低到|升至|降至|变为|到|至)\s*(?P<b>{NUM})\s*%{SEP}"
    rf"(?P<direction>上升|提高|增加|增长|下降|降低|减少)\s*了?\s*(?P<v>{NUM})\s*(?P<unit>个百分点|%){END}",
))
# Rates are compared with rates only. Strict vs inclusive matters at equality.
LIMIT_RULES = tuple(re.compile(p, re.I) for p in (
    rf"{START}(?P<a>{NUM})\s*%\s+(?:is\s+)?(?P<op>above|below|at least|at most|exceeds|meets or exceeds)"
    rf"\s+(?:the\s+)?(?:threshold\s+of\s+)?(?P<b>{NUM})\s*%(?:\s+threshold)?{END}",
    rf"{ZH_START}(?P<a>{NUM})\s*%\s*(?P<op>高于|超过|低于|小于|不低于|不高于|至少为|至多为)"
    rf"\s*(?:阈值|门槛)?\s*(?P<b>{NUM})\s*%(?:的(?:门槛|阈值))?{END}",
))
NEG = re.compile(r"\b(?:not|never|no|didn't|doesn't|at least|at most|about|roughly|approximately|only|under|over)\s*$"
                 r"|(?:并非|不是|约|超过|至少|至多|不足|大约|不到|少于|多于|~|≈|[<>≤≥])\s*$", re.I)
OTHER = re.compile(r"\b(?:skip(?:ped)?|pending|inconclusive|unresolved|aborted|excluded|ties?)\b"
                   r"|跳过|待定|平局|未决|未完成|排除", re.I)
TEXT_LIMIT = 16384


def agrees(value, shown):
    display = Decimal(shown)
    return value.quantize(display, rounding=ROUND_HALF_UP) == display


def rate(m):
    n, k = int(m["n"]), int(m["k"])
    if not n or k > n:
        return None
    failure = m["event"].lower().startswith(("fail", "失败"))
    if failure != m["rate"].lower().startswith(("fail", "失败")):
        if OTHER.search(m.string):
            return None
        k = n - k
    return agrees(Decimal(k * 100) / n, m["v"])


def change(m):
    a, b = Decimal(m["a"]), Decimal(m["b"])
    verb = m.groupdict().get("verb")
    if ((verb in {"上升至", "提高到", "升至"} and b <= a)
            or (verb in {"下降至", "降低到", "降至"} and b >= a)):
        return False
    sign = -1 if m["direction"].lower() in {"decrease", "drop", "fall", "下降", "降低", "减少"} else 1
    delta = (b - a) * sign
    if m["unit"] == "%":
        if not a:
            return None
        delta = delta * 100 / a
    return delta > 0 and agrees(delta, m["v"])


def threshold(m):
    a, b = Decimal(m["a"]), Decimal(m["b"])
    op = m["op"].lower()
    if op in {"above", "exceeds", "高于", "超过"}:
        return a > b
    if op in {"below", "低于", "小于"}:
        return a < b
    if op in {"at most", "不高于", "至多为"}:
        return a <= b
    return a >= b


class Arithmetic:
    def __init__(self):
        self.checked = Counter()
        self.uncertain = 0

    def observe(self, text, where, flag):
        if "%" not in text and "百分点" not in text and "percentage point" not in text.lower():
            return
        if len(text) > TEXT_LIMIT:
            self.uncertain += 1
            flag(where, "arithmetic_text_limit")
            return
        text = " ".join(text.split())
        for kind, rules, compare in (("rate", RATE_RULES, rate), ("change", CHANGE_RULES, change),
                                     ("threshold", LIMIT_RULES, threshold)):
            # Two patterns can describe the same outcome in one clause.
            ends = set()
            for rule in rules:
                for m in rule.finditer(text):
                    if m.end() in ends:
                        continue
                    ends.add(m.end())
                    prefix = text[max(0, m.start()-40):m.start()]
                    with localcontext() as ctx:
                        ctx.prec = 50
                        result = None if NEG.search(prefix) else compare(m)
                    if result is None:
                        self.uncertain += 1
                        flag(where, "check_arithmetic_context", kind)
                    else:
                        self.checked[kind] += 1
                        if not result:
                            flag(where, "check_arithmetic_" + kind)

    def summary(self):
        return {"checked": sum(self.checked.values()), "by_kind": dict(self.checked),
                "unverified": self.uncertain}
