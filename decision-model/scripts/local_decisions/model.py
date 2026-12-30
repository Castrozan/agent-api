import copy
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path

import mlx.core as mx
from mlx_lm import load
from mlx_lm.models.cache import make_prompt_cache

from local_decisions.questions import (
    LETTERS,
    DecisionRequest,
    Question,
    answer,
    asked,
    standing_instructions,
)
from local_decisions.tables import keep_tables_on_disk

REUSED_BUFFER_BYTES = 64 * 1024 * 1024
REMEMBERED_INSTRUCTIONS = 4


@dataclass(frozen=True)
class ReadInstructions:
    tokens: list[int]
    state: list


def shared_start(first: list[int], second: list[int]) -> list[int]:
    length = 0
    for one, other in zip(first, second):
        if one != other:
            break
        length += 1
    return first[:length]


class DecisionModel:
    def __init__(self, path: str):
        mx.set_cache_limit(REUSED_BUFFER_BYTES)
        self.model, self.tokenizer = load(path, lazy=True)
        self.letters = [self.letter_token(letter) for letter in LETTERS]
        keep_tables_on_disk(self.model, Path(path) / "model.safetensors", self.letters)
        mx.eval(self.model.parameters())
        self.remembered: OrderedDict[str, ReadInstructions] = OrderedDict()
        mx.eval(self.model(mx.array([[self.letters[0]]])))

    def letter_token(self, letter: str) -> int:
        tokens = self.tokenizer.encode(letter, add_special_tokens=False)
        if len(tokens) != 1:
            raise RuntimeError(f"the model does not read the letter {letter} as one token")
        return tokens[0]

    def prompt(self, instructions: str, content: str) -> list[int]:
        text = self.tokenizer.apply_chat_template(
            [
                {"role": "system", "content": instructions},
                {"role": "user", "content": content},
            ],
            add_generation_prompt=True,
            tokenize=False,
            enable_thinking=False,
        )
        return self.tokenizer.encode(text, add_special_tokens=False)

    def read(self, instructions: str) -> ReadInstructions:
        if instructions in self.remembered:
            self.remembered.move_to_end(instructions)
            return self.remembered[instructions]
        tokens = shared_start(self.prompt(instructions, "A"), self.prompt(instructions, "1"))
        state = make_prompt_cache(self.model)
        self.model(mx.array(tokens)[None], cache=state)
        mx.eval([layer.state for layer in state])
        self.remembered[instructions] = ReadInstructions(tokens, state)
        if len(self.remembered) > REMEMBERED_INSTRUCTIONS:
            self.remembered.popitem(last=False)
        return self.remembered[instructions]

    def probabilities(self, request: DecisionRequest, question: Question) -> list[float]:
        instructions = standing_instructions(question)
        known = self.read(instructions)
        tokens = self.prompt(instructions, asked(request, question))
        if tokens[: len(known.tokens)] != known.tokens:
            raise RuntimeError("the prompt does not start with the instructions already read")
        unread = mx.array(tokens[len(known.tokens) :])[None]
        logits = self.model(unread, cache=copy.deepcopy(known.state))[0, -1]
        chosen = logits[: len(question.choices)]
        return mx.softmax(chosen.astype(mx.float32)).tolist()

    def decide(self, request: DecisionRequest) -> dict:
        return {
            "answers": [
                answer(question, self.probabilities(request, question))
                for question in request.questions
            ]
        }
