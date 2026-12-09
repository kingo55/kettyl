import io
import json
import os
import re
import signal
import subprocess
import sys
import socket
import time
import unittest
from contextlib import ExitStack, contextmanager, redirect_stderr, redirect_stdout
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch


loader = SourceFileLoader('kettyl', str(Path(__file__).with_name('kettyl')))
kettyl = module_from_spec(spec_from_loader(loader.name, loader))
loader.exec_module(kettyl)


def advance(clock):
    # main() always waits in select(); let the wait move the fake clock instead.
    def wait(_readers, _writers, _errors, delay):
        clock.return_value += delay
        return [], [], []
    return wait


class LinuxNotificationTests(unittest.TestCase):
    def test_foreground_notification_and_fallback(self):
        name = '--help <b>Tea & coffee</b> "茶" 👩‍💻\nSecond line'
        message = name + ' complete.'
        body = '--help &lt;b&gt;Tea &amp; coffee&lt;/b&gt; "茶" 👩‍💻\nSecond line complete.'
        for helper, sound in (('success', True), ('success', False),
                              ('missing', False), ('failing', False), ('failing', True)):
            with self.subTest(helper=helper, sound=sound), ExitStack() as stack:
                root = Path(stack.enter_context(TemporaryDirectory()))
                capture = root / 'notifications'
                if helper != 'missing':
                    script = root / 'notify-send'
                    script.write_text('#!/bin/sh\nprintf "%s\\000" "$@" >> "$CAPTURE"\n'
                                      + ('echo "private helper error" >&2\nexit 1\n'
                                         if helper == 'failing' else ''))
                    script.chmod(0o700)
                config = root / 'config.ini'
                config.write_text(f'[timer]\nsound = {"yes" if sound else "no"}\n'
                                  'reminders = 1\ninterval = 1\n')
                stack.enter_context(patch.dict(kettyl.os.environ, PATH=str(root),
                                               CAPTURE=str(capture), XDG_STATE_HOME=str(root)))
                os.environ.pop('DBUS_SESSION_BUS_ADDRESS', None)
                stack.enter_context(patch.object(kettyl, 'CONFIG', config))
                stack.enter_context(patch.object(kettyl.sys, 'platform', 'linux'))
                stack.enter_context(patch.object(kettyl.sys, 'argv', ['kettyl', '--', '0', name]))
                stack.enter_context(patch.object(kettyl.sys, 'stdin', io.StringIO()))
                play = stack.enter_context(patch.object(kettyl, 'play_linux_sound'))
                clock = stack.enter_context(patch.object(kettyl.time, 'monotonic', return_value=0))
                stack.enter_context(patch.object(kettyl.select, 'select', side_effect=advance(clock)))
                stdout = stack.enter_context(redirect_stdout(io.StringIO()))
                stderr = stack.enter_context(redirect_stderr(io.StringIO()))
                kettyl.main()

                complete = message.replace('\n', r'\n')
                self.assertEqual(stdout.getvalue().splitlines()[1:],
                                 [complete, 'Reminder 1/1: ' + complete])
                self.assertEqual(play.call_count, 2 if sound else 0)
                if sound:
                    play.assert_called_with(completion=True)
                if helper == 'missing':
                    self.assertFalse(capture.exists())
                else:
                    prefix = ['-a', 'kettyl', '-h', 'boolean:suppress-sound:true', '--', 'kettyl']
                    expected = [*prefix, body]
                    if helper == 'success':
                        expected += [*prefix, 'Reminder 1/1: ' + body]
                    self.assertEqual(capture.read_bytes().decode().split('\0'), [*expected, ''])
                if helper == 'success':
                    self.assertEqual(stderr.getvalue(), '')
                else:
                    self.assertEqual(stderr.getvalue().count('desktop notifications disabled'), 1)
                    self.assertNotIn('private helper error', stderr.getvalue())
                record, = (root / 'kettyl/sessions.jsonl').read_text().splitlines()
                record = json.loads(record)
                self.assertEqual((record['name'], record['status'], record['planned_seconds'],
                                  record['elapsed_seconds']), (name, 'completed', 0, 0))

    def test_countdown_plays_without_tty_and_falls_back_if_player_disappears(self):
        with TemporaryDirectory() as tmp, ExitStack() as stack:
            root = Path(tmp)
            player = root / 'pw-play'
            player.touch(mode=0o700)
            sample = root / 'sounds/freedesktop/stereo/bell.oga'
            sample.parent.mkdir(parents=True)
            sample.touch()
            stack.enter_context(patch.dict(kettyl.os.environ, PATH=tmp, XDG_DATA_DIRS=tmp,
                                           XDG_DATA_HOME=tmp + '/unused'))
            stack.enter_context(patch.object(kettyl.sys, 'platform', 'linux'))
            popen = stack.enter_context(patch.object(kettyl.subprocess, 'Popen'))
            reaper = stack.enter_context(patch.object(kettyl, 'Thread'))
            stdout = stack.enter_context(redirect_stdout(io.StringIO()))
            kettyl.linux_sound_commands.cache_clear()
            self.addCleanup(kettyl.linux_sound_commands.cache_clear)

            kettyl.play_countdown_cue()
            popen.assert_called_once_with([str(player), sample], stdin=subprocess.DEVNULL,
                                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                          start_new_session=True)
            reaper.assert_called_once_with(target=popen.return_value.wait, daemon=True)
            reaper.return_value.start.assert_called_once_with()
            self.assertEqual(stdout.getvalue(), '')

            player.unlink()
            popen.side_effect = FileNotFoundError
            with patch.object(stdout, 'isatty', return_value=True):
                kettyl.play_countdown_cue()
            self.assertEqual(popen.call_count, 2)
            self.assertEqual(stdout.getvalue(), '\a')


