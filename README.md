# Private agent capability API

`agent-api` extends the media APIs with one discover/inspect/run interface. The CLI and optional HTTP transport share a
Python service, JSON Schemas and durable operation store. Provider credentials and subprocesses stay inside adapters. It
runs on demand on NixOS and Darwin; installation starts no daemon and adds no per-agent MCP process.

```sh
agent-api --help
agent-api run audio.transcribe recording.mp4
agent-api run speech.generate "The meeting starts at noon" --provider kokoro
agent-api run download.subtitles 'https://www.youtube.com/watch?v=VIDEO' --language pt
agent-api run web.crawl --input-file crawl.json
agent-api discover transcribe
agent-api inspect audio.transcribe
agent-api operation
```

The help lists every capability with a call to copy, and `run CAPABILITY --help` shows one capability's options. The main
input is a plain argument and every other input is an option of the same name; `--input` takes the same inputs as JSON,
and `--input-file` reads that JSON from a file, or from standard input with `-`. The command makes local paths absolute.
Discovery and help never execute providers or create operation state. `media.providers` reads existing media model
catalogs, and `movie.schema` reads the scene contract. `model.map` reads every declared model at each effort with its
intelligence, output speed and cost per task from the `model-sheet` command on `PATH`.

`decision.choose` picks one of up to 26 answers about a text and gives each a probability. It asks `local-decisions`, a
service that runs Gemma 4 E4B on an Apple silicon Mac and answers `POST /v1/decisions` in the shape of the OpenAI
Decisions API, for questions of type `choice`. `local-decisions --launchd-socket NAME` takes its socket from launchd, so
the model, about 5 GB, loads on the first question and leaves memory after ten minutes without one. The address is
`local-decisions` in `api/config/providers.json`. Its probabilities are often near 1 even when it is wrong.

A result is one JSON object on standard output: `files` with full paths, `output`, `operation_id`, `elapsed_seconds` and
`charge_usd`. A text above 12,000 characters shows its start and end and names the file that holds all of it. A failure
exits with a status other than zero and prints, on standard error, a stable `error` code, a `message`, what to do `next`
and, for a wrong input, the fields it `accepts`. The sentences for each code live in `explanations.py`.
`agent-api operation` lists the last ten jobs, which finds a job whose caller was stopped.

`agent.run` launches another agent with its own tools and returns its answer; `agent.swarm` launches one per task and
returns every answer, also when some fail. Both need a model and an effort. A model without a harness goes to the first
harness that has it, in the order of `api/config/harnesses.json`, which holds each harness's command, its models and the
models that need a `--reason`. The answer carries `session`, for a follow-up with `--session`, and `tool_calls`: an
answer that needed a tool and shows 0 was made up. The caller waits, so run it in the background. An agent works with
the permissions its own harness is configured with.

