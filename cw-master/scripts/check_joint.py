"""Bounds or exact counts for jointly meeting conditions on the same trials."""
import argparse
import json
import sys
from decimal import Decimal

sys.dont_write_bytecode = True
from check_files import unique_object


def require(ok):
    if not ok:
        raise ValueError


def check(data):
    require(isinstance(data, dict) and set(data) <= {"total", "wins", "patterns", "minimum_percent", "strict"})
    n, wins = data["total"], data["wins"]
    require(type(n) is int and 0 < n <= 10**12 and isinstance(wins, list) and 2 <= len(wins) <= 64)
    require(all(type(x) is int and 0 <= x <= n for x in wins))
    strict = data.get("strict", False)
    limit = data["minimum_percent"]
    require(type(strict) is bool and type(limit) in (int, Decimal) and 0 <= limit <= 100)
    require(Decimal(limit).as_tuple().exponent >= -8)
    low, high = max(0, sum(wins) - (len(wins)-1)*n), min(wins)
    if "patterns" in data:
        counts = data["patterns"]
        require(isinstance(counts, dict) and counts)
        sums = [0]*len(wins)
        for key, count in counts.items():
            require(len(key) == len(wins) and set(key) <= {"0","1"} and type(count) is int and 0 <= count <= n)
            for i, char in enumerate(key):
                if char == "1":
                    sums[i] += count
        require(sum(counts.values()) == n and sums == wins)
        low = high = counts.get("1"*len(wins), 0)
    def meets(k):
        return 100*k > limit*n if strict else 100*k >= limit*n
    decision = "met" if meets(low) else ("not_met" if not meets(high) else "undetermined")
    return dict(total=n, lower=low, upper=high, exact=low == high, decision=decision,
                basis="patterns" if "patterns" in data else "margins", scope="given_counts_only")


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    try:
        raw = sys.stdin.buffer.read(2**20+1)
        require(len(raw) <= 2**20)
        data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_object,
                          parse_float=Decimal, parse_constant=lambda x: require(False))
        result = check(data)
    except (ArithmeticError, ValueError, TypeError, KeyError, RecursionError):
        print(json.dumps({"error":"invalid_or_inconsistent_counts"}))
        return 2
    print(json.dumps(result))
    return int(result["decision"] == "undetermined")


if __name__ == "__main__":
    sys.exit(main())
