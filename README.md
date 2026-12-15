# heartbeat

Tiny local lifecycle records for agent sessions. Python 3.8+ stdlib, Linux and
macOS; no daemon, package install, sudo, or network service. MIT licensed.
Part of [operatorworks](https://github.com/operatorworks): open source tools for running agents. MIT licensed.

```sh
./install.sh                    # default: ~/.local/bin
./install.sh <bin-directory>
heartbeat run --name op-foo --dir <project-directory> --machine <machine-label> -- <command> <args...>
heartbeat ls
heartbeat ls --json
heartbeat show op-foo
```

The caller creates tmux sessions. Run `heartbeat run` inside the desired pane;
heartbeat records the actual tmux session name independently of `--name`.
It inherits stdin/stdout/stderr so interactive agents keep their terminal.
The log contains launch, exit and notification events, plus hook output;
use tmux capture/logging if you also need the agent's terminal output.

```sh
heartbeat run --name op-foo --dir <project-directory> --machine <machine-label> \
  --interval 5 --stale-after 30 \
  --notify '~/op-ci/bin/op-notify' -- <command> <args...>
```

`--notify` is a trusted shell command prefix. It runs once after the exit record
is saved, in the child's working directory, with four appended arguments:
`<name> <done|failed> <absolute-status-file> <note>`. The note is `exit code N`.
Quote the whole prefix to defer shell expansion; arguments within it need normal
shell quoting. Hooks have a 30 second timeout. Hook failure is recorded without
changing the child's exit code. There are no retries or delivery guarantees.
A wrapper killed abruptly cannot send its notification. A successful hook should
schedule Op's next action, so Op does not need to poll sessions.

The wrapper returns the child's exit code; signals use `128 + signal` (SIGKILL
is 137). Failed executable launches record exit 127 and notify as failed.
SIGINT, SIGTERM and SIGHUP are forwarded to the direct child. Descendants remain
the command's responsibility; heartbeat does not supervise process trees.

Remote inspection is ordinary SSH, with heartbeat installed on the remote machine:

```sh
ssh <ssh-target> 'heartbeat ls --json'
ssh <ssh-target> 'heartbeat show op-foo'
```

There is no aggregator or server. Choose labels such as Spark, M1 or M4 with
`--machine`; the default is `local`, without discovering a network identity.

## Records and states

State defaults to `~/.heartbeat/`. Set `HEARTBEAT_HOME` or use the global option
`heartbeat --state-dir <directory> ...` to override it. Each name has one JSON
record, an append-only `.log`, and a persistent `.lock` file. A successful new
launch with an exited or dead session's name replaces its record and appends to
its log. A name with a live wrapper or child cannot be reused. Session names are
1–128 ASCII letters, digits, dots, underscores or hyphens; the first character
must be a letter or digit. Use unique names to retain history.

Records are atomically replaced; locks prevent concurrent launches with the
same name. New state directories have mode 0700 and JSON records have mode 0600.
Records and logs include command arguments, so keep the directory private.

`ls` is a tab-separated table with locator fields. `ls --json` emits an array
(including `[]` when empty); `show` emits one complete JSON object, including
the resume command. Querying never updates the saved record.

| State | Meaning |
| --- | --- |
| `running` | Heartbeat is fresh and both recorded wrapper and child identities are alive on this boot. |
| `stale` | Heartbeat exceeds the threshold, but both processes still appear alive; the wrapper may be stopped or hung. |
| `lost` | An unfinished record belongs to an earlier boot, or either process is dead, a zombie, reused, or cannot be identified. This takes precedence over heartbeat age. |
| `exited` | Wrapper recorded the child's exit code and end time, even if nonzero. |

Rebooting or killing the wrapper cannot leave a query reporting `running`.
A child killed while its wrapper lives normally becomes `exited` with code 137;
if the wrapper also dies before recording it, the session becomes `lost`.
Lost and stale states are derived on reads; the stored unfinished state remains
`running`. `--stale-after` overrides the threshold for `ls` or `show`.
Intervals and thresholds are positive finite seconds; a launch threshold must
exceed its interval. Age uses the wall clock, so clock corrections affect age.
Linux process identity uses start ticks; macOS uses `ps` process start time
(second resolution). Boot identity prevents records from surviving a reboot as
live sessions. Unresponsive commands may still have live processes: this checks
wrapper liveness, not application progress.

The version 1 JSON format contains:

| Fields | Values |
| --- | --- |
| `version`, `name`, `machine` | Schema version (1), local session name, supplied label. |
| `tmux_session`, `folder` | Actual tmux session or null; absolute working directory. |
| `command`, `launch_command` | Exact argument array and its shell-quoted representation. |
| `resume_command` | `tmux attach-session -t <session>` when available; otherwise `cd <folder> && <command>` to **relaunch** the command. |
| `pid`, `pid_identity` | Direct child's PID and birth token; null if launch failed. |
| `wrapper_pid`, `wrapper_pid_identity`, `boot_id` | Wrapper PID, birth token, boot identity for liveness checks. |
| `started_at`, `ended_at` | UTC ISO 8601 timestamps; end is null while unfinished. |
| `heartbeat_at`, `interval`, `stale_after` | Unix epoch heartbeat seconds and configured timing in seconds. |
| `log_path`, `state`, `exit_code` | Absolute lifecycle log path, stored state, exit code or null. |
| `notify_command`, `notify_exit_code` | Shell prefix or null; hook exit code or null. |
| `notify_error` | Optional error when a hook could not complete. |
| `heartbeat_age_seconds` | Query-only age for unfinished records. |

The resume command attaches to an existing tmux session; it does not implement
agent-specific recovery. To resume an agent conversation after exit, supply that
agent's own resume arguments on the next launch. Local files are trusted input;
manual deletion or editing of active records is unsupported.

## Verification

```sh
python3 -m unittest discover -s tests -v
```

CI runs this on Ubuntu and macOS. See [PROOF.md](PROOF.md) for the real tmux and
signal demonstration, and [STATUS.md](STATUS.md) for the handoff.
