"""Genera las tarjetas de actividad y lenguajes del perfil."""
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
    return res["data"]

KINDS = [("Commits", "totalCommitContributions"), ("Issues", "totalIssueContributions"),
         ("Pull requests", "totalPullRequestContributions"),
         ("Code review", "totalPullRequestReviewContributions")]

def fetch():
    info = gql("""query($u:String!){user(login:$u){
      contributionsCollection{contributionYears}
      repositories(privacy:PUBLIC,ownerAffiliations:OWNER,isFork:false){totalCount}}}""", u=USER)["user"]
    days, kinds = {}, {key: 0 for _, key in KINDS}
    for year in info["contributionsCollection"]["contributionYears"]:
        col = gql("""query($u:String!,$f:DateTime!,$t:DateTime!){user(login:$u){
          contributionsCollection(from:$f,to:$t){""" + " ".join(kinds) + """
          contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}""",
          u=USER, f=f"{year}-01-01T00:00:00Z",
          t=f"{year}-12-31T23:59:59Z")["user"]["contributionsCollection"]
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

# Repos de otras cuentas en los que participé
EXTRA = ["1devLion/muebleria_hermanos_jota"]

def fetch_languages():
    fields = "nameWithOwner languages(first:20){edges{size node{name color}}}"
    extra = " ".join(
        f'x{i}: repository(owner:"{r.split("/")[0]}", name:"{r.split("/")[1]}"){{{fields}}}'
        for i, r in enumerate(EXTRA))
    data = gql(f"""query($u:String!){{ {extra} user(login:$u){{
      repositories(first:100,privacy:PUBLIC,ownerAffiliations:OWNER,isFork:false){{nodes{{{fields}}}}}
      repositoriesContributedTo(first:50,includeUserRepositories:false,
        contributionTypes:[COMMIT,PULL_REQUEST]){{nodes{{{fields}}}}}}}}}""", u=USER)
    user = data.pop("user")
    repos = (user["repositories"]["nodes"] + user["repositoriesContributedTo"]["nodes"]
             + list(data.values()))
    result = {}
    for repo in repos:
        if repo and repo["nameWithOwner"].lower() != f"{USER}/{USER}".lower():
            result[repo["nameWithOwner"]] = {
                e["node"]["name"]: (e["size"], e["node"]["color"] or "#8B949E")
                for e in repo["languages"]["edges"]}
    return result

def render_languages(repos):
    """Cada repositorio pesa lo mismo, así los notebooks no tapan al resto."""
    share, colors = {}, {}
    for langs in repos.values():
        total = sum(size for size, _ in langs.values())
        for name, (size, color) in langs.items():
            share[name] = share.get(name, 0) + size / total
            colors[name] = color
    top = sorted(share.items(), key=lambda item: -item[1])[:8]
    whole = sum(value for _, value in top) or 1
    height = 100 + 28 * ((len(top) + 1) // 2)
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="700" height="{height}" viewBox="0 0 700 {height}" font-family="Segoe UI,Arial,sans-serif">',
           f'<rect x="1" y="1" width="698" height="{height-2}" rx="12" fill="#0D1117" stroke="#30363D"/>',
           text(350, 34, "Lenguajes más usados", 16, "#58A6FF", weight=600)]
    x = 30
    for name, value in top:
        width = 640 * value / whole
        svg.append(f'<rect x="{x:.1f}" y="52" width="{width:.1f}" height="12" fill="{colors[name]}"/>')
        x += width
    for i, (name, value) in enumerate(top):
        cx, cy = 40 + (i % 2) * 330, 92 + (i // 2) * 28
        svg.append(f'<circle cx="{cx}" cy="{cy-5}" r="6" fill="{colors[name]}"/>')
        svg.append(text(cx + 16, cy, f"{name} {100 * value / whole:.1f}%", 14, "#E6EDF3", "start"))
    return "".join(svg) + "</svg>"

if __name__ == "__main__":
    svg = render(*fetch())
    with open("assets/historial.svg", "w", encoding="utf-8") as f:
        f.write(svg)
    with open("assets/lenguajes.svg", "w", encoding="utf-8") as f:
        f.write(render_languages(fetch_languages()))
