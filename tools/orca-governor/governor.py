#!/usr/bin/env python3
"""
Asks "is the computer all right?" each time an AI is about to run a command, and answers by fixed rules: run it on fewer
cores, wait, or don't. Nothing stays running: the AI's own hooks start this for a moment before and after a command.

  governor.py hook claude|antigravity before|after    what the hooks call (JSON on stdin, JSON on stdout)
  governor.py status | report                         what is on, and what it has been good for
  governor.py on | watch | off                        watch: only writes down what it would have done
  governor.py rules [file]                            shows or changes the rules
  governor.py install | uninstall                     copies this to ~/.local/share and adds the hooks to both AIs, or takes the hooks out again
"""
import json, os, re, shlex, shutil, socket, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
STATE = Path(os.environ.get("GOVERNOR_STATE") or Path.home() / ".local/state/orca-governor")
APP = Path.home() / ".local/share/orca-governor"  # what the hooks run, whatever branch the repository is on
CLAUDE = Path.home() / ".claude/settings.json"
ANTIGRAVITY = Path.home() / ".gemini/config/hooks.json"
NAME = "orca-governor"

# ------------------------------------------------------------------ what kind of command it is
HEAVY = {"gradle", "gradlew", "make", "ninja", "mvn", "msbuild", "pytest", "tsc", "webpack", "ffmpeg", "wine", "wine64", "g++", "gcc", "clang", "clang++", "javac", "kotlinc"}
HEAVY_WITH = {"cargo": {"build", "test", "run", "check"}, "go": {"build", "test"}, "dotnet": {"build", "test", "publish", "run"},
              "npm": {"run", "ci", "install", "test", "i"}, "pnpm": {"run", "install", "build", "test"}, "yarn": {"build", "install", "test"},
              "cmake": {"--build"}, "docker": {"build"}, "flutter": {"build", "test"}, "npx": {"tsc", "webpack", "vite"}, "vite": {"build"}}
BEFORE = {"sudo", "nice", "time", "nohup", "setsid", "env", "taskset", "ionice", "timeout", "command", "exec", "then", "do", "else", "if", "while", "!", "{", "("}
SHELLS = {"bash", "sh", "python3", "python"}
QUIET = {"echo", "printf", "grep", "rg", "sed", "awk", "cat", "git", "gh", "find", "ls", "test", "[",
         "agy", "claude", "codex", "orca"}  # only speak about what they are given
HEREDOC = re.compile(r"<<-?[ \t]*(['\"]?)(\w+)\1([^\n]*)\n.*?(?:\n[ \t]*\2[ \t]*(?=\n|$)|\Z)", re.S)
TOUCHES = re.compile(r"\binput (?:-d \d+ )?(?:mouse |touchscreen |keyboard )?(?:tap|swipe|draganddrop|motionevent|keyevent|keycombination|text)\b|\buinput\b|\bam (?:start|task)\b|\bmonkey\b"
                     r"|\b(?:createDesk|removeDesk|removeAllDesks|activateDesk|moveTaskTo\w+|moveTaskOutOfDesk)\b")


def parts(command):
    """The single commands in a line, as lists of words. Quotes are respected; what can't be read is split roughly."""
    try:
        words = shlex.shlex(command.replace("\n", " ; "), posix=True, punctuation_chars=True)
        words.whitespace_split = True
        words.commenters = ""
        words = list(words)
    except ValueError:
        words = re.findall(r"[;&|()]+|[^\s;&|()]+", command.replace("\n", " ; "))
    part = []
    for word in words + [";"]:
        if word and not word.strip(";&|()"):
            if part:
                yield part
            part = []
        else:
            part.append(word)