An effort the model does not take is refused before anything starts; `agent.models` lists what each model takes, `none`
where it has no levels. While agents run, standard error names each answer's file as it lands, and `agent-api operation
ID` shows the counts, the answers so far and how long each running agent has been quiet; both also work after a timeout.
`tokens` counts `input`, `cached_input` and `output` per agent and in total. A Codex follow-up counts its whole session.
`cost_usd` appears only where the harness reports one: Claude Code's is the list price, not a bill, and on a
subscription nothing is charged. `caller_marks` in `harnesses.json` names the variables that mark the caller's own
session, which launched agents do not inherit.
A swarm runs on the host the `compute.placement` directive names, as a detached job there, so a lost connection does not
stop it; the caller checks on it every ten seconds and its transcripts stay on that host. Its agents start in an empty
directory. `--directory` keeps the agents on this machine, and a task that names a file here is refused without it.
`agent.run` stays here unless `--host` names a machine. Every swarm takes its agents' places from one set of locks per
machine, sized by `swarm_agents_at_once` in `harnesses.json`, so the limit holds across all sessions; the kernel frees a
place when its swarm dies. Agents launched by agents have places of their own, so they cannot wait on their parents.

Adding a harness takes an entry there and a reader of its output in
`agent_events.py`.

`toolbox.guide` leads from quick jobs to deep work. Without a name it lists the workspaces this machine's owner keeps for
big jobs, each with its use, host, folder and first file; with a name it returns that first file, or names the host to
read it on. The list is the JSON file named by `AGENT_API_TOOLBOX`, supplied by Nix through `toolboxFile`: an array of
objects with `name`, `use`, `host`, `directory` and `start`.

`film.guide` is the entry point for making a film from code. Without a style it lists them: `story` draws places and
characters with Blender, `motion` draws type and shapes with three.js, `camcorder` draws scenes as hand-held tape or
hand-cranked film with three.js. With a style it returns the full guide and the `media-film` commands that draw, score,
cut and check the film.
Image, speech, movie and native video operations call the existing public CLIs with the gateway's UUID as their child
operation ID. Existing direct consumers keep their interfaces and state.

Local extraction uses Trafilatura, downloads use yt-dlp or HTTP, audio/video inspection and conversion use FFmpeg,
transcription uses Hex or whisper.cpp, and document conversion uses Pandoc. These local paths have no provider fee;
hardware, network and electricity still cost resources. Trafilatura does not execute JavaScript. Pandoc's supported readers are
listed in the capability schema; PDF conversion is not included. yt-dlp's site support changes upstream; some sites
require authentication or a JavaScript runtime. This API does not import browser cookies. A site that turns a download
away gives `download_refused`; any other failure, a wrong address included, gives `download_failed`.

Quick jobs need one input, and speech also names its provider. `speech.generate` takes `text` and `provider`: `kokoro`
for ordinary lines, `elevenlabs` for big work or when quality matters. It speaks `en-us` with the configured voice
unless `language` or `voice` says otherwise; ElevenLabs needs a `voice`. `download.media` takes `url` and
joins the best picture up to `max_height`, 1080 by default, with the best sound. `download.subtitles` takes `url` and
returns the captions as text and VTT, preferring written subtitles to automatic ones, in `language` or `en`.

For transcription, supply an absolute `path` and optionally `language`. Hex writes the text wherever its command is
installed, with the model chosen in Hex, so a running Hex loads nothing more. Without Hex, or with `provider` set to
`whisper-cpp`, the packaged multilingual Whisper large-v3-turbo weights write JSON, text and SRT; `model_path` replaces
those weights and selects `whisper-cpp`. An English-only `.en.` Whisper model requires `language: "en"`; other models
can use `auto`. The WAV is retained. A Hex refusal ends in Hex's own code, such as `hex_no_speech`, and never switches
provider.

Two cloud services answer when `provider` names them: `gemini` runs Gemini Transcribe 1, free on a key without billing,
and `elevenlabs` runs Scribe v3, which is paid and approved. Both return text, word times, SRT and speaker
labels; Gemini labels speakers only up to 15 minutes. They read `GEMINI_API_KEY` or `ELEVENLABS_API_KEY`, or the files
`gemini-api-key` and `elevenlabs-api-key` in `~/.secrets`. The service's reply is retained as `provider-reply.json`.

Whisper runs on the graphics card, a dedicated one first, and on half the processor cores when no card can take the job.
The default 180 seconds cover about an hour of speech on a dedicated laptop card and about three minutes on a processor
alone; a longer recording ends in `deadline_exceeded` unless `--timeout-seconds` is raised, up to 600.

Services differ in what they take: `vocabulary` spells names right, `clean` drops filler words, `translate` writes
English, and `speakers`, `label_speakers`, `entities`, `redact` and `instructions` belong to ElevenLabs. Left without a
provider, a job goes to the first default that takes every option given. A provider that lacks one refuses with
`unsupported_option`, naming those that have it.
Input files must be owned regular files with canonical absolute paths, at most 512 MiB. Their checksums participate in
operation identity, so replacing a file at the same path conflicts with successful replay.

`web.search` asks Exa and turns to Parallel when Exa fails, is rate-limited or finds nothing; the result names the one
that answered. `web.scrape` renders a page through Firecrawl. All three are used anonymously: the adapters read no account
credentials, and rate limits and failures never trigger an account-billed fallback. Searches and page reads run beside
the two long jobs allowed at one time.

`image.generate` takes `prompt` and draws with the default provider. Write the prompt as a full caption: subject,
setting, light, style, and any lettering in quotes. `references` gives one to ten pictures to edit, or to keep a
character, object or style from; every provider takes them. `width` and `height` ask the local model for exact pixels.
`provider` can name `google`, `gemini` or `chatgpt` instead: the result then has status `browser_needed` and lists the
steps for the calling agent to make the image on that site, in the user's own signed-in browser. Without a named
provider the default order is tried, and a site in it returns the browser steps. Every result names its provider.

The local model draws on the host the `compute.placement` directive names, as a detached job there like a swarm, unless
`--host` names another machine. References travel along and the picture comes back. A machine draws one picture at a
time, waits until its NVIDIA card has room, and tries once more when another program took that room. Work on the card that
holds `~/.cache/anime-kit/card.lock` takes turns with it, and may draw a picture itself while it does. When the host cannot
be reached or has not drawn it within 15 minutes, the next default provider takes over.

`image.handwrite` writes words on a blank surface in a picture, such as a chalkboard or a sign, in one of 1,192
real people's handwriting, because image models draw lettering that looks like a font. It takes the picture, the
lines and the surface's four corners in pixels, runs on the machine with
[PenGPT](https://github.com/greydanus/pengpt) and costs nothing. Accents and `$` are added as extra strokes. `--material felt --layout price-card`
writes a market price card the way street vendors do.

`agent-api guide` lists the guides to better results. `agent-api guide image` gives the rules for every picture and the
styles; `agent-api guide image photo` adds the advice for one style, such as the lens, grain and glare that make a photo
look taken rather than rendered. A guide is one file, `api/config/guides/NAME.json`, with `use`, `always` and `styles`.
Adding a file adds a guide, and the help of every capability called `NAME.something` then points to it.

Tools and providers are settings, not code. `api/config/capabilities.json` lists every tool with its inputs, and
`api/config/providers.json` maps each job to its providers: whether each is `paid`, whether the owner `approved` paying
for it, its voices, the `options` it takes beyond the common inputs, the `use` that help gives for it, and the `default`
order used when a request names no provider. A job without a `default` requires a provider. The help, the payment check
and the reported charge all read that mapping. `AGENT_API_PROVIDERS`, or `providersFile` in the Nix package, names an
owner's file whose jobs override it:

```json
{"audio.transcribe": {"default": ["whisper-cpp"]},
 "speech.generate": {"providers": {"elevenlabs": {"voices": {"en-us": "VOICE_ID"}}}}}
