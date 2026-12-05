#!/usr/bin/env python3
"""Genera assets/github-stats.svg (lenguajes, repos recientes y contadores) con la paleta violeta.

Uso en GitHub Actions:  GITHUB_TOKEN=... python scripts/generate_stats.py Yerzyd
Prueba local sin red:   python scripts/generate_stats.py Yerzyd --demo   (datos FALSOS, solo para probar el diseño)
Si la consulta falla, el script termina con error y NO sobrescribe el SVG existente.
"""
import json, math, os, sys, urllib.request
from datetime import datetime, timezone

USER = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else "Yerzyd"
DEMO = "--demo" in sys.argv
OUT = os.path.join(os.path.dirname(__file__), "..", "assets", "github-stats.svg")

PANEL, EDGE, TXT, MUT = "#1B1342", "#3B2A7A", "#EDE9FE", "#A89CC8"
PINK = "#E879F9"
COLORS = ["#7C3AED", "#C084FC", "#E879F9", "#A78BFA", "#7DD3FC", "#FB923C"]
SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
FONT = "ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"

QUERY = """
query($login:String!){
  user(login:$login){
    followers{totalCount}
    repositories(first:100, ownerAffiliations:OWNER, isFork:false, privacy:PUBLIC, orderBy:{field:PUSHED_AT, direction:DESC}){
      totalCount
      nodes{
        name pushedAt stargazerCount
        languages(first:8, orderBy:{field:SIZE, direction:DESC}){ edges{ size node{ name } } }
      }
    }
    contributionsCollection{ contributionCalendar{ totalContributions } }
  }
}
"""

def fetch():
    token = os.environ.get("GITHUB_TOKEN", "")
    if not token:
        raise SystemExit("Falta GITHUB_TOKEN")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": USER}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json", "User-Agent": "perfil-stats"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if "errors" in data or not data.get("data", {}).get("user"):
        raise SystemExit(f"Error de la API: {data.get('errors')}")
    return data["data"]["user"]

def demo():
    now = datetime.now(timezone.utc).isoformat()
    def repo(n, langs): return {"name": n, "pushedAt": now, "stargazerCount": 0,
                                "languages": {"edges": [{"size": s, "node": {"name": l}} for l, s in langs]}}
    return {"followers": {"totalCount": 0},
            "repositories": {"totalCount": 6, "nodes": [
                repo("geo-ide", [("TypeScript", 9000), ("HTML", 3000)]),
                repo("geo-import-raster", [("Python", 5000)]),
                repo("geo-sait", [("TypeScript", 4000), ("HTML", 2500)]),
                repo("geo-hidro", [("Python", 3000), ("Shell", 400)]),
                repo("geo-planimetria", [("HTML", 3500), ("JavaScript", 1200)])]},
            "contributionsCollection": {"contributionCalendar": {"totalContributions": 0}}}

def ago(iso):
    d = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    s = (datetime.now(timezone.utc) - d).total_seconds()
    if s < 3600: return f"hace {max(1,int(s//60))} min"
    if s < 86400: return f"hace {int(s//3600)} h"
    if s < 86400 * 60: return f"hace {int(s//86400)} d"
    return f"hace {int(s//(86400*30))} meses"

