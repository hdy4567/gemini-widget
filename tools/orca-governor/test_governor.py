import json, os, subprocess, sys, tempfile, tomllib, unittest
from pathlib import Path
import governor as g

RULES = tomllib.loads((g.HERE / "rules/googlebook.toml").read_text())


class Kinds(unittest.TestCase):
    def test_commands(self):
        for command, kind in {
            "ls -la; git status": "light", "grep -rn 'gradle build' .": "light", "echo adb shell input tap 1 2": "light", "adb devices": "light",
            "adb shell 'dumpsys input | grep x'": "light", "cat build.gradle": "light", "git commit -m 'make it; cargo build'": "light",
            "./gradlew assembleDebug": "heavy", "cd a && taskset -c 0-3 nice -n 10 ./gradlew test | tail": "heavy", "JAVA_HOME=x ./gradlew t": "heavy",
            "npm run build": "heavy", "npm ls": "light", "cargo build --release": "heavy", "timeout 60 make -j8": "heavy", "python3 -m pytest": "heavy",
            "adb -s 1.2.3.4:5 shell input tap 1 2": "screen", "adb shell 'sleep 1; input swipe 1 2 3 4'": "screen", "adb shell am start -n a/b": "screen",
            "if true; then ./gradlew x; fi": "heavy", "echo don't; ./gradlew x": "heavy", "": "light",
            "cat > a.sh <<'E'\nadb shell input tap 1 2\n./gradlew x\nE\nls": "light", "cat > a <<E; ./gradlew x\nhello\nE": "heavy",
            "sh_(){ adb shell \"$1\"; }; sh_ 'input tap 1 2'": "screen", "A='adb -s x shell'; $A input tap 1 2": "screen", "sh_ 'input tap 1 2'": "light",
            "adb shell dumpsys window | grep 'input tap'": "light", "agy -p 'run: adb shell input tap 1 2'": "light",
        }.items():
            self.assertEqual(g.kind_of(command), kind, command)

    def test_looks_into_scripts(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "b.sh").write_text("cd x\n./gradlew assemble\n")
            Path(d, "t.sh").write_text("adb connect x\nsh_ 'input tap 1 2'\n")
            Path(d, "n.sh").write_text("# ./gradlew is not used here\nls\n")
            self.assertEqual(g.kind_of("bash b.sh", d), "heavy")
            self.assertEqual(g.kind_of(f"cd {d}; bash b.sh; ./t.sh", "/"), "screen")
            Path(d, "f.sh").write_text("sh_(){ adb shell \"$1\"; }\ntap(){ sh_ 'input tap 1 2'; }\n")
            self.assertEqual(g.kind_of(". ./f.sh; sh_ 'dumpsys window'", d), "light")
            self.assertEqual(g.kind_of(". ./f.sh; sh_ 'input tap 1 2'", d), "screen")
            Path(d, "desk.sh").write_text("adb shell dumpsys activity service SystemUIService WMShell desktopmode $*\n")
            self.assertEqual(g.kind_of("bash desk.sh getDeskIds 0", d), "light")
            self.assertEqual(g.kind_of("bash desk.sh removeDesk 7", d), "screen")
            Path(d, "governor.py").write_text(Path(g.__file__).read_text())  # another copy of itself
            self.assertEqual(g.kind_of("python3 governor.py install", d), "light")
            self.assertEqual(g.kind_of("sh n.sh; bash gone.sh", d), "light")


class Rules(unittest.TestCase):
    def rule(self, **seen):
        return g.decide(RULES, seen)["name"]

    def test_every_answer(self):
        ok = dict(cpu_wait=0, mem_free_mb=2000)
        self.assertEqual(self.rule(kind="heavy", **ok), "normal")
        self.assertEqual(self.rule(kind="heavy", cpu_wait=10, mem_free_mb=2000), "cpu_busy")
        self.assertEqual(self.rule(kind="heavy", cpu_wait=30, mem_free_mb=2000), "cpu_full")
        self.assertEqual(self.rule(kind="heavy", cpu_wait=30, mem_free_mb=499), "low_memory")
        self.assertEqual(self.rule(kind="heavy", android_load=9, **ok), "android_busy")
        self.assertEqual(self.rule(kind="screen", phone="ok", user_idle=5, systemui_age=9000, **ok), "user_busy")
        self.assertEqual(self.rule(kind="screen", phone="ok", user_idle=50, systemui_age=9000, **ok), "none")
        self.assertEqual(self.rule(kind="screen", phone="ok", user_idle=50, systemui_age=30, **ok), "systemui_down")
        self.assertEqual(self.rule(kind="screen", phone="silent", **ok), "phone_silent")
        self.assertEqual(self.rule(kind="screen", phone="off", **ok), "phone_off")

    def judge(self, kind, looks, mode="on"):
        t = [0]
        looks = iter(looks)
        last = [None]
        def look(_):
            last[0] = next(looks, last[0])
            return {"kind": kind, **last[0]}
        return g.judge(kind, mode, look, lambda s: t.__setitem__(0, t[0] + s), lambda: t[0])

    def test_waits_until_the_user_is_done(self):
        v = self.judge("screen", [{"user_idle": 1}, {"user_idle": 4}, {"user_idle": 25}])
        self.assertEqual((v["action"], v["waited"], v["first"]), ("run", 6, "user_busy"))

    def test_gives_up(self):
        v = self.judge("screen", [{"user_idle": 1}])
        self.assertEqual((v["action"], v["waited"]), ("deny", 90))
        v = self.judge("heavy", [{"mem_free_mb": 100, "cpu_wait": 0}])
        self.assertEqual((v["action"], v["cores"], v["waited"]), ("run", 1, 60))

    def test_watching_never_waits(self):
        self.assertEqual(self.judge("screen", [{"user_idle": 1}], "watch")["waited"], 0)


