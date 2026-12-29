from agent_api.catalogs.local import about, capability, object_schema, path, text

JOB = about("Job value that compute.submit returned.", text(36))
RELATIVE_PATH = about(
    "Path inside the job's directory.", {**text(), "pattern": "^[^-/]"}
)


def submit_capability():
    return capability(
        "compute.submit",
        "--directory . --cpu-percent 400 -- cargo build --release",
        "systemd",
        "Start a command as a resource-limited job on a compute host and return at once; the host defaults to "
        "the compute.placement directive, directory is a local path that is copied to the host when it is "
        "another machine, and the returned job feeds status, logs, cancel and fetch.",
        object_schema(
            {
                "command": about(
                    "Program and its arguments, after --.",
                    {
                        "type": "array",
                        "minItems": 1,
                        "maxItems": 64,
                        "items": {"type": "string", "maxLength": 4096},
                    },
                ),
                "host": about("Machine name from compute.hosts.", text(63)),
                "directory": about(
                    "Where the command runs. For another machine it must be a Git "
                    "repository, and is copied there.",
                    path(),
                ),
                "memory_megabytes": about(
                    "Memory limit.",
                    {
                        "type": "integer",
                        "minimum": 64,
                        "maximum": 65536,
                        "default": 2048,
                    },
                ),
                "cpu_percent": about(
                    "Processor limit; 100 is one core.",
                    {
                        "type": "integer",
                        "minimum": 10,
                        "maximum": 6400,
                        "default": 100,
                    },
                ),
                "runtime_seconds": about(
                    "The job is stopped after this time.",
                    {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": 86400,
                        "default": 3600,
                    },
                ),
            },
            ["command"],
        ),
    )


def compute_capabilities():
    return [
        capability(
            "compute.hosts",
            "",
            "systemd",
            "List compute hosts with their system, size and trust tier; contacts no host.",
            object_schema({}, []),
        ),
        {
            **submit_capability(),
            "directive": {"id": "compute.placement", "input": "host"},
        },
        capability(
            "compute.status",
            "JOB",
            "systemd",
            "Report whether a submitted job is running, succeeded, failed or unknown, with its exit code.",
            object_schema({"job": JOB}, ["job"]),
        ),
        capability(
            "compute.logs",
            "JOB --lines 50",
            "systemd",
            "Return the most recent output lines of a submitted job from its host.",
            object_schema(
                {
                    "job": JOB,
                    "lines": about(
                        "Last lines to show.",
                        {
                            "type": "integer",
                            "minimum": 1,
                            "maximum": 2000,
                            "default": 200,
                        },
                    ),
                },
                ["job"],
            ),
        ),
        capability(
            "compute.cancel",
            "JOB",
            "systemd",
            "Stop a submitted job and release it; a finished job stays inspectable until cancelled.",
            object_schema({"job": JOB}, ["job"]),
        ),
        capability(
            "compute.fetch",
            "JOB target/result.txt",
            "systemd",
            "Retrieve a file or directory a submitted job left in its working directory as the tar artifact "
            "fetch.tar; relative_path is relative to that directory.",
            object_schema(
                {"job": JOB, "relative_path": RELATIVE_PATH}, ["job", "relative_path"]
            ),
        ),
    ]