def build(u):
    repos = u["repositories"]["nodes"]
    langs = {}
    for r in repos:
        for e in r["languages"]["edges"]:
            langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]
    tot = sum(langs.values()) or 1
    top = sorted(langs.items(), key=lambda x: -x[1])[:5]
    rest = tot - sum(v for _, v in top)
    if rest > 0: top.append(("Otros", rest))
    stars = sum(r["stargazerCount"] for r in repos)
    kpis = [(str(u["repositories"]["totalCount"]), "repos públicos"),
            (str(u["contributionsCollection"]["contributionCalendar"]["totalContributions"]), "contribuciones (año)"),
            (str(stars), "estrellas"), (str(u["followers"]["totalCount"]), "seguidores")]
    recent = [(r["name"], ago(r["pushedAt"])) for r in repos[:5]]
    updated = datetime.now(timezone.utc).strftime("%d/%m/%Y %H:%M UTC")

    W, H = 1100, 380
    P = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="Estadísticas de GitHub de {USER}">',
         '<defs><filter id="glow" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="3" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>',
         f'<rect width="{W}" height="{H}" rx="18" fill="{PANEL}" stroke="{EDGE}"/>',
         f'<text x="40" y="46" font-family="{SANS}" font-size="22" font-weight="700" fill="{TXT}">GitHub en vivo</text>',
         f'<text x="40" y="66" font-family="{SANS}" font-size="12" fill="{MUT}">Actualizado automáticamente · {updated}</text>']
    # contadores
    for i, (v, l) in enumerate(kpis):
        x = 40 + i * 250
        P.append(f'<g opacity="0"><animate attributeName="opacity" from="0" to="1" begin="{i*0.2}s" dur="0.6s" fill="freeze"/>'
                 f'<rect x="{x}" y="86" width="230" height="74" rx="14" fill="#241A55" stroke="{EDGE}"/>'
                 f'<text x="{x+20}" y="128" font-family="{SANS}" font-size="34" font-weight="800" fill="{COLORS[i%len(COLORS)]}">{v}</text>'
                 f'<text x="{x+20}" y="148" font-family="{SANS}" font-size="12" fill="{MUT}">{l}</text></g>')
    # dona de lenguajes
    cx, cy, r = 170, 270, 70; C = 2 * math.pi * r
    P.append(f'<g transform="translate({cx},{cy}) rotate(-90)">')
    acc = 0
    for i, (n, v) in enumerate(top):
        seg = max(C * v / tot - 3, 0.1); off = -C * acc / tot
        P.append(f'<circle r="{r}" fill="none" stroke="{COLORS[i%len(COLORS)]}" stroke-width="24" stroke-dasharray="0 {C:.1f}" stroke-dashoffset="{off:.1f}"><animate attributeName="stroke-dasharray" from="0 {C:.1f}" to="{seg:.1f} {C-seg:.1f}" begin="{0.5+i*0.3}s" dur="1s" fill="freeze"/></circle>')
        acc += v
    P.append('</g>')
    P.append(f'<text x="{cx}" y="{cy+5}" text-anchor="middle" font-family="{SANS}" font-size="13" fill="{MUT}">lenguajes</text>')
    for i, (n, v) in enumerate(top):
        y = 214 + i * 24
        P.append(f'<rect x="290" y="{y-10}" width="12" height="12" rx="3" fill="{COLORS[i%len(COLORS)]}"/>'
                 f'<text x="310" y="{y}" font-family="{SANS}" font-size="13" fill="{TXT}">{n} <tspan fill="{MUT}">{v*100/tot:.1f}%</tspan></text>')
    # repos recientes
    P.append(f'<text x="600" y="214" font-family="{SANS}" font-size="15" font-weight="700" fill="{TXT}">Actividad reciente</text>')
    for i, (n, a) in enumerate(recent):
        y = 244 + i * 26
        P.append(f'<g opacity="0"><animate attributeName="opacity" from="0" to="1" begin="{0.8+i*0.25}s" dur="0.5s" fill="freeze"/>'
                 f'<circle cx="610" cy="{y-4}" r="4" fill="{PINK}" filter="url(#glow)"/>'
                 f'<text x="626" y="{y}" font-family="{FONT}" font-size="13" fill="{TXT}">{n}</text>'
                 f'<text x="1060" y="{y}" text-anchor="end" font-family="{SANS}" font-size="12" fill="{MUT}">{a}</text></g>')
    P.append('</svg>')
    return "\n".join(P)

if __name__ == "__main__":
    svg = build(demo() if DEMO else fetch())
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(svg)
    print("SVG generado:", os.path.abspath(OUT))
