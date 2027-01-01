import argparse
import json
import os
import shlex
import signal
import sys
import uuid
from pathlib import Path

from agent_api.arguments import RunArguments, usage_error
from agent_api.catalog import capabilities, describe, providers, unknown_capability
from agent_api.contract import MAXIMUM_REQUEST_BYTES, CapabilityError, OperationRequest
from agent_api.files import private_directory
from agent_api.guides import guide_text, list_guides
from agent_api.help_text import (
    COMMON_OPTIONS,
    RUN,
    capability_help,
    discovered,
    overview,
)
from agent_api.suggestions import closest

DISCOVER_GUESSES = ("list", "search", "find", "capabilities", "ls")
INSPECT_GUESSES = ("describe", "schema", "show", "capability", "info")
COMMANDS = (
    "run",
    "discover",
    "inspect",
    "guide",
    "operation",
    "providers",
    "directives",
    "direct",
    "serve",
    "worker",
)


class Command(argparse.ArgumentParser):
    def __init__(self, **options):
        super().__init__(
            allow_abbrev=False,
            formatter_class=argparse.RawDescriptionHelpFormatter,
            **options,
        )

    def error(self, message):
        raise usage_error(f"{message[:1].upper()}{message[1:]}.", f"{self.prog} --help")


class RunCommand(Command):
    def parse_known_args(self, args=None, namespace=None):
        job = RunArguments(list(args))
        if job.help:
            if job.entry is None:
                self.print_help()
            else:
                print(capability_help(job.entry))
            self.exit()
        if job.entry is None:
            raise usage_error(
                "run needs a capability.", "agent-api discover lists them all."
            )
        namespace, extra = super().parse_known_args(job.controls, namespace)
        namespace.job = job
        return namespace, extra


def command_parser(**options):
    kind = RunCommand if options["prog"].endswith(" run") else Command
    return kind(**options)


def add_run(commands):
    help_of = dict(COMMON_OPTIONS)
    run = commands.add_parser(
        "run",
        help="Do one job and print its result.",
        description=RUN,
        usage="agent-api run CAPABILITY [ARGUMENTS] [OPTIONS]",
    )
    inputs = run.add_mutually_exclusive_group()
    inputs.add_argument(
        "--input", metavar="JSON", default="{}", help=help_of["--input JSON"]
    )
    inputs.add_argument(
        "--input-file", metavar="FILE", help=help_of["--input-file FILE"]
    )
    run.add_argument(
        "--timeout-seconds",
        metavar="N",
        type=int,
        help=help_of["--timeout-seconds N"],
    )
    run.add_argument(
        "--operation-id", metavar="UUID", help=help_of["--operation-id UUID"]
    )
    run.add_argument("--allow-paid", action="store_true", help=help_of["--allow-paid"])


def add_discovery(commands):
    discover = commands.add_parser(
        "discover", help="List capabilities, or those that match some words."
    )
    discover.add_argument("query", nargs="*", help="Words to look for.")
    discover.add_argument("--provider", help="Only this provider's capabilities.")
    inspect = commands.add_parser(
        "inspect", help="Show one capability with its JSON Schema."
    )
    inspect.add_argument("capability", help="Name from discover.")
    operation = commands.add_parser(
        "operation", help="Show one past job, or list the latest ten."
    )
    operation.add_argument("operation_id", nargs="?", help="The job's operation_id.")
    operation.add_argument(
        "--whole", action="store_true", help="Print long answers in full."
    )
    guide = commands.add_parser(
        "guide", help="Read how to get a better result, such as a natural picture."
    )
    guide.add_argument("topic", nargs="?", help="Guide or capability name.")
    guide.add_argument("style", nargs="?", help="One of the guide's styles.")
    commands.add_parser(
        "providers", help="List the programs and services behind the capabilities."
    )


def add_directives(commands):
    directives = commands.add_parser(
        "directives", help="Show the owner's standing orders, such as where jobs run."
    )
    directives.add_argument(
        "--guidance",
        action="store_true",
        help="Print one line for each order that points at another machine.",
    )
    direct = commands.add_parser("direct", help="Change one standing order.")
    direct.add_argument("directive", help="Name from directives.")
    direct.add_argument("target", help="One of its targets.")
    direct.add_argument(
        "--no-propagate",
        action="store_true",
        help="Change only this machine, not the owner's other ones.",
    )


def build_parser():
    parser = Command(
        prog="agent-api",
        usage="agent-api COMMAND ...",
        description=overview(),
    )
    parser.add_argument(
        "--state-directory",
        metavar="DIRECTORY",
        type=Path,
        default=Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state"))
        / "agent-api",
        help="Where jobs and their files are kept.",
    )
    commands = parser.add_subparsers(
        dest="command",
        required=True,
        title="commands",
        metavar="COMMAND",
        parser_class=command_parser,
        prog="agent-api",
    )
    add_run(commands)
    add_discovery(commands)
    add_directives(commands)
    serve = commands.add_parser(
        "serve", help="Serve the same jobs over HTTP on a private Unix socket."
    )
    serve.add_argument("--socket", type=Path, help="Path of the socket.")
    commands.add_parser("worker").add_argument("directory", type=Path)
    return parser


