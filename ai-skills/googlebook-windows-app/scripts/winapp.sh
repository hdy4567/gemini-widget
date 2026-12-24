#!/usr/bin/env bash
# Build and run Windows desktop apps (WinForms, WPF, MFC) on a Googlebook's Debian VM.
#   winapp.sh check [project]          is this the right tool here, and what is missing?
#   winapp.sh setup                    install .NET SDK, Wine and fonts (asks sudo, about 0.5 GB download)
#   winapp.sh build <app.csproj>       WinForms/WPF -> bin/run/win/x64/<App>.exe
#   winapp.sh run <app.csproj|app.exe> [args...]   build when given a project, then start it with Wine
# WINAPP_FORCE=1 skips the "only on a Googlebook" check (used by CI).
set -euo pipefail

export DOTNET_ROOT="${DOTNET_ROOT:-$HOME/.dotnet}" DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1
export PATH="$DOTNET_ROOT:$PATH"
export WINEPREFIX="${WINEPREFIX:-$HOME/.local/share/winapp/prefix}"
export WINEDEBUG="${WINEDEBUG:--all,err+all}"
OUT=bin/run/win/x64
PACKAGES=(wine wine64 fonts-wine fonts-liberation fonts-dejavu-core fonts-nanum python3-fonttools curl ca-certificates libicu76)

die() { echo "winapp: $*" >&2; exit 1; }
googlebook() { [ "${WINAPP_FORCE:-}" = 1 ] || { [ "$(uname -s)" = Linux ] && uname -r | grep -qi android; }; }
need_googlebook() { googlebook || die "not a Googlebook VM: on Windows use Visual Studio or 'dotnet run' instead"; }

kind() { # winforms | wpf | netframework | mfc | exe | none
  case "$1" in
    *.exe) echo exe ;;
    *.vcxproj) grep -qi '<UseOfMfc>\(static\|dynamic\)' "$1" && echo mfc || echo none ;;
    *.csproj)
      if grep -qiE '<TargetFrameworkVersion>v[1-4]|<TargetFrameworks?>net[1-4][0-9]' "$1"; then echo netframework
      elif grep -qi '<UseWPF>true' "$1"; then echo wpf
      elif grep -qi '<UseWindowsForms>true' "$1"; then echo winforms
      else echo none; fi ;;
    *) echo none ;;
  esac
}

check() {
  googlebook && echo "place: Googlebook VM" || echo "place: not a Googlebook VM, do not use this skill"
  if [ $# -gt 0 ]; then
    [ -f "$1" ] || die "no such file: $1"
    case "$(kind "$1")" in
      none) echo "project: no Windows UI, this skill is not needed" ;;
      mfc) echo "project: MFC, build it on GitHub Windows, then 'run' the exe here" ;;
      netframework) echo "project: old .NET Framework, build it on GitHub Windows" ;;
      *) echo "project: $(kind "$1"), build and run here" ;;
    esac
  fi
  command -v dotnet >/dev/null && echo "dotnet: $(dotnet --version)" || echo "dotnet: missing (run setup)"
  command -v wine >/dev/null && echo "wine: $(wine --version)" || echo "wine: missing (run setup)"
  echo "screen: ${DISPLAY:-none}"
}

windows_fonts() { # WPF finds fonts only by their real name in the registry, so give free fonts the usual Windows names
  /usr/bin/python3 -I - "$WINEPREFIX/drive_c/windows/Fonts" <<'PY'
import sys
from fontTools.ttLib import TTFont
out = sys.argv[1]
root = "/usr/share/fonts/truetype/"
nanum, arial, mono = root + "nanum/NanumGothic", root + "liberation/LiberationSans-", root + "dejavu/DejaVuSansMono"
fonts = (
    ("Malgun Gothic", "맑은 고딕", "malgun", nanum + ".ttf", nanum + "Bold.ttf"),
    ("Segoe UI", None, "segoeui", nanum + ".ttf", nanum + "Bold.ttf"),
    ("Arial", None, "arial", arial + "Regular.ttf", arial + "Bold.ttf"),
    ("Consolas", None, "consola", mono + ".ttf", mono + "-Bold.ttf"),
)
for family, korean, file, *sources in fonts:
    for style, tail, source in zip(("Regular", "Bold"), ("", "b"), sources):
        font = TTFont(source)
        names = font["name"]
        names.names = [n for n in names.names if n.nameID not in (1, 2, 3, 4, 6, 16, 17)]
        suffix = "" if style == "Regular" else " Bold"
        for lang, name in ((0x409, family), (0x412, korean)):
            if name:
                names.setName(name, 1, 3, 1, lang)
                names.setName(style, 2, 3, 1, lang)
                names.setName(name + suffix, 4, 3, 1, lang)
        names.setName("winapp " + family + suffix, 3, 3, 1, 0x409)
        names.setName((family + suffix).replace(" ", ""), 6, 3, 1, 0x409)
        font.save(f"{out}/{file}{tail}.ttf")
        print(f"{family}{suffix} (TrueType)={file}{tail}.ttf")
PY
}

