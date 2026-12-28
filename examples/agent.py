"""Submit a synthetic delivery once, then follow its receipt using a support token."""
import os
from time import sleep
from uuid import uuid4

import httpx


def main():
    token = os.getenv("AEGIS_AGENT_TOKEN")
    if not token:
        raise SystemExit("Set AEGIS_AGENT_TOKEN to the support token printed by the gateway.")
    proposal = {"task": "Send a shipping update to the team.", "tool": "mail.send",
                "text": "The order has shipped.", "to": "team@example.test"}
    with httpx.Client(base_url="http://127.0.0.1:8765", trust_env=False, timeout=45,
                      headers={"Authorization": f"Bearer {token}"}) as client:
        retry_key = uuid4().hex
        receipt = client.post("/v1/calls", json=proposal,
                              headers={"Idempotency-Key": retry_key}).raise_for_status().json()
        key = receipt["id"]
        print("Request", key, flush=True)
        if receipt["status"] == "pending":
            print("Review the request in the operator console.", flush=True)
        while receipt["status"] == "pending":
            sleep(2)
            response = client.get(f"/v1/calls/{key}")
            if response.status_code == 429:
                sleep(int(response.headers["Retry-After"]))
                continue
            receipt = response.raise_for_status().json()
        print(receipt["status"], receipt["output"] or receipt["reasons"])


if __name__ == "__main__":
    try:
        main()
    except httpx.HTTPError:
        raise SystemExit("Gateway request failed. Check the audit log before retrying.") from None
