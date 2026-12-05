
import json
from pathlib import Path

RULES_FILE = Path(__file__).resolve().parent / "data" / "schemes.json"


def load_schemes():
    with open(RULES_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


def check_eligibility(profile):

    results = []

    for scheme in load_schemes():

        rules = scheme.get("verified_rules", [])

        if not rules:
            results.append({
                "name": scheme["name"],
                "state": scheme.get("state", "Central"),
                "status": "Needs manual verification",
                "reason": "No verified eligibility rules are configured yet.",
                "source_url": scheme.get("official_url", "")
            })
            continue

        failed = []
        unknown = []

        for rule in rules:

            field = rule.get("field")
            operator = rule.get("operator")
            expected = rule.get("value")
            actual = profile.get(field)

            if actual is None or str(actual).strip() == "":
                unknown.append(rule.get("description", field))
                continue

            try:

                if operator == "eq":
                    matched = str(actual).strip().casefold() == str(expected).strip().casefold()

                elif operator == "neq":
                    matched = str(actual).strip().casefold() != str(expected).strip().casefold()

                elif operator == "lte":
                    matched = float(actual) <= float(expected)

                elif operator == "gte":
                    matched = float(actual) >= float(expected)

                elif operator == "in":
                    matched = str(actual).strip().casefold() in {
                        str(value).strip().casefold() for value in expected
                    }

                else:
                    unknown.append(rule.get("description", field))
                    continue

            except (TypeError, ValueError):
                unknown.append(rule.get("description", field))
                continue

            if not matched:
                failed.append(rule.get("description", field))

        if failed:
            status = "May not meet configured criteria"
            reason = "Does not meet: " + "; ".join(failed)

        elif unknown:
            status = "Not enough information"
            reason = "Please verify: " + "; ".join(unknown)

        else:
            status = "Potentially eligible"
            reason = (
                "The profile matches configured rules. "
                "Final approval is decided by the government authority."
            )

        results.append({
            "name": scheme["name"],
            "state": scheme.get("state", "Central"),
            "status": status,
            "reason": reason,
            "source_url": scheme.get("official_url", "")
        })

    return results
