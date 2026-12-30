import json
import struct
from pathlib import Path

import mlx.core as mx
import numpy

STORED_TYPES = {"U32": numpy.uint32, "BF16": numpy.uint16}


class StoredRows:
    def __init__(self, path: Path, entry: dict, start: int):
        self.is_half_precision = entry["dtype"] == "BF16"
        self.rows = numpy.memmap(
            path,
            dtype=STORED_TYPES[entry["dtype"]],
            mode="r",
            offset=start + entry["data_offsets"][0],
            shape=tuple(entry["shape"]),
        )

    def read(self, positions: numpy.ndarray) -> mx.array:
        rows = mx.array(self.rows[positions])
        return rows.view(mx.bfloat16) if self.is_half_precision else rows


class StoredTable:
    def __init__(self, path: Path, name: str, loaded):
        with path.open("rb") as file:
            length = struct.unpack("<Q", file.read(8))[0]
            entries = json.loads(file.read(length))
        self.parts = [
            StoredRows(path, entries[f"{name}.{part}"], 8 + length)
            for part in ("weight", "scales", "biases")
        ]
        self.packing = {"group_size": loaded.group_size, "bits": loaded.bits}

    def packed(self, positions: numpy.ndarray) -> list[mx.array]:
        return [part.read(positions) for part in self.parts]

    def __call__(self, tokens: mx.array) -> mx.array:
        return mx.dequantize(*self.packed(numpy.array(tokens)), **self.packing)


class AnswerTable(StoredTable):
    def __init__(self, path: Path, name: str, loaded, answers: list[int]):
        super().__init__(path, name, loaded)
        self.answers = self.packed(numpy.array(answers))

    def as_linear(self, hidden: mx.array) -> mx.array:
        return mx.quantized_matmul(hidden, *self.answers, transpose=True, **self.packing)


def keep_tables_on_disk(model, path: Path, answers: list[int]) -> None:
    text = model.language_model.model
    prefix = "language_model.model"
    text.embed_tokens = AnswerTable(
        path, f"{prefix}.embed_tokens", text.embed_tokens, answers
    )
    text.embed_tokens_per_layer = StoredTable(
        path, f"{prefix}.embed_tokens_per_layer", text.embed_tokens_per_layer
    )
