"""Rank evidence-backed revisions. Reads one JSON object on stdin and never awards marks."""
import json
import sys
from graphlib import TopologicalSorter

sys.dont_write_bytecode = True
from check_files import unique_object

LEVEL = {"low": 0, "medium": 1, "high": 2}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def plan(data):
    require(type(data) is dict and set(data) <= {"minutes", "words_left", "items"}, "Invalid plan")
    items = data.get("items")
    require(type(items) is dict and 0 < len(items) <= 500, "Supply 1 to 500 distinct issues")
    time, space = data.get("minutes"), data.get("words_left")
    require("minutes" not in data or type(time) is int and time >= 0, "Invalid time budget")
    require("words_left" not in data or type(space) is int, "Invalid word budget")
    graph = {}
    for name, item in items.items():
        require(name.strip() == name and name and type(item) is dict and
                set(item) <= {"required", "impact", "risk", "minutes", "words", "basis", "needs"},
                "Invalid issue")
        require(type(item.get("required")) is bool and item.get("impact") in tuple(LEVEL)
                and item.get("risk") in tuple(LEVEL), "Specify requirement, impact and risk")
        require(type(item.get("minutes")) is int and item["minutes"] > 0 and
                type(item.get("words")) is int, "Supply a positive time and signed word change")
        require(type(item.get("basis")) is str and item["basis"].strip(), "Missing evidence")
        deps = item.get("needs", [])
        require(type(deps) is list and all(type(k) is str and k in items for k in deps)
                and len(set(deps)) == len(deps), "Unknown or duplicate prerequisite")
        graph[name] = deps

    # An upstream correction inherits the urgency of the work it unlocks.
    order = list(TopologicalSorter(graph).static_order())
    essential = {k for k in items if items[k]["required"]}
    benefit = {k: LEVEL[row["impact"]] for k, row in items.items()}
    for k in reversed(order):
        for dep in graph[k]:
            if k in essential:
                essential.add(dep)
            benefit[dep] = max(benefit[dep], benefit[k])

    def rank(k):
        row = items[k]
        return (k not in essential, -benefit[k], LEVEL[row["risk"]], row["minutes"], k)

    done, deferred, review = [], {}, []
    remaining = set(items)
    while remaining:
        ready = [k for k in remaining if remaining.isdisjoint(graph[k])]
        k = min(ready, key=rank)
        row = items[k]
        if k not in essential:
            if any(d in deferred for d in graph[k]):
                deferred[k] = "prerequisite"
            elif time is not None and time < row["minutes"]:
                deferred[k] = "time"
            elif space is not None and row["words"] > max(space, 0):
                # Take a feasible cut first, then reconsider the larger change.
                cuts = [d for d in ready if items[d]["words"] < 0
                        and (time is None or items[d]["minutes"] <= time)
                        and not any(p in deferred for p in graph[d])]
                if cuts:
                    k = min(cuts, key=rank)
                    row = items[k]
                else:
                    deferred[k] = "words"
        remaining.remove(k)
        if k in deferred:
            continue
        done.append(k)
        if row["risk"] == "high":
            review.append(k)
        if time is not None:
            time -= row["minutes"]
        if space is not None:
            space -= row["words"]
    over = any(x is not None and x < 0 for x in (time, space))
    return dict(status="over_budget" if over else "planned", order=done,
                essential=[k for k in done if k in essential], high_risk=review,
                deferred=deferred, minutes_left=time, words_left=space)


if __name__ == "__main__":
    try:
        result = plan(json.loads(sys.stdin.buffer.read().decode("utf-8-sig"), object_pairs_hook=unique_object))
    except (ValueError, RecursionError) as exc:
        print(json.dumps({"status": "error", "issue": str(exc)}))
        sys.exit(2)
    print(json.dumps(result))
    sys.exit(int(result["status"] == "over_budget"))