def refuse_unknown_command(arguments):
    words = list(arguments)
    if words and words[0] == "--state-directory":
        words = words[2:]
    if not words or words[0].startswith("-") or words[0] in COMMANDS:
        return
    guess, rest = words[0], words[1:]
    near = closest(guess, COMMANDS[:-1])
    known = next((each["id"] for each in capabilities() if each["id"] == guess), None)
    if known:
        meant = shlex.join(["agent-api", "run", known, *(rest or ["--help"])])
    elif guess in INSPECT_GUESSES:
        meant = " ".join(["agent-api inspect", *(rest[:1] or ["CAPABILITY"])])
    elif near and guess not in DISCOVER_GUESSES:
        meant = f"agent-api {near}"
    else:
        meant = "agent-api discover"
        if guess in DISCOVER_GUESSES:
            meant = " ".join([meant, *(word for word in rest if word.isalnum())])
    raise usage_error(
        f"agent-api has no command {guess}. It has: {', '.join(COMMANDS[:-1])}.", meant
    )


def read_input(args):
    if args.input_file == "-":
        data = sys.stdin.buffer.read(MAXIMUM_REQUEST_BYTES + 1)
    elif args.input_file:
        with Path(args.input_file).expanduser().open("rb") as stream:
            data = stream.read(MAXIMUM_REQUEST_BYTES + 1)
    else:
        data = args.input.encode()
    if len(data) > MAXIMUM_REQUEST_BYTES:
        raise CapabilityError("request_too_large")
    try:
        return json.loads(data)
    except (ValueError, UnicodeError) as error:
        raise CapabilityError(
            "invalid_json", f"The input is not JSON: {error}."
        ) from None


def serve_api(args):
    import uvicorn

    from agent_api.transport import create_app

    state_directory = private_directory(args.state_directory)
    socket_path = args.socket or state_directory / "api.sock"
    private_directory(socket_path.absolute().parent)
    if socket_path.exists():
        raise CapabilityError("socket_exists")
    uvicorn.run(
        create_app(state_directory),
        uds=str(socket_path),
        limit_concurrency=8,
        timeout_keep_alive=5,
        access_log=False,
    )
    return 0


def execute_directive(args):
    from agent_api.directives import DirectiveStore

    store = DirectiveStore(args.state_directory)
    if args.command == "directives":
        return {"directives": store.listing()}
    return store.direct(args.directive, args.target, propagate=not args.no_propagate)


def print_guidance(args):
    from agent_api.directives import DirectiveStore

    for line in DirectiveStore(args.state_directory).guidance_lines():
        print(line)
    return 0


def print_discovered(args):
    query = " ".join(args.query)
    entries = capabilities(query, args.provider)
    if not entries:
        error = unknown_capability(query or args.provider, ())
        raise CapabilityError(
            "nothing_found",
            "No capability matches these words.",
            error.next_step if query else "agent-api providers",
        )
    print(discovered(entries))
    return 0


def execute_operation(args):
    from agent_api.operations import OperationStore
    from agent_api.presentation import inspected

    store = OperationStore(args.state_directory)
    if args.operation_id is None:
        return {"operations": store.latest()}
    return inspected(
        store.inspect(args.operation_id),
        store.directory(args.operation_id),
        args.whole,
    )


def execute_run(args):
    from agent_api.agent_progress import AGENT_CAPABILITIES, ProgressReport
    from agent_api.presentation import finished
    from agent_api.runtime import WorkerExecutor
    from agent_api.service import CapabilityService

    request = OperationRequest(
        args.job.capability,
        args.job.merged_input(read_input(args)),
        args.timeout_seconds,
        args.allow_paid,
    )
    watch = (
        ProgressReport(request.input)
        if request.capability in AGENT_CAPABILITIES
        else None
    )
    service = CapabilityService(args.state_directory, WorkerExecutor(watch))
    operation_id = args.operation_id or str(uuid.uuid4())
    try:
        receipt = service.run(operation_id, request)
    except BaseException as error:
        if service.store.exists(operation_id):
            error.operation_id = operation_id
        raise
    return finished(receipt, service.store.directory(operation_id))


def execute(args):
    if args.command == "providers":
        return {"providers": providers()}
    if args.command == "inspect":
        return describe(args.capability)
    if args.command in ("directives", "direct"):
        return execute_directive(args)
    if args.command == "operation":
        return execute_operation(args)
    return execute_run(args)


def execute_mode(args):
    if args.command == "worker":
        from agent_api.worker import execute_worker

        return execute_worker(args.directory)
    if args.command == "serve":
        return serve_api(args)
    if args.command == "discover":
        return print_discovered(args)
    if args.command == "guide":
        print(guide_text(args.topic, args.style) if args.topic else list_guides())
        return 0
    if args.command == "directives" and args.guidance:
        return print_guidance(args)
    print(json.dumps(execute(args), ensure_ascii=False, allow_nan=False, indent=2))
    return 0


def report(error, described):
    operation_id = getattr(error, "operation_id", None)
    if operation_id:
        described["operation_id"] = operation_id
        described["next"] = described["next"].replace("OPERATION_ID", operation_id)
    print(json.dumps(described, ensure_ascii=False, indent=2), file=sys.stderr)
    return 1


def main(arguments=None):
    os.umask(0o077)
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    arguments = sys.argv[1:] if arguments is None else arguments
    try:
        refuse_unknown_command(arguments)
        return execute_mode(build_parser().parse_args(arguments or ["--help"]))
    except CapabilityError as error:
        return report(error, error.described())
    except (OSError, ValueError, TypeError) as error:
        failure = CapabilityError("storage_or_input_failed", f"{error}.")
        return report(error, failure.described())
    except KeyboardInterrupt as error:
        report(error, CapabilityError("execution_interrupted").described())
        return 130
