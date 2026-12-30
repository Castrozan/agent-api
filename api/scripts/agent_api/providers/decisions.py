from agent_api.configuration import provider_registry
from agent_api.contract import CapabilityError
from agent_api.providers.network import NetworkClient

QUESTION = "decision"


def decision_body(chosen):
    return {
        "input": [{"role": "user", "content": chosen["text"]}],
        "questions": [
            {
                "type": "choice",
                "name": QUESTION,
                "instructions": chosen.get("question", "Which choice fits the message best?"),
                "choices": [{"value": choice} for choice in chosen["choices"]],
            }
        ],
    }


class DecisionProvider:
    def preflight(self, request):
        pass

    def execute(self, request, directory, operation_id):
        address = provider_registry()["local-decisions"]["address"]
        with NetworkClient(request.timeout_seconds) as client:
            try:
                result = client.json("POST", address, decision_body(request.input))
            except CapabilityError as error:
                if str(error) != "network_failed":
                    raise
                raise CapabilityError("decisions_unavailable") from None
        answer = result["answers"][0]
        return {key: answer[key] for key in ("choice", "confidence", "probabilities")}
