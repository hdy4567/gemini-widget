import json
import os
import shutil
import tempfile
import time
import unittest
from ctypes import c_int, c_wchar_p
from unittest import mock

import _test_env  # noqa: F401  (isolated data dir, must come first)
import orca_bridge as ob
import win_shell


def make_shortcut(path: str, target: str, arguments: str = "") -> str:
    """Writes a .lnk the way Explorer does."""
    with win_shell.create(win_shell.CLSID_ShellLink, win_shell.IID_IShellLinkW) as link:
        link.slot(20, (c_wchar_p,), target)                  # SetPath
        link.slot(11, (c_wchar_p,), arguments)               # SetArguments
        with link.query(win_shell.IID_IPersistFile) as persist:
            win_shell.check(persist.slot(6, (c_wchar_p, c_int), path, 1), "Save")
    return path


class TempCase(unittest.TestCase):
    def setUp(self):
        win_shell.com_init()
        self.dir = tempfile.mkdtemp(prefix="orca widget ")
        self.addCleanup(shutil.rmtree, self.dir, True)
        shutil.rmtree(ob.cards_dir(), True)
        state = ob.app_paths.data_file("orca_state.json", migrate=False)
        if os.path.exists(state):
            os.remove(state)

    def path(self, *parts):
        return os.path.join(self.dir, *parts)

    def folder(self, name):
        os.makedirs(self.path(name), exist_ok=True)
        return self.path(name)

    def file(self, name, text="x", encoding="utf-8"):
        with open(self.path(name), "w", encoding=encoding) as f:
            f.write(text)
        return self.path(name)


class TestReadDrop(TempCase):
    def test_folder_is_its_own_address(self):
        path = self.folder("자격증 시험")
        self.assertEqual(ob.read_drop(path + "\\"), ob.Item("자격증 시험", path, True, path))

    def test_shortcut_to_folder_gives_that_folder_under_the_shortcut_name(self):
        target = self.folder("2026-겨울")
        link = make_shortcut(self.path("계절학기 - 바로 가기.lnk"), target)
        self.assertEqual(ob.read_drop(link), ob.Item("계절학기", target, True, link))

    def test_browser_shortcut_gives_the_web_address(self):
        link = make_shortcut(self.path("YouTube.lnk"), os.path.join(os.environ["WINDIR"], "notepad.exe"),
                             '--profile-directory="Profile 5" https://www.youtube.com/watch?v=1&t=2')
        self.assertEqual(ob.read_drop(link), ob.Item("YouTube", "https://www.youtube.com/watch?v=1&t=2", False, link))

    def test_shortcut_to_file_gives_the_file(self):
        target = self.file("보고서.hwp")
        link = make_shortcut(self.path("보고서.hwp - Shortcut.lnk"), target)
        self.assertEqual(ob.read_drop(link), ob.Item("보고서.hwp", target, False, link))

    def test_shortcuts_that_differ_only_in_arguments_stay_different(self):
        launcher = self.file("launcher.exe")
        items = [ob.read_drop(make_shortcut(self.path(f"{n}.lnk"), launcher, f"--launch-product={n}")) for n in "ab"]
        self.assertEqual([i.address for i in items], [self.path("a.lnk"), self.path("b.lnk")])

    def test_explorer_shortcut_with_folder_argument(self):
        target = self.folder("작업 폴더")
        link = make_shortcut(self.path("열기.lnk"), os.path.join(os.environ["WINDIR"], "explorer.exe"), f'/e,"{target}"')
        self.assertEqual(ob.read_drop(link).address, target)
        self.assertTrue(ob.read_drop(link).folder)

    def test_broken_shortcut_is_refused_with_the_missing_path(self):
        link = make_shortcut(self.path("옛날.lnk"), self.path("지워짐"))
        with self.assertRaises(ob.Unsupported) as caught:
            ob.read_drop(link)
        self.assertEqual((caught.exception.message, caught.exception.detail), ("원본을 찾을 수 없어요", self.path("지워짐")))

    def test_shortcut_to_a_drive_that_is_not_connected_keeps_the_address(self):
        free = next(f"{c}:" for c in "QWXYZVUT" if not os.path.exists(f"{c}:\\"))
        link = make_shortcut(self.path("외장.lnk"), free + "\\자료\\과제")
        self.assertEqual(ob.read_drop(link), ob.Item("외장", free + "\\자료\\과제", False, link))

    def test_url_files_in_both_encodings(self):
        for encoding in ("utf-8-sig", "mbcs"):
            path = self.file("코랩.url", "[InternetShortcut]\r\nURL=https://colab.google/노트\r\nIconIndex=0\r\n", encoding)
            self.assertEqual(ob.read_drop(path), ob.Item("코랩", "https://colab.google/노트", False, path))

    def test_url_file_that_points_at_a_folder(self):
        target = self.folder("한글 폴더")
        path = self.file("폴더.url", "[InternetShortcut]\nURL=file:///" + target.replace("\\", "/").replace(" ", "%20") + "\n")
        self.assertEqual(ob.read_drop(path), ob.Item("폴더", target, True, path))

    def test_plain_file_and_whole_drive_become_addresses_only(self):
        path = self.file("메모.txt")
        self.assertEqual(ob.read_drop(path), ob.Item("메모.txt", path, False, path))
        self.assertFalse(ob.read_drop("C:\\").folder)

    def test_vanished_item(self):
        with self.assertRaises(ob.Unsupported):
            ob.read_drop(self.path("없음"))

    def test_links_from_a_browser(self):
        self.assertEqual(ob.read_link("https://www.naver.com/", "네이버"), ob.Item("네이버", "https://www.naver.com/"))
        self.assertEqual(ob.read_link("https://www.naver.com/").name, "naver.com")
        self.assertEqual(ob.read_link("mailto:a@example.com").address, "mailto:a@example.com")
        for bad in ("javascript:alert(1)", "data:text/html,x", "그냥 글자", "", "about:blank"):
            with self.assertRaises(ob.Unsupported, msg=bad):
                ob.read_link(bad)