class Hooks(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def call(self, ai, event, said, env=None):
        r = subprocess.run([sys.executable, g.__file__, "hook", ai, event], input=json.dumps(said), capture_output=True, text=True,
                           env={**os.environ, "GOVERNOR_STATE": self.dir.name, **(env or {})})
        return json.loads(r.stdout) if r.stdout.strip() else None

    def claude(self, command, **more):
        return {"tool_use_id": "t1", "cwd": "/", "tool_input": {"command": command, "description": "d"}, **more}

    def test_claude(self):
        self.assertIsNone(self.call("claude", "before", self.claude("ls")))
        out = self.call("claude", "before", self.claude("make x"))["hookSpecificOutput"]
        self.assertNotIn("permissionDecision", out)
        self.assertTrue(out["updatedInput"]["command"].endswith("; make x"))
        self.assertEqual(out["updatedInput"]["description"], "d")
        self.assertIsNone(self.call("claude", "after", self.claude("make x")))
        last = json.loads(Path(self.dir.name, "log.jsonl").read_text().splitlines()[-1])
        self.assertEqual((last["event"], last["kind"]), ("after", "heavy"))
        self.assertNotIn("make x", Path(self.dir.name, "log.jsonl").read_text())

    def test_antigravity(self):
        said = {"toolCall": {"id": "a", "name": "run_command", "args": {"CommandLine": "make x"}}, "cwd": "/"}
        out = self.call("antigravity", "before", said)
        self.assertEqual(out["decision"], "ask")
        self.assertTrue(out["overwrite"]["CommandLine"].endswith("; make x"))
        self.assertEqual(self.call("antigravity", "after", said), {})

    def test_broken_rules(self):
        Path(self.dir.name, "rules").write_text("/gone.toml")
        out = self.call("claude", "before", self.claude("adb shell input tap 1 2"))["hookSpecificOutput"]
        self.assertEqual(out["permissionDecision"], "deny")
        self.assertIn("0-1", self.call("claude", "before", self.claude("make x"))["hookSpecificOutput"]["updatedInput"]["command"])

    def test_modes(self):
        for mode in "watch", "off":
            Path(self.dir.name, "mode").write_text(mode)
            self.assertIsNone(self.call("claude", "before", self.claude("make x")))

    def test_limit_holds_the_shell(self):
        out = subprocess.run(["bash", "-c", g.limited("nproc; nice; exit 3", 2)], capture_output=True, text=True)
        self.assertEqual((out.stdout.split(), out.returncode), (["2", "10"], 3))

    def test_install_and_uninstall_leave_the_rest(self):
        a, b = Path(self.dir.name, "settings.json"), Path(self.dir.name, "hooks.json")
        a.write_text(json.dumps({"theme": "x", "hooks": {"PreToolUse": [{"matcher": "*", "hooks": [{"command": "orca"}]}]}}))
        b.write_text(json.dumps({"orca-status": {"Stop": []}}))
        old = a.read_text(), b.read_text()
        g.CLAUDE, g.ANTIGRAVITY, g.STATE, g.APP = a, b, Path(self.dir.name, "s"), Path(self.dir.name, "app")
        g.install()
        rules = g.APP / "rules/googlebook.toml"
        rules.write_text(rules.read_text() + "# mine\n")
        g.install()
        self.assertIn("# mine", rules.read_text())
        rules.write_text(rules.read_text().replace("version = 1", "version = 0"))
        g.install()
        self.assertNotIn("# mine", rules.read_text())
        self.assertEqual(len(json.loads(a.read_text())["hooks"]["PreToolUse"]), 2)
        self.assertIn("orca-governor", json.loads(b.read_text()))
        call = json.loads(a.read_text())["hooks"]["PreToolUse"][1]["hooks"][0]["command"]
        said = json.dumps(self.claude("ls"))
        env = {**os.environ, "GOVERNOR_STATE": self.dir.name}
        self.assertEqual(subprocess.run(["sh", "-c", call], input=said, text=True, env=env).returncode, 0)
        self.assertTrue(Path(self.dir.name, "log.jsonl").exists())
        (g.APP / "governor.py").unlink()  # thrown away without uninstalling
        self.assertEqual(subprocess.run(["sh", "-c", call], input=said, text=True, env=env).returncode, 0)
        g.install(False)
        self.assertEqual((json.loads(a.read_text()), json.loads(b.read_text())), tuple(map(json.loads, old)))


if __name__ == "__main__":
    unittest.main()
