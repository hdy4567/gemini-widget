import _test_env  # noqa: F401  -- must come first: isolates settings in a temp dir
import _winapi
import json
import os
import tempfile
import threading
import time
import unittest
import uuid
from unittest.mock import patch

import orca_link
from orca_link import BoardLink, BoardReader, LinkError, LinkLost, LinkUnusable

ROWS = [{"worktreeId": "repo::C:\\work", "path": "C:\\work"}, {"worktreeId": "folder:1", "path": "C:\\other"}]
TOKEN = "secret-token"


class FakeOrca:
    """A named pipe that answers like Orca. `answer(request)` returns the lines to send, or None to hang up."""

    def __init__(self, answer=None):
        self.name = rf"\\.\pipe\orca-test-{uuid.uuid4().hex}"
        self.answer = answer or self.board
        self.requests, self.connections = [], 0
        self._ready = threading.Event()
        threading.Thread(target=self._serve, daemon=True).start()
        self._ready.wait(5)

    @staticmethod
    def board(request, rows=ROWS):
        return [{"id": request["id"], "ok": True, "result": {"worktrees": rows}}]

    def _serve(self):
        while True:
            pipe = _winapi.CreateNamedPipe(self.name, _winapi.PIPE_ACCESS_DUPLEX, _winapi.PIPE_WAIT,
                                           _winapi.PIPE_UNLIMITED_INSTANCES, 65536, 65536, 0, 0)
            self._ready.set()
            try:
                _winapi.ConnectNamedPipe(pipe, 0)
            except OSError:
                pass                                      # the client was faster
            self.connections += 1
            try:
                self._talk(pipe)
            except OSError:
                pass
            _winapi.CloseHandle(pipe)

    def _talk(self, pipe):
        while True:
            request = json.loads(_winapi.ReadFile(pipe, 65536)[0])
            self.requests.append(request)
            lines = self.answer(request)
            if lines is None:
                return
            data = b"".join(line if isinstance(line, bytes) else json.dumps(line).encode() + b"\n" for line in lines)
            for start in range(0, len(data), 40):         # arrives in pieces
                _winapi.WriteFile(pipe, data[start:start + 40])


class LinkTest(unittest.TestCase):
    def setUp(self):
        fd, self.runtime = tempfile.mkstemp(suffix=".json")
        os.close(fd)
        self.addCleanup(os.remove, self.runtime)

    def connect(self, orca, pid=None, timeout=2.0):
        with open(self.runtime, "w", encoding="utf-8") as f:
            json.dump({"pid": pid or os.getpid(), "authToken": TOKEN,
                       "transports": [{"kind": "named-pipe", "endpoint": orca.name}]}, f)
        link = BoardLink(self.runtime, timeout)
        self.addCleanup(link.close)
        return link


