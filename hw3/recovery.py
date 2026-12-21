"""Offline checks for the interrupted group. Pass actual timing IDs to audit."""
def remaining(orders, completed):
    ids = [row["id"] for row in orders]
    if len(set(ids)) != len(ids) or set(completed).difference(ids):
        raise ValueError("Duplicate or unrelated order ID")
    return [row for row in orders if row["id"] not in completed]


def audit(before, after, drawn):
    changed = [key for key, digest in before.items() if after.get(key) != digest]
    return dict(completed_before_interruption=sorted(before),
                generated_on_resume=sorted(set(drawn)),
                regenerated_count=len(set(before).intersection(drawn)),
                changed_or_missing=sorted(changed))
