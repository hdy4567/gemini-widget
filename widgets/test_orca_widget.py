"""Runs the real widget in a hidden window, with a fake Orca and without pictures flying over the screen."""
import contextlib
import json
import os
import threading
import time
import tkinter as tk
import unittest
from types import SimpleNamespace
from unittest import mock

import _test_env  # noqa: F401  (isolated data dir, must come first)
import layout
import orca_bridge as ob
import orca_render as art
import orca_widget as ow
from drop_target import Dragged, DropEvent
from test_orca_bridge import FakeCli, TempCase, make_shortcut


class WidgetCase(TempCase):
    def setUp(self):
        super().setUp()
        for path in (ow.SETTINGS_FILE, layout.LAYOUT_FILE):
            if os.path.exists(path):
                os.remove(path)
        self.homes = {}
        for target, name, value in ((ob, "is_running", lambda: not self.cli.closed), (ob, "show_app", mock.Mock()),
                                    (ow, "PageDrag", mock.Mock()),
                                    (ow.fly_home, "fly", mock.Mock()), (ow.desktop_pin, "set_desktop_pin", mock.Mock()),
                                    (ow.logger, "error", mock.Mock()),
                                    (ow.win_shell, "borrowed_focus", contextlib.nullcontext),
                                    (ow.win_shell, "desktop_icon_centers", lambda paths: self.homes)):
            patcher = mock.patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.cli = FakeCli()
        self.start()

    def start(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.widget = ow.OrcaWidget(self.root, ob.Bridge(ob.Orca(self.cli)))
        self.addCleanup(self.stop, self.root, self.widget)
        self.pump(lambda: self.widget.refreshed_at > 0 or self.cli.closed)

    @staticmethod
    def stop(root, widget):
        widget.drop_target.revoke()
        root.destroy()

    def pump(self, until, timeout=4.0):
        """Runs the real main loop (worker threads can only reach Tk while it runs) until something is true."""
        end = time.time() + timeout

        def check():
            if until() or time.time() > end:
                self.root.quit()
            else:
                self.root.after(4, check)

        self.root.after(0, check)
        self.root.mainloop()
        if not until():
            self.fail(f"nothing happened; the widget says {self.said()}")
        self.widget.draw()

    def said(self):
        message = self.widget._message()
        return message.title, message.detail, message.action

    def rows(self):
        return [(row.name, row.note) for row in self.widget.view.rows]

    def board(self):
        """What the list shows: {heading: names below it, or their number while it is folded}."""
        return {section.name: len(section.rows) if section.folded else [row.name for row in section.rows]
                for section in self.widget.view.sections}

    def drop(self, *paths, wait=True, **link):
        dragged = Dragged(paths=paths, **link)
        self.widget.on_drag(DropEvent("enter", dragged, (10, 20)))
        self.widget.on_drag(DropEvent("drop", dragged, (30, 40)))
        if wait:
            self.pump(lambda: self.widget.notice or (self.cli.closed and self.widget.bridge.pending
                                                     and not self.widget.online))


class TestDropping(WidgetCase):
    def test_folder_becomes_a_todo_and_stays_where_it_was(self):
        path = self.folder("자격증 시험")
        self.homes = {path: (900, 50)}
        self.drop(path)
        self.assertEqual(self.said(), ("할 일에 넣었어요", "자격증 시험", "되돌리기"))
        self.assertEqual(self.rows(), [("자격증 시험", "")])
        self.assertEqual([r["workspaceStatus"] for r in self.cli.rows.values()], ["todo"])
        self.assertTrue(os.path.isdir(path))
        passenger, = ow.fly_home.fly.call_args.args[0]
        self.assertEqual((passenger.start, passenger.home), ((30, 40), (900, 50)))

    def test_message_follows_the_item_held_above(self):
        for dragged, title, detail in (
                (Dragged(paths=(self.path("a - 바로 가기.lnk"), self.path("b"), self.path("c"))), "놓으면 할 일에 추가", "a 외 2개"),
                (Dragged(url="https://x.example/", title="제목"), "놓으면 할 일에 추가", "제목"),
                (Dragged(), "주소가 없는 항목이에요", "폴더, 바로가기, 링크를 놓으세요")):
            self.widget.on_drag(DropEvent("enter", dragged, (0, 0)))
            self.assertEqual(self.said()[:2], (title, detail))
            self.widget.on_drag(DropEvent("leave"))
            self.assertEqual(self.said()[0], "폴더나 바로가기를 놓으세요")

    def test_row_appears_before_orca_answered(self):
        real = self.cli.repo_add
        self.cli.repo_add = lambda *a: (time.sleep(0.3), real(*a))[1]
        self.drop(self.folder("과제"), wait=False)
        self.pump(lambda: self.widget.bridge.pending)
        self.assertEqual(self.rows(), [("과제", "넣는 중이에요")])
        self.assertEqual(self.said()[:2], ("할 일에 넣는 중이에요", "과제"))
        self.pump(lambda: self.widget.notice)
        self.assertEqual(self.rows(), [("과제", "")])

    def test_undo_button_takes_the_card_away_again(self):
        path = self.folder("과제")
        self.drop(path)
        self.widget._click("action")
        self.pump(lambda: self.said()[0] == "되돌렸어요")
        self.assertEqual((self.rows(), self.cli.rows), ([], {}))
        self.assertTrue(os.path.isdir(path))

    def test_link_from_a_browser(self):
        self.drop(url="https://example.com/a", title="예제")
        self.assertEqual(self.said()[:2], ("할 일에 넣었어요", "예제"))
        self.assertEqual(self.widget.view.rows[0].address, "https://example.com/a")
        ow.fly_home.fly.assert_not_called()

    def test_browser_window_held_above_lets_the_widget_come_forward(self):
        page, lower = Dragged(url="https://example.com/a", title="예제"), mock.Mock()
        with mock.patch.object(ow.win_shell, "lift", return_value=lower) as lift, mock.patch.object(ow, "IN_FRONT_MS", 60):
            self.widget.on_drag(DropEvent("enter", page, (0, 0), window=True))
            self.assertEqual(self.said()[:2], ("놓으면 할 일에 추가", "예제"))
            self.widget.on_drag(DropEvent("leave", window=True))
            self.pump(lambda: lower.called)
            lower.reset_mock()
            self.widget.on_drag(DropEvent("enter", page, (0, 0), window=True))
            self.widget.on_drag(DropEvent("drop", page, (0, 0), window=True))
            self.assertEqual((lift.call_count, lower.called), (2, False))
            self.pump(lambda: self.widget.notice)
            self.assertEqual(self.said(), ("할 일에 넣었어요", "예제", "되돌리기"))
            self.pump(lambda: lower.called)
        self.assertEqual([row.address for row in self.widget.view.rows], ["https://example.com/a"])

    def test_widget_stays_in_front_while_the_pointer_may_want_undo(self):
        lower = mock.Mock()
        with mock.patch.object(ow.win_shell, "lift", return_value=lower), mock.patch.object(ow, "IN_FRONT_MS", 60):
            real = self.cli.repo_add
            self.cli.repo_add = lambda *a: (time.sleep(0.3), real(*a))[1]      # Orca takes its time
            self.widget.on_drag(DropEvent("drop", Dragged(url="https://example.com/a"), (0, 0), window=True))
            self.widget.view.controls = True
            self.pump(lambda: self.widget.notice)
            self.widget._step_back()
            lower.assert_not_called()
            self.widget.view.controls = False
            self.pump(lambda: lower.called)

    def test_page_whose_address_could_not_be_read(self):
        with mock.patch.object(ow.win_shell, "lift"):
            self.widget.on_drag(DropEvent("drop", Dragged(), (0, 0), window=True))
            self.pump(lambda: self.widget.notice)
        self.assertEqual(self.said(), ("페이지 주소를 못 읽었어요", "한 번 더 놓아 주세요", ""))
        self.assertEqual(self.cli.rows, {})

    def test_file_dropped_from_a_folder_leaves_the_widget_where_it_is(self):
        with mock.patch.object(ow.win_shell, "lift") as lift:
            self.drop(self.folder("과제"))
        lift.assert_not_called()

    def test_item_without_a_known_place_flies_back_out(self):
        self.drop(self.folder("과제"))
        self.assertIsNotNone(ow.fly_home.fly.call_args.args[0][0].home)

    def test_broken_shortcut_is_refused(self):
        self.drop(make_shortcut(self.path("옛날.lnk"), self.path("지워짐")))
        self.assertEqual(self.said(), ("원본을 찾을 수 없어요", self.path("지워짐"), ""))
        self.assertTrue(self.widget.notice.alert)
        self.assertEqual((self.widget.bridge.pending, self.cli.rows), ((), {}))

    def test_several_at_once_give_one_message(self):
        broken = make_shortcut(self.path("옛날.lnk"), self.path("지워짐"))
        self.drop(self.folder("하나"), self.folder("둘"), broken)
        self.assertEqual(self.said(), ("2개를 할 일에 넣었어요", "1개는 못 넣었어요", "되돌리기"))
        self.widget._click("action")
        self.pump(lambda: self.said()[0] == "되돌렸어요")
        self.assertEqual(self.cli.rows, {})

    def test_orca_watches_until_the_item_is_in_the_list(self):
        self.widget.on_drag(DropEvent("enter", Dragged(paths=(self.folder("과제"),)), (0, 0)))
        self.pump(lambda: self.widget.view.spy == 1.0)
        answer = threading.Event()
        real = self.cli.repo_add
        self.cli.repo_add = lambda *a: (answer.wait(3), real(*a))[1]
        self.widget.on_drag(DropEvent("drop", Dragged(paths=(self.path("과제"),)), (0, 0)))
        self.widget.dropped_at -= 2
        self.pump(lambda: self.widget.bridge.pending)
        self.assertEqual(self.widget.view.spy, 1.0)
        answer.set()
        self.pump(lambda: self.widget.view.spy == 0.0)
        self.assertEqual(self.said()[0], "할 일에 넣었어요")

    def test_same_folder_again(self):
        path = self.folder("과제")
        self.drop(path)
        self.drop(path)
        self.assertEqual(self.said(), ("이미 할 일에 있어요", "과제", ""))
        self.assertEqual(len(self.cli.rows), 1)

    def test_card_in_progress_can_be_moved_to_todo(self):
        path = self.folder("과제")
        row = self.cli.seed(path, "in-progress")
        self.drop(path)
        self.assertEqual(self.said(), ("이미 진행 중이에요", "과제", "할 일로 옮기기"))
        self.assertGreater(self.widget.view.rows[0].glow, 0)            # shows where it is
        self.widget._click("action")
        self.pump(lambda: self.said()[0] == "할 일로 옮겼어요")
        self.assertEqual(row["workspaceStatus"], "todo")
        self.assertEqual(self.board(), {"할 일": ["과제"], "진행 중": [], "완료": 0})

    def test_refused_by_orca_offers_another_try(self):
        self.cli.repo_add = mock.Mock(side_effect=ob.OrcaError("boom"))
        self.drop(self.folder("과제"))
        self.assertEqual(self.said(), ("할 일에 넣지 못했어요", "과제", "다시 시도"))
        del self.cli.repo_add
        self.widget._click("action")
        self.pump(lambda: self.said()[0] == "할 일에 넣었어요")


class TestFollowing(WidgetCase):
    def follow(self):
        """One round of following; whether it drew anything."""
        done = []
        with mock.patch.object(self.widget, "_wake", wraps=self.widget._wake) as wake:
            self.widget._follow()
            self.widget.orca.submit(lambda: None, done.append)
            self.pump(lambda: done)
            return wake.called

    def test_card_made_in_orca_appears(self):
        self.widget.bridge.orca._reader.live = True
        self.cli.seed(self.folder("과제"), "todo")
        self.assertTrue(self.follow())
        self.assertEqual(self.rows(), [("과제", "")])

    def test_unchanged_board_is_not_drawn_again(self):
        self.widget.bridge.orca._reader.live = True
        self.assertFalse(self.follow())

    def test_agent_that_starts_and_finishes_is_seen_on_its_row(self):
        self.widget.bridge.orca._reader.live = True
        row = self.cli.seed(self.folder("과제"), "in-progress")
        self.follow()
        self.pump(lambda: any(self.widget.icons.values()))         # it draws once more
        key, address = self.widget.view.rows[0].key, art.short_address(self.path("과제"))
        self.widget.view.hot = "row:" + key
        working, done = {"state": "working"}, {"state": "done"}
        for summary, unread, agents, label, sentence in (
                ("working", False, [working], "작업 중", "AI가 일하고 있어요"),
                ("working", False, [working, working], "작업 중 2", "AI 2개가 일하고 있어요"),
                ("permission", False, [{"state": "waiting"}], "답 기다림", "AI가 답이나 허락을 기다려요"),
                ("failed", False, [done], "멈춤", "AI가 오류로 멈췄어요"),
                ("inactive", True, [done], "새 답", "아직 안 본 AI 답이 있어요"),
                ("inactive", False, [done], "", address)):
            row.update(sidebarStatus=summary, unread=unread, agents=agents)
            self.assertTrue(self.follow())
            self.assertEqual((self.widget.view.rows[0].tag, self.said()), (label, ("과제", sentence, "")))
            self.assertFalse(self.follow())

    def test_nothing_is_said_about_agents_of_a_closed_orca(self):
        self.widget.bridge.orca._reader.live = True
        self.cli.seed(self.folder("과제"), "in-progress", sidebarStatus="working", agents=[{"state": "working"}])
        self.follow()
        self.assertEqual(self.widget.view.rows[0].tag, "작업 중")
        self.widget.online = False
        self.widget.draw()
        self.assertEqual(self.widget.view.rows[0].tag, "")

    def test_cli_is_not_called_every_two_seconds(self):
        calls = len(self.cli.calls)
        self.assertFalse(self.follow())
        self.assertEqual(len(self.cli.calls), calls)


class TestSky(WidgetCase):
    def test_the_widget_changes_its_sky_when_the_hour_changes(self):
        later = (self.widget.view.hour + 1) % 24
        self.pump(lambda: not self.widget._ticking)
        with mock.patch.object(self.widget, "_hour", lambda: later), mock.patch.object(self.widget, "sync_board"):
            self.widget._watch()
            self.pump(lambda: self.widget.view.hour == later)
        self.assertEqual(self.widget.view.hour, later)

    def test_next_button_shows_the_next_picture_and_the_clock_goes_on_from_there(self):
        clock = SimpleNamespace(tm_hour=22)
        with mock.patch.object(ow.time, "localtime", lambda: clock):
            for expected in (6, 12):
                self.widget.view.controls = True            # the real pointer is not on the hidden window
                self.widget.draw()
                x0, y0, x1, y1 = next(box for box, key in self.widget.hits if key == "next")
                s = self.widget.scale
                spot = SimpleNamespace(x=round((x0 + x1) / 2 * s), y=round((y0 + y1) / 2 * s), x_root=0, y_root=0)
                self.widget._on_press(spot)
                self.widget._on_release(spot)
                self.widget.draw()
                self.assertEqual(self.widget.view.hour, expected)
            clock.tm_hour = 23
            self.widget.draw()
            self.assertEqual(self.widget.view.hour, 13)
            self.start()                                  # the choice survives a restart
            self.widget.draw()
            self.assertEqual(self.widget.view.hour, 13)
            self.widget.show_sky(0)
            self.widget.draw()
            self.assertEqual(self.widget.view.hour, 23)

    def test_it_stays_at_rest_within_the_hour(self):
        self.pump(lambda: not self.widget._ticking)
        with mock.patch.object(self.widget, "_hour", lambda: self.widget.view.hour), \
                mock.patch.object(self.widget, "sync_board"):
            self.widget._watch()
            self.assertFalse(self.widget._ticking)


class TestClosedOrca(WidgetCase):
    def test_items_wait_and_go_in_once_orca_runs(self):
        self.cli.closed = True
        self.widget._watch()
        self.assertEqual(self.said(), ("폴더나 바로가기를 놓으세요", "Orca가 꺼져 있어도 담아 둘게요", "Orca 켜기"))
        self.drop(self.folder("과제"))
        self.assertEqual(self.said(), ("Orca가 꺼져 있어요", "켜지면 자동으로 넣을게요", "Orca 켜기"))
        self.assertEqual(self.rows(), [("과제", "Orca가 켜지면 넣을게요")])
        self.assertFalse(self.widget.view.online)
        self.widget._click("action")
        self.pump(lambda: ob.show_app.called)
        self.cli.closed = False
        self.widget._watch()
        self.pump(lambda: self.said()[0] == "할 일에 넣었어요")
        self.assertEqual(self.rows(), [("과제", "")])

    def test_nothing_is_sent_to_a_closed_orca(self):
        self.cli.closed = True
        calls = len(self.cli.calls)
        self.drop(self.folder("과제"))
        self.widget.sync_board()
        self.widget._watch()
        self.root.after(300, self.root.quit)
        self.root.mainloop()
        self.assertEqual(len(self.cli.calls), calls)
        self.assertEqual(len(self.widget.bridge.pending), 1)

    def test_orca_that_is_still_starting_keeps_the_items(self):
        self.cli.closed = True
        with mock.patch.object(ob, "is_running", return_value=True):
            self.drop(self.folder("과제"))
            self.assertEqual(self.rows(), [("과제", "Orca가 켜지면 넣을게요")])
            self.cli.closed = False
            self.widget._watch()
            self.pump(lambda: self.rows() == [("과제", "")])

    def test_last_board_is_still_shown_but_cannot_be_changed(self):
        self.cli.seed(self.folder("과제"), "todo")
        self.widget.sync_board()
        self.pump(lambda: self.rows())
        self.cli.closed = True
        self.start()
        self.widget.draw()
        self.assertEqual(self.rows(), [("과제", "")])
        self.widget._click("done:" + self.widget.view.rows[0].key)
        self.assertEqual(self.said(), ("Orca가 꺼져 있어요", "켜진 뒤에 다시 눌러 주세요", "Orca 켜기"))
        self.assertEqual(self.rows(), [("과제", "")])


class TestRows(WidgetCase):
    def seed(self, *names):
        for name in names:
            self.cli.seed(self.folder(name), "todo")
        self.widget.sync_board()
        self.pump(lambda: len(self.widget.view.rows) == len(names))
        return [row.key for row in self.widget.view.rows]

    def test_circle_finishes_a_card_and_undo_brings_it_back(self):
        newest, oldest = self.seed("하나", "둘")
        self.widget._click("done:" + newest)
        self.pump(lambda: self.said()[0] == "완료로 옮겼어요")
        self.assertEqual(self.rows(), [("하나", "")])
        self.widget._click("action")
        self.pump(lambda: self.said()[0] == "되돌렸어요")
        self.assertEqual(self.rows(), [("둘", ""), ("하나", "")])

    def test_row_returns_when_orca_refuses(self):
        key, = self.seed("과제")
        self.cli.fail_set = ob.OrcaError("boom")
        self.widget._click("done:" + key)
        self.pump(lambda: self.widget.notice)
        self.assertEqual(self.said()[0], "완료로 옮기지 못했어요")
        self.assertEqual(self.rows(), [("과제", "")])

    def test_row_opens_the_workspace(self):
        key, = self.seed("과제")
        self.widget._click("row:" + key)
        ob.show_app.assert_called_once()
        self.pump(lambda: self.cli.opened)
        self.assertEqual(self.cli.opened, [key])

    def test_wheel_scrolls_within_the_list(self):
        self.seed(*"123456789")
        wheel = lambda delta: self.widget._on_wheel(SimpleNamespace(delta=delta, x=0, y=0))
        for _ in range(9):
            wheel(-120)
        self.assertEqual(self.widget.view.scroll, art.last_scroll(self.widget.view))
        self.assertGreater(self.widget.view.scroll, 0)
        for _ in range(9):
            wheel(120)
        self.assertEqual(self.widget.view.scroll, 0)

    def visible(self, key):
        self.widget.draw()
        return any(hit == key for _, hit in self.widget.hits)

    def test_scrollbar_can_be_pulled_even_while_pinned(self):
        for i in range(14):
            self.cli.seed(self.folder(f"과제 {i}"), "todo")
        self.widget.sync_board()
        self.pump(lambda: len(self.rows()) == 14)
        self.widget.toggle_desktop_pin()
        view, s, place = self.widget.view, self.widget.scale, (self.widget.x, self.widget.y)
        last = art.last_scroll(view)
        self.assertGreater(last, 3)
        self.widget.draw()

        def at(y):
            return SimpleNamespace(x=round((view.width - 5) * s), y=round(y * s), x_root=0, y_root=round(y * s))

        top, length, travel = art.bar_span(view)
        self.widget._on_press(at(top + 5))
        self.assertEqual(view.scroll, 0)                    # taking hold moves nothing
        seen = []
        for step in range(11):
            self.widget._on_pull(at(top + 5 + travel * step / 10))
            self.widget.draw()
            seen.append(view.scroll)
            self.assertAlmostEqual(art.bar_span(view)[0], top + travel * step / 10, delta=1)
        self.assertEqual((seen, seen[0], seen[-1]), (sorted(seen), 0, last))
        self.widget._on_pull(at(9999))
        self.widget._on_release(at(9999))
        self.assertEqual((view.scroll, view.held, self.widget.notice), (last, None, None))
        self.assertEqual((self.widget.x, self.widget.y), place)
        self.widget.draw()
        self.widget._on_press(at(art.LIST_TOP + 1))          # beside the handle: it comes to the pointer
        self.widget._on_release(at(art.LIST_TOP + 1))
        self.assertEqual(view.scroll, 0)

    def test_dropping_a_known_card_scrolls_to_it(self):
        oldest = self.seed(*"123456789")[-1]
        self.assertFalse(self.visible("row:" + oldest))
        self.drop(self.path("1"))
        self.assertTrue(self.visible("row:" + oldest))

    def menu(self, hit):
        """Entries of the menu after a right click on `hit`."""
        menu = self.widget.menu
        with mock.patch.object(menu, "tk_popup"), mock.patch.object(self.widget, "_hit", return_value=hit):
            self.widget._on_right_click(SimpleNamespace(x_root=0, y_root=0))
        return [menu.entrycget(i, "label") for i in range(menu.index("end") + 1) if menu.type(i) == "command"]

    def test_menu_matches_the_row(self):
        key, = self.seed("과제")
        self.assertEqual(self.menu("row:" + key)[0], "Orca에서 열기")
        self.assertEqual(self.menu("")[0], "Orca 앞으로 가져오기")
        self.assertEqual(self.menu("head:todo"), self.menu(""))

    def test_menu_offers_to_remove_only_what_the_widget_made(self):
        key, = self.seed("남의 카드")
        self.assertNotIn("Orca에서 빼기", self.menu("row:" + key))
        self.drop(self.folder("내 카드"))
        self.pump(lambda: self.said()[0] == "할 일에 넣었어요")
        made, = (row.key for row in self.widget.view.rows if row.name == "내 카드")
        self.assertIn("Orca에서 빼기", self.menu("row:" + made))

    def test_copy_address(self):
        key, = self.seed("과제")
        with mock.patch.object(self.root, "clipboard_append") as put, mock.patch.object(self.root, "clipboard_clear"):
            self.widget.copy_address(self.widget._card(key))
        put.assert_called_once_with(self.path("과제"))

    def test_open_address_prefers_the_shortcut(self):
        link = make_shortcut(self.path("게임.lnk"), self.file("launcher.exe"), "--game=1")
        self.drop(link)
        card = self.widget.bridge.column("todo")[0]
        with mock.patch.object(ow.win_shell, "start") as start:
            self.widget.open_address(card)
            start.assert_called_once_with(link)


class TestBots(WidgetCase):
    def seed(self, name, summary="inactive", said="", **more):
        agents = [{"state": {"working": "working", "permission": "waiting"}.get(summary, "done"),
                   "orcaSessionId": "chat of " + name, "lastAssistantMessage": said}]
        self.cli.seed(self.folder(name), "in-progress", bot=name, botHome=True, sidebarStatus=summary, agents=agents,
                      createdAt=len(self.cli.rows), **more)

    def read(self):
        self.widget.refreshed_at = 0
        self.widget.sync_board()
        self.pump(lambda: self.widget.refreshed_at > 0)
        return [(bot.name, bot.tag) for bot in self.widget.view.bots]

    def test_bots_have_their_place_above_the_water_and_are_no_rows(self):
        self.seed("비서")
        self.seed("개발 봇", "working")
        self.assertEqual(self.read(), [("개발 봇", "작업 중"), ("비서", "쉬는 중")])
        self.assertEqual(self.board(), {"할 일": [], "진행 중": [], "완료": 0})

    def test_the_most_urgent_come_first_and_the_rest_are_counted(self):
        for name, summary in (("가", "inactive"), ("나", "working"), ("다", "permission")):
            self.seed(name, summary)
        self.assertEqual(self.read(), [("다", "답 기다림"), ("나", "작업 중"), ("가", "쉬는 중")])
        self.seed("라", "failed")
        self.assertEqual(self.read(), [("다", "답 기다림"), ("라", "멈춤"), ("외 2개", "")])
        self.widget._click("bot:more")
        ob.show_app.assert_called_once()

    def test_card_grows_for_them_and_the_saved_size_stays_that_of_the_card_without(self):
        self.assertEqual((self.widget.view.height, self.widget.view.lift), (art.HEIGHT, 0))
        self.seed("비서")
        self.read()
        self.assertGreater(self.widget.view.lift, 0)
        self.assertEqual(self.widget.view.height, art.HEIGHT + self.widget.view.lift)
        self.widget.save_settings()
        with open(ow.SETTINGS_FILE, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["height"], art.HEIGHT)
        self.start()                                          # as tall as before from the first moment
        self.assertEqual(self.widget.view.height, art.HEIGHT + self.widget.view.lift)
        self.cli.rows.clear()
        self.read()
        self.assertEqual((self.widget.view.height, self.widget.view.lift), (art.HEIGHT, 0))

    def test_card_at_the_lower_edge_grows_upwards(self):
        screen = self.widget.screen[1]
        taskbar = screen - 48
        self.seed("비서")
        with mock.patch.object(ow.win_shell, "work_bottom", return_value=taskbar * self.widget.scale):
            for y, edge in ((100, None), (taskbar - art.HEIGHT - 10, taskbar), (taskbar - art.HEIGHT, taskbar),
                            (screen - art.HEIGHT - 10, screen), (screen - 50, None)):      # the last one hangs out
                self.widget.bridge.bots = ()
                self.widget.draw()
                self.widget._place(self.widget.x, y)
                self.read()
                self.assertEqual(self.widget.y, y if edge is None else edge - self.widget.view.height)

    def test_card_at_the_taskbar_is_not_behind_it_after_a_restart(self):
        taskbar = self.widget.screen[1] - 48
        self.seed("비서")
        with mock.patch.object(ow.win_shell, "work_bottom", return_value=taskbar * self.widget.scale):
            self.widget._place(self.widget.x, taskbar - art.HEIGHT)
            self.widget.save_settings()                       # nothing else is saved when it grows
            self.read()
            for _ in range(2):
                self.start()
                self.assertGreater(self.widget.view.lift, 0)
                self.assertEqual(self.widget.y + self.widget.view.height, taskbar)
                self.widget.save_settings()

    def test_card_as_tall_as_the_screen_keeps_its_top_in_sight(self):
        screen = self.widget.screen[1]
        self.seed("비서")
        with mock.patch.object(ow.win_shell, "work_bottom", return_value=screen * self.widget.scale):
            self.widget.height = self.widget.view.height = screen - 5
            self.widget._place(self.widget.x, 3)
            self.read()
        self.assertEqual(self.widget.y, 0)

    def test_pulling_the_corner_counts_without_the_bots(self):
        self.seed("비서")
        self.read()
        lift = self.widget.view.lift
        corner = SimpleNamespace(x=(art.WIDTH - 3) * self.widget.scale, y=(art.HEIGHT + lift - 3) * self.widget.scale,
                                 x_root=0, y_root=0)
        self.widget._on_enter()
        self.widget.draw()
        self.widget._on_press(corner)
        self.widget._on_pull(SimpleNamespace(x_root=40 * self.widget.scale, y_root=84 * self.widget.scale))
        self.assertEqual((self.widget.height, self.widget.view.height), (art.HEIGHT + 84, art.HEIGHT + 84 + lift))

    def test_bot_under_the_pointer_tells_what_it_said_last(self):
        self.seed("비서", said="안녕하세요! 무엇부터 할까요?")
        self.seed("개발 봇", "working")
        self.read()
        key = {bot.name: "bot:" + bot.key for bot in self.widget.view.bots}
        self.widget.view.hot = key["비서"]
        self.assertEqual(self.said(), ("비서", "무엇부터 할까요?", ""))
        self.widget.draw()
        self.assertTrue(self.widget.view.quote)
        self.widget.view.hot = key["개발 봇"]
        self.assertEqual(self.said(), ("개발 봇", "AI가 일하고 있어요", ""))
        self.widget.view.hot = "bot:gone"
        self.assertEqual(self.said()[0], "폴더나 바로가기를 놓으세요")

    def test_click_opens_the_conversation(self):
        self.seed("비서")
        self.read()
        self.widget._click("bot:" + self.widget.view.bots[0].key)
        ob.show_app.assert_called_once()
        self.pump(lambda: self.cli.opened)
        self.assertEqual(self.cli.opened, [("open", "chat of 비서", "--bot", "비서", "--focus")])

    def test_workspace_made_by_a_bot_is_marked_as_its_work(self):
        self.seed("비서")
        self.cli.seed(self.folder("맡은 일"), "in-progress", bot="비서")
        self.cli.seed(self.folder("내 일"), "in-progress")
        self.read()
        self.assertEqual({row.name: row.robot for row in self.widget.view.rows}, {"맡은 일": 0, "내 일": -1})

    def test_nothing_is_said_about_the_bots_of_a_closed_orca(self):
        self.seed("비서", "working")
        self.read()
        self.widget.online = False
        self.widget.draw()
        self.assertEqual([(bot.name, bot.tag) for bot in self.widget.view.bots], [("비서", "")])


class TestColumns(WidgetCase):
    def seed(self, **columns):
        """seed(todo="ab", done="c"): cards named after the letters."""
        ids = {"todo": "todo", "doing": "in-progress", "review": "in-review", "done": "completed"}
        for column, names in columns.items():
            for name in names:
                self.cli.seed(self.folder(name), ids[column])
        self.widget.sync_board()
        # also until the widget knows that it was read: before that it doesn't read the board again
        self.pump(lambda: len(self.widget.bridge.cards) == len(self.cli.rows) and not self.widget._refreshing)

    def key(self, name):
        return next(card.key for card in self.widget.bridge.cards if card.name == name)

    def status(self, name):
        return self.cli.rows[os.path.normcase(self.path(name))]["workspaceStatus"]

    def menu(self, name):
        """Commands of the right-click menu of a card, by their label."""
        menu = self.widget.menu
        with mock.patch.object(menu, "tk_popup"), \
                mock.patch.object(self.widget, "_hit", return_value="row:" + self.key(name)):
            self.widget._on_right_click(SimpleNamespace(x_root=0, y_root=0))
        return {menu.entrycget(i, "label"): i for i in range(menu.index("end") + 1) if menu.type(i) == "command"}

    def test_every_card_is_listed_under_its_column(self):
        self.seed(todo="a", doing="bc", done="de")
        self.assertEqual(self.board(), {"할 일": ["a"], "진행 중": ["c", "b"], "완료": 2})
        self.seed(review="f")
        self.assertEqual(self.board(), {"할 일": ["a"], "진행 중": ["c", "b"], "검토 중": ["f"], "완료": 2})

    def test_heading_folds_its_column_for_good(self):
        self.seed(doing="ab", done="c")
        self.widget._click("head:completed")
        self.widget._click("head:in-progress")
        self.widget.draw()
        self.assertEqual(self.board(), {"할 일": [], "진행 중": 2, "완료": ["c"]})
        self.start()
        self.widget.draw()
        self.assertEqual(self.board(), {"할 일": [], "진행 중": 2, "완료": ["c"]})

    def test_unfolding_brings_the_rows_into_view(self):
        self.seed(doing="abcdefgh", done="xyz")
        self.widget.view.scroll = art.last_scroll(self.widget.view)
        self.widget._click("head:completed")
        self.widget.draw()
        shown = {key for _, key in self.widget.hits}
        self.assertLessEqual({"head:completed", *("row:" + self.key(name) for name in "xyz")}, shown)

    def test_circle_of_a_finished_card_opens_it_again(self):
        self.seed(done="a")
        self.widget._click("head:completed")
        self.widget._click("done:" + self.key("a"))
        self.pump(lambda: self.said()[0] == "할 일로 옮겼어요")
        self.assertEqual((self.status("a"), self.board()["할 일"]), ("todo", ["a"]))

    def test_undo_returns_a_card_to_the_column_it_came_from(self):
        self.seed(doing="ab")
        self.widget._click("done:" + self.key("a"))
        self.pump(lambda: self.said()[0] == "완료로 옮겼어요")
        self.assertEqual(self.board(), {"할 일": [], "진행 중": ["b"], "완료": 1})
        self.widget._click("action")
        self.pump(lambda: self.said()[0] == "되돌렸어요")
        self.assertEqual(self.status("a"), "in-progress")
        self.assertEqual(self.board(), {"할 일": [], "진행 중": ["b", "a"], "완료": 0})

    def test_menu_moves_a_card_to_every_other_column(self):
        self.seed(todo="a")
        for label, said, status in (("진행 중으로 옮기기", "진행 중으로 옮겼어요", "in-progress"),
                                    ("검토 중으로 옮기기", "검토 중으로 옮겼어요", "in-review"),
                                    ("완료로 옮기기", "완료로 옮겼어요", "completed"),
                                    ("할 일로 옮기기", "할 일로 옮겼어요", "todo")):
            entries = self.menu("a")
            self.assertEqual(sum(entry.endswith("옮기기") for entry in entries), 3)
            self.widget.menu.invoke(entries[label])
            self.pump(lambda: self.said()[0] == said)
            self.assertEqual(self.status("a"), status)
            self.assertNotIn(label, self.menu("a"))

    def test_list_stays_put_while_cards_are_ticked_off(self):
        self.seed(doing="abcdefghijkl", done="z")
        self.widget._click("head:completed")
        self.widget.view.scroll = 2
        self.widget._click("done:" + self.key("i"))
        self.pump(lambda: self.said()[0] == "완료로 옮겼어요")
        self.assertEqual(self.widget.view.scroll, 2)

    def test_row_under_the_pointer_tells_its_full_name_and_address(self):
        self.seed(doing="a", done="b")
        self.widget.view.hot = "row:" + self.key("a")
        self.assertEqual(self.said(), ("a", art.short_address(self.path("a")), ""))
        self.widget.view.hot = "done:" + self.key("a")
        self.assertEqual(self.said(), ("완료로 옮기기", "a", ""))
        self.widget.show(ow.Notice("완료로 옮겼어요", "c", "되돌리기"))          # its button must stay reachable
        self.assertEqual(self.said(), ("완료로 옮겼어요", "c", "되돌리기"))
        self.widget.notice = None
        self.widget.view.hot = "done:" + self.key("b")
        self.assertEqual(self.said()[0], "폴더나 바로가기를 놓으세요")            # folded: nothing is there any more
        self.widget.toggle_fold("completed")
        self.assertEqual(self.said(), ("할 일로 옮기기", "b", ""))


class TestWindow(WidgetCase):
    def event(self, x, y, dx=0, dy=0):
        """Mouse event at logical (x, y) on the card, pulled by (dx, dy)."""
        s = self.widget.scale
        return SimpleNamespace(x=round(x * s), y=round(y * s), x_root=round((500 + x + dx) * s), y_root=round((300 + y + dy) * s))

    def pull(self, start, dx, dy):
        self.widget._on_enter()
        self.widget.draw()
        self.widget._on_press(self.event(*start))
        self.widget._on_pull(self.event(*start, dx, dy))
        self.widget._on_release(self.event(*start, dx, dy))

    def saved(self):
        with open(ow.SETTINGS_FILE, encoding="utf-8") as f:
            return json.load(f)

    def test_moving_saves_the_position(self):
        x, y = self.widget.x, self.widget.y
        self.pull((60, 20), -30, 12)
        self.assertEqual((self.saved()["x"], self.saved()["y"]), (x - 30, y + 12))
        self.assertEqual(layout.load()["widgets"]["orca"]["x"], x - 30)
        self.assertEqual(layout.load()["screen"], list(self.widget.screen))

    def test_pinned_widget_keeps_its_place_and_size(self):
        self.widget.toggle_desktop_pin()
        x = self.widget.x
        self.pull((60, 20), -30, 12)
        self.assertEqual(self.widget.x, x)
        self.assertEqual(self.said()[0], "바탕화면에 고정돼 있어요")
        self.pull((art.WIDTH - 3, art.HEIGHT - 3), 40, 84)
        self.assertEqual((self.widget.view.width, self.widget.view.height), (art.WIDTH, art.HEIGHT))

    def test_only_a_pinned_widget_leaves_the_keyboard_alone(self):
        passive = lambda: bool(ow.win_shell.user32.GetWindowLongW(self.widget.drop_target.hwnd, -20) & 0x8000000)
        with mock.patch.object(ow.win_shell, "yield_focus") as give:
            self.widget._on_focus()
            self.assertEqual((passive(), give.called), (False, False))
            self.widget.toggle_desktop_pin()
            self.assertEqual((passive(), give.call_count), (True, 1))
            self.widget._on_focus()
            self.assertEqual(give.call_count, 2)
            self.widget.toggle_always_on_top()
            self.assertFalse(passive())

    def test_pulling_the_corner_makes_the_card_larger(self):
        self.pull((art.WIDTH - 3, art.HEIGHT - 3), 40, 84)
        self.assertEqual((self.saved()["width"], self.saved()["height"]), (art.WIDTH + 40, art.HEIGHT + 84))

    def test_size_has_limits(self):
        self.pull((art.WIDTH - 3, art.HEIGHT - 3), -900, -900)
        self.assertEqual((self.widget.view.width, self.widget.view.height), (art.MIN_W, art.MIN_H))

    def test_pin_and_on_top_exclude_each_other(self):
        self.widget.toggle_desktop_pin()
        self.widget.toggle_always_on_top()
        self.assertEqual((self.widget.desktop_pinned, self.widget.always_on_top), (False, True))
        self.widget.toggle_desktop_pin()
        self.assertEqual((self.widget.desktop_pinned, self.widget.always_on_top), (True, False))

    def test_saved_place_outside_the_screen_is_pulled_back(self):
        with open(ow.SETTINGS_FILE, "w") as f:
            json.dump({"x": 99999, "y": -50, "width": 5, "height": 400}, f)
        self.start()
        self.assertEqual((self.widget.view.width, self.widget.view.height), (art.MIN_W, 400))
        self.assertEqual((self.widget.x, self.widget.y), (self.widget.screen[0] - art.MIN_W, 0))

    def test_click_needs_press_and_release_on_the_same_spot(self):
        self.cli.seed(self.folder("과제"), "todo")
        self.widget.sync_board()
        self.pump(lambda: self.rows())
        row = (60, art.LIST_TOP + art.HEAD_H + 10)
        self.widget._on_press(self.event(*row))
        self.widget._on_release(self.event(60, 20))
        self.assertFalse(self.cli.opened)
        self.widget._on_press(self.event(*row))
        self.widget._on_release(self.event(*row))
        self.pump(lambda: self.cli.opened)

    def test_drawing_stops_when_nothing_moves(self):
        self.drop(self.folder("과제"))
        self.widget.dropped_at = self.widget.splash_at = self.widget.nod_at = 0
        self.pump(lambda: not self.widget._ticking, timeout=6)
        self.assertEqual((self.widget.view.spy, self.widget.view.splash), (0.0, -1.0))

    def test_without_windows_animations_it_only_switches_pictures(self):
        self.widget.motion_allowed = False
        self.widget.on_drag(DropEvent("enter", Dragged(paths=(self.folder("과제"),)), (0, 0)))
        self.root.update()
        self.assertEqual(self.widget.view.spy, 1.0)
        self.widget.on_drag(DropEvent("drop", Dragged(paths=(self.path("과제"),)), (0, 0)))
        self.pump(lambda: self.widget.notice)
        ow.fly_home.fly.assert_not_called()

    def test_message_with_a_button_waits_for_the_pointer_to_leave(self):
        notice = ow.Notice("할 일에 넣었어요", "과제", "되돌리기")
        self.widget.show(notice)
        self.widget.view.controls = True
        self.widget._expire(notice)
        self.assertIs(self.widget.notice, notice)
        self.widget.view.controls = False
        self.widget._expire(notice)
        self.assertIsNone(self.widget.notice)


del TempCase  # imported for its helpers only; its own tests run in test_orca_bridge

if __name__ == "__main__":
    unittest.main()
