"""Genera assets/historial.svg con la actividad de GitHub desde el primer año."""
import json, os, urllib.request
from datetime import date, timedelta

USER = os.environ.get("GH_USER", "bentadev")

def gql(query, **variables):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {os.environ['GH_TOKEN']}"},
    )
    res = json.load(urllib.request.urlopen(req))
    if "errors" in res:
        raise SystemExit(res["errors"])  # si falla, se conserva la imagen anterior
    return res["data"]["user"]

def fetch():
    info = gql("""query($u:String!){user(login:$u){
      contributionsCollection{contributionYears}
      repositories(privacy:PUBLIC,ownerAffiliations:OWNER,isFork:false){totalCount}}}""", u=USER)
    days = {}
    for year in info["contributionsCollection"]["contributionYears"]:
        cal = gql("""query($u:String!,$f:DateTime!,$t:DateTime!){user(login:$u){
          contributionsCollection(from:$f,to:$t){contributionCalendar{
          weeks{contributionDays{date contributionCount}}}}}}""",
          u=USER, f=f"{year}-01-01T00:00:00Z", t=f"{year}-12-31T23:59:59Z")
        for week in cal["contributionsCollection"]["contributionCalendar"]["weeks"]:
            for d in week["contributionDays"]:
                days[d["date"]] = d["contributionCount"]
    return days, info["repositories"]["totalCount"]

def render(days, repos):
    years, best, run, prev = {}, 0, 0, None
    for key in sorted(days):
        day, n = date.fromisoformat(key), days[key]
        years[day.year] = years.get(day.year, 0) + n
        run = (run + 1 if prev == day - timedelta(1) else 1) if n else 0
        prev, best = day, max(best, run)
    stats = [(sum(days.values()), "contribuciones históricas"),
             (best, "días de racha máxima"), (repos, "repositorios públicos")]
    shown = sorted(years.items())[-6:]
    top = max([v for _, v in shown] + [1])
    height = 150 + 28 * len(shown)
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="700" height="{height}" viewBox="0 0 700 {height}" font-family="Segoe UI,Arial,sans-serif">',
           f'<rect x="1" y="1" width="698" height="{height-2}" rx="12" fill="#0D1117" stroke="#30363D"/>']
    for i, (value, label) in enumerate(stats):
        x = 120 + i * 230
        svg.append(f'<text x="{x}" y="55" text-anchor="middle" font-size="32" font-weight="700" fill="#58A6FF">{value}</text>'
                   f'<text x="{x}" y="80" text-anchor="middle" font-size="13" fill="#8B949E">{label}</text>')
    for i, (year, value) in enumerate(shown):
        y = 120 + i * 28
        width = max(4, round(500 * value / top))
        svg.append(f'<text x="30" y="{y+13}" font-size="14" fill="#E6EDF3">{year}</text>'
                   f'<rect x="90" y="{y}" width="{width}" height="16" rx="4" fill="#2F81F7"/>'
                   f'<text x="{100+width}" y="{y+13}" font-size="13" fill="#8B949E">{value}</text>')
    return "".join(svg) + "</svg>"

if __name__ == "__main__":
    svg = render(*fetch())
    with open("assets/historial.svg", "w", encoding="utf-8") as f:
        f.write(svg)
