import json
import os
import socket
import tempfile
import threading
import time
import unittest
import unittest.mock
import urllib.error
import urllib.request
from pathlib import Path

import orca_board as ob


def row(key, status="todo", **more):
    return {"worktreeId": key, "path": f"/w/{key}", "displayName": key, "workspaceStatus": status, "repoId": f"r-{key}"} | more


class FakeOrca:
    """Stands in for both the socket and the command."""
    def __init__(self, *rows):
        self.rows, self.on, self.calls, self.fail = list(rows), True, [], None
        self.hidden, self.asked = set(), 0                # projects that are no rows; how often the projects were read
        self.said = {}                                    # {workspace: {chat: what was said}}
        self.closed = {}                                  # the same for chats without a tab

    def runtime(self):
        return {"pid": 1} if self.on else None

    def close(self):
        pass

    def worktrees(self):
        return [dict(r) for r in self.rows]

    def projects(self):
        self.asked += 1
        if self.fail:
            raise self.fail
        return {r["path"] for r in self.rows} | self.hidden

    def chats(self, worktree):
        return list(self.said.get(worktree, {}))

    def is_empty(self, chat):
        return not any(chats.get(chat) for chats in self.said.values())

    def past_chats(self, worktree):
        return [c for chats in (self.closed, self.said) for c, said in chats.get(worktree, {}).items() if said]

    def reveal(self, chat):
        self.calls.append(("reveal", chat))
        for key, chats in self.closed.items():
            if chat in chats:
                self.said.setdefault(key, {})[chat] = chats.pop(chat)
                return
        raise ob.OrcaError("gone")

    def start_chat(self, worktree):
        self.said.setdefault(worktree, {})["new"] = []
        return "new"

    def end_chat(self, chat):
        self.calls.append(("end", chat))
        for chats in self.said.values():
            chats.pop(chat, None)

    def show(self, worktree, chat=""):
        self.calls.append(("show", worktree, chat))

    def __call__(self, *args):
        self.calls.append(args)
        if self.fail:
            raise self.fail
        if args[:2] == ("repo", "add"):
            path = args[3]
            self.rows.append({"worktreeId": "new", "path": path, "repoId": "new", "workspaceStatus": "in-progress"})
            return {"repo": {"id": "new", "addedAt": time.time() * 1000}}
        if args[:2] == ("worktree", "set"):
            wanted = args[3]
            found = next(r for r in self.rows if wanted in (f"id:{r['worktreeId']}", f"path:{r['path']}"))
            found["workspaceStatus"] = args[5]
            for extra in args[6:]:
                if extra.startswith("--display-name="):
                    found["displayName"] = extra.split("=", 1)[1]
            return {"worktree": dict(found)}
        if args[:2] == ("project", "setup-delete"):
            self.rows = [r for r in self.rows if r["repoId"] != args[3]]
        return {}


class Case(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)

    def board(self, *rows):
        self.orca = FakeOrca(*rows)
        self.window = {"old"}
        board = ob.Board(self.dir, self.orca, self.orca, lambda: set(self.window))
        board.refresh()
        return board


class TestRows(unittest.TestCase):
    def test_state_of_the_agents(self):
        busy = [{"state": "working"}, {"state": "working"}, {"state": "working", "parentPaneKey": "p"}]
        self.assertEqual(ob.ai_of({"sidebarStatus": "working", "agents": busy}), ("working", 2))
        self.assertEqual(ob.ai_of({"sidebarStatus": "monitoring"}), ("working", 1))
        self.assertEqual(ob.ai_of({"sidebarStatus": "permission"}), ("asking", 0))
        self.assertEqual(ob.ai_of({"sidebarStatus": "failed"}), ("failed", 0))
        self.assertEqual(ob.ai_of({"unread": True, "agents": [{"state": "done"}]}), ("answered", 0))
        self.assertEqual(ob.ai_of({"unread": False, "agents": [{"state": "done"}]}), ("", 0))

    def test_words_end_with_the_question(self):
        self.assertEqual(ob.words_of("# Done\n**All** good. [Shall](x) I go on?"), "Shall I go on?")


