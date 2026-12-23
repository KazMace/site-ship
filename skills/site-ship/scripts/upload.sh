#!/usr/bin/env bash
# Upload named files of a static site over FTPS, and prove each one landed.
#
#   upload.sh https://site.example index.html css/site.css     save the live copies, upload, check
#   upload.sh --dry-run https://site.example index.html        say what would happen; no login, no network
#   upload.sh --undo https://site.example [backup-folder]      put the last saved live copies back
#
# Run it from the site folder. Login comes from .env there: FTP_HOST, FTP_USER, FTP_PASS, FTP_DIR.
# Every file is checked before anything is sent. Secret and internal files are refused.
# The live copy of each file is saved first, in ${SITE_SHIP_STATE:-~/.local/state/site-ship}/<host>/<time>/.
# Exit: 0 every file matches live; 1 an upload failed or a live file differs; 2 stopped before any upload.
set -uo pipefail
stop() { echo "STOP: $*" >&2; exit 2; }

mode=upload
case "${1:-}" in --dry-run) mode=dry; shift;; --undo) mode=undo; shift;; -*) stop "unknown option $1";; esac
site="${1:-}"; [ $# -gt 0 ] && shift
[[ "$site" =~ ^https://[A-Za-z0-9.-]+(:[0-9]+)?(/.*)?$ ]] || stop "first give the site address, starting https://"
site="${site%/}"
host="${site#https://}"; host="${host%%/*}"
state="${SITE_SHIP_STATE:-$HOME/.local/state/site-ship}/${host//:/_}"

refused() { # secret or internal files that must never reach the server
  local lower="${1,,}"
  case "/$lower" in
    */.env|*/.env.*|*.env|*/.git/*|*/.ssh/*|*/id_rsa*|*.pem|*.key|*.p12|*.sqlite|*.sqlite3|*.db|*.sql|*/.claude/*|*/node_modules/*) return 0;;
    */facts.md|*/tasks.md|*/claude.md|*/notes.md) return 0;;
  esac
  return 1
}
check_name() {
  case "/$1/" in //*|*/../*|*/./*) stop "$1: give a path inside the site folder, with no .. or leading /";; esac
  [[ "$1" =~ [[:cntrl:]] ]] && stop "a file name has a control character in it"
  refused "$1" && stop "$1 looks like a secret or an internal file. Nothing was uploaded."
  return 0
}
enc() { # percent-encode a path, byte by byte
  local LC_ALL=C s="$1" out="" c i
  for ((i = 0; i < ${#s}; i++)); do
    c="${s:i:1}"
    case "$c" in [a-zA-Z0-9._~/-]) out+="$c";; *) printf -v c '%%%02X' "'$c"; out+="%${c: -2}";; esac
  done
  printf '%s' "$out"
}

files=(); from=.; new=()
if [ "$mode" = undo ]; then
  from="${1:-}"
  [ -n "$from" ] || from="$(find "$state" -mindepth 1 -maxdepth 1 -type d 2>/dev/null | sort | tail -1)"
  [ -n "$from" ] && [ -f "$from/uploaded.txt" ] || stop "no saved copies found in $state"
  while IFS= read -r f; do
    [ -n "$f" ] || continue
    check_name "$f"
    if [ -f "$from/files/$f" ]; then files+=("$f"); else new+=("$f"); fi
  done < "$from/uploaded.txt"
  from="$from/files"
  [ ${#new[@]} -eq 0 ] || printf 'was new in that upload, so there is nothing to put back (delete it by hand if unwanted): %s\n' "${new[@]}"
  [ ${#files[@]} -gt 0 ] || stop "that upload replaced no files"
else
  [ $# -gt 0 ] || stop "name the files to upload"
  for f in "$@"; do
    f="${f#./}"; check_name "$f"
    [ -f "$f" ] || stop "$f is not a file here"
    [ ! -L "$f" ] || stop "$f is a link to another file"
    files+=("$f")
  done
fi

if [ "$mode" = dry ]; then
  printf 'would save the live copy of, upload and check: %s\n' "${files[@]}"; exit 0
fi

[ -f .env ] || stop "no .env in this folder"
rd() { # one value from .env, read as text: the file is never run as a script
  local v; v="$(sed -n "s/^\(export \)\{0,1\}$1=//p" .env | tail -1)"; v="${v%$'\r'}"
  case "$v" in \"*\") v="${v#\"}"; v="${v%\"}";; \'*\') v="${v#\'}"; v="${v%\'}";; esac
  printf '%s' "$v"
}
FTP_HOST="$(rd FTP_HOST)"; FTP_USER="$(rd FTP_USER)"; FTP_PASS="$(rd FTP_PASS)"; FTP_DIR="$(rd FTP_DIR)"
[ -n "$FTP_HOST" ] && [ -n "$FTP_USER" ] && [ -n "$FTP_PASS" ] || stop ".env needs FTP_HOST, FTP_USER and FTP_PASS"
base="ftp://$FTP_HOST/"; dir="${FTP_DIR#/}"; dir="${dir%/}"; [ -z "$dir" ] || base+="$(enc "$dir")/"
# The login goes to curl on standard input, so it never shows in the process list.
login="$FTP_USER:$FTP_PASS"; login="${login//\\/\\\\}"; login="${login//\"/\\\"}"
ftp() { printf 'user = "%s"\n' "$login" | curl -sS --ssl-reqd --connect-timeout 20 -m 300 -K - "$@"; }

work="$(mktemp -d)"; trap 'rm -rf "$work"' EXIT
bad=0; sent=()

if [ "$mode" = upload ]; then
  save="$state/$(date +%Y%m%d-%H%M%S)-$$"; mkdir -p "$save/files" && chmod 700 "$save" || stop "cannot write to $state"
  for f in "${files[@]}"; do
    mkdir -p "$save/files/$(dirname "$f")"
    ftp -o "$work/old" "$base$(enc "$f")" 2> "$work/err"; rc=$?
    case $rc in
      0) if [ -f "$work/old" ]; then mv "$work/old" "$save/files/$f"; else : > "$save/files/$f"; fi;;
      78|9) # 78: no such file. 9: no such folder. Either way, look at the site before calling it new.
        code="$(curl -s -o /dev/null -m 30 -w '%{http_code}' "$site/$(enc "$f")?nocache=$RANDOM$RANDOM")"
        [ "$code" != 200 ] || stop "$f is on the site but not in FTP_DIR, so FTP_DIR looks wrong. Nothing was uploaded."
        echo "new    $f";;
      *) stop "could not read the live copy of $f (curl $rc: $(head -1 "$work/err")). Nothing was uploaded.";;
    esac
    printf '%s\n' "$f" >> "$save/uploaded.txt"
  done
  echo "saved the live copies in $save"
fi

for f in "${files[@]}"; do
  if ftp --ftp-create-dirs -T "$from/$f" "$base$(enc "$f")" 2> "$work/err"; then sent+=("$f")
  else echo "UPLOAD FAILED  $f: $(head -1 "$work/err")"; bad=1; break; fi
done

for f in ${sent[@]+"${sent[@]}"}; do
  got=""
  for wait in 0 2 5; do # a host can take a few seconds to serve the new copy
    sleep "$wait"; rm -f "$work/live"
    code="$(curl -sS -m 60 -o "$work/live" -w '%{http_code}' "$site/$(enc "$f")?nocache=$RANDOM$RANDOM" 2>/dev/null)"
    [ -f "$work/live" ] || : > "$work/live"
    if [ "$code" = 200 ] && cmp -s "$from/$f" "$work/live"; then got=1; break; fi
  done
  if [ -n "$got" ]; then echo "match   $f"; else echo "DIFFER  $f (the site answered $code)"; bad=1; fi
done

if [ "$bad" != 0 ]; then
  echo "NOT DONE: ${#sent[@]} of ${#files[@]} files were sent, and at least one is not right on the live site."
  [ "$mode" = undo ] || echo "To go back: upload.sh --undo $site"
  exit 1
fi
echo "All ${#files[@]} files match the live site."
