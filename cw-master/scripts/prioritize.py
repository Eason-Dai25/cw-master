"""Rank evidence-backed revisions. Reads one JSON object on stdin and never awards marks."""
import json
import sys
from fractions import Fraction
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
        require(type(name) is str and name.strip() == name and name and type(item) is dict and
                set(item) <= {"required", "impact", "risk", "minutes", "words", "basis", "needs", "protected"},
                "Invalid issue")
        require(type(item.get("protected", False)) is bool, "Invalid protection flag")
        require(type(item.get("required")) is bool and item.get("impact") in tuple(LEVEL)
                and item.get("risk") in tuple(LEVEL), "Specify requirement, impact and risk")
        require(("minutes" not in item and time is None) or
                (type(item.get("minutes")) is int and item["minutes"] > 0), "Missing or invalid time")
        require(("words" not in item and space is None) or
                type(item.get("words")) is int, "Missing or invalid word change")
        require(type(item.get("basis")) is str and item["basis"].strip(), "Missing evidence")
        deps = item.get("needs", [])
        require(type(deps) is list and all(type(k) is str and k in items for k in deps)
                and len(set(deps)) == len(deps), "Unknown or duplicate prerequisite")
        graph[name] = deps

    # Price whole goals, counting a shared prerequisite only once. A goal that
    # cannot fit never promotes its prerequisites above feasible alternatives.
    order = list(TopologicalSorter(dict(sorted(graph.items()))).static_order())
    closure = {}
    protected = {k for k in items if items[k].get("protected")}
    required = {k for k in items if items[k]["required"]}
    for k in order:
        closure[k] = {k}.union(*(closure[d] for d in graph[k]))
    blocked = {k for k in items if not closure[k].isdisjoint(protected)}
    essential = set().union(*(closure[k] for k in required - blocked))
    remaining = set(items) - blocked
    timed = all("minutes" in row for row in items.values())
    done = []

    def cost(group):
        return sum(items[k]["minutes"] for k in group) if timed else 0

    def words(group):
        return sum(items[k]["words"] for k in group) if space is not None else 0

    def risk(group):
        return max(LEVEL[items[k]["risk"]] for k in group)

    def take(group):
        nonlocal time, space
        done.extend(k for k in order if k in group)
        remaining.difference_update(group)
        if time is not None:
            time -= cost(group)
        if space is not None:
            space -= words(group)

    while remaining:
        bundles = {k: closure[k] & remaining for k in remaining}
        def rank(k):
            group = bundles[k]
            return (-LEVEL[items[k]["impact"]], risk(group), cost(group), k)

        must = remaining & required
        if must:
            take(bundles[min(must, key=rank)])
            continue
        fits = {k for k, group in bundles.items() if time is None or cost(group) <= time}
        if not fits:
            break
        if space is not None and space < 0:
            # Do not spend time on optional polish while a hard word limit is unmet.
            cuts = [k for k in fits if words(bundles[k]) < 0]
            if not cuts:
                break
            def rescue(k):
                group = bundles[k]
                saving, minutes = -words(group), cost(group)
                # Prefer a complete fix, then the least risky and least costly one.
                if saving >= -space:
                    return (0, risk(group), minutes, saving, k)
                return (1, -Fraction(saving, minutes or 1), risk(group), minutes, k)
            take(bundles[min(cuts, key=rescue)])
            continue
        feasible = [k for k in fits if space is None or words(bundles[k]) <= space]
        if not feasible:
            break
        best = min(feasible, key=rank)
        # A cut may unlock a higher-value expansion. Reserve the time for both.
        goal = min(fits, key=rank)
        if goal != best:
            def unlocks(k):
                if words(bundles[k]) >= 0:
                    return False
                joint = bundles[goal] | bundles[k]
                return words(joint) <= space and (time is None or cost(joint) <= time)
            best = min((k for k in feasible if unlocks(k)), key=rank, default=best)
        take(bundles[best])

    deferred = {}
    for k in order:
        if k in protected:
            deferred[k] = "protected"
        elif any(dep in deferred for dep in graph[k]):
            deferred[k] = "prerequisite"
        elif k in remaining:
            deferred[k] = "time" if time is not None and cost({k}) > time else "words"
    over = any(x is not None and x < 0 for x in (time, space))
    conflicts = sorted(required & blocked)
    return dict(status="review" if conflicts else "over_budget" if over else "planned", order=done,
                essential=[k for k in done if k in essential], blocked_required=conflicts,
                high_risk=[k for k in done if items[k]["risk"] == "high"], deferred=deferred,
                minutes_left=time, words_left=space)


if __name__ == "__main__":
    try:
        result = plan(json.loads(sys.stdin.buffer.read().decode("utf-8-sig"), object_pairs_hook=unique_object))
    except (ValueError, RecursionError) as exc:
        print(json.dumps({"status": "error", "issue": str(exc)}))
        sys.exit(2)
    print(json.dumps(result))
    sys.exit(int(result["status"] != "planned"))
