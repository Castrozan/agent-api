from agent_api.configuration import provider_uses
from agent_api.contract import CapabilityError
from agent_api.suggestions import (
    accepted_fields,
    closest,
    positional_fields,
    run_command,
)


def renamed_fields(unknown, missing, inputs, properties):
    renamed = {}
    free = [name for name in properties if name not in inputs]
    for name in unknown:
        match = closest(name, [each for each in free if each not in renamed.values()])
        if match is None and len(unknown) == len(missing) == 1:
            match = missing[0]
        if match is not None:
            renamed[name] = match
    return renamed


def value_problem(error):
    field = ".".join(map(str, error.absolute_path))
    specification = error.schema
    value = repr(error.instance)
    if len(value) > 60:
        value = value[:60] + "..."
    if error.validator == "enum":
        choices = ", ".join(map(str, specification["enum"]))
        return f"{field} is {value}, but must be one of: {choices}"
    if error.validator == "type":
        return f"{field} is {value}, but must be of type {specification['type']}"
    if error.validator in ("minimum", "maximum"):
        return (
            f"{field} is {value}, but its {error.validator} is {error.validator_value}"
        )
    if error.validator == "maxLength":
        return f"{field} is longer than {error.validator_value} characters"
    if error.validator == "minLength":
        return f"{field} is empty"
    return f"{field or 'input'}: {error.message[:160]}"


def corrected_values(errors, inputs):
    corrected = {}
    for error in errors:
        path = list(error.absolute_path)
        if error.validator != "enum" or len(path) != 1:
            return None
        match = closest(str(error.instance), map(str, error.validator_value))
        if match is None:
            return None
        corrected[path[0]] = match
    return {**inputs, **corrected}


def input_error(entry, inputs, errors):
    schema = entry["input_schema"]
    unknown = [name for name in inputs if name not in schema["properties"]]
    missing = [name for name in schema["required"] if name not in inputs]
    values = [
        error
        for error in errors
        if error.absolute_path
        or error.validator not in ("additionalProperties", "required")
    ]
    problems = [f"no field is called {name}" for name in unknown]
    problems += [f"{name} is missing" for name in missing]
    problems += [value_problem(error) for error in values]
    renamed = renamed_fields(unknown, missing, inputs, schema["properties"])
    corrected = corrected_values(values, inputs)
    unnamed_provider = missing == ["provider"] and not unknown and not values
    solved = (
        corrected is not None
        and set(renamed) == set(unknown)
        and set(missing) <= set(renamed.values())
    )
    if solved:
        next_step = run_command(
            entry, {renamed.get(name, name): each for name, each in corrected.items()}
        )
    elif unnamed_provider:
        problems = ["name a provider: " + provider_uses(entry["id"])]
        next_step = run_command(entry, {**inputs, "provider": "PROVIDER"})
    elif "command" in positional_fields(entry) and unknown:
        next_step = "Put the job's own command after --: " + entry["example"]
    else:
        next_step = entry["example"]
    return CapabilityError(
        "invalid_input",
        f"{entry['id']}: " + "; ".join(problems) + ".",
        next_step,
        accepted_fields(entry),
    )
