"""Nominal PDK scope, expression formatting and SPICE tokenization shared by the port."""
from __future__ import annotations

import re
from collections import defaultdict

from spice_expr import Evaluator, ExprError, number
from spice_parse import split_assignments


NOMINAL = {"sw_stat_global": 0, "sw_stat_mismatch": 0, "fnoicor": 0}
NOTICE = "* Model data copyright 2022 GlobalFoundries PDK Authors. Licensed under Apache-2.0."


def fmt(value: float) -> str:
    return "0" if value == 0 else format(value, ".17g")


class Log:
    def __init__(self):
        self.items = defaultdict(set)

    def add(self, topic: str, detail: str) -> None:
        self.items[topic].add(detail)

    def render(self) -> str:
        lines = ["# GF180MCU conversion log", "",
                 "The build uses deterministic GF180D corners and nominal flicker-noise settings.", ""]
        for topic, entries in self.items.items():
            lines.extend([f"## {topic}", "", *(f"- {detail}" for detail in sorted(entries)), ""])
        return "\n".join(lines)


def numeric(params: dict, card, scope: dict | None = None) -> dict[str, float]:
    """Evaluate only in the global/explicit local scope. Missing instance variables fail the build."""
    env = Evaluator({**params, **(scope or {})}, overrides=NOMINAL)
    values = {}
    for name, expression in card.params:
        try:
            values[name] = number(expression)
        except ExprError:
            values[name] = env.eval(expression)
    return values


def tokens(text: str) -> list[str]:
    """Whitespace split respecting quoted values and groups, adapted from sky130."""
    words, chunk = [], []
    depth = 0
    quote = None
    for char in text:
        if quote:
            if char == quote:
                quote = None
        elif char in "'\"":
            quote = char
        elif char in "({":
            depth += 1
        elif char in ")}":
            depth -= 1
        elif char.isspace() and depth == 0:
            if chunk:
                words.append("".join(chunk))
                chunk.clear()
            continue
        chunk.append(char)
    if chunk:
        words.append("".join(chunk))
    return words


def subckt_header(line: str) -> tuple[str, list[str], dict[str, str]]:
    fields = tokens(line)
    pins = [item for item in fields[2:] if "=" not in item and item.lower() != "params:"]
    params = dict(split_assignments(line))
    return fields[1].lower(), pins, params


def raw_expr(value: str) -> str:
    return value.strip().strip("{}'\"").strip().lower()


def lt_expr(value: str) -> str:
    result = raw_expr(value)
    result = re.sub(r"\btemper\b", "temp", result)
    return result.replace("^", "**").replace("||", "|").replace("&&", "&")


def brace(value: str) -> str:
    return "{" + value + "}"


def tc_factor(linear: str, quadratic: str, tnom: str, dtemp: str) -> str:
    delta = f"(temp+({dtemp})-({tnom}))"
    return f"(1+({linear})*{delta}+({quadratic})*{delta}**2)"


def model(name: str, kind: str, values: dict) -> list[str]:
    pairs = [f"{key}={value if isinstance(value, str) else fmt(value)}" for key, value in values.items()]
    return [f".model {name} {kind}", *("+ " + " ".join(pairs[i:i+5]) for i in range(0, len(pairs), 5))]