class LinuxMenuTests(unittest.TestCase):
    def test_optional_helper_launch(self):
        with patch.object(kettyl.sys, 'platform', 'linux'), \
                patch.dict(os.environ, DBUS_SESSION_BUS_ADDRESS='unix:path=/example', DISPLAY=':0'), \
                redirect_stderr(io.StringIO()) as stderr, \
                patch.object(kettyl.subprocess, 'Popen') as start:
            with kettyl.menu_status(False) as menu:
                self.assertIsNone(menu)
            start.assert_not_called()
            with patch.dict(os.environ, DBUS_SESSION_BUS_ADDRESS=''):
                with kettyl.menu_status(True) as menu:
                    self.assertIsNone(menu)
            start.assert_not_called()
            self.assertEqual(stderr.getvalue(), '')
            with kettyl.menu_status(True, 'teal') as menu:
                self.assertFalse(menu.visible)
            self.assertEqual(start.call_args.args[0][1:],
                             [str(Path(kettyl.__file__).resolve()), '--linux-menu-helper', 'teal'])
            start.return_value.terminate.assert_called_once_with()
            start.side_effect = FileNotFoundError
            with kettyl.menu_status(True) as menu:
                self.assertIsNone(menu)
            warning, = stderr.getvalue().splitlines()
            self.assertTrue(warning.startswith('kettyl: '))
            self.assertIn('tray helper', warning)

    def test_session_display_reads_only_display_variables(self):
        listing = 'HOME=/home/me\nDISPLAY=:1\nWAYLAND_DISPLAY=wayland-1\nXAUTHORITY=/run/user/1/x=auth\nLANG=C\n'
        with patch.object(kettyl.subprocess, 'run') as run:
            run.return_value.stdout = listing
            self.assertEqual(kettyl.session_display(), {'DISPLAY': ':1', 'WAYLAND_DISPLAY': 'wayland-1',
                                                        'XAUTHORITY': '/run/user/1/x=auth'})
            run.return_value.stdout = 'HOME=/home/me\n'
            self.assertEqual(kettyl.session_display(), {})
            for error in (FileNotFoundError, kettyl.subprocess.CalledProcessError(1, 'systemctl'),
                          kettyl.subprocess.TimeoutExpired('systemctl', 5)):
                run.side_effect = error
                self.assertEqual(kettyl.session_display(), {})

    def test_progress_ring_steps_and_geometry(self):
        for remaining, total, step in ((33, 32, 0), (32, 32, 0), (31.5, 32, 0), (31, 32, 1),
                                       (16, 32, 16), (0.5, 32, 31), (0, 32, 32),
                                       (-1, 32, 32), (0, 0, 32)):
            with self.subTest(remaining=remaining, total=total):
                self.assertEqual(kettyl.linux_ring_step(remaining, total), step)
        empty = kettyl.linux_tray_svg(0)
        self.assertIn('cx="16" cy="16" r="14" stroke-width="0.75"', empty)
        self.assertNotIn('M16 2A', empty)
        self.assertIn('M16 2A14 14 0 0 1 30.00 16.00', kettyl.linux_tray_svg(8))
        self.assertIn('M16 2A14 14 0 1 1 2.00 16.00', kettyl.linux_tray_svg(24))
        full = kettyl.linux_tray_svg(32)
        self.assertIn('<circle cx="16" cy="16" r="14"/>', full)
        self.assertNotIn('M16 2A', full)
        fills = {color: kettyl.linux_tray_svg(8, color).count(fill)
                 for color, fill in kettyl.LINUX_COLORS.items()}
        self.assertEqual(fills, dict.fromkeys(kettyl.COLORS, 3))

    def exercise_session(self, events, *, terminal=False, seconds=3, reminders=0, completions=1):
        with ExitStack() as stack:
            read_fd, write_fd = os.pipe()
            reader = stack.enter_context(os.fdopen(read_fd, 'rb', buffering=0))
            writer = stack.enter_context(os.fdopen(write_fd, 'wb', buffering=0))
            snapshots = io.BytesIO()
            menu = kettyl.MenuStatus(Mock(stdin=snapshots, stdout=reader), awaiting_ready=True)
            clock = stack.enter_context(patch.object(kettyl.time, 'monotonic', return_value=0))
            stack.enter_context(patch.object(kettyl.time, 'time', side_effect=lambda: clock.return_value))
            stack.enter_context(patch.object(kettyl.time, 'sleep',
                                            side_effect=lambda delay: setattr(
                                                clock, 'return_value', clock.return_value + delay)))
            stack.enter_context(patch.object(kettyl.sys, 'stdin', io.StringIO()))
            stack.enter_context(patch.dict(os.environ, DISPLAY=':0'))
            stdout = stack.enter_context(redirect_stdout(io.StringIO()))
            stack.enter_context(patch.object(stdout, 'isatty', return_value=terminal))
            stderr = stack.enter_context(redirect_stderr(io.StringIO()))
            notify = stack.enter_context(patch.object(kettyl, 'desktop_notify'))
            root = Path(stack.enter_context(TemporaryDirectory()))
            stack.enter_context(patch.dict(os.environ, XDG_STATE_HOME=str(root)))
            history = root / 'kettyl/sessions.jsonl'
            events = iter(events)
            event = next(events, None)

            def wait(readers, _writers, _errors, delay):
                nonlocal event
                wake = float('inf') if delay is None else clock.return_value + delay
                if event and event[0] <= wake:
                    clock.return_value, action = event
                    if action == 'ready':
                        self.assertEqual(snapshots.getvalue(), b'')
                    if action is None:
                        writer.close()
                    else:
                        message = {'action': action} if isinstance(action, str) else action
                        writer.write(json.dumps(message).encode() + b'\n')
                    event = next(events, None)
                    self.assertIn(reader, readers)
                    return [reader], [], []
                self.assertIsNotNone(delay, 'paused session has no further actions')
                clock.return_value = wake
                return [], [], []

            stack.enter_context(patch.object(kettyl.select, 'select', side_effect=wait))
            kettyl.run_session('Tea', 0, seconds, 'Tea', False, reminders, 5, True, menu)
            self.assertIsNone(event)
            self.assertEqual(sum(call.args == ('Tea complete.', False) for call in notify.call_args_list),
                             completions)
            record, = map(json.loads, history.read_text().splitlines())
            states = [json.loads(line) for line in snapshots.getvalue().splitlines()]
            return clock.return_value, states, stdout.getvalue(), stderr.getvalue(), record

    def test_ready_helper_can_pause_resume_extend_and_dismiss(self):
        elapsed, states, _, stderr, record = self.exercise_session(
            [(0.5, 'ready'), (1, 'toggle'), (2, 'toggle'), (3, 'extend5'), (305, 'end')])
        self.assertEqual(elapsed, 305)
        self.assertEqual(stderr, '')
        self.assertEqual([(s['name'], s['deadline'], s['pausedLeft']) for s in states],
                         [('Tea', 3, None), ('Tea', 3, 2), ('Tea', 4, None),
                          ('Tea', 304, None), ('Tea', None, None)])
        self.assertEqual(record['elapsed_seconds'], 303)
        self.assertEqual([s['elapsed'] for s in states], [0, 1, 1, 1, 303])

    def test_extend_after_done_with_late_menu_readiness_logs_one_session(self):
        _, states, _, _, record = self.exercise_session(
            [(1501, 'ready'), (1510, 'extend5'), (1812, 'end')],
            seconds=1500, reminders=1, completions=2)
        self.assertEqual([(s['deadline'], s['elapsed']) for s in states],
                         [(None, 1500), (1810, 1500), (None, 1800)])
        self.assertEqual(states[1]['segmentStart'], 1510)
        self.assertEqual((record['status'], record['planned_seconds'], record['elapsed_seconds']),
                         ('completed', 1500, 1800))
        start, end = (datetime.fromisoformat(record[key]) for key in ('started_at', 'ended_at'))
        self.assertEqual(end - start, timedelta(seconds=1810))

    def test_repeated_extensions_count_only_active_time_when_cancelled(self):
        _, states, _, _, record = self.exercise_session(
            [(1, 'ready'), (5, 'extend5'), (310, 'extend10'), (316, 'end')], completions=2)
        self.assertEqual([(s['deadline'], s['elapsed']) for s in states],
                         [(3, 0), (None, 3), (305, 3), (None, 303), (910, 303)])
        self.assertEqual((record['status'], record['elapsed_seconds']), ('cancelled', 309))

    def test_restart_resets_display_but_not_history_or_later_extensions(self):
        _, states, _, _, record = self.exercise_session(
            [(0.5, 'ready'), (2, 'restart'), (6, 'extend5'), (307, None)], completions=2)
        self.assertEqual([(s['deadline'], s['elapsed']) for s in states],
                         [(3, 0), (5, 0), (None, 3), (306, 3), (None, 303)])
        self.assertEqual((record['status'], record['elapsed_seconds']), ('completed', 305))

    def test_extension_at_deadline_banks_the_first_countdown_before_extending(self):
        for at, done_first in ((2.75, False), (3, True), (3.25, True)):
            with self.subTest(at=at):
                _, states, _, _, record = self.exercise_session(
                    [(0.5, 'ready'), (at, 'extend5'), (304, 'end')], completions=1 + done_first)
                self.assertEqual(states[-2]['deadline'], max(3, at) + 300)
                self.assertEqual(states[-2]['elapsed'], 3 if done_first else 0)
                self.assertEqual(record['elapsed_seconds'], 303)

    def test_only_visible_menu_holds_completion_and_host_loss_ends_hold(self):
        for events, elapsed, published in (([], 3, 0), ([(0.5, 'ready'), (4, None)], 4, 2)):
            with self.subTest(events=events):
                end, states, _, stderr, _ = self.exercise_session(events)
                self.assertEqual(end, elapsed)
                self.assertEqual(len(states), published)
                self.assertEqual(stderr, '')

    def test_panel_unavailable_warns_once_and_redraws_countdown(self):
        for reason, fact in ((None, 'tray helper'), ('pygobject', 'PyGObject'),
                             ('gtk', 'GTK 3'), ('indicator', 'libappindicator'),
                             ('no-host', 'no StatusNotifier tray host'), ('headless', None)):
            with self.subTest(reason=reason):
                event = None if reason is None else {'action': 'unavailable', 'reason': reason}
                end, states, stdout, stderr, _ = self.exercise_session([(0.5, event)], terminal=True)
                self.assertEqual((end, states), (3, []))
                if fact:
                    warning, = stderr.splitlines()
                    self.assertTrue(warning.startswith('kettyl: '))
                    self.assertIn(fact, warning)
                    first = '\r00:03 remaining\033[K'
                    self.assertIn(first + '\r\033[K' + first, stdout)
                else:
                    self.assertEqual(stderr, '')
                    self.assertEqual(stdout.count('00:03 remaining'), 1)


