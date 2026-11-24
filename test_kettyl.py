import io
import json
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