class TestBoardLink(LinkTest):
    def test_many_reads_share_one_connection(self):
        orca = FakeOrca()
        link = self.connect(orca)
        for _ in range(20):
            rows = link.worktrees()
        self.assertEqual([r["path"] for r in rows], [r["path"] for r in ROWS])
        self.assertEqual((orca.connections, len(orca.requests)), (1, 20))

    def test_cards_are_named_as_the_command_names_them(self):
        rows = self.connect(FakeOrca()).worktrees()
        self.assertEqual([r["address"]["worktree"] for r in rows], ["id:repo::C:\\work", "folder:1"])

    def test_only_reads(self):
        orca = FakeOrca()
        self.connect(orca).worktrees()
        self.assertEqual({r["method"] for r in orca.requests}, {"worktree.ps"})

    def test_connection_closed_by_orca_is_replaced(self):
        orca = FakeOrca(lambda r: None if len(orca.requests) == 2 else FakeOrca.board(r))
        link = self.connect(orca)
        link.worktrees()
        self.assertEqual(len(link.worktrees()), 2)
        self.assertEqual(orca.connections, 2)

    def test_restarted_orca_is_found_at_its_new_address(self):
        old = FakeOrca(lambda r: None if len(old.requests) == 2 else FakeOrca.board(r))
        link = self.connect(old)
        link.worktrees()
        new = FakeOrca(lambda r: FakeOrca.board(r, ROWS[:1]))
        self.connect(new)
        self.assertEqual(len(link.worktrees()), 1)

    def test_new_connection_that_fails_is_not_retried(self):
        orca = FakeOrca(lambda r: None)
        with self.assertRaises(LinkLost):
            self.connect(orca).worktrees()
        self.assertEqual(len(orca.requests), 1)

    def test_silence_ends_at_the_time_limit(self):
        link = self.connect(FakeOrca(lambda r: []), timeout=0.3)
        started = time.monotonic()
        with self.assertRaises(LinkError):
            link.worktrees()
        self.assertLess(time.monotonic() - started, 1.5)

    def test_half_an_answer_ends_at_the_time_limit(self):
        with self.assertRaises(LinkError):
            self.connect(FakeOrca(lambda r: [b'{"id": ']), timeout=0.3).worktrees()

    def test_keepalive_is_skipped(self):
        orca = FakeOrca(lambda r: [{"_keepalive": True}, *FakeOrca.board(r)])
        self.assertEqual(len(self.connect(orca).worktrees()), 2)

    def test_unexpected_answers(self):
        for lines in ([b"not json\n"], [b"[1]\n"], [{"id": "other", "ok": True, "result": {}}]):
            with self.subTest(lines=lines), self.assertRaises(LinkUnusable):
                self.connect(FakeOrca(lambda r: lines)).worktrees()
        for result in ([], {}, {"worktrees": None}, {"worktrees": [{"path": "x"}]}):
            with self.subTest(result=result), self.assertRaises(LinkUnusable):
                self.connect(FakeOrca(lambda r: [{"id": r["id"], "ok": True, "result": result}])).worktrees()

    def test_token_is_not_sent_to_another_program(self):
        orca = FakeOrca()
        with self.assertRaises(LinkError):
            self.connect(orca, pid=os.getpid() + 1).worktrees()
        self.assertEqual(orca.requests, [])

    def test_no_orca(self):
        with self.assertRaises(LinkError):
            BoardLink(self.runtime + ".missing").worktrees()


class TestBoardReader(LinkTest):
    def reader(self, orca, **options):
        self.commands = 0

        def command():
            self.commands += 1
            return ["from the command"]
        return BoardReader(command, self.connect(orca, **options))

    def test_connection_comes_first(self):
        reader = self.reader(FakeOrca())
        self.assertEqual(len(reader.rows()), 2)
        self.assertEqual((reader.live, self.commands), (True, 0))

    def test_falls_back_at_once_and_returns_to_the_connection(self):
        working = [True]
        reader = self.reader(FakeOrca(lambda r: FakeOrca.board(r) if working[0] else None))
        reader.rows()
        working[0] = False
        with patch.object(orca_link.logger, "warn") as warn:
            self.assertEqual(reader.rows(), ["from the command"])
            self.assertEqual(reader.rows(), ["from the command"])
        self.assertFalse(reader.live)
        warn.assert_called_once()
        self.assertNotIn(TOKEN, str(warn.call_args))
        working[0] = True
        self.assertEqual(len(reader.rows()), 2)
        self.assertTrue(reader.live)

    def test_silent_orca_falls_back(self):
        self.assertEqual(self.reader(FakeOrca(lambda r: []), timeout=0.3).rows(), ["from the command"])

    def test_changed_protocol_is_not_tried_again(self):
        orca = FakeOrca(lambda r: [b"not json\n"])
        reader = self.reader(orca)
        with patch.object(orca_link.logger, "warn") as warn:
            for _ in range(3):
                self.assertEqual(reader.rows(), ["from the command"])
        warn.assert_called_once()
        self.assertEqual((len(orca.requests), self.commands), (1, 3))

    def test_errors_of_the_command_reach_the_caller(self):
        def command():
            raise ValueError("closed")
        with self.assertRaises(ValueError):
            BoardReader(command, BoardLink(self.runtime + ".missing")).rows()


if __name__ == "__main__":
    unittest.main()