```

An unknown job, an unknown provider or a paid default without approval is refused. A paid provider that is not approved
needs `--allow-paid` or HTTP `allow_paid: true`. It grants account use, not a price reservation or dollar cap. The gateway does
not create accounts, provision keys, buy credits or switch providers after a failure. API credentials and billing remain
separate from agent harness subscriptions.

## Programmatic crawling

`web.crawl` runs Scrapy over HTTP without opening or connecting to a browser. It follows links only within the starting
URL's exact origin, including scheme and port. Supply the final HTTPS URL when a site redirects from HTTP. It respects
robots.txt, disables cookies, proxies and retries, and downloads one response at a time with a 250 ms delay.

```sh
agent-api run web.crawl https://docs.scrapy.org/en/2.13/ --max-pages 5 --max-depth 1
```

The default is ten distinct page targets and two link levels below the starting page. `max_pages` accepts 1 through 50;
`max_depth` accepts 0 through 5. Failed or robots-excluded targets consume page slots. Robots and redirects can add HTTP
requests; redirects are limited to five hops and cannot leave the origin. Each response is limited to 1 MiB, and the
operation uses the gateway's existing deadline. JavaScript is not executed.

Optional `extraction` defines a CSS `item_selector` and named CSS expressions in `fields`:

```json
{
  "url": "https://example.com/catalogue",
  "max_pages": 1,
  "extraction": {
    "item_selector": "article.product",
    "fields": { "title": "h2::text", "link": "a::attr(href)" }
  }
}
```

Each field returns its first match as a string, or null when absent. Relative links remain relative to that page's URL.
Extraction accepts at most 20 fields, 1,000 records per page and 16,384 characters per field; oversized extraction is
reported as a page error. Page content and extracted records are retained in `crawl.jsonl`, one JSON object per page.
The receipt returns page summaries, errors and the artifact name. Partial crawls expose their failed pages; a crawl with
no successful pages fails. Successful replay reads the retained artifact without fetching the site again.

## Durable operations and limits

State defaults to `$XDG_STATE_HOME/agent-api`, or `~/.local/state/agent-api`. Its directory requires mode 0700. Each
canonical UUID claims one operation transactionally in SQLite. Successful identical requests replay without a worker or
provider preflight, after checking retained artifact checksums. Changed requests conflict. Running, failed and
interrupted UUIDs cannot submit again. Deadlines and payment permission are part of request identity.

The API permits two active jobs per state directory, 1 to 600 seconds per job or up to 86400 for agents, images and
movies, 64 KiB of request JSON, 4 MiB of result JSON and 512 MiB of retained artifacts per operation. Workers run in
separate process groups; deadline cleanup interrupts them, then kills an unresponsive group after five seconds. Expired
leases release concurrency slots and mark operations interrupted without resubmitting them. Retention is persistent;
this interface does not delete old jobs.

Media child IDs are recorded before dispatch. A local timeout does not cancel a cloud job or establish that it was free.
Inspect the retained operation and its media child receipt before deciding how to recover. The gateway never retries
submission.

## Directives

A directive is a standing order with a fixed target set, chosen by the user. When a capability's entry names a directive
and the request leaves the governed input out, the service fills that input with the directive's current target before
the operation is claimed. An explicit input value always wins. The first directive, `compute.placement`, governs the
`host` input of `compute.submit`, `image.generate` and, without `--directory`, `agent.swarm`; its targets are the inventory hosts and its default is `local`.

```sh
agent-api directives
agent-api directives --guidance
agent-api direct compute.placement <host>
agent-api direct compute.placement <host> --no-propagate
```

`directives` lists every directive with its targets, current target and guidance sentence, and creates no state.
`direct` accepts only a target from the inventory; any other target fails with `unsupported_target` and leaves the
previous target in place. Choices are stored in `directives.json` in the state directory, one file per machine.

`direct` writes locally, then runs `agent-api direct <id> <target> --no-propagate` over ssh on every inventory host
that is reached over ssh and has `owned` trust, one after another. The result carries `"propagated": {"<host>":
true|false}`. An unreachable or failing host is reported as `false` and never fails the local change, and it keeps its
old target until the next `direct`. A target names the same machine everywhere, so `kira` is local on kira and ssh on
the others.

`directives --guidance` prints one line per directive whose current target resolves to a host reached over ssh, and
nothing at all otherwise. A session-start hook passes that output to every agent session as context. It stays silent
for `local` and for the machine's own name.

The resolved target is part of the request identity, so replaying one UUID after its directive moved conflicts. A
stored target that has left the inventory fails with `unsupported_target` instead of falling back to the default.
Discovery shows which directive governs each capability. The HTTP transport does not expose directives.

## Remote compute

`compute.hosts` lists the compute hosts with their system, size and trust tier, and contacts none of them.
`compute.submit` starts a command as a resource-limited job on a host and returns at once, with the `job` (the submit
operation's UUID), the `host`, the `runner` and `limits_enforced`. `compute.status`, `compute.logs`, `compute.cancel`
and `compute.fetch` take that `job`.

```sh
agent-api run compute.submit --directory /path/to/repository -- nix run nixpkgs#hello
agent-api run compute.status JOB
agent-api run compute.logs JOB --lines 50
agent-api run compute.fetch JOB result.txt
agent-api run compute.cancel JOB
```

The gateway drives `agent-api-job`, a standard-library program installed on every machine: directly for `local`, and as
`ssh -o BatchMode=yes -o ConnectTimeout=10 <ssh_alias> -- <quoted agent-api-job command>` for another machine.
`agent-api-job` owns the job on its host and picks the runner: a transient `systemd` user unit where a user manager
answers, otherwise a detached `supervisor` process, which is the only runner on Darwin. Systemd enforces memory, CPU and
runtime limits; the supervisor enforces only the runtime limit, and `limits_enforced` names what the host enforced.

Defaults are 2048 MiB, 100 percent of one core and 3600 seconds; the accepted ranges are 64 to 65536 MiB, 10 to 6400
percent and 1 to 86400 seconds. Under systemd, tools that size their parallelism from the cgroup quota see one core at
the default, so a build needs `cpu_percent` raised to use more. The job's runtime limit is separate from the 1 to 600
second deadline of the submit operation itself.

Arguments reach the job verbatim: `local` runs no shell, remote arguments are shell-quoted before ssh sends them, and
the runner expands nothing. A job inherits its host's user manager or supervisor environment, not the caller's, so it
brings its own tools through `nix shell` or `nix run`. Without `directory` the job runs in the home directory.

`directory` is an absolute local path. For `local` it becomes the working directory as it is. For another machine the
gateway copies the working tree first: it lists `git ls-files -co --exclude-standard`, drops entries that are
directories or no longer exist, and streams a tar of exactly those files to the host, so files git ignores never leave
the machine. A directory outside a git repository fails with `directory_not_a_repository`. The host keeps one tree per
source machine and directory, so a later submit reuses it; each copy removes only the files its predecessor delivered
and this one dropped, which leaves build outputs in place. A copy stops at 512 MiB.

`compute.fetch` brings a file or directory the job left in its working directory back as the artifact `fetch.tar` of
the fetch operation. `relative_path` is relative to that directory and may not leave it.

The inventory is the JSON file named by `AGENT_API_COMPUTE_INVENTORY`, generated by Nix from the machine registry: an
object with `self`, this machine's name, and `hosts`, at most 32 objects with `name` and `trust` (`owned` or `rented`),
plus optional `ssh_alias` (default: the name), `system`, `cores` and `memory_gigabytes`. `compute.hosts` lists `local`
first, then every inventory host: the one named `self` is reached as `local` and every other one over ssh. Without the
variable only `local` exists.

Status reports `running`, `succeeded`, `failed` or `unknown`, with the exit code and result once the job has finished.
A finished job stays inspectable until `compute.cancel` releases it, after which status reports `unknown`. Logs return
the last `lines` lines (default 200, at most 2000), keeping at most 262,144 characters from the end, so the escaped
result stays under the 4 MiB result limit. A far-side failure surfaces as the error code the host program printed, or
as `host_command_failed` when it printed none.

Status, logs, cancel and fetch find the host from the retained submit request, not from the current directive. The
gateway never retries a submit.

## Private HTTP transport

```sh
agent-api serve
curl --unix-socket "$HOME/.local/state/agent-api/api.sock" http://localhost/v1/capabilities
curl --unix-socket "$HOME/.local/state/agent-api/api.sock" http://localhost/openapi.json
```

The server binds only a Unix socket inside a private directory. Access grants the same file and provider capabilities as
the CLI; it is intended for processes owned by the same user. It has no TCP listener. Invoke the CLI through existing
SSH access for another machine. No socket replacement, service installation or network exposure happens implicitly. A
stopped server can leave its socket path; remove that stale socket before starting it again.

Use `PUT /v1/operations/{uuid}` with `capability`, `input`, optional `timeout_seconds` and optional `allow_paid`.
`GET /v1/operations/{uuid}` returns state and receipts. Successful retained files are available at
`GET /v1/operations/{uuid}/artifacts/{filename}`. `/docs` and `/openapi.json` expose the transport contract.
