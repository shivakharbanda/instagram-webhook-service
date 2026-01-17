"""X-Hub-Signature-256 validation for Meta webhooks."""

import hashlib
import hmac


def verify_signature(payload: bytes, signature: str, secret: str) -> bool:
    """
    Verify Meta's X-Hub-Signature-256 header.

    Args:
        payload: Raw request body bytes
        signature: Value from X-Hub-Signature-256 header
        secret: META_APP_SECRET from environment

    Returns:
        True if signature is valid, False otherwise
    """
    if not signature or not secret:
        return False

    if not signature.startswith("sha256="):
        return False

    expected_signature = hmac.new(
        key=secret.encode("utf-8"),
        msg=payload,
        digestmod=hashlib.sha256,
    ).hexdigest()

    received_signature = signature[7:]  # Remove "sha256=" prefix

    # Use constant-time comparison to prevent timing attacks
    return hmac.compare_digest(expected_signature, received_signature)
