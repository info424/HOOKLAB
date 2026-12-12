#!/usr/bin/env bash
# HOOKLAB end-to-end smoke test. Calls the API exactly the way the frontend does (CONTRACT.md).
#
#   usage: scripts/smoke.sh BASE_URL [audio_file]
#     scripts/smoke.sh http://localhost:8000
#     scripts/smoke.sh https://hooklab-api-xxxx.up.railway.app path/to/song.mp3
#
# Env: ORIGIN (default https://hooklab.vercel.app) for the CORS checks,
#      JOB_TIMEOUT (default 180 s), UPLOAD_TIMEOUT (default 120 s).
# Needs only bash, curl and python3 (json module). Exit code = number of FAILs (capped at 1).

set -u -o pipefail

if [ $# -lt 1 ] || [ $# -gt 2 ]; then
  echo "usage: $0 BASE_URL [audio_file]" >&2
  exit 2
fi

BASE="${1%/}"
AUDIO="${2:-}"
ORIGIN="${ORIGIN:-https://hooklab.vercel.app}"
JOB_TIMEOUT="${JOB_TIMEOUT:-180}"
UPLOAD_TIMEOUT="${UPLOAD_TIMEOUT:-120}"

if [ -n "$AUDIO" ] && [ ! -f "$AUDIO" ]; then
  echo "audio file not found: $AUDIO" >&2
  exit 2
fi

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
BODY="$TMP/body.json"
HDRS="$TMP/headers.txt"

PASSES=0
FAILS=0
pass() { PASSES=$((PASSES + 1)); printf 'PASS  %s\n' "$*"; }
fail() { FAILS=$((FAILS + 1)); printf 'FAIL  %s\n' "$*"; }
info() { printf '      %s\n' "$*"; }
section() { printf '\n== %s\n' "$*"; }

# Contract checks in Python (stdlib json only). Usage: check <kind> <file> [arg]
# Prints one summary line on success; prints the reason and exits 1 on failure.
PY_CHECK='
import json, sys

kind, path = sys.argv[1], sys.argv[2]
arg = sys.argv[3] if len(sys.argv) > 3 else ""
CODES = {"BAD_AUDIO", "TOO_LARGE", "NOT_FOUND", "NOT_READY", "PIPELINE_FAILED"}

def die(msg):
    print(msg); sys.exit(1)

try:
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
except Exception as e:
    with open(path, encoding="utf-8", errors="replace") as f:
        die("body is not JSON (%s): %s" % (e, f.read(200).replace("\n", " ")))

def absolute(u, what):
    if not isinstance(u, str) or not u.startswith(("http://", "https://")) or "/media/" not in u:
        die("%s is not an absolute /media/ URL: %r" % (what, u))

def variant(v):
    for k in ("variant_id", "hook_id", "style", "video_url", "thumb_url", "duration_sec",
              "caption", "post_text", "hashtags", "score", "score_breakdown", "reason"):
        if k not in v: die("variant missing %r" % k)
    if v["style"] not in ("lyric", "punch", "pov"): die("bad style %r" % v["style"])
    b = v["score_breakdown"]
    for k, mx in (("hook", 30), ("length", 25), ("cut_density", 25), ("caption", 20)):
        if not isinstance(b.get(k), int) or not 0 <= b[k] <= mx:
            die("%s: score_breakdown.%s=%r outside 0..%d" % (v["variant_id"], k, b.get(k), mx))
    if v["score"] != sum(b[k] for k in ("hook", "length", "cut_density", "caption")):
        die("%s: score %r != sum(score_breakdown)" % (v["variant_id"], v["score"]))
    if len(v["hashtags"]) > 5 or any(h.startswith("#") for h in v["hashtags"]):
        die("%s: hashtags must be <=5 and without #" % v["variant_id"])
    absolute(v["video_url"], v["variant_id"] + ".video_url")
    absolute(v["thumb_url"], v["variant_id"] + ".thumb_url")

if kind == "health":
    if d != {"status": "ok"}: die("expected {\"status\":\"ok\"}, got %r" % d)
    print("status ok")

elif kind == "track":
    if "error" in d: die("error body: %r" % d["error"])
    for k in ("track_id", "title", "duration_sec", "bpm", "audio_url", "waveform", "hooks"):
        if k not in d: die("track missing %r" % k)
    if arg and d["track_id"] != arg: die("track_id %r != %r" % (d["track_id"], arg))
    w = d["waveform"]
    if len(w) != 400: die("waveform has %d values, expected 400" % len(w))
    if any(not isinstance(x, (int, float)) or not 0 <= x <= 1 for x in w):
        die("waveform values outside [0,1]")
    hs = d["hooks"]
    if len(hs) != 3: die("expected 3 hooks, got %d" % len(hs))
    if [h["score"] for h in hs] != sorted([h["score"] for h in hs], reverse=True):
        die("hooks not sorted by score desc")
    if hs[0]["hook_id"] != "h1": die("first hook is %r, expected h1" % hs[0]["hook_id"])
    for h in hs:
        ln = h["end_sec"] - h["start_sec"]
        if not 8 - 0.011 <= ln <= 15 + 0.011: die("%s length %.2f s not in 8..15" % (h["hook_id"], ln))
    absolute(d["audio_url"], "audio_url")
    print("%s %r %.1fs bpm=%s hooks=%s" % (d["track_id"], d["title"], d["duration_sec"], d["bpm"],
          ",".join("%s:%d" % (h["hook_id"], h["score"]) for h in hs)))

elif kind == "job":
    if "error" in d and "job_id" not in d: die("error body: %r" % d["error"])
    for k in ("job_id", "track_id", "status", "progress", "done", "total", "variants", "error"):
        if k not in d: die("job missing %r" % k)
    if d["status"] not in ("queued", "running", "done", "failed"): die("bad status %r" % d["status"])
    for v in d["variants"]: variant(v)
    print("%s\t%s\t%s\t%s\t%s" % (d["job_id"], d["status"], d["done"], d["total"], d["error"] or ""))

elif kind == "results":
    if "error" in d: die("error body: %r" % d["error"])
    for k in ("track_id", "winner_variant_id", "variants", "summary", "explanation"):
        if k not in d: die("results missing %r" % k)
    vs = d["variants"]
    if len(vs) != 9: print("note: %d variants (contract expects 9)" % len(vs), file=sys.stderr)
    if not vs: die("no variants")
    for v in vs: variant(v)
    sc = [v["score"] for v in vs]
    if sc != sorted(sc, reverse=True): die("variants not sorted by score desc")
    if d["winner_variant_id"] != vs[0]["variant_id"]: die("winner is not the first variant")
    for k in ("variants_generated", "best_score", "avg_score", "generation_sec", "manual_hours_saved"):
        if k not in d["summary"]: die("summary missing %r" % k)
    if not d["explanation"]: die("empty explanation")
    print("%s\t%s\t%d variants, best=%d, gen=%ss" % (vs[0]["video_url"], d["winner_variant_id"],
          len(vs), sc[0], d["summary"]["generation_sec"]))

elif kind == "error":
    e = d.get("error") if isinstance(d, dict) else None
    if set(d) != {"error"} or not isinstance(e, dict): die("not an error body: %r" % d)
    if e.get("code") not in CODES: die("unknown error code %r" % e.get("code"))
    if arg and e["code"] != arg: die("code %r, expected %r" % (e["code"], arg))
    if not isinstance(e.get("message"), str) or not e["message"]: die("empty message")
    print("%s: %s" % (e["code"], e["message"]))

elif kind == "field":
    print(d.get(arg, ""))
'
check() { python3 -c "$PY_CHECK" "$@"; }

# req METHOD PATH [curl args...] -> sets CODE, body in $BODY, headers in $HDRS. CODE=000 on network error.
req() {
  local method="$1" path="$2"; shift 2
  : >"$BODY"; : >"$HDRS"
  CODE="$(curl -sS -X "$method" -o "$BODY" -D "$HDRS" -w '%{http_code}' --max-time 30 "$@" "$BASE$path" 2>"$TMP/curl.err")"
  if [ "$CODE" = "000" ] || [ -z "$CODE" ]; then
    CODE="000"
    info "curl: $(tr '\n' ' ' <"$TMP/curl.err")"
  fi
}

header() { grep -i "^$1:" "$HDRS" | tail -1 | cut -d: -f2- | tr -d '\r' | sed 's/^ *//'; }

# head_ok URL LABEL: HEAD a media URL, expect 200.
head_ok() {
  local url="$1" label="$2" code ctype
  : >"$TMP/head.txt"
  code="$(curl -sS -I -o "$TMP/head.txt" -w '%{http_code}' --max-time 30 "$url" 2>/dev/null)"
  ctype="$(grep -i '^content-type:' "$TMP/head.txt" | tr -d '\r' | cut -d: -f2- | sed 's/^ *//')"
  if [ "$code" = "200" ]; then pass "HEAD $label -> 200 ($ctype)"; else fail "HEAD $label -> $code ($url)"; fi
  case "$url" in
    "$BASE"/*) ;;
    *) info "media URL does not start with $BASE: check PUBLIC_BASE_URL on the server" ;;
  esac
}

# start_variants TRACK_ID -> sets JOB_ID / JOB_STATUS, or empty on failure
start_variants() {
  local tid="$1" out
  JOB_ID=""; JOB_STATUS=""
  req POST "/api/tracks/$tid/variants" -H "Content-Type: application/json" -H "Origin: $ORIGIN" -d '{}'
  if [ "$CODE" != "202" ]; then
    fail "POST /api/tracks/$tid/variants -> HTTP $CODE, expected 202 ($(check error "$BODY" 2>/dev/null || head -c 200 "$BODY"))"
    return
  fi
  if out="$(check job "$BODY")"; then
    IFS=$'\t' read -r JOB_ID JOB_STATUS _ _ _ <<<"$out"
    pass "POST /api/tracks/$tid/variants -> 202 job $JOB_ID status=$JOB_STATUS"
  else
    fail "POST /api/tracks/$tid/variants -> 202 but bad Job: $out"
  fi
}

# poll_job JOB_ID -> polls every 1 s until done/failed or JOB_TIMEOUT; sets JOB_STATUS
poll_job() {
  local jid="$1" start now el out status done total error
  start=$(date +%s)
  JOB_STATUS=""
  while :; do
    now=$(date +%s); el=$((now - start))
    req GET "/api/jobs/$jid" -H "Origin: $ORIGIN"
    if [ "$CODE" != "200" ]; then
      fail "GET /api/jobs/$jid -> HTTP $CODE ($(check error "$BODY" 2>/dev/null || head -c 200 "$BODY"))"
      return
    fi
    if ! out="$(check job "$BODY")"; then
      fail "GET /api/jobs/$jid bad Job: $out"
      return
    fi
    IFS=$'\t' read -r _ status done total error <<<"$out"
    printf '      [%4ss] %-8s %s/%s\n' "$el" "$status" "$done" "$total"
    case "$status" in
      done)   JOB_STATUS=done;   pass "job $jid done ($done/$total) in ${el}s"; return ;;
      failed) JOB_STATUS=failed; fail "job $jid failed after ${el}s: ${error:-no error message}"; return ;;
    esac
    if [ "$el" -ge "$JOB_TIMEOUT" ]; then
      fail "job $jid still '$status' ($done/$total) after ${JOB_TIMEOUT}s"
      return
    fi
    sleep 1
  done
}

# check_results TRACK_ID -> validate Results, HEAD the winner video
check_results() {
  local tid="$1" out url winner rest
  req GET "/api/tracks/$tid/results" -H "Origin: $ORIGIN"
  if [ "$CODE" != "200" ]; then
    fail "GET /api/tracks/$tid/results -> HTTP $CODE ($(check error "$BODY" 2>/dev/null || head -c 200 "$BODY"))"
    return
  fi
  if out="$(check results "$BODY")"; then
    IFS=$'\t' read -r url winner rest <<<"$out"
    pass "GET /api/tracks/$tid/results -> winner $winner, $rest"
    head_ok "$url" "winner video $winner"
  else
    fail "GET /api/tracks/$tid/results bad Results: $out"
  fi
}

echo "HOOKLAB smoke test against $BASE (origin $ORIGIN)"

# 1. health ---------------------------------------------------------------------------------
section "health"
req GET /api/health
if [ "$CODE" = "200" ] && out="$(check health "$BODY")"; then
  pass "GET /api/health -> 200 $out"
else
  fail "GET /api/health -> HTTP $CODE $(head -c 200 "$BODY")"
  if [ "$CODE" = "000" ]; then echo; echo "Server unreachable, stopping."; exit 1; fi
fi

# 2. CORS ------------------------------------------------------------------------------------
section "CORS ($ORIGIN)"
req OPTIONS /api/tracks -H "Origin: $ORIGIN" -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: content-type"
acao="$(header access-control-allow-origin)"
if [ "$CODE" = "200" ] && { [ "$acao" = "$ORIGIN" ] || [ "$acao" = "*" ]; }; then
  pass "preflight OPTIONS /api/tracks -> 200, allow-origin=$acao, methods=$(header access-control-allow-methods)"
else
  fail "preflight OPTIONS /api/tracks -> HTTP $CODE, allow-origin='$acao' (add $ORIGIN to CORS_ORIGINS / CORS_ORIGIN_REGEX)"
fi
req GET /api/health -H "Origin: $ORIGIN"
acao="$(header access-control-allow-origin)"
if [ "$acao" = "$ORIGIN" ] || [ "$acao" = "*" ]; then
  pass "GET with Origin -> allow-origin=$acao"
else
  fail "GET with Origin -> allow-origin='$acao'"
fi

# 3. demo track (cache) ------------------------------------------------------------------------
section "demo track (served from cache/demo)"
out=""
req GET /api/tracks/demo -H "Origin: $ORIGIN"
if [ "$CODE" = "200" ] && out="$(check track "$BODY" demo)"; then
  pass "GET /api/tracks/demo -> $out"
  head_ok "$(check field "$BODY" audio_url)" "demo audio_url"
else
  fail "GET /api/tracks/demo -> HTTP $CODE: ${out:-$(head -c 200 "$BODY")} (is cache/demo frozen and committed?)"
fi

start_variants demo
if [ -n "$JOB_ID" ]; then
  if [ "$JOB_STATUS" = "done" ]; then
    pass "demo job returned already done"
  else
    fail "demo job returned '$JOB_STATUS', expected done straight from cache; polling anyway"
    poll_job "$JOB_ID"
  fi
fi
check_results demo

# 4. error shape -----------------------------------------------------------------------------
section "error shape"
for spec in "GET /api/tracks/t_000000" "GET /api/jobs/j_doesnotexist" "POST /api/tracks/t_000000/variants"; do
  read -r m p <<<"$spec"
  out=""
  if [ "$m" = POST ]; then
    req POST "$p" -H "Content-Type: application/json" -d '{}'
  else
    req GET "$p"
  fi
  if [ "$CODE" = "404" ] && out="$(check error "$BODY" NOT_FOUND)"; then
    pass "$spec -> 404 $out"
  else
    fail "$spec -> HTTP $CODE, expected 404 NOT_FOUND error body: ${out:-$(head -c 200 "$BODY")}"
  fi
done
out=""
req GET /api/tracks/t_000000/results
if { [ "$CODE" = "404" ] || [ "$CODE" = "409" ]; } && out="$(check error "$BODY")"; then
  pass "GET /api/tracks/t_000000/results -> $CODE $out"
else
  fail "GET /api/tracks/t_000000/results -> HTTP $CODE, expected an error body: ${out:-$(head -c 200 "$BODY")}"
fi

# 5. live upload (optional) ------------------------------------------------------------------
if [ -n "$AUDIO" ]; then
  section "live pipeline with $(basename "$AUDIO")"
  t0=$(date +%s)
  : >"$BODY"; : >"$HDRS"
  CODE="$(curl -sS -o "$BODY" -D "$HDRS" -w '%{http_code}' --max-time "$UPLOAD_TIMEOUT" \
    -H "Origin: $ORIGIN" \
    -F "file=@$AUDIO" \
    --form-string "title=Smoke test" \
    --form-string "notes=test smoke, fără versuri" \
    "$BASE/api/tracks" 2>"$TMP/curl.err")" || CODE="${CODE:-000}"
  el=$(( $(date +%s) - t0 ))
  TID=""; out=""
  if [ "$CODE" = "200" ] && out="$(check track "$BODY")"; then
    TID="${out%% *}"
    pass "POST /api/tracks -> 200 in ${el}s: $out"
    [ "$TID" = "demo" ] && info "upload returned the demo track: DEMO_MODE=cache is ON"
    head_ok "$(check field "$BODY" audio_url)" "uploaded audio_url"
  else
    fail "POST /api/tracks -> HTTP $CODE in ${el}s: ${out:-$(head -c 300 "$BODY")} $(tr '\n' ' ' <"$TMP/curl.err")"
  fi

  if [ -n "$TID" ]; then
    out=""
    req GET "/api/tracks/$TID" -H "Origin: $ORIGIN"
    if [ "$CODE" = "200" ] && out="$(check track "$BODY" "$TID")"; then
      pass "GET /api/tracks/$TID -> 200"
    else
      fail "GET /api/tracks/$TID -> HTTP $CODE ${out:-}"
    fi
    start_variants "$TID"
    if [ -n "$JOB_ID" ]; then
      if [ "$JOB_STATUS" = "done" ]; then
        pass "job $JOB_ID returned already done"
      else
        poll_job "$JOB_ID"
      fi
      [ "$JOB_STATUS" = "done" ] && check_results "$TID"
    fi
  fi
fi

# summary ---------------------------------------------------------------------------------------
echo
echo "== $PASSES passed, $FAILS failed"
[ "$FAILS" -eq 0 ]
