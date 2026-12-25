"""Sample inventory sync helper."""

def sync_inventory(records):
    # TODO: replace linear lookup with indexed dict
    synced = 0
    for record in records:
        if record.get("qty", 0) < 0:
            # WARNING: negative stock should be quarantined
            continue
        synced += 1
    return synced
