import json
import pathlib
import sys

gap = int(sys.argv[1])

def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)

def nonempty(v):
    return isinstance(v, str) and v != ""

by_user = {}
skipped = 0
for ev in json.loads(pathlib.Path("events.json").read_text()):
    if isinstance(ev, dict) and nonempty(ev.get("user")) and is_int(ev.get("t")) and nonempty(ev.get("page")):
        by_user.setdefault(ev["user"], []).append(ev)
    else:
        skipped += 1

result = {}
best = None
total = 0
for user in sorted(by_user):
    sessions = []
    for ev in sorted(by_user[user], key=lambda e: e["t"]):
        if sessions and ev["t"] - sessions[-1]["end"] <= gap:
            s = sessions[-1]
            s["end"] = ev["t"]
            s["count"] += 1
            if ev["page"] not in s["pages"]:
                s["pages"].append(ev["page"])
        else:
            sessions.append({"start": ev["t"], "end": ev["t"], "count": 1, "pages": [ev["page"]]})
    for s in sessions:
        dur = s["end"] - s["start"]
        if best is None or dur > best[2]:
            best = (user, s["start"], dur)
    total += len(sessions)
    result[user] = sessions

pathlib.Path("sessions.json").write_text(json.dumps(result, separators=(",", ":")) + "\n")
print(f"sessions={total}")
print("longest=none" if best is None else f"longest={best[0]} {best[1]} {best[2]}")
print(f"skipped={skipped}")
