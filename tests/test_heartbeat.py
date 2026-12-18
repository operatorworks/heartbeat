import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import signal
import shlex
import subprocess
import sys
import tempfile
import time
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / 'heartbeat'
loader = importlib.machinery.SourceFileLoader('heartbeat', str(SCRIPT))
spec = importlib.util.spec_from_loader(loader.name, loader)
hb = importlib.util.module_from_spec(spec)
loader.exec_module(hb)


class HeartbeatTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.state = self.root / 'state'
        self.env = dict(os.environ)
        self.env.pop('TMUX', None)
        self.env.pop('TMUX_PANE', None)
        self.processes = []
        self.addCleanup(self.cleanup_processes)

    def cleanup_processes(self):
        for process in self.processes:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=3)
            if process.stdout:
                process.stdout.close()
            if process.stderr:
                process.stderr.close()

    def cli(self, *args):
        return [sys.executable, str(SCRIPT), '--state-dir', str(self.state), *args]

    def run_cli(self, *args):
        return subprocess.run(self.cli(*args), capture_output=True, text=True, timeout=10, env=self.env)

    def launch_args(self, name='test', code='pass', *options):
        return ['run', '--name', name, '--dir', str(self.root),
                '--interval', '0.05', '--stale-after', '1', *options,
                '--', sys.executable, '-c', code]

    def start(self, *options):
        process = subprocess.Popen(self.cli(*self.launch_args('live', 'import time; time.sleep(60)', *options)),
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=self.env)
        self.processes.append(process)
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            path = self.state / 'live.json'
            if path.exists():
                record = json.loads(path.read_text())
                if record['pid'] and record['pid_identity']:
                    return process, record
            if process.poll() is not None:
                self.fail(process.communicate()[1].decode())
            time.sleep(0.02)
        self.fail('wrapper did not publish child pid')

    def show(self, name='live'):
        result = self.run_cli('show', name, '--json')
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_exit_and_locator(self):
        result = self.run_cli(*self.launch_args('ok', 'import sys; sys.exit(7)', '--machine', 'test-machine'))
        self.assertEqual(result.returncode, 7, result.stderr)
        record = self.show('ok')
        self.assertEqual(record['state'], 'exited')
        self.assertEqual(record['exit_code'], 7)
        self.assertEqual(record['machine'], 'test-machine')
        self.assertEqual(record['folder'], str(self.root.resolve()))
        self.assertEqual(record['command'], [sys.executable, '-c', 'import sys; sys.exit(7)'])
        self.assertIn('sys.exit(7)', record['resume_command'])
        self.assertTrue(record['ended_at'])
        self.assertIn('exit 7', Path(record['log_path']).read_text())

    def test_notify_success_and_failure(self):
        for code, status in [(0, 'done'), (2, 'failed')]:
            target = self.root / ('notify-' + str(code))
            hook = self.root / 'hook.py'
            hook.write_text('import json, pathlib, sys\npathlib.Path(sys.argv[1]).write_text(json.dumps(sys.argv[2:]))\n')
            notify = shlex.join([sys.executable, str(hook), str(target)])
            result = self.run_cli(*self.launch_args('notify', 'raise SystemExit(' + str(code) + ')', '--notify', notify))
            self.assertEqual(result.returncode, code, result.stderr)
            arguments = json.loads(target.read_text())
            self.assertEqual(arguments, ['notify', status, str((self.state / 'notify.json').resolve()), 'exit code ' + str(code)])
            self.assertEqual(self.show('notify')['notify_exit_code'], 0)

    def test_failed_hook_preserves_child_exit(self):
        result = self.run_cli(*self.launch_args('hook', 'pass', '--notify', 'exit 9; #'))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.show('hook')['notify_exit_code'], 9)

    def test_running_ls_and_heartbeat(self):
        process, record = self.start()
        self.assertEqual(self.show()['state'], 'running')
        time.sleep(0.15)
        self.assertGreater(self.show()['heartbeat_at'], record['heartbeat_at'])
        result = self.run_cli('ls', '--json')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)[0]['state'], 'running')
        self.assertIn('live\trunning', self.run_cli('ls').stdout)
        process.terminate()
        self.assertEqual(process.wait(timeout=5), 143)
        self.assertEqual(self.show()['exit_code'], 143)

    def test_sigkill_child_is_exited(self):
        process, record = self.start()
        os.kill(record['pid'], signal.SIGKILL)
        self.assertEqual(process.wait(timeout=5), 137)
        self.assertEqual(self.show()['state'], 'exited')
        self.assertEqual(self.show()['exit_code'], 137)

    def test_sigkill_wrapper_is_lost_even_if_heartbeat_fresh(self):
        process, record = self.start()
        try:
            process.kill()
            process.wait(timeout=5)
            self.assertEqual(self.show()['state'], 'lost')
            duplicate = self.run_cli(*self.launch_args('live'))
            self.assertEqual(duplicate.returncode, 1)
            self.assertIn('live process', duplicate.stderr)
        finally:
            # This is the child started by this test, identified by its saved PID.
            if hb.alive(record, 'pid'):
                os.kill(record['pid'], signal.SIGKILL)

    def test_stopped_wrapper_reports_stale_in_ls(self):
        process, record = self.start()
        try:
            os.kill(record['wrapper_pid'], signal.SIGSTOP)
            time.sleep(1.1)
            result = self.run_cli('ls', '--json')
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)[0]['state'], 'stale')
        finally:
            if process.poll() is None:
                os.kill(record['wrapper_pid'], signal.SIGCONT)

    def test_stale_and_lost_classification(self):
        record = dict(state='running', boot_id=hb.boot_id(), heartbeat_at=time.time() - 100,
                      stale_after=30, pid=os.getpid(), pid_identity=hb.identity(os.getpid()),
                      wrapper_pid=os.getpid(), wrapper_pid_identity=hb.identity(os.getpid()))
        self.assertEqual(hb.classified(record)['state'], 'stale')
        record['pid_identity'] = 'different process'
        self.assertEqual(hb.classified(record)['state'], 'lost')
        record['pid_identity'] = hb.identity(os.getpid())
        record['boot_id'] = 'previous boot'
        self.assertEqual(hb.classified(record)['state'], 'lost')
        record['state'] = 'exited'
        self.assertEqual(hb.classified(record)['state'], 'exited')

    def test_duplicate_name_rejected(self):
        self.start()
        result = self.run_cli(*self.launch_args('live'))
        self.assertEqual(result.returncode, 1)
        self.assertIn('already owns', result.stderr)

    def test_previous_boot_record_can_be_reused(self):
        self.state.mkdir()
        hb.save(self.state / 'reboot.json', dict(
            state='running', boot_id='previous boot', pid=os.getpid(),
            pid_identity=hb.identity(os.getpid()), wrapper_pid=os.getpid(),
            wrapper_pid_identity=hb.identity(os.getpid())))
        result = self.run_cli(*self.launch_args('reboot'))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.show('reboot')['state'], 'exited')

    def test_missing_executable_recorded(self):
        args = self.launch_args('missing')
        args[-3:] = ['missing-heartbeat-test-executable']
        result = self.run_cli(*args)
        self.assertEqual(result.returncode, 127, result.stderr)
        self.assertEqual(self.show('missing')['exit_code'], 127)

    def test_empty_list_and_missing_show(self):
        self.assertEqual(json.loads(self.run_cli('ls', '--json').stdout), [])
        self.assertEqual(self.run_cli('show', 'missing').returncode, 1)

    def test_invalid_inputs(self):
        for options in [('--interval', 'nan'), ('--interval', '0'),
                        ('--interval', '2', '--stale-after', '1'), ('--name', '../escape')]:
            self.assertNotEqual(self.run_cli(*self.launch_args('bad', 'pass', *options)).returncode, 0)
        self.assertNotEqual(self.run_cli('run', '--name', 'bad', '--dir', str(self.root), '--').returncode, 0)

    def test_install(self):
        destination = self.root / 'bin space'
        result = subprocess.run([str(SCRIPT.parent / 'install.sh'), str(destination)],
                                capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)
        result = subprocess.run([str(destination / 'heartbeat'), '--state-dir', str(self.state), 'ls', '--json'],
                                capture_output=True, text=True, timeout=5)
        self.assertEqual(json.loads(result.stdout), [])


if __name__ == '__main__':
    unittest.main()