def kind_of(command, cwd="", deep=True):
    """light, heavy or screen. Looks into the scripts it starts, one level deep; text for a file (<<) is no command."""
    found = "light"
    command = HEREDOC.sub(r" \3", command)
    reaches = "adb" in command
    for part in parts(command):
        while part and (part[0] in BEFORE or re.match(r"\w+=", part[0]) or part[0].startswith("-") or re.fullmatch(r"\d[\d.,-]*[smh]?", part[0])):
            part = part[1:]
        if not part:
            continue
        program, rest = os.path.basename(part[0]), part[1:]
        if program == "cd" and rest:
            cwd = os.path.join(cwd, os.path.expanduser(rest[0]))
        if program in ("source", ".") and rest:  # brings functions, does nothing yet
            reaches = reaches or "adb" in text_of(os.path.join(cwd, os.path.expanduser(rest[0])))
            continue
        script = next((os.path.join(cwd, os.path.expanduser(w)) for w in ([part[0]] if program not in SHELLS else rest) if w.endswith((".sh", ".py"))), None)
        if (reaches or script and "adb" in text_of(script)) and program not in QUIET and TOUCHES.search(" ".join(rest)):
            return "screen"
        if program in HEAVY or HEAVY_WITH.get(program, set()) & set(rest[:3]) or program in ("python3", "python") and "pytest" in rest[:2]:
            found = "heavy"
        if deep and script:
            inside = kind_of_script(script)
            if inside == "screen":
                return inside
            found = inside if inside == "heavy" else found
    return found


def text_of(file):
    try:
        with open(file, encoding="utf-8", errors="replace") as f:
            return f.read(65536)
    except OSError:
        return ""


def kind_of_script(file):
    text = text_of(file)
    if file.endswith(".sh"):
        return kind_of(re.sub(r"(?m)^\s*#.*$", "", text), os.path.dirname(file), deep=False)
    return "screen" if "adb" in text and TOUCHES.search(text) and os.path.basename(file) != "governor.py" else "light"  # names them itself


# ------------------------------------------------------------------ how the computer is doing
def pressure():
    line = open("/proc/pressure/cpu").readline()
    return float(re.search(r"avg10=([\d.]+)", line)[1]), int(re.search(r"total=(\d+)", line)[1])


def ticks():
    """(time taken away from the VM by Android, time in which the VM worked or wanted to), in ticks."""
    t = list(map(int, open("/proc/stat").readline().split()[1:9]))
    return t[7], sum(t) - t[3] - t[4]


def look(kind):
    seen = {"kind": kind, "cpu_wait": pressure()[0]}
    seen["mem_free_mb"] = int(re.search(r"MemAvailable: +(\d+)", open("/proc/meminfo").read())[1]) // 1024
    seen.update(phone(kind))
    return seen


