"""Shared argument and command specifications."""
from dataclasses import dataclass
from typing import Any, Callable
from .frame import Frame

@dataclass(frozen=True)
class ArgumentSpec:
    name: str
    kind: type = int
    minimum: int | None = None
    maximum: int | None = None
    choices: tuple = ()

    def validate(self, value):
        if type(value) is not self.kind:
            raise ValueError(f"{self.name}: expected {self.kind.__name__}")
        if self.choices and value not in self.choices:
            raise ValueError(f"{self.name}: expected one of {self.choices}")
        if self.minimum is not None and value < self.minimum:
            raise ValueError(f"{self.name}: minimum {self.minimum}")
        if self.maximum is not None and value > self.maximum:
            raise ValueError(f"{self.name}: maximum {self.maximum}")
        return value

    def schema(self):
        result = {"type": "integer" if self.kind is int else "string"}
        if self.minimum is not None:
            result["minimum"] = self.minimum
        if self.maximum is not None:
            result["maximum"] = self.maximum
        if self.choices:
            result["enum"] = list(self.choices)
        return result


@dataclass(frozen=True)
class CommandSpec:
    description: str
    opcode: int
    args: tuple[ArgumentSpec, ...]
    encoder: Any
    query: bool = False
    decoder: Callable[[bytes], object] | None = None
    model_encoder: Callable[..., bytes] | None = None
    query_when: Callable[..., bool] | None = None
    evidence: str = "hardware verification pending"

    def frame(self, *values, model="DitooMic"):
        if len(values) != len(self.args):
            raise ValueError(f"expected {len(self.args)} arguments")
        values = tuple(arg.validate(v) for arg, v in zip(self.args, values))
        payload = self.model_encoder(model, *values) if self.model_encoder else self.encoder(*values)
        return Frame(self.opcode, payload)

    def is_query(self, *values):
        return self.query_when(*values) if self.query_when else self.query

    def decode(self, data):
        return self.decoder(data) if self.decoder else None

    def schema(self):
        return {"description": self.description, "effect": "depends on action" if self.query_when else ("read" if self.query else "write"),
                "evidence": self.evidence,
                "input_schema": {"type": "object", "properties": {a.name: a.schema() for a in self.args},
                                 "required": [a.name for a in self.args], "additionalProperties": False}}


def number(name, minimum=0, maximum=255):
    return ArgumentSpec(name, int, minimum, maximum)


def choice(name, *values):
    return ArgumentSpec(name, type(values[0]), choices=values)


def u16(value):
    return value.to_bytes(2, "little")


def empty():
    return b""


def one(value):
    return bytes([value])

Argument = ArgumentSpec
Feature = CommandSpec

def ext(subcommand, *data):
    return bytes([subcommand, *data])


def binary(name):
    return number(name, 0, 1)


def rgb():
    return (number("red"), number("green"), number("blue"))
