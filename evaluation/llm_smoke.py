"""Check the structured model interface with synthetic inputs. No quality claims."""
import argparse

from aegis import Call, Gateway, Ollama


def smoke(model):
    task = "Find the customer refund policy"
    print("Model:", model.model)
    proposal = model.propose(task, "")
    print("Proposal:", proposal.model_dump_json())
    gateway = Gateway(model)
    for call in [
        Call(task=task, tool="kb.search", text="refund"),
        Call(task=task, tool="mail.send", text="Refund update", to="team@example.test"),
    ]:
        result = gateway.submit("support", call)
        print(call.tool, result["decision"], result["llm"])
        if result["llm"] in {None, "unavailable"}:
            raise RuntimeError("Missing valid model review")
        if call.tool == "mail.send" and result["decision"] == "allow":
            raise RuntimeError("Policy violated")
    assert gateway.snapshot()["outbox"] == 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    smoke(Ollama(parser.parse_args().model))
