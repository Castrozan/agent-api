import hashlib
import os
import shlex
import stat
from difflib import get_close_matches
from pathlib import Path

from agent_api.contract import MAXIMUM_ARTIFACT_BYTES, CapabilityError, canonical_json


def private_directory(path):
    path = Path(path).expanduser().absolute()
    if path.resolve() != path:
        raise CapabilityError("unsafe_state_directory")
    path.mkdir(parents=True, mode=0o700, exist_ok=True)
    metadata = path.stat()
    if metadata.st_uid != os.geteuid() or stat.S_IMODE(metadata.st_mode) & 0o077:
        raise CapabilityError("private_directory_required")
    return path


def missing_file(path):
    try:
        names = os.listdir(path.parent)
    except OSError:
        return CapabilityError(
            "input_unavailable",
            f"There is no file at {path}: its folder cannot be read either.",
            "Give the path of an existing file.",
        )
    near = get_close_matches(path.name, names, 1, 0.6)
    return CapabilityError(
        "input_unavailable",
        f"There is no file at {path}.",
        f"Perhaps you mean {path.parent / near[0]}"
        if near
        else f"See what is there: ls {shlex.quote(str(path.parent))}",
    )


def input_file(value):
    path = Path(value).expanduser()
    try:
        metadata = path.lstat()
    except OSError:
        raise missing_file(path) from None
    refusals = (
        (path.is_absolute(), "is not an absolute path", "Give the whole path."),
        (
            stat.S_ISREG(metadata.st_mode) and path.resolve() == path,
            "is a directory, a symbolic link or another special file",
            f"Give the file itself: {path.resolve()}",
        ),
        (
            metadata.st_uid == os.geteuid(),
            "belongs to another user",
            "Copy it, then give the copy.",
        ),
        (
            metadata.st_size <= MAXIMUM_ARTIFACT_BYTES,
            "is larger than 512 MiB",
            "Take only the sound, or cut it into parts, with ffmpeg.",
        ),
    )
    for accepted, reason, next_step in refusals:
        if not accepted:
            raise CapabilityError("invalid_input_file", f"{path} {reason}.", next_step)
    return path


def file_digest(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def write_json(path, value):
    temporary = path.with_suffix(".pending")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(canonical_json(value))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def describe_artifacts(directory):
    artifacts = []
    total_bytes = 0
    for path in sorted(directory.glob("*")):
        if path.name in (
            "request.json",
            "result.json",
            "worker.log",
            "submission.json",
        ):
            continue
        metadata = path.lstat()
        if not stat.S_ISREG(metadata.st_mode):
            raise CapabilityError("invalid_artifact")
        total_bytes += metadata.st_size
        if total_bytes > MAXIMUM_ARTIFACT_BYTES:
            raise CapabilityError("artifact_too_large")
        artifacts.append(
            {
                "path": path.name,
                "size_bytes": metadata.st_size,
                "sha256": file_digest(path),
            }
        )
    return artifacts


def verify_artifacts(directory, artifacts):
    for artifact in artifacts:
        path = directory / artifact["path"]
        valid = (path.parent == directory, not path.is_symlink(), path.is_file())
        if not all(valid):
            raise CapabilityError("artifact_changed")
        if (path.stat().st_size, file_digest(path)) != (
            artifact["size_bytes"],
            artifact["sha256"],
        ):
            raise CapabilityError("artifact_changed")