class TestBoard(Case):
    def test_cards_bots_and_names(self):
        board = self.board(row("a", "odd", repo="proj", sortOrder=1), row("b", repo="b", sortOrder=2),
                           row("m", repo="proj", defaultBranch=True, branch="refs/heads/m"),
                           row("gone", isArchived=True), row("home", botHome=True, bot="Bo"))
        view = board.view()
        self.assertEqual([(c["name"], c["column"]) for c in view["cards"]],
                         [("b", "todo"), ("proj · a", "in-progress"), ("proj", "todo")])
        self.assertEqual([b["name"] for b in view["bots"]], ["Bo"])
        self.assertNotIn("path", view["cards"][0])

    def test_add_then_undo_leaves_nothing(self):
        board = self.board(row("a"))
        change = board.add("https://example.com/x", "Example")
        self.assertEqual((change["before"], change["column"]), (None, "todo"))
        card = next(c for c in board.view()["cards"] if c["key"] == change["key"])
        self.assertEqual((card["name"], card["address"], card["removable"]), ("Example", "https://example.com/x", True))
        board.remove(change["key"])
        self.assertEqual([c["key"] for c in board.view()["cards"]], ["id:a"])
        self.assertEqual(list((self.dir / "cards").iterdir()), [])

    def test_adding_twice_keeps_one_card(self):
        board = self.board()
        board.add("https://example.com")
        self.assertEqual(board.add("https://example.com")["before"], "todo")
        self.assertEqual(sum(c[:2] == ("repo", "add") for c in self.orca.calls), 1)

    def test_items_wait_while_orca_is_closed_even_over_a_restart(self):
        board = self.board()
        self.orca.on = False
        self.assertTrue(board.add("https://example.com", "E")["waiting"])
        self.assertEqual(self.orca.calls, [])
        again = ob.Board(self.dir, self.orca, self.orca)
        self.orca.on = True
        self.assertEqual(len(again.deliver()), 1)
        self.assertEqual((again.pending, len(again.cards)), ([], 1))

    def test_only_own_idle_cards_can_be_removed(self):
        board = self.board(row("a"))
        with self.assertRaises(ob.OrcaError):
            board.remove("id:a")
        change = board.add("https://example.com")
        self.orca.rows[-1]["agents"] = [{"state": "working"}]
        with self.assertRaises(ob.OrcaError):
            board.remove(change["key"])
        self.assertFalse(any(c[0] == "project" for c in self.orca.calls))

    def test_a_folder_is_its_own_workspace_and_outlives_the_card(self):
        folder = self.dir / "work" / "My  Project"
        folder.mkdir(parents=True)
        (folder / "a.txt").write_text("mine")
        board = self.board()
        change = board.add(str(folder))
        self.assertEqual((change["name"], change["before"], change["column"]), ("My  Project", None, "todo"))
        self.assertIn(("repo", "add", "--path", str(folder), "--kind", "folder"), self.orca.calls)
        card = board.view()["cards"][0]
        self.assertEqual((card["address"], card["removable"], card["file"]), (str(folder), True, False))
        self.assertEqual(board.add(str(folder) + "/")["before"], "todo")
        board.remove(change["key"])
        self.assertEqual((folder / "a.txt").read_text(), "mine")
        self.assertFalse((self.dir / "cards").exists())

    def test_a_folder_already_on_the_board_is_left_alone(self):
        folder = self.dir / "p"
        folder.mkdir()
        board = self.board(row("p", "in-review", path=str(folder)))
        self.assertEqual(board.add(str(folder))["column"], "in-review")
        self.assertFalse(board.view()["cards"][0]["removable"])
        self.assertEqual(self.orca.calls, [])

    def test_git_folders_are_registered_as_such(self):
        (self.dir / "g" / ".git").mkdir(parents=True)
        self.board().add(str(self.dir / "g"))
        self.assertIn(("repo", "add", "--path", str(self.dir / "g")), self.orca.calls)

    def test_a_file_gets_an_address_card(self):
        file = self.dir / "Plan.pdf"
        file.write_text("mine")
        (self.dir / "plan.pdf").write_text("another")
        board = self.board()
        change = board.add(str(file))
        card = board.view()["cards"][0]
        self.assertEqual((card["name"], card["address"], card["file"]), ("Plan.pdf", str(file), True))
        self.assertNotEqual(board._folder_for({"name": "plan.pdf", "address": str(self.dir / "plan.pdf")}).parent,
                            Path(board.cards[0]["path"]).parent)
        board.remove(change["key"])
        self.assertEqual(file.read_text(), "mine")

    def test_shortcuts_whole_disks_and_missing_paths(self):
        file = self.dir / "Site.url"
        file.write_text("[InternetShortcut]\r\nURL=https://example.com/a\r\n")
        self.assertEqual(ob.read_item(str(file)), {"name": "Site", "address": "https://example.com/a", "folder": False})
        file.write_text("[InternetShortcut]\nURL=file:///etc/passwd\n")
        with self.assertRaises(ValueError):
            ob.read_item(str(file))
        self.assertFalse(ob.read_item("//")["folder"])
        gone = self.board().add("/mnt/shared/nothing here")
        self.assertEqual((gone["error"], gone["name"]), ("missing", "nothing here"))
        self.assertEqual(self.orca.calls, [])

    def test_an_app(self):
        change = self.board().add("android-app://com.example.app", "Example")
        self.assertEqual((change["name"], change["address"]), ("Example", "android-app://com.example.app"))

    def test_opens_the_chat_that_matters(self):
        chats = [{"state": "done", "stateStartedAt": 9, "orcaSessionId": "late"}, {"state": "working", "stateStartedAt": 1, "orcaSessionId": "busy"},
                 {"state": "waiting", "parentPaneKey": "p", "orcaSessionId": "helper"}]
        board = self.board(row("a", agents=chats), row("b", agents=chats[:1]), row("c"))
        self.orca.said = {"id:a": {"late": ["x"], "busy": ["x"]}, "id:b": {"late": ["x"]}}
        for key in "abc":
            board.open(f"id:{key}")
        self.assertEqual(self.orca.calls, [("show", "id:a", "busy"), ("show", "id:b", "late"), ("show", "id:c", "new")])
        with self.assertRaises(ob.OrcaError):
            board.open("id:gone")

    def test_prefers_a_chat_in_which_something_was_said(self):
        board = self.board(row("a"), row("b"), row("c", agents=[{"state": "done", "orcaSessionId": "lost"}]))
        self.orca.said = {"id:a": {"empty": [], "talk": ["x"]}, "id:b": {"empty": []}, "id:c": {"empty": []}}
        self.orca.closed = {"id:a": {"older": ["x"]}, "id:b": {"past": ["x"], "older": ["x"]}}
        for key in "abbc":
            board.open(f"id:{key}")
        self.assertEqual(self.orca.calls, [("show", "id:a", "talk"), ("reveal", "past"), ("show", "id:b", "past"),
                                           ("show", "id:b", "past"), ("reveal", "lost"), ("show", "id:c", "empty")])

    def test_shows_the_card_again_in_a_new_window(self):
        board, before = self.board(row("a")), {"old"}
        for windows, shown in (([{"old"}] * 4, 0), ([{"old"}, {"old", "n"}, set(), {"n"}, {"n", "m"}, {"n", "m"}], 5)):
            self.orca.calls, left = [], list(windows)
            board.browser = lambda: left.pop(0) if len(left) > 1 else left[0]
            with unittest.mock.patch.object(ob, "FOLLOW_SEC", 0.3):
                board._follow(board.opened, before, "id:a", "c", pause=0.01)
            self.assertEqual(self.orca.calls, [("show", "id:a", "c")] * shown)
        self.orca.calls = []
        board._follow(board.opened - 1, before, "id:a", "c", pause=0.01)      # another card was opened since
        self.assertEqual(self.orca.calls, [])

    def test_connections_of_the_browser(self):
        (self.dir / "tcp").write_text("sl local remote st\n0: 0100007F:C000 0100007F:1B59 01\n1: 0100007F:1B59 0100007F:C000 01\n"
                                      "2: 0100007F:C002 0100007F:1B59 06\n")
        self.assertEqual(ob.browser_links(self.dir / "tcp"), {"0100007F:C000"})

    def test_starts_only_one_chat(self):
        board = self.board(row("a"), row("b"))
        self.orca.said["id:b"] = {"old": ["hello"]}
        for key in "aab":
            board.open(f"id:{key}")
        self.assertEqual([c[2] for c in self.orca.calls], ["new", "new", "old"])
        self.assertEqual(self.orca.said["id:a"], {"new": []})

    def test_takes_back_a_card_with_an_empty_chat(self):
        board = self.board()
        change = board.add("https://a.example/x", "X")
        board.open(change["key"])
        board.remove(change["key"])
        self.assertEqual((self.orca.rows, self.orca.said[change["key"]]), ([], {}))
        self.assertLess(self.orca.calls.index(("end", "new")), next(i for i, c in enumerate(self.orca.calls) if "--force" in c))

    def test_keeps_a_card_with_a_conversation(self):
        board = self.board()
        change = board.add("https://a.example/x", "X")
        self.orca.said[change["key"]] = {"empty": [], "talk": ["hello"]}
        with self.assertRaises(ob.OrcaError) as refused:
            board.remove(change["key"])
        self.assertEqual(str(refused.exception), ob.IN_USE)
        self.assertEqual((len(self.orca.rows), len(self.orca.said[change["key"]])), (1, 2))
        self.assertFalse(any("--force" in c or c[0] == "end" for c in self.orca.calls))

    def test_tidies_up_after_a_removal_in_orca(self):
        board = self.board(row("home"))
        for name in "abc":
            board.add(f"https://{name}.example/", name)
        notes = {c["name"]: Path(c["path"]) for c in board.cards if c["name"] in "abc"}
        self.orca.asked = 0
        board.refresh()
        self.assertEqual(self.orca.asked, 0)                                  # nothing is gone
        (notes["b"] / "mine.txt").write_text("x")
        self.orca.hidden = {str(notes["c"])}
        self.orca.rows, rows = self.orca.rows[:1], self.orca.rows
        self.orca.fail = ob.LinkError("x")
        board.refresh()
        self.assertTrue(notes["a"].exists())                                  # not without asking
        self.orca.fail = None
        board.refresh()
        self.assertEqual([notes[n].exists() for n in "abc"], [False, True, True])
        self.assertTrue((notes["b"] / ob.NOTE).exists())
        self.orca.asked = 0
        board.refresh()
        self.assertEqual(self.orca.asked, 0)                                  # not again while the board stays the same

    def test_keeps_notes_while_orca_knows_no_projects(self):
        board = self.board()
        board.add("https://a.example/", "a")
        note = Path(board.cards[0]["path"])
        self.orca.rows = []
        board.refresh()
        self.assertTrue(note.exists())

    def test_no_address(self):
        for bad in ("", "hello", "javascript:alert(1)", "file:///etc/passwd", "--help", "../x", "/a\nb", "android-app://a/b;c"):
            with self.assertRaises(ValueError):
                self.board().add(bad)