class TestCardFolder(TempCase):
    def test_holds_the_address_and_is_reused(self):
        item = ob.Item('나 "좋은" <커리어>? 사람인 | 취업...', "https://www.saramin.co.kr/?a=1", False, "")
        folder = ob.make_card_folder(item)
        self.assertEqual(os.path.basename(folder), "나 좋은 커리어 사람인 취업")
        self.assertEqual(ob.read_card_folder(folder), (item.address, ""))
        self.assertTrue(os.path.exists(os.path.join(folder, "icon.png")))
        renamed = ob.Item("다른 이름", item.address.upper())
        self.assertEqual(ob.make_card_folder(renamed), folder)
        self.assertNotEqual(ob.make_card_folder(ob.Item(item.name, "https://other.example/")), folder)

    def test_remembers_the_shortcut(self):
        link = make_shortcut(self.path("앱.lnk"), self.file("app.exe"))
        folder = ob.make_card_folder(ob.read_drop(link))
        self.assertEqual(ob.read_card_folder(folder), (self.path("app.exe"), link))

    def test_awkward_names(self):
        self.assertEqual([ob._safe_name(n) for n in ("CON", "nul.txt", "...", "a/b:c", "x" * 99)],
                         ["_CON", "_nul.txt", "_", "a b c", "x" * 60])

    def test_delete_keeps_files_of_the_user(self):
        kept, gone = (ob.make_card_folder(ob.Item(n, f"https://{n}.example/")) for n in ("kept", "gone"))
        with open(os.path.join(kept, "메모.txt"), "w") as f:
            f.write("mine")
        ob.delete_card_folder(kept)
        ob.delete_card_folder(gone)
        self.assertEqual(os.listdir(kept), ["메모.txt"])
        self.assertFalse(os.path.exists(os.path.dirname(gone)))

    def test_never_touches_other_folders(self):
        folder = self.folder("진짜 폴더")
        note = self.file(os.path.join("진짜 폴더", ob.NOTE), "주소: https://x.example/\n")
        self.assertEqual(ob.read_card_folder(folder), ("", ""))
        ob.delete_card_folder(folder)
        self.assertTrue(os.path.exists(note))