class NotificationFailureTests(unittest.TestCase):
    def test_failure_keeps_terminal_reminder_and_menu_session(self):
        for fail_setup in (True, False):
            with self.subTest(fail_setup=fail_setup), ExitStack() as stack:
                stdout = stack.enter_context(redirect_stdout(io.StringIO()))
                stderr = stack.enter_context(redirect_stderr(io.StringIO()))
                stack.enter_context(patch.object(kettyl.sys, 'stdin', io.StringIO()))
                stack.enter_context(patch.object(kettyl.sys, 'platform', 'darwin'))
                setup = stack.enter_context(patch.object(kettyl, 'notification_app', return_value='kettyl.app'))
                deliver = stack.enter_context(patch.object(kettyl.subprocess, 'run'))
                if fail_setup:
                    setup.side_effect = OSError('cannot create helper')
                else:
                    deliver.side_effect = subprocess.CalledProcessError(1, 'open')
                log = stack.enter_context(patch.object(kettyl, 'log_session'))
                clock = stack.enter_context(patch.object(kettyl.time, 'monotonic', return_value=0))
                menu = Mock(active=True)
                # Extend after the first reminder; dismiss just after the extension finishes.
                events = iter([(2, 'extend5'), (304, 'end')])
                event = next(events)

                def wait(readers, writers, errors, delay):
                    nonlocal event
                    wake = clock.return_value + delay
                    if event and event[0] <= wake:
                        clock.return_value, action = event
                        menu.actions.return_value = [{'action': action}]
                        event = next(events, None)
                        return [menu.process.stdout], [], []
                    clock.return_value = wake
                    return [], [], []

                stack.enter_context(patch.object(kettyl.select, 'select', side_effect=wait))
                kettyl.run_session('Tea', 0, 0, 'Tea', False, 1, 1, True, menu)

                setup.assert_called_once_with()
                self.assertEqual(deliver.call_count, 0 if fail_setup else 1)
                self.assertEqual(stderr.getvalue().count('desktop notifications disabled'), 1)
                self.assertEqual(stdout.getvalue().splitlines(),
                                 ['Tea complete.', 'Reminder 1/1: Tea complete.', 'Tea complete.',
                                  'Reminder 1/1: Tea complete.'])
                self.assertEqual([call.args[1] for call in menu.publish.call_args_list], [0, None, 302, None])
                self.assertIsNone(event)
                log.assert_called_once()
                self.assertEqual(log.call_args.args[3:], (0, 300, 'completed'))