def adb(*args):
    return subprocess.run(["adb", *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=3).stdout


def phone(kind):
    """Asks only if someone has already connected: it neither connects nor leaves an adb server behind."""
    with socket.socket() as s:
        s.settimeout(0.3)
        if s.connect_ex(("127.0.0.1", 5037)):
            return {"phone": "off"}
    try:
        serial = next((l.split()[0] for l in adb("devices").splitlines()[1:] if l.endswith("\tdevice")), None)
        if not serial:
            return {"phone": "off"}
        said = adb("-s", serial, "shell", "cat /proc/loadavg; ps -A -o ELAPSED,NAME | grep 'com.android.systemui$'; dumpsys power | grep -m1 lastUserActivityTime=")
        seen = {"phone": "ok", "android_load": float(said.split()[0])}
        idle = re.search(r"lastUserActivityTime=\d+ \((\d+) ms", said)
        ages = re.findall(r"(?m)^ *(?:(\d+)-)?(?:(\d+):)?(\d+):(\d+) com\.android\.systemui$", said)  # one for each user
        if ages:
            seen["systemui_age"] = min(sum(int(n or 0) * s for n, s in zip(age, (86400, 3600, 60, 1))) for age in ages)
        if idle:
            idle = int(idle[1]) / 1000
            try:  # what the last screen test did itself isn't the user
                own = time.time() - (STATE / "last-screen").stat().st_mtime
            except OSError:
                own = -10
            seen["user_idle"] = 9999 if own >= 0 and idle >= own - 2 else round(idle)
        return seen
    except (subprocess.SubprocessError, OSError, ValueError, IndexError):
        return {"phone": "silent"}


# ------------------------------------------------------------------ the rules
def rules_file():
    try:
        return Path((STATE / "rules").read_text().strip())
    except OSError:
        return HERE / "rules/googlebook.toml"


def fits(when, seen):
    for name, wanted in when.items():
        value = seen.get(name)
        test = re.fullmatch(r"(<=|>=|<|>) *(-?[\d.]+)", str(wanted))
        if value is None:
            return False
        if test:
            limit = float(test[2])
            if not {"<": value < limit, "<=": value <= limit, ">": value > limit, ">=": value >= limit}[test[1]]:
                return False
        elif value != wanted:
            return False
    return True


def decide(rules, seen):
    return next((r for r in rules["rule"] if fits(r["when"], seen)), {"name": "none", "do": "run"})


def judge(kind, mode, look=look, sleep=time.sleep, clock=time.monotonic):
    """{"action": "run"|"deny", "cores", "reason", ...}: the answer to one question."""
    import tomllib
    rules = tomllib.loads(rules_file().read_text())
    began, seen = clock(), look(kind)
    rule = first = decide(rules, seen)
    if mode == "on":
        while rule["do"] == "wait" and clock() - began < rule["seconds"]:
            sleep(3)
            seen = look(kind)
            rule = decide(rules, seen)
    action = rule.get("then", "run") if rule["do"] == "wait" and mode == "on" else rule["do"]
    return {"action": action, "cores": rule.get("cores"), "reason": rule["name"], "first": first["name"], "say": rule.get("say", ""),
            "waited": round(clock() - began) if first["do"] == "wait" and mode == "on" else 0, "seen": seen, "rules": f"{rules['label']} v{rules['version']}"}


def limited(command, cores):
    """Holds the shell of this one command, and all it starts, to the first cores. All AIs get the same ones, so they share them."""
    if not cores or cores >= os.cpu_count():
        return command
    return f"taskset -cp 0-{cores - 1} $$ >/dev/null 2>&1; renice -n 10 -p $$ >/dev/null 2>&1; {command}"


# ------------------------------------------------------------------ the two AIs
def read(ai, said):
    if ai == "claude":
        what = said.get("tool_input") or {}
        return said.get("tool_use_id", ""), what.get("command", ""), said.get("cwd", ""), bool(what.get("run_in_background"))
    call = said.get("toolCall") or {}
    what = call.get("args") or {}
    return str(call.get("id") or said.get("stepIdx", "")), what.get("CommandLine", ""), what.get("Cwd") or said.get("cwd", ""), False


def answer(ai, said, verdict, command):
    """What the AI's program wants to hear; None leaves everything as it was."""
    why = f"[{NAME}] {verdict['say'] or verdict['reason']}"
    new = limited(command, verdict["cores"])
    if ai == "claude":
        if verdict["action"] == "deny":
            return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": why}}
        # no decision about the permission: whoever is asked for one now still is
        return None if new == command else {"hookSpecificOutput": {"hookEventName": "PreToolUse", "updatedInput": {**said["tool_input"], "command": new}}}
    if verdict["action"] == "deny":
        return {"decision": "deny", "reason": why}
    return None if new == command else {"decision": "ask", "overwrite": {"CommandLine": new}}  # "allow" would skip the user's permission


# ------------------------------------------------------------------ before and after
def mode():
    try:
        return (STATE / "mode").read_text().strip()
    except OSError:
        return "on"


def note(**what):
    """No command text: it may hold secrets."""
    STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    log = STATE / "log.jsonl"
    if log.exists() and log.stat().st_size > 2_000_000:
        log.replace(STATE / "log.old.jsonl")
    with open(log, "a") as f:
        f.write(json.dumps({"at": round(time.time()), **what}, ensure_ascii=False) + "\n")


def age_ms():
    """How long this process has been there, with Python's own start."""
    born = int(open("/proc/self/stat").read().rsplit(")", 1)[1].split()[19]) / os.sysconf("SC_CLK_TCK")
    return round((time.clock_gettime(time.CLOCK_BOOTTIME) - born) * 1000)


def before(ai, said, now):
    key, command, cwd, background = read(ai, said)
    kind = kind_of(command, cwd) if command else "light"
    if kind == "light":
        return note(ai=ai, event="before", kind=kind, ms=age_ms())
    try:
        verdict = judge(kind, now)
    except Exception as e:  # broken rules must not stop the work, but nobody may touch the screen unasked
        print(f"{NAME}: {type(e).__name__}: {e}", file=sys.stderr)
        verdict = {"action": "deny" if kind == "screen" else "run", "cores": 2, "reason": "broken", "first": "broken", "waited": 0,
                   "say": f"규칙을 읽지 못해 화면 시험을 막았습니다 ({type(e).__name__}). `governor.py status`를 보세요."}
    note(ai=ai, event="before", kind=kind, mode=now, action=verdict["action"], cores=verdict["cores"], rule=verdict["reason"], first=verdict["first"],
         waited=verdict["waited"], seen=verdict.get("seen"), rules=verdict.get("rules"), ms=age_ms() - verdict["waited"] * 1000)
    if now == "on" and verdict["action"] == "deny":
        return answer(ai, said, verdict, command)
    if key and not background:
        folder = STATE / "running"
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        (folder / re.sub(r"\W", "_", key)).write_text(json.dumps({"kind": kind, "began": time.time(), "wait": pressure()[1], "ticks": ticks()}))
    return answer(ai, said, verdict, command) if now == "on" else None


def after(ai, said):
    key = re.sub(r"\W", "_", read(ai, said)[0])
    file = STATE / "running" / key
    if not key or not file.exists():
        return
    was = json.loads(file.read_text())
    file.unlink()
    if was["kind"] == "screen":
        (STATE / "last-screen").touch()
    took = max(time.time() - was["began"], 0.01)
    lost, busy = (b - a for a, b in zip(was["ticks"], ticks()))
    note(ai=ai, event="after", kind=was["kind"], took=round(took, 1), cpu_wait=round((pressure()[1] - was["wait"]) / took / 10_000, 1),
         stolen=round(100 * lost / busy, 1) if busy > 20 else 0, ms=age_ms())


def hook(ai, event):
    now = mode()
    if now == "off":
        return
    said = json.load(sys.stdin)
    result = before(ai, said, now) if event == "before" else after(ai, said)
    if result:
        print(json.dumps(result, ensure_ascii=False))
    elif ai == "antigravity" and event == "after":
        print("{}")


# ------------------------------------------------------------------ for the user
def hooks_of(ai):
    file = shlex.quote(str(APP / "governor.py"))
    call = f"[ ! -f {file} ] || /usr/bin/python3 -I {file} hook {ai}"  # without the file Python would say 2, which blocks every command
    def on(tool, event, timeout):
        return [{"matcher": tool, "hooks": [{"type": "command", "command": f"{call} {event}", "timeout": timeout}]}]
    if ai == "claude":
        return {"PreToolUse": on("Bash", "before", 150), "PostToolUse": on("Bash", "after", 10), "PostToolUseFailure": on("Bash", "after", 10)}
    return {"PreToolUse": on("run_command", "before", 150), "PostToolUse": on("run_command", "after", 10)}


def without(groups):
    return [g for g in groups if not any("governor.py" in h.get("command", "") for h in g.get("hooks", []))]


def change(file, edit):
    old = file.read_text()
    data = json.loads(old)
    edit(data)
    new = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    if json.loads(old) == data:
        return
    STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    (STATE / f"{file.name}.before").write_text(old)
    beside = file.with_name(file.name + ".governor")
    beside.write_text(new)
    beside.chmod(file.stat().st_mode & 0o777)
    beside.replace(file)


def copy():
    """Rules that were changed in place stay, until the repository has a higher version."""
    import tomllib
    if HERE == APP:
        return
    (APP / "rules").mkdir(parents=True, exist_ok=True, mode=0o700)
    shutil.copy(HERE / "governor.py", APP)
    for new in (HERE / "rules").glob("*.toml"):
        old = APP / "rules" / new.name
        if not old.exists() or tomllib.loads(old.read_text())["version"] < tomllib.loads(new.read_text())["version"]:
            shutil.copy(new, old)


def install(add=True):
    if add:
        copy()
    def claude(data):
        hooks = data.setdefault("hooks", {})
        for event, groups in hooks_of("claude").items():
            hooks[event] = without(hooks.get(event, [])) + (groups if add else [])
            if not hooks[event]:
                del hooks[event]
    def antigravity(data):
        data.pop(NAME, None)
        if add:
            data[NAME] = hooks_of("antigravity")
    for file, edit in (CLAUDE, claude), (ANTIGRAVITY, antigravity):
        if file.exists():
            change(file, edit)


def installed():
    def has(file):
        return file.exists() and "governor.py" in file.read_text()
    return {"Claude": has(CLAUDE), "Antigravity": has(ANTIGRAVITY)}


def status():
    import tomllib
    rules = tomllib.loads(rules_file().read_text())
    print(f"상태    {mode()}")
    print("연결    " + ", ".join(f"{k} {'O' if v else 'X'}" for k, v in installed().items()))
    print(f"규칙    {rules['label']} v{rules['version']}  ({rules_file()})")
    for kind in "heavy", "screen":
        seen = look(kind)
        rule = decide(rules, seen)
        print(f"{kind:7} {rule['name']}: {rule['do']}" + (f", {rule['cores']}코어" if "cores" in rule else ""))
    print("지금    " + ", ".join(f"{k}={v}" for k, v in seen.items() if k != "kind"))


def report():
    lines = []
    for f in STATE / "log.old.jsonl", STATE / "log.jsonl":
        if f.exists():
            lines += map(json.loads, f.read_text().splitlines())
    asked = [l for l in lines if l["event"] == "before"]
    if not asked:
        return print("기록이 없습니다.")
    real = [l for l in asked if l["kind"] != "light"]
    acted = [l for l in real if l["action"] == "deny" or l["waited"] or (l["cores"] or 9) < 4]
    print(f"기간          {time.strftime('%m-%d %H:%M', time.localtime(lines[0]['at']))} ~ {time.strftime('%m-%d %H:%M', time.localtime(lines[-1]['at']))}")
    print(f"물어본 횟수   {len(asked)}  (무거운 작업 {sum(l['kind'] == 'heavy' for l in asked)}, 화면 시험 {sum(l['kind'] == 'screen' for l in asked)})")
    print("AI별          " + ", ".join(f"{a} {sum(l['ai'] == a for l in asked)}" for a in sorted({l["ai"] for l in asked})))
    print(f"실제로 개입   {len(acted)}  (막음 {sum(l['action'] == 'deny' for l in acted)}, 기다림 {sum(bool(l['waited']) for l in acted)}, 4코어보다 줄임 {sum(l['action'] == 'run' and (l['cores'] or 9) < 4 for l in acted)})")
    for rule in sorted({l["first"] for l in real}):
        print(f"  {rule:14} {sum(l['first'] == rule for l in real)}")
    ms = sorted(l["ms"] for l in lines)
    print(f"훅에 든 시간  한 번에 {ms[len(ms) // 2]} ms, 모두 {sum(ms) / 1000:.1f}초 + 기다린 시간 {sum(l['waited'] for l in real)}초")
    runs = [l for l in lines if l["event"] == "after" and l["kind"] == "heavy" and l["took"] > 3]
    if runs:
        print(f"무거운 작업 중 평균 CPU 대기 {sum(l['cpu_wait'] for l in runs) / len(runs):.0f}%, 안드로이드에 빼앗긴 시간 {sum(l['stolen'] for l in runs) / len(runs):.0f}%")
    print("\n개입이 거의 없으면 필요 없는 것이니 `uninstall`, 엉뚱하게 막으면 규칙의 숫자를 고치면 됩니다.")


def main(args):
    if args[:1] == ["hook"] and len(args) == 3:
        return hook(*args[1:])
    if args in (["on"], ["watch"], ["off"]):
        STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
        (STATE / "mode").write_text(args[0])
        return status()
    if args[:1] == ["rules"]:
        if args[1:]:
            import tomllib
            file = Path(args[1]).resolve()
            for r in tomllib.loads(file.read_text())["rule"]:
                assert r["name"] and r["when"] and r["do"] in ("run", "wait", "deny"), r
            STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
            (STATE / "rules").write_text(str(file))
        return print(rules_file())
    if args in (["install"], ["uninstall"]):
        install(args[0] == "install")
        return print(installed())
    if args in (["status"], ["report"]):
        return globals()[args[0]]()
    print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
