"""Compare declared precision evidence. No job control, input generation or acceptance."""
from math import isfinite
import json
from pathlib import Path

LEVELS = ("P0", "P1", "P2", "P3", "P4")
ROUTES = {
    "electronic": "dft", "aimd": "dft", "potential": "md", "dynamics": "md",
    "compare": "mixed", "review": "mixed", "growth": "mixed",
}


def number(value, positive=False):
    if type(value) not in (int, float) or not isfinite(value) or value < 0 or (positive and not value):
        raise ValueError("expected a finite nonnegative number, positive for tolerances")
    return value


def label(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("missing label, unit or evidence")
    return value.strip()


def unique(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise ValueError("duplicate field: " + k)
        out[k] = v
    return out


def read_plan(path, route):
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
    if route not in ROUTES or data.get("route") != route:
        raise ValueError("unsupported or mismatched route")
    return evaluate(data)


def check_keys(obj, required, optional=()):
    if not isinstance(obj, dict) or set(required) - obj.keys() or obj.keys() - set(required) - set(optional):
        raise ValueError("incorrect fields, required: " + ", ".join(required))


def evaluate(spec):
    check_keys(spec, ("route", "target", "minimum", "metric_unit", "tolerance", "basis",
                      "cost_unit", "budget", "ranking", "options"))
    route = spec["route"]
    if route not in ROUTES or spec["minimum"] not in LEVELS or type(spec["ranking"]) is not bool:
        raise ValueError("invalid route, minimum level or ranking flag")
    unit, cost_unit = label(spec["metric_unit"]), label(spec["cost_unit"])
    budget = spec["budget"]
    if budget is not None:
        number(budget)
    tol = spec["tolerance"]
    if tol is not None:
        number(tol, positive=True)
    if not isinstance(spec["options"], list) or not spec["options"]:
        raise ValueError("supply at least one option")
    output = dict(route=route, domain=ROUTES[route], target=label(spec["target"]), minimum=spec["minimum"],
                  basis=label(spec["basis"]), metric_unit=unit, tolerance=tol, cost_unit=cost_unit,
                  budget=budget, ranking=spec["ranking"], execution_authorized=False,
                  scientific_acceptance=False, recommendation=None, options=[])
    seen = set()
    eligible = []
    for row in spec["options"]:
        check_keys(row, ("name", "level", "metric_unit", "cost_unit", "cases", "cost_per_case",
                         "overhead", "error_bound", "comparable", "branch_stable",
                         "validated", "evidence"), ("gap",))
        name = label(row["name"])
        level = row["level"]
        if name in seen or level not in LEVELS:
            raise ValueError("duplicate option or invalid level")
        seen.add(name)
        reasons = []
        if row["metric_unit"] != unit or row["cost_unit"] != cost_unit:
            raise ValueError("inconsistent units")
        if LEVELS.index(level) < LEVELS.index(spec["minimum"]):
            reasons.append("below_minimum")
        for flag in ("comparable", "branch_stable", "validated"):
            if row[flag] is not True:
                if row[flag] is not False and row[flag] is not None:
                    raise ValueError("expected true, false or null")
                reasons.append(flag + ("_unknown" if row[flag] is None else "_failed"))
        if not isinstance(row["evidence"], str) or not row["evidence"].strip():
            reasons.append("missing_evidence")
        bound = row["error_bound"]
        if bound is not None:
            number(bound)
        if tol is None or bound is None:
            reasons.append("calibration_needed")
        elif bound > tol:
            reasons.append("refine")
        gap = row.get("gap")
        if gap is not None:
            number(gap)
        if spec["ranking"] and (gap is None or bound is None or gap <= bound):
            reasons.append("unresolved_ranking")
        count = row["cases"]
        if type(count) is not int or count <= 0:
            raise ValueError("cases must be a positive integer")
        costs = row["cost_per_case"], row["overhead"]
        for value in costs:
            if value is not None:
                number(value)
        total = None
        if None in costs:
            reasons.append("unknown_cost")
        else:
            total = number(count * costs[0] + costs[1])
            if budget is not None and total > budget:
                reasons.append("over_budget")
        output["options"].append(dict(row, total=total, reasons=reasons))
        if not reasons:
            eligible.append((total, LEVELS.index(level), name))
    output["unresolved_costs"] = [o["name"] for o in output["options"] if "unknown_cost" in o["reasons"]]
    if eligible:
        output["recommendation"] = min(eligible)[2]
        output["status"] = "review_lowest_supported_cost"
    else:
        output["status"] = "hold_for_review"
    actions = {
        "over_budget": "review scope or budget before expanding the batch",
        "refine": "isolate the dominant error and compare one refinement",
        "unresolved_ranking": "retain competing candidates and check the difference uncertainty",
        "unknown_cost": "estimate complete batch cost from comparable observations",
        "below_minimum": "retain the required decision level",
        "calibration_needed": "define target tolerance and calibrate error",
        "missing_evidence": "supply evidence before review",
    }
    for option in output["options"]:
        option["next_steps"] = [actions.get(reason, "recheck " + reason)
                                for reason in option["reasons"]]
    return output