prefix() { # first start only: Wine folder plus font names Windows apps expect
  [ -f "$WINEPREFIX/.winapp-ready" ] && return
  mkdir -p "$WINEPREFIX"
  # mscoree off only here, so Wine does not stop to offer its own .NET (Mono)
  export WINEDLLOVERRIDES="mscoree,mshtml="
  wineboot -i >/dev/null 2>&1 || die "wineboot failed (is DISPLAY set?)"
  local nt='HKLM\Software\Microsoft\Windows NT\CurrentVersion' list p
  list=$(windows_fonts) || die "could not prepare fonts: run setup"
  while read -r p; do wine reg add "$nt\Fonts" /v "${p%%=*}" /d "${p#*=}" /f >/dev/null 2>&1 </dev/null; done <<<"$list"
  for p in "굴림=NanumGothic" "Gulim=NanumGothic" "Microsoft Sans Serif=Liberation Sans"; do
    wine reg add "$nt\FontSubstitutes" /v "${p%%=*}" /d "${p#*=}" /f >/dev/null 2>&1
  done
  wineserver -w
  touch "$WINEPREFIX/.winapp-ready"
}

setup() {
  need_googlebook
  local sudo=sudo; [ "$(id -u)" = 0 ] && sudo=
  $sudo apt-get update -qq
  $sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends "${PACKAGES[@]}"
  if ! command -v dotnet >/dev/null; then
    local t; t=$(mktemp)
    curl -fsSL -o "$t" https://dot.net/v1/dotnet-install.sh
    bash "$t" --channel 10.0 --install-dir "$DOTNET_ROOT"
    rm -f "$t"
  fi
  check
}

build() { # prints only the exe path on stdout
  need_googlebook
  [ -f "${1:-}" ] || die "give a .csproj file"
  case "$(kind "$1")" in
    winforms|wpf) ;;
    mfc|netframework) die "$(kind "$1") cannot be built here: build it on GitHub Windows, then run the exe" ;;
    *) die "no Windows UI in this project: use plain 'dotnet run'" ;;
  esac
  command -v dotnet >/dev/null || die "dotnet is missing: run setup"
  local dir name exe; dir=$(cd "$(dirname "$1")" && pwd); name=$(basename "$1")
  (cd "$dir" && dotnet publish "$name" -c Release -r win-x64 --self-contained -p:EnableWindowsTargeting=true -o "$OUT") >&2
  exe=$(sed -n 's:.*<AssemblyName>\(.*\)</AssemblyName>.*:\1:p' "$1" | head -1)
  exe="$dir/$OUT/${exe:-${name%.csproj}}.exe"
  [ -f "$exe" ] || die "built, but $exe is not there"
  echo "$exe"
}

run() {
  need_googlebook
  [ -f "${1:-}" ] || die "give a .csproj or .exe file"
  command -v wine >/dev/null || die "wine is missing: run setup"
  [ -n "${DISPLAY:-}" ] || die "no screen: DISPLAY is empty"
  local target="$1"; shift
  [ "$(kind "$target")" = exe ] || target=$(build "$target")
  prefix
  # mscoree must stay on: libraries such as SQLite.Interop.dll import it
  export WINEDLLOVERRIDES="mshtml="
  exec wine "$target" "$@"
}

cmd="${1:-}"; [ $# -gt 0 ] && shift
case "$cmd" in
  check|setup|build|run) "$cmd" "$@" ;;
  *) sed -n '2,7s/^# \{0,1\}//p' "$0"; exit 2 ;;
esac
