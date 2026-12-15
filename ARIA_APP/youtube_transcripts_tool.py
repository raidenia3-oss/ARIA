import urllib.request
import json
import sys
import os
import re

ANDROID_UA = "com.google.android.youtube/20.09.37 (Linux; U; Android 14) gzip"

def http_post(url, body, headers):
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))

def get_json(url, headers=None):
    req = urllib.request.Request(url, headers=headers or {"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))

def player_request(vid):
    body = {
        "context": {
            "client": {
                "clientName": "ANDROID",
                "clientVersion": "20.09.37",
                "androidSdkVersion": 34,
                "hl": "es",
                "gl": "US",
            }
        },
        "videoId": vid,
    }
    headers = {
        "Content-Type": "application/json",
        "Origin": "https://www.youtube.com",
        "User-Agent": ANDROID_UA,
    }
    url = "https://www.youtube.com/youtubei/v1/player?prettyPrint=false"
    return http_post(url, body, headers)

def pick_track(caps):
    for t in caps:
        if t.get("kind") != "asr":
            return t
    return caps[0] if caps else None

def fetch_track_json3(base):
    if "fmt=" in base:
        base = re.sub(r"fmt=[^&]*", "fmt=json3", base)
    else:
        base = base + "&fmt=json3"
    url = base.replace("\\u0026", "&")
    return get_json(url, headers={"User-Agent": "Mozilla/5.0", "Referer": "https://www.youtube.com"})

def build_segments(events):
    segs = []
    for ev in events:
        tstart = ev.get("tStartMs", 0) / 1000.0
        dur = ev.get("dDurationMs", 0) / 1000.0
        parts = [s.get("utf8", "") for s in ev.get("segs", []) if s.get("utf8")]
        text = "".join(parts).strip()
        if not text:
            continue
        segs.append({"start": round(tstart, 3), "duration": round(dur, 3), "text": text})
    return segs

def fetch_transcript(vid):
    resp = player_request(vid)
    status = resp.get("playabilityStatus", {}).get("status")
    if status != "OK":
        return {"success": False, "reason": status, "playability": status}
    caps = resp.get("captions", {}).get("playerCaptionsTracklistRenderer", {}).get("captionTracks", [])
    if not caps:
        return {"success": False, "reason": "captions_disabled"}
    track = pick_track(caps)
    base = track["baseUrl"]
    data = fetch_track_json3(base)
    events = data.get("events", [])
    segs = build_segments(events)
    return {
        "success": True,
        "video_id": vid,
        "language": track.get("languageCode", ""),
        "auto_generated": track.get("kind") == "asr",
        "segment_count": len(segs),
        "segments": segs,
    }

def main():
    if len(sys.argv) < 3:
        print("usage: youtube_transcripts_tool.py OUTDIR VID [VID...]")
        sys.exit(1)
    outdir = sys.argv[1]
    vids = sys.argv[2:]
    os.makedirs(outdir, exist_ok=True)
    summary = {}
    for vid in vids:
        try:
            r = fetch_transcript(vid)
        except Exception as e:
            r = {"success": False, "error": str(e)}
        print(vid, r.get("success"), r.get("reason", r.get("segment_count", "")))
        summary[vid] = r
        if r.get("success"):
            path = os.path.join(outdir, vid + ".json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(r, f, ensure_ascii=False, indent=2)
    with open(os.path.join(outdir, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
