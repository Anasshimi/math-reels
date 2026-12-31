# Robot Facebook : publie sur la Page UN Reel déjà sorti sur Instagram (2 h minimum entre deux).
import json, os, sys, time, struct, urllib.request, urllib.parse, urllib.error
from datetime import datetime, timezone, timedelta
G = os.environ.get("FB_API", "https://graph.facebook.com/v26.0"); U = os.environ.get("FB_UP", "https://rupload.facebook.com/video-upload/v26.0")
TOKEN = os.environ.get("FB_TOKEN", "").strip(); PAUSE = float(os.environ.get("PAUSE", "15"))
if not TOKEN or not os.path.exists("page.json"): print("Facebook n'est pas configuré."); sys.exit()
PAGE = json.load(open("page.json"))["id"]

def appel(url, methode="GET", entetes=None, **p):
    d = urllib.parse.urlencode(p)
    if methode == "GET": url, data = url + "?" + d, None
    else: data = d.encode()
    q = urllib.request.Request(url, data=data, method=methode, headers=entetes or {"Authorization": "Bearer " + TOKEN})
    try: return json.load(urllib.request.urlopen(q, timeout=300))
    except urllib.error.HTTPError as e: raise RuntimeError(f"ERREUR Facebook {e.code} : {e.read().decode()[:500]}")
def duree(f):
    b = open(f, "rb").read(200000); i = b.find(b"mvhd")
    if i < 0: return 0
    if b[i + 4] == 0: t, d = struct.unpack(">II", b[i + 16:i + 24])
    else: t, d = struct.unpack(">IQ", b[i + 24:i + 36])
    return d / t

P = json.load(open("planning.json", encoding="utf-8")); now = datetime.now(timezone.utc)
dates = [datetime.fromisoformat(v["fb_le"]) for v in P if v.get("fb_le")]
att = sorted((v for v in P if v.get("publie_le") and not v.get("fb_le") and v.get("fb_essais", 0) < 3), key=lambda v: v["publie_le"])
if not att: print("Rien à publier sur Facebook."); sys.exit()
att.sort(key=lambda v: (not v.get("force"), v["publie_le"]))
if dates and not att[0].get("force") and now - max(dates) < timedelta(minutes=25): print("Facebook : dernière publication il y a moins de 25 min, j'attends."); sys.exit()
v = att[0]; print("Facebook :", v["titre"])
texte = v["legende"].replace("(lien en bio)", "").replace("mathexce.com ", "https://mathexce.com ").replace("#reels", "#reels #mathexcellence")
if v.get("ia"): texte += "\n\nVoix générée avec l'IA."
def couverture(vid):
    try:
        img = open("v/" + v["cover_url"].rsplit("/", 1)[1], "rb").read(); b = "limite7391"
        corps = (f'--{b}\r\nContent-Disposition: form-data; name="is_preferred"\r\n\r\ntrue\r\n--{b}\r\nContent-Disposition: form-data; name="source"; filename="c.jpg"\r\nContent-Type: image/jpeg\r\n\r\n').encode() + img + f"\r\n--{b}--\r\n".encode()
        urllib.request.urlopen(urllib.request.Request(f"{G}/{vid}/thumbnails", data=corps, headers={"Authorization": "Bearer " + TOKEN, "Content-Type": "multipart/form-data; boundary=" + b}), timeout=120); print("Couverture Facebook : OK")
    except Exception as e: print("Couverture Facebook impossible :", e, getattr(e, "read", lambda: b"")()[:300])
def fin(vid):
    v["fb_le"], v["fb_id"] = datetime.now(timezone.utc).isoformat(), vid
    json.dump(P, open("planning.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1); print("PUBLIÉ sur la Page Facebook")
try:
    try:
        for r in appel(f"{G}/{PAGE}/video_reels", fields="id,description", limit=25).get("data", []):
            if (r.get("description") or "").strip()[:60] == texte.strip()[:60]: print("Déjà sur la Page, je le note."); fin(r["id"]); sys.exit()
    except RuntimeError as e: print("(vérification anti-doublon impossible)", e)
    s = duree("v/" + v["video_url"].rsplit("/", 1)[1]); print(f"Durée : {s:.0f} s")
    if s > 89:      # trop long pour un Reel de Page : vidéo classique
        vid = appel(f"{G}/{PAGE}/videos", "POST", file_url=v["video_url"], description=texte, title=v["titre"][:200])["id"]
    else:
        vid = appel(f"{G}/{PAGE}/video_reels", "POST", upload_phase="start")["video_id"]
        appel(f"{U}/{vid}", "POST", entetes={"Authorization": "OAuth " + TOKEN, "file_url": v["video_url"]})
        for _ in range(20):
            st = appel(f"{G}/{vid}", fields="status").get("status", {})
            if st.get("video_status") == "error" or st.get("uploading_phase", {}).get("status") == "error": raise RuntimeError(f"ERREUR Facebook, vidéo refusée : {st}")
            if st.get("uploading_phase", {}).get("status") == "complete": break
            time.sleep(PAUSE)
        appel(f"{G}/{PAGE}/video_reels", "POST", upload_phase="finish", video_id=vid, video_state="PUBLISHED", description=texte)
    fin(vid); couverture(vid)
except RuntimeError as e:
    v["fb_essais"] = v.get("fb_essais", 0) + 1
    json.dump(P, open("planning.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1); sys.exit(str(e))
