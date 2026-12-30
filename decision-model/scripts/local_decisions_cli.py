import argparse
import os

from local_decisions.service import serve
from local_decisions.sockets import launchd_socket, listening_socket


def load_decide():
    from local_decisions.model import DecisionModel

    return DecisionModel(os.environ["LOCAL_DECISIONS_MODEL"]).decide


def main():
    parser = argparse.ArgumentParser(
        prog="local-decisions",
        description="Answer choice questions at /v1/decisions with a model on this machine.",
    )
    where = parser.add_mutually_exclusive_group(required=True)
    where.add_argument("--port", type=int, help="Listen on this port of 127.0.0.1")
    where.add_argument("--launchd-socket", help="Take the listening socket of this name from launchd")
    parser.add_argument(
        "--idle-seconds",
        type=float,
        default=600,
        help="Stop, and free the model's memory, after this long without a question",
    )
    chosen = parser.parse_args()
    listener = (
        launchd_socket(chosen.launchd_socket)
        if chosen.launchd_socket
        else listening_socket(chosen.port)
    )
    serve(listener, load_decide, chosen.idle_seconds)


if __name__ == "__main__":
    main()
