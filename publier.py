# Robot : publie au plus UN Reel par passage, quand sa date est arrivée.
import json, os, sys, time, urllib.request, urllib.parse, urllib.error
from datetime import datetime, timezone, timedelta
C = json.load(open("compte.json", encoding="utf-8"))      # compte choisi dans la cellule 1
API = os.environ.get("IG_API", C["api"])
TOKEN = os.environ["IG_TOKEN"].strip()
PAUSE = float(os.environ.get("PAUSE", "20"))

def ig(chemin, methode="GET", **p):
    url, data = f"{API}/{chemin}", urllib.parse.urlencode(p)
    if methode == "GET": url, data = url + "?" + data, None
    else: data = data.encode()
    q = urllib.request.Request(url, data=data, method=methode, headers={"Authorization": "Bearer " + TOKEN})
    try: return json.load(urllib.request.urlopen(q, timeout=120))
    except urllib.error.HTTPError as e: sys.exit(f"ERREUR Instagram {e.code} sur {chemin} : {e.read().decode()[:600]}")

def sauver(): json.dump(P, open("planning.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

P = json.load(open("planning.json", encoding="utf-8"))
now = datetime.now(timezone.utc)
dates = [datetime.fromisoformat(v["publie_le"]) for v in P if v.get("publie_le")]
dus = sorted((v for v in P if not v.get("publie_le") and datetime.fromisoformat(v["date"]) <= now), key=lambda v: v["date"])
if not dus: print("Rien à publier maintenant."); sys.exit()
if dates and not dus[0].get("force") and now - max(dates) < timedelta(hours=2): print("Un Reel est déjà sorti il y a moins de 20 h : j'attends."); sys.exit()
v = dus[0]; print("À publier :", v["titre"])

uid = C["id"]
# sécurité anti-doublon : déjà en ligne ?
for m in ig(f"{uid}/media", fields="id,caption,permalink", limit=50).get("data", []):
    if (m.get("caption") or "").strip()[:80] == v["legende"].strip()[:80]:
        v["publie_le"], v["lien"] = now.isoformat(), m.get("permalink", ""); sauver(); print("Déjà en ligne, je le note."); sys.exit()

p = dict(media_type="REELS", video_url=v["video_url"], caption=v["legende"], share_to_feed="true")
if v.get("cover_url"): p["cover_url"] = v["cover_url"]
if v.get("ia"): p["is_ai_generated"] = "true"
cid = ig(f"{uid}/media", "POST", **p)["id"]
for _ in range(45):
    time.sleep(PAUSE); s = ig(cid, fields="status_code,status")
    if s["status_code"] == "FINISHED": break
    if s["status_code"] in ("ERROR", "EXPIRED"): sys.exit(f"Instagram refuse la vidéo : {s}")
else: sys.exit("Instagram met trop de temps, nouvel essai au prochain passage.")
mid = ig(f"{uid}/media_publish", "POST", creation_id=cid)["id"]
v["publie_le"], v["media_id"] = datetime.now(timezone.utc).isoformat(), mid; sauver()
print("PUBLIÉ sur @" + C["username"])