class FakeCli:
    """The answers of the real `orca` CLI, kept in memory."""

    def __init__(self):
        self.rows, self.calls, self.closed, self.fail_set, self.opened = {}, [], False, None, []

    def seed(self, path, status, **more):
        repo = f"repo{len(self.rows)}"
        self.rows[os.path.normcase(path)] = {
            "worktreeId": f"{repo}::{path}", "repoId": repo, "path": path, "displayName": os.path.basename(path),
            "workspaceStatus": status, "comment": "", "sortOrder": len(self.rows) + 1, "agents": [], "liveTerminalCount": 0,
            "linkedItems": [], "childWorktreeIds": [], "isArchived": False,
            "address": {"worktree": f"identity:wt2:local:{repo}"}, **more}
        return self.rows[os.path.normcase(path)]

    def __call__(self, *args):
        self.calls.append(args)
        if self.closed:
            raise ob.OrcaClosed("runtime_unavailable")
        return getattr(self, "_".join(args[:2]).replace("-", "_"))(*args[2:])

    def worktree_ps(self, *_):
        return {"worktrees": [dict(r) for r in self.rows.values()]}

    def repo_add(self, flag, path, *kind):
        if not os.path.isdir(path):
            raise ob.OrcaError("Folder does not exist: " + path)
        row, added = self.rows.get(os.path.normcase(path)), 1.0
        if row is None:
            row, added = self.seed(path.replace("\\", "/"), "in-progress"), time.time() * 1000
            self.rows[os.path.normcase(path)] = self.rows.pop(os.path.normcase(path.replace("\\", "/")), row)
        return {"repo": {"id": row["repoId"], "path": row["path"], "addedAt": added, "kind": kind}}

    def worktree_set(self, flag, selector, _, status, *more):
        if self.fail_set:
            raise self.fail_set
        kind, _, value = selector.partition(":")
        row = next(r for r in self.rows.values()
                   if (ob.same_path(r["path"], value) if kind == "path" else r["worktreeId"] == value))
        row["workspaceStatus"] = status
        for option in more:
            name, _, text = option.partition("=")
            row[{"--comment": "comment", "--display-name": "displayName"}[name]] = text
        shown = {k: v for k, v in row.items() if k not in ("worktreeId", "address")}
        return {"worktree": {**shown, "id": row["worktreeId"]}}

    def project_setup_delete(self, flag, repo, *_):
        self.rows = {k: r for k, r in self.rows.items() if r["repoId"] != repo}
        return {}

    def bot_chats(self, *args):
        self.opened.append(args)
        return {}

    def worktree_activate(self, flag, selector):
        self.opened.append(selector)
        return {}


