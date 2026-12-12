def cycle_summary(profile_name, steps, water_1, cycle_id=None):
    consumed = 0

    for row in steps:
        action = row.get("action") if isinstance(row, dict) else None

        if isinstance(action, dict) and action.get("accepted") is True:
            litres = action.get("actual_litres", 0)

            if type(litres) in (int, float):
                consumed += litres

        summary = {
            "profile_name": profile_name,
            "steps": steps,
            "water_1": water_1,
            "consumed_1": consumed,
        }

        if cycle_id is not None:
            summary["cycle_id"] = cycle_id

        return summary


def cycle_refusal(profile, steps):
    if not isinstance(steps, list) or not all(isinstance(row, dict) for row in steps):
        return "incomplete_cycle"

    reason = next(
        (row.get("reason") for row in steps if row.get("status") == "refused"), None
    )

    in_order = [row.get("reason") for row in steps] == profile["ordered_steps"]
    confirmed = all(
        row.get("step_index") == index
        and (
            row.get("status") == "skipped"
            or (
                row.get("status") == "confirmed"
                and isinstance(row.get("action"), dict)
                and row["action"].get("accepted") is True
            )
        )
        for index, row in enumerate(steps)
    )

    if in_order and confirmed:
        return None

    return reason or "incomplete_cycle"