class CountdownCueTests(unittest.TestCase):
    def test_heads_up_plays_once_when_counting_down_through_the_mark(self):
        # (duration, pause/resume times, expected heads-up cues); pausing after the mark must not replay it.
        for seconds, pause, expected in ((20, None, 1), (15, None, 0), (20, (5.5, 50), 1), (20, (3.5, 50), 1)):
            with self.subTest(seconds=seconds, pause=pause), ExitStack() as stack:
                stack.enter_context(redirect_stdout(io.StringIO()))
                stack.enter_context(patch.object(kettyl.sys, 'stdin', io.StringIO()))
                clock = stack.enter_context(patch.object(kettyl.time, 'monotonic', return_value=0))
                stack.enter_context(patch.object(kettyl, 'desktop_notify'))
                stack.enter_context(patch.object(kettyl, 'play_linux_sound'))
                cue = stack.enter_context(patch.object(kettyl, 'play_countdown_cue'))
                heads_up = stack.enter_context(patch.object(kettyl, 'play_heads_up_cue'))
                menu = Mock(active=True)
                events = []
                if pause:
                    events = [(pause[0], {'action': 'pause'}), (pause[1], {'action': 'resume'})]
                events = iter(events + [(200, {'action': 'end'})])
                event = next(events)

                def wait(readers, writers, errors, delay):
                    nonlocal event
                    wake = float('inf') if delay is None else clock.return_value + delay
                    if event[0] <= wake:
                        clock.return_value, action = event
                        menu.actions.return_value = [action]
                        event = next(events, None)
                        return [menu.process.stdout], [], []
                    clock.return_value = wake
                    return [], [], []

                stack.enter_context(patch.object(kettyl.select, 'select', side_effect=wait))
                kettyl.run_session('Tea', 0, seconds, 'Tea', True, 0, 5, False, menu,
                                   countdown_ticks=3, heads_up=15)
                self.assertEqual(heads_up.call_count, expected)
                self.assertEqual(cue.call_count, 3)


