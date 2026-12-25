"""Sample notification dispatcher."""

def send_alert(channel, message):
    # TODO: add exponential backoff on transient failures
    if not channel:
        raise ValueError("ERROR: notification channel is required")
    return {"channel": channel, "message": message, "status": "queued"}
