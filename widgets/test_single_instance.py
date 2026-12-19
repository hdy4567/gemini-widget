import _test_env  # noqa: F401  -- must come first: isolates settings in a temp dir
import os
import subprocess
import sys
import tempfile
import time
import unittest

import single_instance


class TestSingleInstance(unittest.TestCase):
    def setUp(self):
        self.proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"],
                                     creationflags=subprocess.CREATE_NO_WINDOW)
        self.addCleanup(self.proc.wait)
        self.addCleanup(self.proc.kill)
        fd, self.pid_file = tempfile.mkstemp(suffix=".pid")
        os.write(fd, str(self.proc.pid).encode())
        os.close(fd)
        self.addCleanup(os.remove, self.pid_file)

    def recorded_pid(self):
        with open(self.pid_file, encoding="utf-8") as f:
            return int(f.read())

    def test_previous_instance_is_ended(self):
        os.utime(self.pid_file, (time.time() + 1,) * 2)
        single_instance.ensure(self.pid_file)
        self.assertIsNotNone(self.proc.poll())
        self.assertEqual(self.recorded_pid(), os.getpid())

    def test_reused_pid_of_another_program_is_left_alone(self):
        os.utime(self.pid_file, (time.time() - 3600,) * 2)
        single_instance.ensure(self.pid_file)
        self.assertIsNone(self.proc.poll())
        self.assertEqual(self.recorded_pid(), os.getpid())


if __name__ == "__main__":
    unittest.main()