class PauseTests(unittest.TestCase):
    def test_menu_pause_excludes_break_from_completed_and_cancelled_sessions(self):
        for resume, extend in ((False, False), (True, False), (True, True)):
            with self.subTest(resume=resume, extend=extend), ExitStack() as stack:
                root = stack.enter_context(TemporaryDirectory())
                history = Path(root) / 'kettyl/sessions.jsonl'
                stack.enter_context(patch.dict(kettyl.os.environ, XDG_STATE_HOME=root))
                stack.enter_context(redirect_stdout(io.StringIO()))
                stack.enter_context(patch.object(kettyl.sys, 'stdin', io.StringIO()))
                clock = stack.enter_context(patch.object(kettyl.time, 'monotonic', return_value=0))
                notify = stack.enter_context(patch.object(kettyl, 'desktop_notify'))
                cue = stack.enter_context(patch.object(kettyl, 'play_countdown_cue'))
                stack.enter_context(patch.object(kettyl, 'play_linux_sound'))
                menu = Mock(active=True)
                extension = 300 if extend else 0
                events = [(6.5, {'action': 'pause'})]
                if extend:
                    events.extend([(50, {'action': 'extend5'}), (75, {'action': 'label', 'name': 'Coffee'})])
                if resume:
                    events.append((100, {'action': 'resume'}))
                events = iter(events + [(104 + extension if resume else 100, {'action': 'end'})])
                event = next(events)

                def wait(readers, writers, errors, delay):
                    nonlocal event
                    wake = float('inf') if delay is None else clock.return_value + delay
                    if event[0] <= wake:
                        clock.return_value, action = event
                        if event[0] == 100:
                            notify.assert_not_called()
                            self.assertEqual(cue.call_count, 2)
                            self.assertFalse(history.exists())
                        menu.actions.return_value = [action]
                        event = next(events, None)
                        return [menu.process.stdout], [], []
                    clock.return_value = wake
                    return [], [], []

                stack.enter_context(patch.object(kettyl.select, 'select', side_effect=wait))
                kettyl.run_session('Tea', 0, 10, 'Tea', True, 1, 5, True, menu)

                self.assertIsNone(event)
                self.assertEqual(menu.publish.call_args_list[1].args[2:], ('Tea — Paused · 00:04 left', 10, 3.5))
                if extend:
                    self.assertEqual(menu.publish.call_args_list[2].args[3:], (310, 303.5))
                    self.assertEqual(menu.publish.call_args_list[3].args[3:], (310, 303.5))
                if resume:
                    self.assertEqual(menu.publish.call_args_list[-2].args[1], 103.5 + extension)
                    notify.assert_called_once_with('Coffee complete.' if extend else 'Tea complete.', True)
                    self.assertEqual(cue.call_count, 7 if extend else 5)
                else:
                    notify.assert_not_called()
                record = json.loads(history.read_text())
                self.assertEqual(record['name'], 'Coffee' if extend else 'Tea')
                self.assertEqual(record['status'], 'completed' if resume else 'cancelled')
                self.assertEqual(record['planned_seconds'], 10)
                self.assertEqual(record['elapsed_seconds'], 10 + extension if resume else 6.5)


class TerminationTests(unittest.TestCase):
    def test_sigterm_and_sighup_log_a_cancelled_session(self):
        for signum in (signal.SIGTERM, signal.SIGHUP):
            with self.subTest(signum=signum), TemporaryDirectory() as tmp:
                env = dict(os.environ, XDG_STATE_HOME=tmp, XDG_CONFIG_HOME=tmp)
                with subprocess.Popen([sys.executable, kettyl.__file__, '60', 'Killed', '--no-menu'], env=env,
                                      stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                      stderr=subprocess.DEVNULL) as process:
                    started = Path(tmp) / f'kettyl/running/{process.pid}.json'
                    while not started.exists():  # Written once the session is under way.
                        self.assertIsNone(process.poll())
                        time.sleep(0.01)
                    process.send_signal(signum)
                    self.assertEqual(process.wait(10), 128 + signum)
                record = json.loads((Path(tmp) / 'kettyl/sessions.jsonl').read_text())
                self.assertEqual((record['name'], record['status'], record['planned_seconds']),
                                 ('Killed', 'cancelled', 60))
                self.assertLess(record['elapsed_seconds'], 10)