class TestPhone(Case):
    """A fake adb; its "forward" puts a small Chrome behind the socket file."""
    PAGES = [{"type": "page", "title": "A  page", "url": "https://a.example/x"}, {"type": "page", "title": "", "url": "https://www.b.example/"},
             {"type": "page", "title": "Orca", "url": "http://localhost:7000/web-index.html"}, {"type": "page", "title": "New", "url": "chrome://newtab/"},
             {"type": "service_worker", "title": "w", "url": "https://a.example/w"}, {"type": "page", "title": "Again", "url": "https://a.example/x"}]

    def setUp(self):
        super().setUp()
        self.calls, self.devices, self.accepts, self.chrome = [], [], True, True
        self.phone = ob.Phone(self.dir, self.adb, lambda: "10.0.0.1")

    def adb(self, *args):
        self.calls.append(args)
        if args[0] == "devices":
            return "List of devices attached\n" + "".join(f"{d}\tdevice\n" for d in self.devices) + "10.0.0.1:9\toffline\n"
        if args[0] == "connect" and self.accepts:
            self.devices.append(args[1])
        if args[0] == "disconnect":
            self.devices.remove(args[1])
        if "forward" in args and "--remove" not in args and self.chrome:
            server = socket.socket(socket.AF_UNIX)
            server.bind(args[3].removeprefix("localfilesystem:"))
            server.listen()
            body = json.dumps(self.PAGES).encode()

            def answer():
                with server, server.accept()[0] as c:
                    c.recv(4096)
                    c.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: %d\r\n\r\n" % len(body) + body)
            threading.Thread(target=answer, daemon=True).start()
        return ""

    def test_lists_web_pages_and_leaves_no_trace(self):
        self.assertEqual(self.phone.tabs(4711), {"tabs": [{"name": "A page", "address": "https://a.example/x"},
                                                         {"name": "b.example", "address": "https://www.b.example/"}]})
        self.assertIn(("connect", "10.0.0.1:4711"), self.calls)
        self.assertEqual((self.devices, list(self.dir.iterdir())), ([], []))

    def test_keeps_a_connection_that_was_there(self):
        self.devices = ["10.0.0.1:5000"]
        self.assertEqual(len(self.phone.tabs()["tabs"]), 2)
        self.assertEqual(self.devices, ["10.0.0.1:5000"])
        self.assertFalse(any(c[0] in ("connect", "disconnect") for c in self.calls))

    def test_what_is_missing(self):
        self.assertEqual(self.phone.tabs(), {"error": "adb"})
        self.accepts = False
        self.assertEqual(self.phone.tabs(4711), {"error": "adb"})
        self.accepts, self.chrome = True, False
        self.assertEqual(self.phone.tabs(4711), {"error": "chrome"})
        self.assertEqual(self.devices, [])

    def test_androids_address(self):
        (self.dir / "route").write_text("Iface\tDestination\tGateway\tFlags\ne\t0000000A\t00000000\t1\ne\t00000000\t0100000A\t3\n")
        self.assertEqual(ob.android_host(self.dir / "route"), "10.0.0.1")

    def test_marks_the_window(self):
        said = ["INSTRUMENTATION_CODE: -1\n", "INSTRUMENTATION_FAILED: x\n"]
        fake, self.phone.adb = self.adb, lambda *a: (self.calls.append(a), said.pop(0))[1] if "shell" in a else fake(*a)
        self.assertEqual([self.phone.arm(4711, 10), self.phone.arm(4711, 10)], [{}, {"error": "refused"}])
        asked = next(c for c in self.calls if "shell" in c)
        self.assertIn("--user 10 --no-restart -w com.hdy4567.geminiwidget/.orca.DragPermit", asked[-1])
        self.assertEqual(self.devices, [])

    HOME = """
          History:
            ItemInfo(id=62 type=WIDGET container=# x targetComponent=ComponentInfo{old.app/old.app.W} screen=0)
          com.android.launcher3.DragLayer{1 V.E... ... 0,0-2880,1800 #7f01 app:id/drag_layer}
            com.android.launcher3.Workspace{2 V.E... ... 0,0-2880,1800 #7f02 app:id/workspace}
              com.android.launcher3.CellLayout{3 V.E... ... 10,20-2870,1700}
                com.android.launcher3.widget.LauncherAppWidgetHostView{4 V.E... ... 40,50-240,150 #3e}
                com.android.launcher3.views.DoubleShadowBubbleTextView{a VFED. ... 1000,100-1156,256 #38}
              com.android.launcher3.CellLayout{5 V.E... ... 2924,20-5784,1700}
                com.android.launcher3.ShortcutAndWidgetContainer{6 V.E... ... 30,40-2800,1600}
                  com.android.launcher3.widget.LauncherAppWidgetHostView{7 V.E... ... 9,85-771,645 #3f}
                    android.widget.FrameLayout{8 V.E... ... 0,0-762,560 #3f}
                  com.android.launcher3.views.DoubleShadowBubbleTextView{b IFED. ... 970,60-1126,216 #39}
            com.android.launcher3.pageindicators.PaginationArrow{c VF%sD..C.. ... -16,-16-62,62 #7f03 app:id/left_indicator_arrow}
            com.android.launcher3.pageindicators.PaginationArrow{d VF%sD..C.. ... 79,-16-157,62 #7f04 app:id/right_indicator_arrow}
          Items:
            ItemInfo(id=56 type=APP container=# a@1
          workspace {
          } targetComponent=ComponentInfo{first.app/first.app.Main} screen=0)
            ItemInfo(id=57 type=APP container=# a@2 targetComponent=ComponentInfo{second.app/second.app.Main} screen=1)
            ItemInfo(id=62 type=WIDGET container=# a@3 targetComponent=ComponentInfo{b.app/b.app.W} screen=0)
            ItemInfo(id=60 type=FOLDER container=# a@4 screen=0)
            ItemInfo(id=63 type=WIDGET container=# a@5 targetComponent=ComponentInfo{c.app/c.app.W} screen=1)
            ItemInfo(id=-1 type=APP container=# a@6 targetComponent=ComponentInfo{d.app/d.app.Main})
    """

    def test_finds_the_widget_on_any_page(self):
        dump = self.HOME % ("E", ".")
        self.assertEqual(ob.place_of(dump, "c.app/c.app.W"), [49, 145, 762, 560])
        self.assertEqual(ob.place_of(dump, "b.app/b.app.W"), [50, 70, 200, 100])
        self.assertIsNone(ob.place_of(dump, "old.app/old.app.W"))
        self.assertIsNone(ob.place_of("", "c.app/c.app.W"))

    def test_names_the_app_that_was_dragged(self):
        for left, right, app in ((".", "E", "first.app"), ("E", ".", "second.app"), ("E", "E", "")):
            self.assertEqual(ob.app_at(self.HOME % (left, right), 1080, 190), app)
        dump = self.HOME % ("E", ".")
        self.assertEqual([ob.app_at(dump, 1190, 190), ob.app_at(dump, 100, 200), ob.app_at(dump, 1300, 190), ob.app_at("", 1, 1)],
                         ["second.app", "", "", ""])

    def test_sees_what_lies_on_the_widget(self):
        home = "  ACTIVITY home.app/.Launcher 509aa1e pid=1\n" + self.HOME % ("E", ".")
        line = "        {}: name={}, id=1, displayId=0, inputConfig={}, alpha=1.00, frame=[0,0][9,9], touchableRegion={}, ownerPid=1\n"
        windows = "".join(line.format(i, *w) for i, w in enumerate((
            ("aa Orca drop", "NOT_FOCUSABLE", "[49,145][811,705]"), ("[Gesture Monitor] x/y", "SPY", "[0,0][2880,1800]"),
            ("ab gone.app/gone.app.Main", "NOT_VISIBLE", "[0,0][2880,1800]"), ("ac web.app/web.app.Main", "0x0", "[400,200][2000,1500]"),
            ("ad home.app/home.app.Launcher", "0x0", "[0,0][2880,1800]"), ("ae far.app/far.app.Main", "0x0", "[0,0][2880,1800]"))))
        self.assertEqual(ob.covers_of(home, windows, "c.app/c.app.W"), [[400, 200, 811, 705]])
        self.assertEqual(ob.covers_of(home, windows, "b.app/b.app.W"), [[50, 70, 250, 170]])   # on the page that isn't in front
        self.assertEqual(ob.covers_of(home, "", "c.app/c.app.W"), [])                          # can't tell

    def test_looks_at_the_home_screen(self):
        fake = self.adb
        self.phone.adb = lambda *a: (self.calls.append(a), self.HOME % ("E", "."))[1] if "shell" in a else fake(*a)
        self.assertEqual(self.phone.home(4711, 10, (1080, 190)), {"place": None, "app": "second.app"})
        self.assertEqual(self.phone.home(4711, 10), {"place": None})
        self.assertEqual(self.phone.home(4711, 10, None, True), {"place": None, "covers": []})
        self.assertIn("--user 10", next(c for c in self.calls if "shell" in c)[-1])

    def test_finds_the_window_of_an_app(self):
        line = "  * Recent #%d: Task{e9c1f36 #%d type=standard A=%d:%s}\n    affinity=1:x\n"
        recent = "".join(line % f for f in ((0, 7, 10250, "org.web.a_v2"), (1, 8, 1010250, "org.web.a_v2"), (2, 9, 1010251, "org.web.b")))
        fake = self.adb
        self.phone.adb = lambda *a: recent if "shell" in a else fake(*a)
        self.assertEqual([self.phone.task(4711, 10, app) for app in ("org.web.a_v2", "org.web")], [{"task": 8}, {"task": 0}])

    def test_numbers(self):
        self.assertEqual((ob.number({}, "port", 65535), ob.number({"port": 4711}, "port", 65535)), (0, 4711))
        for bad in ("1", -1, 70000, True, None):
            with self.assertRaises(ValueError):
                ob.number({"port": bad}, "port", 65535)


