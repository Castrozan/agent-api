import string
from dataclasses import dataclass

LETTERS = string.ascii_uppercase


class InvalidRequest(Exception):
    pass


@dataclass(frozen=True)
class Choice:
    value: str
    description: str


@dataclass(frozen=True)
class Question:
    name: str
    instructions: str
    choices: tuple[Choice, ...]


@dataclass(frozen=True)
class DecisionRequest:
    system: str
    messages: tuple[str, ...]
    questions: tuple[Question, ...]


def text_of(entry: dict, field: str) -> str:
    value = entry.get(field)
    if not isinstance(value, str):
        raise InvalidRequest(f"{field} must be text")
    return value


def objects_in(entry: dict, field: str) -> list[dict]:
    values = entry.get(field)
    if not isinstance(values, list) or not values:
        raise InvalidRequest(f"{field} must be a list with at least one entry")
    if not all(isinstance(value, dict) for value in values):
        raise InvalidRequest(f"every entry of {field} must be an object")
    return values


def read_choice(entry: dict) -> Choice:
    return Choice(text_of(entry, "value"), entry.get("description") or "")


def read_question(entry: dict) -> Question:
    if entry.get("type") != "choice":
        raise InvalidRequest("the local model answers only questions of type choice")
    choices = tuple(read_choice(choice) for choice in objects_in(entry, "choices"))
    if len(choices) > len(LETTERS):
        raise InvalidRequest(f"a question takes at most {len(LETTERS)} choices")
    return Question(text_of(entry, "name"), entry.get("instructions") or "", choices)


def read_request(body: object) -> DecisionRequest:
    if not isinstance(body, dict):
        raise InvalidRequest("the body must be a JSON object")
    messages = objects_in(body, "input")
    leading = 0
    while leading < len(messages) and messages[leading].get("role") in ("developer", "system"):
        leading += 1
    return DecisionRequest(
        system="\n\n".join(text_of(message, "content") for message in messages[:leading]),
        messages=tuple(text_of(message, "content") for message in messages[leading:]),
        questions=tuple(read_question(question) for question in objects_in(body, "questions")),
    )


def standing_instructions(question: Question) -> str:
    return "\n\n".join(
        part
        for part in (question.instructions, "Answer with the letter of the choice only.")
        if part
    )


def asked(request: DecisionRequest, question: Question) -> str:
    *earlier, latest = request.messages or ("",)
    listed = "\n".join(
        f"{letter}) {choice.value}" + (f": {choice.description}" if choice.description else "")
        for letter, choice in zip(LETTERS, question.choices)
    )
    parts = [request.system, f"Choices:\n{listed}", *earlier, f"Latest message: {latest}"]
    return "\n\n".join(part for part in parts if part)


def answer(question: Question, probabilities: list[float]) -> dict:
    ranked = max(range(len(probabilities)), key=probabilities.__getitem__)
    return {
        "type": "choice",
        "name": question.name,
        "choice": question.choices[ranked].value,
        "confidence": probabilities[ranked],
        "probabilities": [
            {"value": choice.value, "probability": probability}
            for choice, probability in zip(question.choices, probabilities)
        ],
    }