class DetachTests(unittest.TestCase):
    def test_detached_timers_are_listed_and_stopped(self):
        with TemporaryDirectory() as tmp:
            def run(*args):
                env = dict(os.environ, XDG_STATE_HOME=tmp, XDG_CONFIG_HOME=tmp)
                return subprocess.run([sys.executable, kettyl.__file__, *args], env=env, timeout=30,
                                      stdin=subprocess.DEVNULL, capture_output=True, text=True)

            def status():
                return [json.loads(line) for line in run('status', '--json').stdout.splitlines()]

            pids = []
            try:
                self.assertEqual(run('status').returncode, 1)
                for name in ('#7 Review', 'Other'):
                    started = run('--detach', '--no-menu', '60', name)
                    self.assertEqual(started.returncode, 0, started.stderr)
                    pids.append(int(re.match(rf'Started timer (\d+): {name} — finishes at ', started.stdout)[1]))
                first, second = status()
                self.assertEqual([(r['id'], r['name'], r['state'], r['planned_seconds']) for r in (first, second)],
                                 [(pids[0], '#7 Review', 'running', 60), (pids[1], 'Other', 'running', 60)])
                self.assertTrue(0 < first['remaining_seconds'] <= 60)
                self.assertIn(f'{pids[0]}  running  ', run('status', '#7').stdout)

                paused = run('pause', '#7')
                self.assertEqual(paused.returncode, 0, paused.stderr)
                self.assertIn(f'{pids[0]}  paused  ', paused.stdout)
                left = status()[0]['remaining_seconds']
                self.assertEqual(run('pause', '#7').returncode, 1)
                time.sleep(0.2)
                self.assertEqual([(r['state'], r['remaining_seconds']) for r in status()][0], ('paused', left))
                self.assertEqual(status()[1]['state'], 'running')
                self.assertIn(f'{pids[0]}  running  ', run('resume', str(pids[0])).stdout)
                self.assertEqual(run('resume', '#7').returncode, 1)

                ambiguous = run('stop')
                self.assertEqual(ambiguous.returncode, 1)
                self.assertIn(f'{pids[0]} (#7 Review), {pids[1]} (Other)', ambiguous.stderr)
                self.assertEqual(run('stop', '#7').returncode, 0)
                self.assertEqual([r['id'] for r in status()], [pids[1]])
                self.assertEqual(run('stop', str(pids[1])).returncode, 0)
                self.assertEqual(run('status').returncode, 1)
                self.assertEqual(run('stop').returncode, 1)
                history = [json.loads(line) for line in (Path(tmp) / 'kettyl/sessions.jsonl').read_text().splitlines()]
                self.assertEqual([(r['name'], r['status']) for r in history],
                                 [('#7 Review', 'cancelled'), ('Other', 'cancelled')])

                # A killed timer's leftover file is neither listed nor kept.
                dead = subprocess.Popen([sys.executable, '-c', ''])
                dead.wait()
                stale = Path(tmp) / f'kettyl/running/{dead.pid}.json'
                stale.write_text(json.dumps(dict(first, id=dead.pid, updated_at=0)))
                self.assertEqual(run('status').returncode, 1)
                self.assertFalse(stale.exists())
            finally:
                for pid in pids:
                    try:
                        os.kill(pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass


class TerminalLabelTests(unittest.TestCase):
    def test_label_is_escaped_only_for_terminal_output(self):
        name = '茶 👩‍💻\n\r\t\x1b[2J\x07\x7f\x9b\u202e!'
        display = '茶 👩‍💻' + r'\n\r\t\x1b[2J\x07\x7f\x9b\u202e!'
        with ExitStack() as stack:
            root = stack.enter_context(TemporaryDirectory())
            stack.enter_context(patch.dict(kettyl.os.environ, XDG_STATE_HOME=root))
            stack.enter_context(patch.object(kettyl.sys, 'argv', ['kettyl', '--no-menu', '0', name]))
            stack.enter_context(patch.object(kettyl.sys, 'stdin', io.StringIO()))
            stack.enter_context(patch.object(kettyl, 'settings', return_value=(0, False, 5, 0, 1, 1, True, [])))
            desktop = stack.enter_context(patch.object(kettyl, 'desktop_notify', side_effect=OSError(name)))
            clock = stack.enter_context(patch.object(kettyl.time, 'monotonic', return_value=0))
            stack.enter_context(patch.object(kettyl.select, 'select', side_effect=advance(clock)))
            stdout = stack.enter_context(redirect_stdout(io.StringIO()))
            stderr = stack.enter_context(redirect_stderr(io.StringIO()))
            kettyl.main()

            startup, complete, reminder = stdout.getvalue().splitlines()
            self.assertTrue(startup.startswith(display + ' — finishes at '))
            self.assertEqual(complete, display + ' complete.')
            self.assertEqual(reminder, 'Reminder 1/1: ' + complete)
            self.assertEqual(stderr.getvalue(), f'kettyl: desktop notifications disabled for this session: {display}\n')
            desktop.assert_called_once_with(name + ' complete.', False)
            record = json.loads((Path(root) / 'kettyl/sessions.jsonl').read_text())
            self.assertEqual(record['name'], name)


SECRET = 'https://example.org/api/webhook/s3cret-id'


@contextmanager
def receiver():
    posts = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers['Content-Length']))
            posts.append((self.path, dict(self.headers), json.loads(body)))
            self.send_response(200)
            self.send_header('Content-Length', '0')
            self.end_headers()

        def log_message(self, *args):
            pass

    server = HTTPServer(('127.0.0.1', 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f'http://127.0.0.1:{server.server_port}', posts
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


class WebhookTests(unittest.TestCase):
    def read_settings(self, text):
        with TemporaryDirectory() as root:
            config = Path(root) / 'config.ini'
            config.write_text(text)
            with patch.object(kettyl, 'CONFIG', config):
                return kettyl.settings()

    def test_config_sections(self):
        *_, hooks = self.read_settings(f'[timer]\nseconds = 5\n[webhook:home-assistant]\nurl = {SECRET}\n'
                                       '[webhook:b]\nurl = http://localhost:8123/x?y=1\nevents = started , completed\n')
        self.assertEqual(hooks, [('home-assistant', SECRET, frozenset(kettyl.EVENTS)),
                                 ('b', 'http://localhost:8123/x?y=1', frozenset({'started', 'completed'}))])
        self.assertEqual(self.read_settings('')[-1], [])

    def test_invalid_config_is_rejected_without_echoing_url(self):
        for body in (f'url = {SECRET}\nsound = no', f'url = ftp://example.org/{SECRET[8:]}',
                     f'url = {SECRET}\nevents = started, paused2', f'events = started', f'url = {SECRET} x',
                     f'url = {SECRET}\nevents ='):
            with self.subTest(body=body), self.assertRaises(ValueError) as caught:
                self.read_settings(f'[webhook:ha]\n{body}\n')
            self.assertIn('[webhook:ha]', str(caught.exception))
            self.assertNotIn('s3cret', str(caught.exception))
        for text in (f'[webhook:]\nurl = {SECRET}\n', f'[hook]\nurl = {SECRET}\n',
                     f'[timer]\nurl = {SECRET}\n', f'[DEFAULT]\nsound = no\n[webhook:ha]\nurl = {SECRET}\n'):
            with self.subTest(text=text), self.assertRaises(ValueError) as caught:
                self.read_settings(text)
            self.assertNotIn('s3cret', str(caught.exception))

    def run_main(self, config, *argv):
        with ExitStack() as stack:
            root = stack.enter_context(TemporaryDirectory())
            path = Path(root) / 'config.ini'
            path.write_text('[timer]\nsound = no\nreminders = 0\n' + config)
            stack.enter_context(patch.object(kettyl, 'CONFIG', path))
            stack.enter_context(patch.dict(kettyl.os.environ, XDG_STATE_HOME=root))
            stack.enter_context(patch.object(kettyl.sys, 'argv', ['kettyl', '--no-menu', *argv]))
            stack.enter_context(patch.object(kettyl.sys, 'stdin', io.StringIO()))
            stack.enter_context(patch.object(kettyl, 'desktop_notify'))
            clock = stack.enter_context(patch.object(kettyl.time, 'monotonic', return_value=0))
            stack.enter_context(patch.object(kettyl.select, 'select', side_effect=advance(clock)))
            stack.enter_context(redirect_stdout(io.StringIO()))
            stderr = stack.enter_context(redirect_stderr(io.StringIO()))
            kettyl.main()
            history = [json.loads(line) for line in (Path(root) / 'kettyl/sessions.jsonl').read_text().splitlines()]
            return stderr.getvalue(), history

    def test_started_and_completed_are_delivered_in_order(self):
        with receiver() as (base, posts):
            stderr, history = self.run_main(f'heads_up_seconds = 9\n[webhook:all]\nurl = {base}/all\n'
                                            f'[webhook:done]\nurl = {base}/done\nevents = completed\n',
                                            '5', 'Tea <b>')
        self.assertEqual(stderr, '')
        self.assertEqual([record['status'] for record in history], ['completed'])
        self.assertEqual([(path, body['event']) for path, _, body in posts],
                         [('/all', 'started'), ('/all', 'completed'), ('/done', 'completed')])
        by_path = {}
        for path, headers, body in posts:
            by_path.setdefault(path, []).append(body)
            self.assertEqual(headers['Content-Type'], 'application/json')
            self.assertEqual(headers['User-Agent'], 'kettyl')
        self.assertEqual([body['event'] for body in by_path['/all']], ['started', 'completed'])
        self.assertEqual([body['event'] for body in by_path['/done']], ['completed'])
        started, completed = by_path['/all']
        self.assertIn(started['color'], kettyl.COLORS)
        self.assertEqual((started['state'], started['elapsed_seconds'], started['remaining_seconds']),
                         ('running', 0.0, 5.0))
        self.assertEqual((completed['state'], completed['elapsed_seconds'], completed['remaining_seconds'],
                          completed['ends_at']), ('completed', 5.0, 0, None))
        for body in (started, completed):
            self.assertEqual((body['name'], body['planned_seconds'], body['started_at'], body['color'],
                              body['heads_up_seconds']),
                             ('Tea <b>', 5, started['started_at'], started['color'], 9))
        began = datetime.fromisoformat(started['started_at'])
        self.assertEqual(began.utcoffset(), timedelta(0))
        self.assertAlmostEqual((datetime.fromisoformat(started['ends_at']) - began).total_seconds(), 5, delta=1)

    def test_unreachable_webhook_warns_once_and_leaves_timer_alone(self):
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        url = f'http://127.0.0.1:{port}/api/webhook/s3cret-id'
        stderr, history = self.run_main(f'[webhook:down]\nurl = {url}\n', '0')
        self.assertEqual([record['status'] for record in history], ['completed'])
        self.assertEqual(len(stderr.splitlines()), 1)
        self.assertTrue(stderr.startswith('kettyl: webhook down failed'))
        self.assertNotIn('s3cret', stderr)
        self.assertNotIn(str(port), stderr)

    def run_scripted(self, events, **options):
        with ExitStack() as stack, receiver() as (base, posts):
            stack.enter_context(redirect_stdout(io.StringIO()))
            stack.enter_context(patch.object(kettyl.sys, 'stdin', io.StringIO()))
            clock = stack.enter_context(patch.object(kettyl.time, 'monotonic', return_value=0))
            menu = Mock(active=True)
            events = iter(events)
            event = next(events)

            def wait(readers, writers, errors, delay):
                nonlocal event
                wake = float('inf') if delay is None else clock.return_value + delay
                if event[0] <= wake:
                    clock.return_value, action = event
                    menu.actions.return_value = [action]
                    event = next(events, None)
                    return [menu.process.stdout], [], []
                clock.return_value = wake
                return [], [], []

            stack.enter_context(patch.object(kettyl.select, 'select', side_effect=wait))
            hooks = kettyl.Webhooks([('ha', base + '/x', frozenset(kettyl.EVENTS))])
            try:
                kettyl.run_session('Tea', 0, 10, 'Tea', False, 0, 1, False, menu, hooks=hooks, **options)
            finally:
                hooks.close()
        self.assertIsNone(event)
        return [body for _, _, body in posts]

    def test_menu_end_delivers_cancelled_with_partial_elapsed(self):
        posts = self.run_scripted([(4, {'action': 'pause'}), (5, {'action': 'resume'}), (7, {'action': 'end'})])
        self.assertEqual([body['event'] for body in posts], ['started', 'paused', 'resumed', 'cancelled'])
        self.assertEqual([(body['state'], body['elapsed_seconds'], body['remaining_seconds'], body['ends_at'] is None)
                          for body in posts],
                         [('running', 0.0, 10.0, False), ('paused', 4.0, 6.0, True), ('running', 4.0, 6.0, False),
                          ('cancelled', 6.0, 4.0, True)])

    def test_color_is_in_payloads_and_follows_label_actions(self):
        posts = self.run_scripted([(1, {'action': 'label', 'name': 'Tea', 'color': 'teal'}),
                                   (2, {'action': 'label', 'name': 'Tea', 'color': 'mauve'}),
                                   (3, {'action': 'label', 'name': 'Tea'}),
                                   (4, {'action': 'label', 'name': 'Tea', 'color': 'pink'}),
                                   (5, {'action': 'end'})], color='green')
        self.assertEqual([(body['event'], body['color']) for body in posts],
                         [('started', 'green'), ('renamed', 'teal'), ('renamed', 'teal'), ('renamed', 'teal'),
                          ('renamed', 'pink'), ('cancelled', 'pink')])

    def test_color_defaults_and_helper_arguments(self):
        self.assertEqual(self.run_scripted([(1, {'action': 'end'})])[0]['color'], kettyl.COLORS[0])
        names = re.findall(r"\['(\w+)', \$\.NSColor\.system\w+Color\]", kettyl.MENU_SCRIPT)
        self.assertEqual([name.lower() for name in names], list(kettyl.COLORS))
        with patch.object(kettyl.sys, 'platform', 'darwin'), patch.object(kettyl.subprocess, 'Popen') as start:
            with kettyl.menu_status(True, 'pink'):
                pass
        self.assertEqual(start.call_args.args[0][-2:], [str(os.getpid()), '4'])

    def test_no_thread_without_subscribed_hooks(self):
        hooks = kettyl.Webhooks([('ha', SECRET, frozenset({'completed'}))])
        hooks.emit('started', {})
        hooks.close()
        self.assertIsNone(hooks.thread)
