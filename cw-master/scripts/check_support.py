"""Check reviewed citation records from UTF-8 JSON on stdin. No semantic verification."""
import argparse
import json
import sys

sys.dont_write_bytecode = True
from check_files import unique_object
from check_release import mapping, require

LEVELS = ("direct", "partial", "background", "unsupported", "contradicts", "unknown")
VIEWS = ("full", "excerpt", "abstract", "metadata", "none")


def label(value):
    return isinstance(value, str) and value and value == value.strip()


def index_records(data):
    mapping(data, ("claims", "sources", "reviews"))
    claims, sources, reviews = data.get("claims"), data.get("sources"), data.get("reviews", [])
    require(isinstance(claims, dict) and claims and isinstance(sources, dict)
            and isinstance(reviews, list), "Expected claims, sources and optional reviews")
    pairs = {}
    for key, claim in claims.items():
        mapping(claim, ("where", "text", "cites"))
        cites = claim.get("cites")
        require(label(key) and label(claim.get("where")) and label(claim.get("text"))
                and isinstance(cites, list) and all(map(label, cites))
                and len(cites) == len(set(cites)), "Invalid claim or duplicate citation")
    for key, source in sources.items():
        mapping(source, ("entry", "bib", "passages", "reading"))
        passages = source.get("passages", {})
        require(label(key) and label(source.get("entry"))
                and source.get("bib", "unknown") in ("verified", "conflict", "unknown")
                and type(source.get("reading", False)) is bool and isinstance(passages, dict)
                and all(label(k) and label(v) for k, v in passages.items()), "Invalid source")
    for review in reviews:
        mapping(review, ("claim", "source", "text", "entry", "view", "level", "at", "quote", "why"))
        pair = review.get("claim"), review.get("source")
        require(all(map(label, pair)) and pair not in pairs, "Invalid or duplicate review pair")
        require(review.get("view", "none") in VIEWS and review.get("level", "unknown") in LEVELS
                and all(isinstance(v, str) for v in review.values()), "Invalid review")
        pairs[pair] = review
    return claims, sources, pairs


def audit(data):
    claims, sources, pairs = index_records(data)
    rows, cited = [], set()
    for cid, claim in claims.items():
        if not claim["cites"]:
            rows.append(dict(claim=cid, flags=["no_citation"]))
        for sid in claim["cites"]:
            cited.add(sid)
            source = sources.get(sid, {})
            review = pairs.pop((cid, sid), {})
            bib = source.get("bib", "unknown")
            level, view = review.get("level", "unknown"), review.get("view", "none")
            flags = []
            if not source:
                flags.append("missing_entry")
            elif source.get("reading"):
                flags.append("cited_as_further_reading")
            if bib != "verified":
                flags.append("bib_" + bib)
            if not review:
                flags.append("missing_review")
            else:
                if review.get("text") != claim["text"]:
                    flags.append("claim_mismatch")
                if source and review.get("entry") != source["entry"]:
                    flags.append("source_mismatch")
                if view != "full":
                    flags.append("limited_view")
                if level != "direct":
                    flags.append(level)
                if not label(review.get("why")):
                    flags.append("missing_reason")
                passage = source.get("passages", {}).get(review.get("at"))
                quote = review.get("quote")
                if not passage or not label(quote) or quote not in passage:
                    flags.append("unmatched_evidence")
            rows.append(dict(claim=cid, source=sid, bib=bib, view=view, level=level, flags=flags))
    for cid, sid in pairs:
        rows.append(dict(claim=cid, source=sid, flags=["orphan_review"]))
    for sid, source in sources.items():
        if sid not in cited and not source.get("reading"):
            rows.append(dict(source=sid, flags=["uncited_entry"]))
    pending = any(row["flags"] for row in rows)
    return dict(status="review" if pending else "records_aligned", scope="records_only", rows=rows)


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    try:
        result = audit(json.load(sys.stdin.buffer, object_pairs_hook=unique_object))
    except (ValueError, TypeError, RecursionError) as exc:
        print(json.dumps(dict(status="error", error=str(exc))))
        return 2
    print(json.dumps(result))
    return int(result["status"] == "review")


if __name__ == "__main__":
    sys.exit(main())
