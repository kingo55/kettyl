import io
import json
import os
import subprocess
import unittest
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch


loader = SourceFileLoader('kettyl', str(Path(__file__).with_name('kettyl')))
kettyl = module_from_spec(spec_from_loader(loader.name, loader))
loader.exec_module(kettyl)


class LinuxNotificationTests(unittest.TestCase):
    def test_foreground_notification_and_fallback(self):
        name = '--help <b>Tea & coffee</b> "茶" 👩‍💻\nSecond line'
        message = name + ' complete.'
        body = '--help &lt;b&gt;Tea &amp; coffee&lt;/b&gt; "茶" 👩‍💻\nSecond line complete.'
        for helper, sound in (('success', True), ('success', False),
                              ('missing', False), ('failing', False)):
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
                clock = stack.enter_context(patch.object(kettyl.time, 'monotonic', return_value=0))
                stack.enter_context(patch.object(kettyl.time, 'sleep',
                                                side_effect=lambda delay: setattr(
                                                    clock, 'return_value', clock.return_value + delay)))
                stdout = stack.enter_context(redirect_stdout(io.StringIO()))
                stderr = stack.enter_context(redirect_stderr(io.StringIO()))
                kettyl.main()

                complete = message.replace('\n', r'\n')
                self.assertEqual(stdout.getvalue().splitlines()[1:],
                                 [complete, 'Reminder 1/1: ' + complete])
                if helper == 'missing':
                    self.assertFalse(capture.exists())
                else:
                    hint = 'string:sound-name:bell' if sound else 'boolean:suppress-sound:true'
                    prefix = ['-h', hint, '--', 'kettyl']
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


class LinuxMenuTests(unittest.TestCase):
    def test_optional_helper_launch(self):
        with patch.object(kettyl.sys, 'platform', 'linux'), \
                patch.dict(os.environ, DBUS_SESSION_BUS_ADDRESS='unix:path=/example'), \
                patch.object(kettyl.subprocess, 'Popen') as start:
            with kettyl.menu_status(False) as menu:
                self.assertIsNone(menu)
            start.assert_not_called()
            with kettyl.menu_status(True) as menu:
                self.assertFalse(menu.visible)
            self.assertEqual(start.call_args.args[0][1:],
                             [str(Path(kettyl.__file__).resolve()), '--linux-menu-helper'])
            start.return_value.terminate.assert_called_once_with()
            start.side_effect = FileNotFoundError
            with kettyl.menu_status(True) as menu:
                self.assertIsNone(menu)

    def exercise_session(self, events):
        with ExitStack() as stack:
            read_fd, write_fd = os.pipe()
            reader = stack.enter_context(os.fdopen(read_fd, 'rb', buffering=0))
            writer = stack.enter_context(os.fdopen(write_fd, 'wb', buffering=0))
            snapshots = io.BytesIO()
            menu = kettyl.MenuStatus(Mock(stdin=snapshots, stdout=reader), awaiting_ready=True)
            clock = stack.enter_context(patch.object(kettyl.time, 'monotonic', return_value=0))
            stack.enter_context(patch.object(kettyl.time, 'sleep',
                                            side_effect=lambda delay: setattr(
                                                clock, 'return_value', clock.return_value + delay)))
            stack.enter_context(patch.object(kettyl.sys, 'stdin', io.StringIO()))
            stdout = stack.enter_context(redirect_stdout(io.StringIO()))
            notify = stack.enter_context(patch.object(kettyl, 'desktop_notify'))
            log = stack.enter_context(patch.object(kettyl, 'log_session'))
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
                        writer.close()  # missing dependency, no host or a disappearing host
                    else:
                        writer.write(json.dumps({'action': action}).encode() + b'\n')
                    event = next(events, None)
                    self.assertIn(reader, readers)
                    return [reader], [], []
                self.assertIsNotNone(delay, 'paused session has no further actions')
                clock.return_value = wake
                return [], [], []

            stack.enter_context(patch.object(kettyl.select, 'select', side_effect=wait))
            kettyl.run_session('Tea', 0, 3, 'Tea', False, 0, 1, True, menu)
            self.assertIsNone(event)
            notify.assert_called_once_with('Tea complete.', False)
            self.assertEqual(stdout.getvalue().splitlines()[-1], 'Tea complete.')
            log.assert_called_once()
            return clock.return_value, [json.loads(line) for line in snapshots.getvalue().splitlines()]

    def test_ready_helper_can_pause_resume_extend_and_dismiss(self):
        elapsed, states = self.exercise_session(
            [(0.5, 'ready'), (1, 'toggle'), (2, 'toggle'), (3, 'extend5'), (305, 'end')])
        self.assertEqual(elapsed, 305)
        self.assertEqual([(s['name'], s['deadline'], s['pausedLeft']) for s in states],
                         [('Tea', 3, None), ('Tea', 3, 2), ('Tea', 4, None),
                          ('Tea', 304, None), ('Tea', None, None)])

    def test_only_visible_menu_holds_completion_and_host_loss_ends_hold(self):
        for events, elapsed, published in (([], 3, 0), ([(1, None)], 3, 0),
                                          ([(0.5, 'ready'), (4, None)], 4, 2)):
            with self.subTest(events=events):
                end, states = self.exercise_session(events)
                self.assertEqual(end, elapsed)
                self.assertEqual(len(states), published)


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


class TerminalLabelTests(unittest.TestCase):
    def test_label_is_escaped_only_for_terminal_output(self):
        name = '茶 👩‍💻\n\r\t\x1b[2J\x07\x7f\x9b\u202e!'
        display = '茶 👩‍💻' + r'\n\r\t\x1b[2J\x07\x7f\x9b\u202e!'
        with ExitStack() as stack:
            root = stack.enter_context(TemporaryDirectory())
            stack.enter_context(patch.dict(kettyl.os.environ, XDG_STATE_HOME=root))
            stack.enter_context(patch.object(kettyl.sys, 'argv', ['kettyl', '--no-menu', '0', name]))
            stack.enter_context(patch.object(kettyl.sys, 'stdin', io.StringIO()))
            stack.enter_context(patch.object(kettyl, 'settings', return_value=(0, False, 1, 1, True)))
            desktop = stack.enter_context(patch.object(kettyl, 'desktop_notify', side_effect=OSError(name)))
            clock = stack.enter_context(patch.object(kettyl.time, 'monotonic', return_value=0))
            stack.enter_context(patch.object(kettyl.time, 'sleep',
                                            side_effect=lambda delay: setattr(clock, 'return_value', delay)))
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
