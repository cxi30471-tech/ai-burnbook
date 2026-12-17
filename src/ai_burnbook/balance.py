"""Optional relay/API balance fetching.

Keys are read from an environment variable named in the ledger (``key_env``)
and are never written to disk. Only well-known balance endpoints are tried,
and only against the base URL the user recorded for their own account.
"""

from __future__ import annotations

import json
import os
import urllib.request

# NewAPI / One-API style relays report quota units; 500_000 units = $1 is the
# long-standing convention on those panels. Treated as an estimate.
NEWAPI_QUOTA_PER_USD = 500_000


def parse_balance_payload(payload: dict) -> float | None:
    """Extract a remaining balance (major currency units) from known shapes."""
    if not isinstance(payload, dict):
        return None
    data = payload.get("data") if isinstance(payload.get("data"), dict) else payload
    # sub2api / generic: {"remaining": 12.3} or {"balance": 12.3}
    for key in ("remaining", "balance", "remaining_balance", "credit_balance"):
        value = data.get(key)
        if isinstance(value, (int, float)):
            return float(value)
    # NewAPI token usage: {"data": {"total_available": 1500000, ...}}
    available = data.get("total_available")
    if isinstance(available, (int, float)):
        return float(available) / NEWAPI_QUOTA_PER_USD
    # OpenAI-style billing: hard limit minus usage is handled by caller pairing;
    # a lone hard_limit_usd is a limit, not a balance, so ignore it.
    return None


def fetch_balance(item: dict, timeout: float = 10.0) -> float:
    base = (item.get("base_url") or "").rstrip("/")
    if not base:
        raise ValueError(f"{item.get('name')}: no base_url recorded")
    key_env = item.get("key_env") or ""
    key = os.environ.get(key_env, "") if key_env else ""
    if not key:
        raise ValueError(
            f"{item.get('name')}: set the API key in environment variable {key_env or '(key_env not recorded)'}; "
            "BurnBook never stores keys in the ledger"
        )
    paths = ["/api/usage/token/", "/v1/usage", "/api/user/self"]
    errors = []
    for path in paths:
        request = urllib.request.Request(
            base + path,
            headers={"Authorization": f"Bearer {key}", "Accept": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                payload = json.loads(response.read().decode("utf-8", "replace"))
        except Exception as exc:  # noqa: BLE001 - report and try the next known shape
            errors.append(f"{path}: {exc}")
            continue
        balance = parse_balance_payload(payload)
        if balance is not None:
            return balance
        errors.append(f"{path}: unrecognised response shape")
    raise RuntimeError(f"{item.get('name')}: could not read balance ({'; '.join(errors)})")