class TestLink(Case):
    def serve(self, answers, pid=None):
        """A socket that gives each connection its own list of answers."""
        path = str(self.dir / "s")
        server = socket.socket(socket.AF_UNIX)
        server.bind(path)
        server.listen()
        self.addCleanup(server.close)

        def run():
            for lines in answers:
                try:
                    conn, _ = server.accept()
                except OSError:
                    return
                with conn, conn.makefile("rwb") as f:
                    for line in lines:
                        asked = f.readline()
                        if not asked:
                            break
                        self.asked.append(json.loads(asked))
                        f.write(line)
                        f.flush()
        self.asked = []
        threading.Thread(target=run, daemon=True).start()
        (self.dir / "r.json").write_text(json.dumps({"pid": pid or os.getpid(), "authToken": "T",
                                                     "transports": [{"kind": "unix", "endpoint": path}]}))
        link = ob.Link(self.dir / "r.json", timeout=0.5)
        self.addCleanup(link.close)
        return link

    def test_reads_and_connects_again(self):
        good = b'{"_keepalive":1}\n{"id":"board","ok":true,"result":{"worktrees":[{"worktreeId":"a"}]}}\n'
        link = self.serve([[good], [good]])
        self.assertEqual(link.worktrees()[0]["worktreeId"], "a")
        self.assertEqual(link.worktrees()[0]["worktreeId"], "a")
        self.assertEqual({a["method"] for a in self.asked}, {"worktree.ps"})

    def test_bad_answers(self):
        for answer in (b"nonsense\n", b'{"ok":true,"result":{}}\n', b'{"ok":false}\n'):
            with self.subTest(answer), self.assertRaises(ob.LinkError):
                (self.dir / "s").unlink(missing_ok=True)
                self.serve([[answer]]).worktrees()

    def test_shows_a_chat_in_the_browser(self):
        ok, gone = b'{"ok":true,"result":{}}\n', b'{"ok":false,"error":{"message":"tab_not_found"}}\n'
        self.serve([[ok, gone]]).show("id:a", "c")
        self.assertEqual([(a["method"], a["params"]) for a in self.asked], [
            ("worktree.activate", {"worktree": "id:a", "navigation": "clients"}),
            ("session.tabs.activate", {"worktree": "id:a", "tabId": "agent-session:c", "navigation": "clients"})])

    def test_past_chats_of_one_workspace(self):
        def said(chat, when, where="a", count=3, **more):
            return {"updatedAt": when, "messageCount": count, "structuredSession": {"sessionId": chat, "workspaceId": where}} | more
        found = [said("old", "2026-01-01"), said("new", "2026-01-03"), said("old", "2026-01-02"), said("other", "2026-01-04", "b"),
                 said("empty", "2026-01-05", count=0), said("helper", "2026-01-06", subagent={"id": 1}),
                 {"updatedAt": "2026-01-07", "messageCount": 2, "structuredSession": None}]
        link = self.serve([[json.dumps({"ok": True, "result": {"sessions": found}}).encode() + b"\n"]])
        self.assertEqual(link.past_chats("id:a"), ["new", "old"])

    def test_empty_means_that_orca_says_so(self):
        for answer, empty in ((b'{"entries":[]}', True), (b'{"entries":[{}]}', False), (b'{}', False)):
            (self.dir / "s").unlink(missing_ok=True)
            self.assertEqual(self.serve([[b'{"ok":true,"result":' + answer + b'}\n']]).is_empty("c"), empty)

    def test_a_refused_workspace_is_an_error(self):
        with self.assertRaises(ob.OrcaError):
            self.serve([[b'{"ok":false,"error":{"message":"selector_not_found"}}\n']]).show("id:a", "c")

    def test_token_only_goes_to_orca(self):
        link = self.serve([[b"{}\n"]], pid=os.getppid())
        with self.assertRaises(ob.LinkError):
            link.worktrees()
        self.assertEqual(self.asked, [])


