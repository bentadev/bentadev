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

KINDS = [("Commits", "totalCommitContributions"), ("Issues", "totalIssueContributions"),
         ("Pull requests", "totalPullRequestContributions"),
         ("Code review", "totalPullRequestReviewContributions")]

def fetch():
    info = gql("""query($u:String!){user(login:$u){
      contributionsCollection{contributionYears}
      repositories(privacy:PUBLIC,ownerAffiliations:OWNER,isFork:false){totalCount}}}""", u=USER)
    days, kinds = {}, {key: 0 for _, key in KINDS}
    for year in info["contributionsCollection"]["contributionYears"]:
        col = gql("""query($u:String!,$f:DateTime!,$t:DateTime!){user(login:$u){
          contributionsCollection(from:$f,to:$t){""" + " ".join(kinds) + """
          contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}""",
          u=USER, f=f"{year}-01-01T00:00:00Z", t=f"{year}-12-31T23:59:59Z")["contributionsCollection"]
        for key in kinds:
            kinds[key] += col[key]
        for week in col["contributionCalendar"]["weeks"]:
            for d in week["contributionDays"]:
                days[d["date"]] = d["contributionCount"]
    return days, kinds, info["repositories"]["totalCount"]

def text(x, y, value, size=13, color="#8B949E", anchor="middle", weight=400):
    return (f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" '
            f'font-weight="{weight}" fill="{color}">{value}</text>')

def line(x1, y1, x2, y2, width=2):
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#3FB950" '
            f'stroke-width="{width}" stroke-linecap="round"/>')

def render(days, kinds, repos):
    years, best, run, prev = {}, 0, 0, None
    for key in sorted(days):
        day, n = date.fromisoformat(key), days[key]
        years[day.year] = years.get(day.year, 0) + n
        run = (run + 1 if prev == day - timedelta(1) else 1) if n else 0
        prev, best = day, max(best, run)
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="700" height="390" viewBox="0 0 700 390" font-family="Segoe UI,Arial,sans-serif">',
           '<rect x="1" y="1" width="698" height="388" rx="12" fill="#0D1117" stroke="#30363D"/>',
           text(350, 34, "Actividad en GitHub desde el inicio", 16, "#E6EDF3", weight=600)]
    totals = [(sum(days.values()), "contribuciones"), (kinds["totalCommitContributions"], "commits"),
              (kinds["totalPullRequestContributions"], "pull requests"),
              (best, "días de racha máxima"), (repos, "repositorios")]
    for i, (value, label) in enumerate(totals):
        x = 80 + i * 135
        svg += [text(x, 80, value, 28, "#58A6FF", weight=700), text(x, 102, label, 12)]
    # Cruz de actividad: cada brazo crece según el porcentaje de ese tipo
    cx, cy, size = 180, 252, 75
    total = sum(kinds.values()) or 1
    arms = {"totalCommitContributions": (-1, 0), "totalIssueContributions": (1, 0),
            "totalPullRequestContributions": (0, 1), "totalPullRequestReviewContributions": (0, -1)}
    svg += [line(cx - size, cy, cx + size, cy), line(cx, cy - size, cx, cy + size)]
    points = []
    for name, key in KINDS:
        dx, dy = arms[key]
        share = kinds[key] / total
        points.append(f"{cx + dx * size * share},{cy + dy * size * share}")
        x, y = cx + dx * (size + 45), cy + dy * (size + 25)
        svg += [text(x, y, f"{round(share * 100)}%", 12, "#E6EDF3"), text(x, y + 15, name, 12)]
    order = [points[0], points[3], points[1], points[2]]  # izq, arriba, der, abajo
    svg.append(f'<polygon points="{" ".join(order)}" fill="#3FB950" fill-opacity=".45" '
               'stroke="#3FB950" stroke-width="7" stroke-linejoin="round"/>')
    shown = sorted(years.items())[-6:]
    top = max([v for _, v in shown] + [1])
    svg.append(text(380, 150, "Contribuciones por año", 13, "#E6EDF3", "start", 600))
    for i, (year, value) in enumerate(shown):
        y = 170 + i * 30
        width = max(4, round(220 * value / top))
        svg += [text(380, y + 13, year, 13, "#E6EDF3", "start"),
                f'<rect x="425" y="{y}" width="{width}" height="16" rx="4" fill="#2F81F7"/>',
                text(435 + width, y + 13, value, 13, anchor="start")]
    return "".join(svg) + "</svg>"

if __name__ == "__main__":
    svg = render(*fetch())
    with open("assets/historial.svg", "w", encoding="utf-8") as f:
        f.write(svg)
