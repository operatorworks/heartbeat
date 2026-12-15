# Status

Built for Matt Spurlin in `operatorworks/heartbeat` (private). Ready for Op to
push. Work is committed on `main`, authored and committed as
Matt Spurlin <mattsp1290@gmail.com>. Nothing has been pushed.

## Built

- Executable Python stdlib CLI: `run`, `ls`, `ls --json`, and `show`.
- Atomic JSON heartbeats, process birth and boot checks, duplicate-name locks,
  lifecycle logs, signal forwarding, and optional exit notifications.
- Running, stale, lost and exited classifications with full session locators.
- POSIX installer, usage and schema documentation, SSH inspection instructions,
  MIT license, and Ubuntu/macOS CI.

## Validation

Final runs passed all **14 tests** on Linux aarch64 with both Python 3.14.7 and system
Python 3.12.3 (33.797s and 25.635s respectively). Commands:

```sh
DD_TRACE_ENABLED=false DD_CIVISIBILITY_ENABLED=false python3 -m unittest discover -s tests -v
DD_TRACE_ENABLED=false DD_CIVISIBILITY_ENABLED=false /usr/bin/python3 -m unittest discover -s tests -v
sh -n install.sh
git diff --check
```

Tracing flags disable this machine's injected Python instrumentation; heartbeat
itself needs no such configuration. Tests cover exit codes, launch failure,
notification success/failure and arguments, heartbeat advancement, locator data,
JSON output, missing records, input validation, installation, duplicate launches,
stopped-wrapper staleness, killed children/wrappers, and previous-boot reuse.

[PROOF.md](PROOF.md) contains the sanitized transcript of a real tmux session
named `op-hb-proof` running `sleep 20`: running -> exited/0, with a successful
file-writing hook. A separate recorded child was SIGKILLed and became exited/137.
A separate recorded wrapper was SIGKILLed and became lost with its child still
alive. That child was then cleaned up by its recorded PID. No unrelated
processes were signalled.

One critical self-review was completed for correctness and simplicity. Fixes
included precise Linux process birth tokens, isolation from inherited tmux in
tests, blocking name reuse while an abandoned child survives, and checking boot
identity before rejecting name reuse. Regression tests cover these paths.
No dependencies, server, polling service or agent-specific adapters were added.

## Known limits

No failing local checks remain. Linux aarch64 was exercised locally; macOS
validation is pending CI and a target-machine smoke test.
The macOS process birth token has one-second resolution. Checks establish
process liveness rather than application progress. Signals reach the direct
child; commands manage their descendants. Logs preserve lifecycle and hook
output; terminal output stays in tmux. Notifications are best effort with no
retry and cannot run after wrapper SIGKILL or reboot. Resume attaches to tmux,
or relaunches the exact command when no tmux session was recorded; agent
conversation recovery requires that agent's own resume arguments.

## Exact next steps for Op

1. Add the private repository's clone URL as `origin` (no remote is configured):

   ```sh
   git remote add origin <private-repository-url>
   git push -u origin main
   ```

   Substitute the clone URL for `operatorworks/heartbeat`; the placeholder keeps
   network addresses out of the repository. Op performs the push.

2. Open the repository's Actions tab, select the `tests` workflow for that push,
   and verify both `ubuntu-latest` and `macos-latest` jobs pass. Fix any failure
   and push the correction before rollout.
3. On each target machine, run `./install.sh`, ensure its destination is on PATH,
   and smoke-test a short command. Wrap future agent launches with a unique
   `--name`, the working directory, a Spark/M1/M4 `--machine` label, and Op's
   notification command. Use SSH plus `heartbeat ls --json` for remote inspection.
