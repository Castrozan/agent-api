import json
import os
import shlex

from agent_api.catalog import describe
from agent_api.contract import CapabilityError
from agent_api.suggestions import option_name, positional_fields, run_command

VALUED_CONTROLS = ("--input", "--input-file", "--operation-id", "--timeout-seconds")
CONTROLS = (*VALUED_CONTROLS, "--allow-paid")
WORD_LISTS = ("command", "choices")


def usage_error(message, next_step):
    return CapabilityError("invalid_usage", message, next_step)


def parsed_json(text):
    try:
        return json.loads(text)
    except ValueError:
        return None


def field_value(field, specification, text):
    kind = specification.get("type")
    if kind == "string" or kind is None:
        return text
    if kind == "array":
        value = parsed_json(text)
        if isinstance(value, list):
            return value
        return shlex.split(text) if field in WORD_LISTS else [text]
    value = parsed_json(text)
    return text if value is None else value


def real_paths(value, specification):
    if isinstance(value, list):
        return [real_paths(item, specification.get("items", {})) for item in value]
    if value and isinstance(value, str) and specification.get("format") == "path":
        return os.path.realpath(os.path.expanduser(value))
    return value


class RunArguments:
    def __init__(self, tokens):
        self.capability = None
        self.entry = None
        self.help = False
        self.controls = []
        self.fields = {}
        self.values = []
        self.command = None
        if "--" in tokens:
            separator = tokens.index("--")
            tokens, self.command = tokens[:separator], tokens[separator + 1 :]
        self.read(list(tokens))

    def read(self, tokens):
        while tokens:
            token = tokens.pop(0)
            if token in ("-h", "--help"):
                self.help = True
            elif token.startswith("--"):
                self.read_option(token, tokens)
            elif self.capability is None:
                self.capability = token
                self.entry = describe(token, tokens)
            else:
                self.values.append(token)

    def read_option(self, token, tokens):
        name, separator, value = token.partition("=")
        if name == "--allow-paid":
            self.controls.append(token)
            return
        if not separator:
            value = self.option_value(name, tokens)
        if name in CONTROLS:
            self.controls.extend([name, value])
        else:
            self.set_field(name[2:].replace("-", "_"), value)

    def specification(self, field):
        if self.entry is None:
            raise usage_error(
                f"The capability comes before {option_name(field)}.",
                "agent-api run CAPABILITY [ARGUMENTS] [OPTIONS]",
            )
        return self.entry["input_schema"]["properties"].get(field, {})

    def option_value(self, name, tokens):
        if name not in CONTROLS:
            specification = self.specification(name[2:].replace("-", "_"))
            if not specification:
                self.refuse_loose_command(name, tokens)
            if specification.get("type") == "boolean":
                explicit = tokens and tokens[0] in ("true", "false")
                return tokens.pop(0) if explicit else "true"
        if not tokens or tokens[0].startswith("--"):
            raise usage_error(
                f"{name} needs a value after it.",
                f"A value that starts with -- is written {name}=VALUE",
            )
        return tokens.pop(0)

    def refuse_loose_command(self, name, tokens):
        properties = self.entry["input_schema"]["properties"]
        for field in positional_fields(self.entry):
            if properties[field].get("type") == "array" and self.values:
                command = [*self.values, name, *tokens]
                raise usage_error(
                    "The job's own command goes after --.",
                    run_command(self.entry, {**self.fields, field: command}),
                )

    def set_field(self, field, text):
        value = field_value(field, self.specification(field), text)
        if isinstance(value, list) and field in self.fields:
            self.fields[field] += value
            return
        if field in self.fields:
            raise usage_error(
                f"{field} is given twice.", f"Keep one {option_name(field)}."
            )
        self.fields[field] = value

    def plain_fields(self):
        values = self.values
        if self.command is None and len(values) == 1 and values[0].startswith("{"):
            whole = parsed_json(values[0])
            if isinstance(whole, dict):
                for name, value in whole.items():
                    self.add_plain(name, value)
                return self.fields
        names = [
            name for name in positional_fields(self.entry) if name not in self.fields
        ]
        properties = self.entry["input_schema"]["properties"]
        listed = [name for name in names if properties[name].get("type") == "array"]
        if self.command is not None:
            if listed:
                self.fields[listed[0]] = self.command
                names.remove(listed[0])
            else:
                values = values + self.command
        elif listed and len(values) > 1:
            raise usage_error(
                "The job's own command goes after --.",
                run_command(self.entry, {**self.fields, listed[0]: values}),
            )
        if len(values) > len(names):
            self.refuse_extra(names, values)
        for name, value in zip(names, values):
            self.fields[name] = field_value(name, properties[name], value)
        return self.fields

    def add_plain(self, name, value):
        if name in self.fields:
            raise usage_error(f"{name} is given twice.", "Give it once.")
        self.fields[name] = value

    def refuse_extra(self, names, values):
        takes = ", ".join(names) if names else "no more plain arguments"
        if len(names) == 1:
            next_step = run_command(
                self.entry, {**self.fields, names[0]: " ".join(values)}
            )
            message = (
                f"{self.capability} takes one plain argument, {takes}, "
                f"and got {len(values)}. Quote a value that has spaces."
            )
        else:
            next_step = f"agent-api run {self.capability} --help"
            message = f"{self.capability} takes {takes}, and got {len(values)}."
        raise usage_error(message, next_step)

    def merged_input(self, whole):
        fields = self.plain_fields()
        if not isinstance(whole, dict):
            raise CapabilityError(
                "invalid_input",
                "The input must be a JSON object.",
                self.entry["example"],
            )
        twice = sorted(set(whole) & set(fields))
        if twice:
            raise usage_error(
                f"{', '.join(twice)} is given both plainly and in the JSON input.",
                "Give it once.",
            )
        return self.with_real_paths({**whole, **fields})

    def with_real_paths(self, inputs):
        properties = self.entry["input_schema"]["properties"]
        return {
            name: real_paths(value, properties.get(name, {}))
            for name, value in inputs.items()
        }