class TestPort(Case):
    def setUp(self):
        super().setUp()
        self.b = self.board(row("a"))
        follower = ob.Follower(self.b, wait=0.6, poll=0.05, closed=0.05)
        server = ob.Server(("127.0.0.1", 0), ob.handler(self.b, follower, "K"))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.url = f"http://127.0.0.1:{server.server_port}"

    def ask(self, path, body=None, **headers):
        request = urllib.request.Request(self.url + path, None if body is None else json.dumps(body).encode(),
                                         {"Authorization": "Bearer K"} | headers)
        try:
            with urllib.request.urlopen(request, timeout=5) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            with e:
                return e.code, json.load(e)

    def test_needs_the_key_and_no_web_page(self):
        self.assertEqual(self.ask("/board", Authorization="Bearer x")[0], 403)
        self.assertEqual(self.ask("/board", Authorization="")[0], 403)
        self.assertEqual(self.ask("/board", Origin="http://localhost:7010")[0], 403)
        self.assertEqual(self.ask("/move", {"key": "id:a", "column": "completed"}, Authorization="")[0], 403)
        self.assertEqual(self.orca.calls, [])

    def test_waits_for_a_change(self):
        rev = self.ask("/board")[1]["rev"]
        start = time.monotonic()
        self.assertEqual(self.ask(f"/board?seen={rev}")[1]["rev"], rev)
        self.assertGreater(time.monotonic() - start, 0.5)
        threading.Timer(0.15, lambda: self.orca.rows.append(row("b"))).start()
        start = time.monotonic()
        self.assertEqual(len(self.ask(f"/board?seen={rev}")[1]["cards"]), 2)
        self.assertLess(time.monotonic() - start, 0.5)

    def test_changes_and_errors(self):
        self.assertEqual(self.ask("/move", {"key": "id:a", "column": "completed"})[1]["before"], "todo")
        self.assertEqual(self.ask("/move", {"key": "id:a", "column": "odd"})[0], 400)
        self.assertEqual(self.ask("/move", {"key": "id:zzz", "column": "todo"})[0], 409)
        self.assertEqual(self.ask("/remove", {"key": "id:a"}), (409, {"error": "in use"}))
        self.assertEqual(self.ask("/nope", {"a": 1})[0], 404)
        self.orca.fail = ob.OrcaClosed()
        self.assertEqual(self.ask("/move", {"key": "id:a", "column": "todo"})[0], 503)


if __name__ == "__main__":
    unittest.main()
