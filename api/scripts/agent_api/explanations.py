INSPECT = "agent-api operation OPERATION_ID shows the job, its request and its files."
RETRY = "Run the same command again; a job without --operation-id is always a new one."
TOO_BIG = "Ask for less: a smaller page, a shorter recording or a lower --max-height."
REPORT = "This is a fault of the machine's setup or of agent-api: tell its owner."

EXPLANATIONS = {
    "agent_failed": (
        "The agent did not finish.",
        "agent-api operation OPERATION_ID names the folder with its transcript.",
    ),
    "agents_too_deep": (
        "This agent was itself launched by launched agents, and may launch no more.",
        "Do the task yourself, or return it to the agent that launched you.",
    ),
    "harness_unavailable": (
        "This machine does not have that harness.",
        "agent-api run agent.models",
    ),
    "reason_required": (
        "This model or effort is dear, so say why a cheaper one will not do.",
        "Add --reason 'your reason in a few words', or choose from agent-api run model.map",
    ),
    "unknown_effort": (
        "This model does not take that effort.",
        "agent-api run agent.models lists what each model takes.",
    ),
    "models_unavailable": (
        "A harness on this machine did not list its models.",
        "Run it again; name another program with --harness claude or --harness codex.",
    ),
    "unknown_model": (
        "No harness on this machine has that model.",
        "agent-api run agent.models lists them all.",
    ),
    "invalid_capability": ("The capability's name is not valid.", "agent-api discover"),
    "invalid_input": (
        "The input does not fit this capability.",
        "agent-api run CAPABILITY --help",
    ),
    "artifact_changed": (
        "A file this operation kept was changed or removed, so it can no longer be replayed.",
        "Run it again without --operation-id.",
    ),
    "artifact_too_large": ("The job made more than 512 MiB of files.", TOO_BIG),
    "authentication_failed": ("The service refused the account's key.", REPORT),
    "capacity_exceeded": (
        "Two jobs are already running, which is the most at one time.",
        "agent-api operation lists them; run yours again when one has finished.",
    ),
    "crawl_empty": (
        "The crawl fetched no page: the site failed or its robots.txt refused.",
        "Try one page: agent-api run web.scrape URL",
    ),
    "crawl_failed": ("The crawler stopped on an error.", INSPECT),
    "decisions_unavailable": (
        "No local decision service answers on this machine.",
        "Run it on a machine that has the local-decisions service, or decide without it.",
    ),
    "deadline_exceeded": (
        "The job was stopped at its time limit.",
        "Raise it, up to 600 seconds, or 86400 for agents, images and movies: --timeout-seconds N",
    ),
    "directory_not_a_repository": (
        "Only a Git repository can be copied to another machine.",
        "In that directory run: git init && git add -A. Files Git ignores are not copied.",
    ),
    "directory_unavailable": (
        "The directory does not exist where the job runs.",
        "Give --directory an existing directory.",
    ),
    "download_failed": (
        "Nothing could be downloaded from this address.",
        "Check the address: agent-api run download.metadata URL",
    ),
    "download_incomplete": ("The download ended without one complete file.", RETRY),
    "download_refused": (
        "The site refused the download: it wants a sign-in or is limiting requests.",
        "The address may be right. Try again later.",
    ),
    "english_model_requires_english": (
        "The model at model_path only knows English.",
        "Add --language en or give another --model-path.",
    ),
    "execution_failed": ("The job stopped on an unexpected error.", INSPECT),
    "execution_interrupted": ("The job was interrupted.", RETRY),
    "extraction_too_large": (
        "The CSS extraction matched too much on one page.",
        "Use a narrower item_selector or fewer fields.",
    ),
    "fetch_failed": (
        "The page did not answer with success.",
        "Check the address, or try: agent-api run web.scrape URL",
    ),
    "host_command_failed": ("The other machine could not run the job program.", REPORT),
    "host_unavailable": (
        "ssh could not start.",
        "Run it on this machine: --host local",
    ),
    "host_unreachable": (
        "ssh could not reach the other machine, or lost it.",
        "Try again, or run it on this machine: --host local",
    ),
    "task_names_local_file": (
        "A task names a file on this machine, and the agents would run on another.",
        "Add --directory DIRECTORY to run the agents here, or put the text in the task.",
    ),
    "directory_is_local": (
        "A directory is on this machine, so its agents run here.",
        "Leave out --host, or leave out --directory.",
    ),
    "host_unresponsive": (
        "The other machine did not answer in time.",
        "Try again, or run it on this machine: --host local",
    ),
    "input_changed": ("The input file changed while the job ran.", RETRY),
    "invalid_deadline": (
        "The time limit must be a whole number from 1 to 600 seconds, or to 86400 for agents, images and movies.",
        "The job's own limit in compute.submit is --runtime-seconds, up to 86400.",
    ),
    "invalid_host_response": (
        "The other machine answered something unreadable.",
        REPORT,
    ),
    "invalid_inventory": ("The list of compute machines is broken.", REPORT),
    "invalid_json": (
        "The input is not valid JSON.",
        "Give plain arguments instead: agent-api run CAPABILITY --help",
    ),
    "invalid_operation_id": (
        "An operation or job identifier is a lowercase UUID.",
        "agent-api operation lists the recent ones.",
    ),
    "invalid_provider_response": (
        "The service answered something unreadable.",
        INSPECT,
    ),
    "invalid_redirect": (
        "The page redirects without saying where.",
        "Give the final address.",
    ),
    "invalid_selector": (
        "A CSS expression in extraction is not valid.",
        "See agent-api inspect web.crawl",
    ),
    "invalid_toolbox": ("The list of workspaces is broken.", REPORT),
    "invalid_url": (
        "The address must be a complete http or https URL without a password.",
        "Write it whole, such as https://example.com/page",
    ),
    "job_not_found": (
        "No submitted job has this identifier.",
        "Use the job value that compute.submit returned; agent-api operation lists recent ones.",
    ),
    "job_not_loaded": (
        "The other machine no longer holds this job.",
        "Submit it again with compute.submit.",
    ),
    "logs_unavailable": ("The job's output cannot be read.", INSPECT),
    "media_film_unavailable": ("The media-film program is not installed.", REPORT),
    "media_operation_failed": ("The media program did not finish the job.", INSPECT),
    "missing_credentials": (
        "This service has no key on this machine.",
        "Leave out --provider to use the owner's choice, or ask the owner for a key.",
    ),
    "model_sheet_unavailable": ("The model-sheet program is not installed.", REPORT),
    "network_failed": (
        "The network request failed.",
        "Check the address, then try again.",
    ),
    "no_content": (
        "The page has no readable text without running its JavaScript.",
        "Try the rendered page: agent-api run web.scrape URL",
    ),
    "no_speech": ("No speech was heard in the recording.", "Check the recording."),
    "operation_conflict": (
        "This --operation-id already belongs to a different request.",
        "Leave out --operation-id.",
    ),
    "operation_incomplete": (
        "This operation is running, failed or was interrupted, and cannot run again.",
        INSPECT + " Leave out --operation-id to start a new one.",
    ),
    "operation_not_found": (
        "No operation has this identifier.",
        "agent-api operation lists the recent ones.",
    ),
    "path_unavailable": (
        "The job left nothing at this path.",
        "The path is relative to the job's directory; agent-api run compute.logs JOB shows its output.",
    ),
    "permission_denied": ("The service refused this request.", REPORT),
    "private_directory_required": (
        "The state directory must belong to you and be closed to others.",
        "chmod 700 the directory given in --state-directory.",
    ),
    "provider_failed": ("The service failed.", "Try again later."),
    "rate_limited": ("The service is limiting requests.", "Try again later."),
    "request_too_large": (
        "The request is larger than 64 KiB.",
        "Send less text, or split it into several jobs.",
    ),
    "response_too_large": ("The answer is larger than agent-api accepts.", TOO_BIG),
    "single_media_required": (
        "The address holds a playlist or no media.",
        "Give the address of one video or recording.",
    ),
    "socket_exists": (
        "A server already uses this socket, or a stopped one left it behind.",
        "Remove the socket file if no server runs.",
    ),
    "speech_model_unavailable": ("The local speech model is not installed.", REPORT),
    "start_failed": (
        "The job's command could not start.",
        "Check that the program exists on that machine; nothing expands shell syntax.",
    ),
    "state_unavailable": ("The job program cannot use its folder.", REPORT),
    "storage_or_input_failed": ("A file could not be read or written.", INSPECT),
    "subtitles_unavailable": (
        "The video has no subtitles in this language.",
        "Add --language CODE, or download it with download.media and run audio.transcribe.",
    ),
    "too_many_redirects": ("The page redirects too often.", "Give the final address."),
    "tool_failed": ("The program that does this job failed.", INSPECT),
    "tree_copy_failed": ("The directory could not be copied.", RETRY),
    "tree_too_large": (
        "The directory is larger than 512 MiB.",
        "Let Git ignore the large files, or submit a smaller directory.",
    ),
    "unsafe_state_directory": (
        "The state directory is reached through a symbolic link.",
        "Give its real path in --state-directory.",
    ),
    "unsupported_content_type": (
        "The address holds a file, not a web page.",
        "Download it: agent-api run web.download URL",
    ),
    "unsupported_directive": ("No directive has this name.", "agent-api directives"),
    "unsupported_host": (
        "No compute machine has this name.",
        "agent-api run compute.hosts",
    ),
    "unsupported_option": (
        "This provider does not take that option.",
        "agent-api run CAPABILITY --help says which provider takes each option.",
    ),
    "unsupported_target": (
        "This directive cannot point there.",
        "agent-api directives",
    ),
    "translation_model_required": (
        "The packaged speech model cannot translate.",
        "Add --model-path with a multilingual whisper.cpp model that is not turbo.",
    ),
    "unsupported_guide": ("No guide has this name.", "agent-api guide"),
    "unsupported_workspace": (
        "No workspace has this name.",
        "agent-api run toolbox.guide",
    ),
    "voice_required": (
        "This provider needs a voice.",
        "media-speech voices --provider elevenlabs lists the voices; add --voice ID.",
    ),
    "worker_failed": ("The job ended without an answer.", INSPECT),
    "workspace_start_missing": ("The workspace's first file is missing.", REPORT),
}

UNEXPLAINED = ("The job failed.", INSPECT)


def explain(code):
    return EXPLANATIONS.get(code, UNEXPLAINED)
