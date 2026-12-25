"""Trusted in-process host only. Give untrusted agents scoped HTTP credentials."""
from aegis import Call, Gateway

gateway = Gateway()
proposal = Call(task="Tell the team about the delivery", tool="mail.send",
                to="team@example.test", text="The delivery arrived.")
receipt = gateway.submit("support", proposal)
print(receipt["status"], receipt["reasons"])
if receipt["status"] == "pending":
    print(gateway.snapshot()["pending"][0]["call"])
    answer = input("Simulate this delivery once? [y/N] ")
    print(gateway.resolve(receipt["id"], answer.lower() == "y")["status"])
