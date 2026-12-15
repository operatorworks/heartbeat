# End-to-end proof

Executed on 2026-12-15 on Linux aarch64 with system Python 3.12.3 and real tmux.
`<repo>` and `<proof>` replace absolute directories throughout this transcript;
these are display placeholders, not shell syntax. PIDs and timestamps are from
the actual run. The proof used an isolated state directory. The notification
hook only wrote a local file. No remote notification service was called.
Machine Python tracing was disabled for these subprocesses.

The tmux session ran `sleep 20`, reported running, then exited successfully and
wrote the four notification arguments. A second child was SIGKILLed using its
recorded PID and became exited/137. Killing a third wrapper by its recorded PID
produced lost after its heartbeat aged out, even with its child still alive.
Only processes launched by this proof were signalled; its surviving child was
then cleaned up by recorded PID. The completed tmux session closed naturally.

```text
$ cat <proof>/notify.sh
printf '%s\n' "$@" > <proof>/notified.txt
$ tmux new-session -d -s op-hb-proof -c <proof> 'env DD_TRACE_ENABLED=false DD_CIVISIBILITY_ENABLED=false /usr/bin/python3 <repo>/heartbeat --state-dir <proof>/state run --name op-hb-proof --dir <proof> --machine proof-machine --interval 1 --stale-after 5 --notify '"'"'/bin/sh <proof>/notify.sh'"'"' -- sleep 20'
$ /usr/bin/python3 <repo>/heartbeat --state-dir <proof>/state ls
NAME	STATE	EXIT	MACHINE	TMUX	PID	FOLDER	RESUME
op-hb-proof	running	-	proof-machine	op-hb-proof	1328742	<proof>	tmux attach-session -t op-hb-proof
$ /usr/bin/python3 <repo>/heartbeat --state-dir <proof>/state show op-hb-proof
{
  "version": 1,
  "name": "op-hb-proof",
  "machine": "proof-machine",
  "tmux_session": "op-hb-proof",
  "folder": "<proof>",
  "command": [
    "sleep",
    "20"
  ],
  "launch_command": "sleep 20",
  "resume_command": "tmux attach-session -t op-hb-proof",
  "pid": 1328742,
  "pid_identity": "256625880",
  "wrapper_pid": 1328575,
  "wrapper_pid_identity": "256625848",
  "boot_id": "3aed37dc-e0f9-41ea-84d7-46acd3beea5b",
  "started_at": "2026-12-15T16:31:52.928721+00:00",
  "ended_at": null,
  "heartbeat_at": 1797352312.9299874,
  "interval": 1.0,
  "stale_after": 5.0,
  "log_path": "<proof>/state/op-hb-proof.log",
  "state": "running",
  "exit_code": null,
  "notify_command": "/bin/sh <proof>/notify.sh",
  "notify_exit_code": null,
  "heartbeat_age_seconds": 0.887
}
$ /usr/bin/python3 <repo>/heartbeat --state-dir <proof>/state ls
NAME	STATE	EXIT	MACHINE	TMUX	PID	FOLDER	RESUME
op-hb-proof	exited	0	proof-machine	op-hb-proof	1328742	<proof>	tmux attach-session -t op-hb-proof
$ cat <proof>/notified.txt
op-hb-proof
done
<proof>/state/op-hb-proof.json
exit code 0
$ /usr/bin/python3 <repo>/heartbeat --state-dir <proof>/state run --name op-hb-kill --dir <proof> --interval 0.1 --stale-after 1 -- sleep 60 &
$ read recorded pid from <proof>/state/op-hb-kill.json
1335290
$ kill -KILL 1335290
$ /usr/bin/python3 <repo>/heartbeat --state-dir <proof>/state ls
NAME	STATE	EXIT	MACHINE	TMUX	PID	FOLDER	RESUME
op-hb-kill	exited	137	local	op-hb-impl	1335290	<proof>	tmux attach-session -t op-hb-impl
op-hb-proof	exited	0	proof-machine	op-hb-proof	1328742	<proof>	tmux attach-session -t op-hb-proof
$ /usr/bin/python3 <repo>/heartbeat --state-dir <proof>/state run --name op-hb-lost --dir <proof> --interval 0.1 --stale-after 1 -- sleep 60 &
$ read recorded wrapper_pid from <proof>/state/op-hb-lost.json
1335850
$ kill -KILL 1335850
$ /usr/bin/python3 <repo>/heartbeat --state-dir <proof>/state ls --json
[
  {
    "version": 1,
    "name": "op-hb-kill",
    "machine": "local",
    "tmux_session": "op-hb-impl",
    "folder": "<proof>",
    "command": [
      "sleep",
      "60"
    ],
    "launch_command": "sleep 60",
    "resume_command": "tmux attach-session -t op-hb-impl",
    "pid": 1335290,
    "pid_identity": "256627969",
    "wrapper_pid": 1335261,
    "wrapper_pid_identity": "256627940",
    "boot_id": "3aed37dc-e0f9-41ea-84d7-46acd3beea5b",
    "started_at": "2026-12-15T16:32:13.818594+00:00",
    "ended_at": "2026-12-15T16:32:13.835060+00:00",
    "heartbeat_at": 1797352333.8350651,
    "interval": 0.1,
    "stale_after": 1.0,
    "log_path": "<proof>/state/op-hb-kill.log",
    "state": "exited",
    "exit_code": 137,
    "notify_command": null,
    "notify_exit_code": null
  },
  {
    "version": 1,
    "name": "op-hb-lost",
    "machine": "local",
    "tmux_session": "op-hb-impl",
    "folder": "<proof>",
    "command": [
      "sleep",
      "60"
    ],
    "launch_command": "sleep 60",
    "resume_command": "tmux attach-session -t op-hb-impl",
    "pid": 1335905,
    "pid_identity": "256628073",
    "wrapper_pid": 1335850,
    "wrapper_pid_identity": "256628046",
    "boot_id": "3aed37dc-e0f9-41ea-84d7-46acd3beea5b",
    "started_at": "2026-12-15T16:32:14.856864+00:00",
    "ended_at": null,
    "heartbeat_at": 1797352334.8577905,
    "interval": 0.1,
    "stale_after": 1.0,
    "log_path": "<proof>/state/op-hb-lost.log",
    "state": "lost",
    "exit_code": null,
    "notify_command": null,
    "notify_exit_code": null,
    "heartbeat_age_seconds": 1.498
  },
  {
    "version": 1,
    "name": "op-hb-proof",
    "machine": "proof-machine",
    "tmux_session": "op-hb-proof",
    "folder": "<proof>",
    "command": [
      "sleep",
      "20"
    ],
    "launch_command": "sleep 20",
    "resume_command": "tmux attach-session -t op-hb-proof",
    "pid": 1328742,
    "pid_identity": "256625880",
    "wrapper_pid": 1328575,
    "wrapper_pid_identity": "256625848",
    "boot_id": "3aed37dc-e0f9-41ea-84d7-46acd3beea5b",
    "started_at": "2026-12-15T16:31:52.928721+00:00",
    "ended_at": "2026-12-15T16:32:12.944462+00:00",
    "heartbeat_at": 1797352332.944478,
    "interval": 1.0,
    "stale_after": 5.0,
    "log_path": "<proof>/state/op-hb-proof.log",
    "state": "exited",
    "exit_code": 0,
    "notify_command": "/bin/sh <proof>/notify.sh",
    "notify_exit_code": 0
  }
]
$ kill -KILL 1335905 # clean up this proof's recorded child
```