class TestBridge(TempCase):
    def setUp(self):
        super().setUp()
        self.cli = FakeCli()
        self.bridge = self.restart()

    def restart(self):
        return ob.Bridge(ob.Orca(self.cli))

    def deliver(self, *items, bridge=None):
        bridge, outcomes = bridge or self.bridge, []
        bridge.enqueue(items)
        bridge.deliver(outcomes.append)
        return outcomes

    def test_folder_lands_in_todo_with_its_address_as_comment(self):
        path = self.folder("과제")
        change, = self.deliver(ob.read_drop(path))
        row, = self.cli.rows.values()
        self.assertEqual((row["workspaceStatus"], row["comment"], row["displayName"]), ("todo", path, "과제"))
        self.assertEqual((change.before, change.card.address, change.card.path), (None, path, path))
        self.assertEqual([c.name for c in self.bridge.column("todo")], ["과제"])
        self.assertEqual(self.bridge.pending, ())
        self.assertTrue(os.path.isdir(path))

    def test_git_checkout_is_added_as_git_but_a_linked_worktree_as_folder(self):
        self.folder(r"repo\.git")
        self.folder("linked")
        self.file(r"linked\.git", "gitdir: elsewhere")
        self.deliver(ob.read_drop(self.path("repo")), ob.read_drop(self.path("linked")))
        self.assertEqual([c[4:] for c in self.cli.calls if c[:2] == ("repo", "add")], [(), ("--kind", "folder")])

    def test_card_tells_what_its_agents_are_up_to(self):
        working, done, helper = {"state": "working"}, {"state": "done"}, {"state": "working", "parentPaneKey": "x"}
        row = self.cli.seed(self.folder("과제"), "in-progress")
        for summary, unread, agents, expected in (
                ("inactive", False, [], ("", 0)),
                ("inactive", True, [], ("", 0)),                              # news, but not from an agent
                ("inactive", False, [done], ("", 0)),                         # read already
                ("inactive", True, [done], (ob.ANSWERED, 0)),
                ("done", True, [done, done], (ob.ANSWERED, 0)),
                ("working", True, [working, done, working, helper], (ob.WORKING, 2)),
                ("working", False, [done, helper], (ob.WORKING, 1)),
                ("monitoring", False, [done], (ob.WORKING, 1)),
                ("inactive", False, [working], ("", 0)),                      # Orca lost track of it
                ("permission", True, [{"state": "waiting"}, working], (ob.ASKING, 1)),
                ("failed", True, [done], (ob.FAILED, 0)),
                ("something new", False, None, ("", 0))):
            row.update(sidebarStatus=summary, unread=unread, agents=agents)
            self.bridge.refresh()
            self.assertEqual((self.bridge.cards[0].ai, self.bridge.cards[0].working), expected, (summary, unread, agents))
        del row["sidebarStatus"]                                              # an Orca that doesn't sum up
        row["status"] = "permission"
        self.bridge.refresh()
        self.assertEqual(self.bridge.cards[0].ai, ob.ASKING)

    def test_agents_count_as_a_change_but_are_not_saved(self):
        """The saved file has to stay readable for versions of the widget that know nothing about agents."""
        row = self.cli.seed(self.folder("과제"), "in-progress")
        self.bridge.refresh()
        with open(self.bridge._file, encoding="utf-8") as f:
            before = f.read()
        row.update(sidebarStatus="working", agents=[{"state": "working", "updatedAt": 1}])
        self.assertTrue(self.bridge.refresh())
        row["agents"][0]["updatedAt"] = 2                                     # changes all the time while one works
        self.assertFalse(self.bridge.refresh())
        with open(self.bridge._file, encoding="utf-8") as f:
            saved = f.read()
        self.assertEqual(set(json.loads(saved)["cards"][0]), {
            "key", "name", "path", "address", "status", "repo_id", "comment", "order", "busy"})
        self.assertEqual(json.loads(saved)["cards"][0] | {"busy": False}, json.loads(before)["cards"][0])
        self.assertEqual(ob.Bridge(self.bridge.orca).cards[0].ai, "")

    def test_web_address_gets_a_card_folder(self):
        change, = self.deliver(ob.read_link("https://example.com/a", "예제"))
        self.assertEqual((change.card.name, change.card.address), ("예제", "https://example.com/a"))
        self.assertTrue(ob.is_card_folder(change.card.path))
        self.bridge.refresh()
        self.assertEqual(self.bridge.column("todo")[0].address, "https://example.com/a")

    def test_same_thing_twice_changes_nothing(self):
        path = self.folder("과제")
        self.deliver(ob.read_drop(path))
        self.cli.rows[os.path.normcase(path)]["comment"] = "내 메모"
        change, = self.deliver(ob.read_drop(path.upper()))
        self.assertEqual(change.before, "todo")
        self.assertEqual([r["comment"] for r in self.cli.rows.values()], ["내 메모"])

    def test_finished_card_comes_back_and_undo_finishes_it_again(self):
        path = self.folder("과제")
        row = self.cli.seed(path, "completed", comment="내 메모")
        change, = self.deliver(ob.read_drop(path))
        self.assertEqual((change.before, row["workspaceStatus"], row["comment"]), ("completed", "todo", "내 메모"))
        self.bridge.undo(change)
        self.assertEqual(row["workspaceStatus"], "completed")

    def test_card_being_worked_on_is_left_alone(self):
        path = self.folder("과제")
        row = self.cli.seed(path, "in-review")
        change, = self.deliver(ob.read_drop(path))
        self.assertEqual((change.before, row["workspaceStatus"]), ("in-review", "in-review"))

    def test_undo_of_a_new_card_removes_it_and_only_our_files(self):
        path = self.folder("과제")
        folder, link = self.deliver(ob.read_drop(path), ob.read_link("https://example.com/", "예제"))
        self.bridge.undo(folder)
        self.bridge.undo(link)
        self.assertEqual(self.cli.rows, {})
        self.assertTrue(os.path.isdir(path))
        self.assertFalse(os.path.exists(link.card.path))
        self.assertEqual(self.bridge.created, set())

    def test_card_in_use_is_not_removed(self):
        change, = self.deliver(ob.read_drop(self.folder("과제")))
        self.assertTrue(self.bridge.can_remove(change.card))
        next(iter(self.cli.rows.values()))["agents"] = [{"state": "working"}]
        with self.assertRaises(ob.OrcaError):
            self.bridge.undo(change)
        self.assertEqual(len(self.cli.rows), 1)

    def test_cards_of_the_user_are_never_removable(self):
        self.cli.seed(self.folder("원래 있던 것"), "todo")
        self.bridge.refresh()
        self.assertFalse(self.bridge.can_remove(self.bridge.column("todo")[0]))

    def test_folder_already_known_but_not_on_the_board_is_not_ours(self):
        path = self.folder("보관함")
        self.cli.seed(path, "in-progress", isArchived=True)
        change, = self.deliver(ob.read_drop(path))
        self.assertEqual(change.before, "in-progress")
        self.assertEqual(self.bridge.created, set())

    def test_items_wait_while_orca_is_closed_even_across_a_restart(self):
        item = ob.read_drop(self.folder("과제"))
        self.cli.closed = True
        with self.assertRaises(ob.OrcaClosed):
            self.deliver(item)
        again = self.restart()
        self.assertEqual([p.item for p in again.pending], [item])
        self.cli.closed = False
        self.assertEqual([c.before for c in self.deliver(bridge=again)], [None])
        self.assertEqual(self.restart().pending, ())

    def test_half_finished_item_resumes_and_still_counts_as_new(self):
        path = self.folder("과제")
        self.cli.fail_set = ob.OrcaClosed("restarting")
        with self.assertRaises(ob.OrcaClosed):
            self.deliver(ob.read_drop(path))
        self.assertEqual(self.cli.rows[os.path.normcase(path)]["workspaceStatus"], "in-progress")
        self.cli.fail_set = None
        again = self.restart()
        change, = self.deliver(bridge=again)
        self.assertEqual((change.before, change.card.status), (None, "todo"))
        self.assertTrue(again.can_remove(change.card))

    def test_failure_is_reported_and_the_rest_still_goes_through(self):
        gone, fine = ob.read_drop(self.folder("곧 삭제")), ob.read_drop(self.folder("과제"))
        os.rmdir(gone.address)
        with mock.patch.object(ob.logger, "error"):
            failure, change = self.deliver(gone, fine)
        self.assertEqual((failure.item, change.card.name), (gone, "과제"))
        self.assertEqual(self.bridge.pending, ())

    def test_unknown_column_is_an_error(self):
        path = self.folder("과제")
        self.cli.seed(path, "completed")
        self.bridge.refresh()
        real = self.cli.worktree_set
        self.cli.worktree_set = lambda *a: {"worktree": {**real(*a)["worktree"], "workspaceStatus": "other"}}
        with self.assertRaises(ob.OrcaError):
            self.bridge.move(self.bridge.cards[0], "todo")

    def test_cancelled_item_is_not_added(self):
        item = ob.read_drop(self.folder("과제"))
        self.bridge.enqueue([item, item])
        self.assertEqual(len(self.bridge.pending), 1)
        self.bridge.cancel(item)
        self.assertEqual(self.deliver(), [])
        self.assertEqual(self.cli.rows, {})

    def test_newest_card_comes_first_and_every_column_is_remembered_for_the_next_start(self):
        for i, name in enumerate(("하나", "둘", "셋")):
            self.cli.seed(self.folder(name), "todo" if name != "둘" else "in-progress", sortOrder=i)
        self.bridge.refresh()
        self.cli.closed = True
        for bridge in (self.bridge, self.restart()):
            self.assertEqual([[c.name for c in bridge.column(name)] for name in ob.COLUMNS], [["셋", "하나"], ["둘"], [], []])

    def test_the_version_before_this_one_can_still_read_the_state(self):
        """It builds its Card from exactly these fields and forgets what the widget made if there are others."""
        self.deliver(ob.read_drop(self.folder("과제")))
        with open(self.bridge._file, encoding="utf-8") as f:
            state = ob.json.load(f)
        self.assertEqual(set(state), {"pending", "created", "cards", "bots"})      # it doesn't look at the bots
        self.assertEqual(set(state["cards"][0]), {"key", "name", "path", "address", "status", "repo_id", "comment",
                                                  "order", "busy"})

    def test_status_that_orca_does_not_know_counts_as_in_progress(self):
        self.cli.seed(self.folder("과제"), "blocked")
        self.cli.seed(self.folder("숙제"), "")
        self.bridge.refresh()
        self.assertEqual([c.name for c in self.bridge.column("in-progress")], ["숙제", "과제"])

    def test_home_of_a_bot_is_no_card_but_the_workspace_it_made_is(self):
        self.cli.seed(self.folder("비서의 집"), "in-progress", bot="비서", botHome=True, createdAt=2)
        self.cli.seed(self.folder("선배의 집"), "in-progress", bot="선배", botHome=True, createdAt=1)
        self.cli.seed(self.folder("맡은 일"), "in-progress", bot="비서")
        self.cli.seed(self.folder("내 일"), "in-progress")
        self.bridge.refresh()
        self.assertEqual({(card.name, card.bot) for card in self.bridge.cards}, {("맡은 일", "비서"), ("내 일", "")})
        self.assertEqual([bot.name for bot in self.bridge.bots], ["선배", "비서"])
        self.cli.closed = True
        self.assertEqual([bot.name for bot in self.restart().bots], ["선배", "비서"])

    def test_bot_tells_its_state_and_speaks_through_the_conversation_that_matters(self):
        row = self.cli.seed(self.folder("비서"), "in-progress", bot="비서", botHome=True)
        old, new, busy, asking = (
            {"state": state, "stateStartedAt": at, "orcaSessionId": text, "lastAssistantMessage": text}
            for state, at, text in (("done", 1, "옛날 말"), ("done", 4, "새 말"), ("working", 3, "하는 중"), ("waiting", 2, "고르세요")))
        for summary, unread, agents, expected in (
                ("inactive", False, None, ("", "", "")),
                ("inactive", False, [new, old], ("", "새 말", "새 말")),
                ("done", True, [old, new], (ob.ANSWERED, "새 말", "새 말")),
                ("working", False, [old, new, busy], (ob.WORKING, "하는 중", "하는 중")),
                ("permission", False, [busy, asking, new], (ob.ASKING, "고르세요", "고르세요"))):
            row.update(sidebarStatus=summary, unread=unread, agents=agents)
            self.assertTrue(self.bridge.refresh())
            bot, = self.bridge.bots
            self.assertEqual((bot.ai, bot.words, bot.chat), expected)
        self.assertFalse(self.bridge.refresh())
        with open(self.bridge._file, encoding="utf-8") as f:
            self.assertEqual(ob.json.load(f)["bots"], [{"key": bot.key, "name": "비서"}])     # what it said stays out

    def test_words_of_a_bot_fit_one_glance(self):
        for said, shown in (("안녕하세요! 무엇부터 할까요?", "무엇부터 할까요?"),
                            ("## 결과\n- **끝**났어요. [PR #7](https://x.example/7)을 `main`에 넣었어요.",
                             "결과 끝났어요. PR #7을 main에 넣었어요."),
                            ("v1.2로 바꿀까요?", "v1.2로 바꿀까요?"), ("a " * 400, ("a " * 100)), ("", "")):
            self.assertEqual(ob._words(said), shown)

    def test_open_bot_goes_to_its_conversation(self):
        row = self.cli.seed(self.folder("비서"), "in-progress", bot="비서", botHome=True)
        self.bridge.refresh()
        self.bridge.open_bot(self.bridge.bots[0])                             # it never said anything
        self.assertEqual(self.cli.opened, [])
        row["agents"] = [{"state": "done", "orcaSessionId": "abc"}]
        self.bridge.refresh()
        self.bridge.open_bot(self.bridge.bots[0])
        self.assertEqual(self.cli.opened, [("open", "abc", "--bot", "비서", "--focus")])

    def test_card_has_the_same_key_however_the_board_was_read(self):
        path = self.folder("과제")
        row = self.cli.seed(path, "todo")
        for rows in ([row], [{k: v for k, v in row.items() if k != "address"}]):      # command, open connection
            self.assertEqual(ob.Orca(lambda *_: {"worktrees": rows}).board()[0][0].key, f"id:repo0::{path}")
        row["worktreeId"] = "folder:1"
        self.bridge.refresh()
        self.assertEqual(self.bridge.cards[0].key, "folder:1")

    def test_card_is_named_so_that_its_project_can_be_recognised(self):
        branch = "refs/heads/me/"
        for name, more in (("앱", {"displayName": "master", "branch": "refs/heads/master", "defaultBranch": True}),
                           ("앱 · 로그인", {"displayName": "로그인", "branch": branch + "로그인"}),
                           ("앱 · 새 이름", {"displayName": "새 이름", "branch": "refs/heads/master", "defaultBranch": True}),
                           ("앱", {"displayName": "앱"})):
            self.cli.rows.clear()
            self.cli.seed(self.folder("앱"), "in-progress", repo="앱", **more)
            self.bridge.refresh()
            self.assertEqual(self.bridge.cards[0].name, name)

    def test_dropped_things_keep_their_own_name(self):
        link = make_shortcut(self.path("계절학기 - 바로 가기.lnk"), self.folder("2026-겨울"))
        self.deliver(ob.read_drop(link), ob.read_link("https://example.com/", "나: 예제"))
        for row in self.cli.rows.values():                # Orca names the project after the folder
            row["repo"] = os.path.basename(row["path"])
        self.bridge.refresh()
        self.assertEqual([c.name for c in self.bridge.column("todo")], ["나: 예제", "계절학기"])

    def test_state_is_saved_although_another_program_is_reading_it(self):
        self.bridge.enqueue([ob.read_drop(self.folder("하나"))])
        reader = open(self.bridge._file)
        with mock.patch.object(ob.time, "sleep", side_effect=lambda _: reader.close()) as sleep:
            self.bridge.enqueue([ob.read_drop(self.folder("둘"))])
        sleep.assert_called_once()
        self.assertEqual([p.item.name for p in self.restart().pending], ["하나", "둘"])

    def test_unreadable_state_starts_empty(self):
        with open(ob.app_paths.data_file("orca_state.json", migrate=False), "w") as f:
            f.write('{"pending": [1]}')
        with mock.patch.object(ob.logger, "warn"):
            self.assertEqual(self.restart().pending, ())

    def test_open_activates_the_workspace(self):
        row = self.cli.seed(self.folder("과제"), "todo")
        self.bridge.refresh()
        self.bridge.open(self.bridge.cards[0])
        self.assertEqual(self.cli.opened, ["id:" + row["worktreeId"]])
        self.bridge.open(ob.replace(self.bridge.cards[0], key="folder:1"))
        self.assertEqual(len(self.cli.opened), 1)


class TestRunCli(unittest.TestCase):
    """How answers of the real program are told apart."""

    def answer(self, stdout: str):
        done = mock.Mock(stdout=stdout.encode("utf-8"), stderr=b"")
        with mock.patch.object(ob.subprocess, "run", return_value=done), \
                mock.patch.object(ob.shutil, "which", return_value="orca"):
            return ob.run_cli("worktree", "ps")

    def test_answers(self):
        self.assertEqual(self.answer('{"ok": true, "result": {"이름": 1}}'), {"이름": 1})
        with self.assertRaises(ob.OrcaClosed):
            self.answer('{"ok": false, "error": {"code": "runtime_unavailable", "message": "x"}}')
        with self.assertRaises(ob.OrcaError):
            self.answer('{"ok": false, "error": {"code": "selector_not_found", "message": "x"}}')
        with self.assertRaises(ob.OrcaError):
            self.answer("not json")

    def test_variables_of_an_agent_session_are_dropped(self):
        with mock.patch.dict(os.environ, {"ORCA_TERMINAL_HANDLE": "t1", "CLAUDECODE": "1", "KEEP": "1"}):
            ob.leave_agent_session()
            left = [name for name in os.environ if name.startswith(("ORCA_", "CLAUDE", "KEEP"))]
        self.assertEqual(left, ["KEEP"])


if __name__ == "__main__":
    unittest.main()
