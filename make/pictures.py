"""Draw the two pictures of the README from the files of the package and the results.

    python make/pictures.py

Writes docs/names.svg (four made-up names, one after the other, light up the map) and docs/models.svg (the 20 models with the best scores).
"""
import html
import json
import pathlib
import sys

HOME = pathlib.Path(__file__).parents[1]
sys.path.insert(0, str(HOME / "src"))
from never_heard_of_you.guesser import HERE, Birthplaces  # noqa: E402
from readme import model_name, results  # noqa: E402

WIDE, TOP = 960, 84                    # width of both pictures, height of the line with the name
SHOWN, SECONDS = ("Giulia Ferrari", "Sakura Yamamoto", "Kwame Mensah", "Rafael dos Santos"), 3.5
START = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDE} %d" font-family="Georgia, \'Times New Roman\', serif" style="font-variant-numeric: lining-nums tabular-nums">\n'


def names():
    guesser, page = Birthplaces(), (HERE / "page.html").read_text(encoding="utf-8")
    land = json.loads(page.split('<script id="data" type="application/json">')[1].split("</script>")[0])["land"]
    f = WIDE / 360
    x, y = lambda lon: round((lon + 180) * f, 1), lambda lat: round(TOP + (80 - lat) * f, 1)
    tall = round(TOP + 138 * f)
    spots = [(k, x(p["lon"]), y(p["lat"])) for k, p in enumerate(guesser.places) if p["lon"] is not None]
    step = 100 / len(SHOWN)
    out = [START % tall, f"""<title>Made-up names are typed one after the other, and the places where the letters point to light up on a map of the world</title>
<style>
.name {{ opacity: 0; animation: turn {SECONDS * len(SHOWN)}s infinite; }} .first {{ opacity: 1; }}
@keyframes turn {{ 0% {{ opacity: 0; }} 3% {{ opacity: 1; }} {step - 2:.0f}% {{ opacity: 1; }} {step + 1:.0f}% {{ opacity: 0; }} 100% {{ opacity: 0; }} }}
@media (prefers-reduced-motion: reduce) {{ .name {{ animation: none; }} }}
</style>
<rect width="{WIDE}" height="{tall}" fill="#0b1220"/>
<path fill="#1a2438" d="{"".join("M" + " ".join(f"{x(ring[i])} {y(ring[i + 1])}" for i in range(0, len(ring), 2)) + "z" for ring in land)}"/>
<path stroke="#ffcf7a" stroke-opacity=".16" stroke-width="1.6" stroke-linecap="round" d="{"".join(f"M{a} {b}h0" for _, a, b in spots)}"/>
<rect x="20" y="18" width="460" height="50" rx="6" fill="#141d30" stroke="#35425e"/>
"""]
    for n, name in enumerate(SHOWN):
        odds = guesser.odds(name)
        top = odds[:-1].max()
        bright = [(a, b, (odds[k] / top) ** 0.5) for k, a, b in spots if odds[k] > 0.03 * top]
        out.append(f'<g class="name{" first" if not n else ""}" style="animation-delay: {n * SECONDS}s"><text x="36" y="53" font-size="29" font-weight="600" fill="#fff">{name}</text>\n')
        out += [f'<circle cx="{a}" cy="{b}" r="{14 * s:.1f}" fill="#ffaa3c" fill-opacity="{0.2 * s:.2f}"/><circle cx="{a}" cy="{b}" r="{0.8 + 1.9 * s:.1f}" fill="#ffcf7a" fill-opacity="{s:.2f}"/>\n' for a, b, s in bright]
        for row, (place, chance) in enumerate(guesser.best(name, 3)):
            at = tall - 78 + 26 * row
            out.append(f'<text x="22" y="{at}" font-size="18" fill="#f1ead9">{html.escape(place)}</text><text x="330" y="{at}" font-size="18" text-anchor="end" fill="#ffcf7a">{chance:.1%}</text>\n')
        out.append("</g>\n")
    return "".join(out) + "</svg>\n"


def bars(helm, many=20):
    """One bar for each model: what is left without luck, and behind it the part that the letters explain."""
    table, twins = helm["models"], helm["comparison"]["most different twins"]
    best = sorted(table, key=lambda m: -table[m]["score"])[:many]
    luck = [1 - table[m]["known"] / table[m]["score"] for m in best]
    left, right, row, head = 268, 812, 23, 74
    f, tall = (right - left) / table[best[0]]["score"], head + many * row + 16
    out = [START % tall, f"""<title>The {many} models with the best scores: the letters of the names explain between {min(luck):.0%} and {max(luck):.0%} of the score</title>
<rect width="{WIDE}" height="{tall}" rx="8" fill="#fffdf8"/>
<rect x="{left}" y="20" width="13" height="13" rx="3" fill="#b8480f"/><text x="{left + 20}" y="32" font-size="16" fill="#1d2433">left without luck</text>
<rect x="{left + 170}" y="20" width="13" height="13" rx="3" fill="#b4aea0"/><text x="{left + 190}" y="32" font-size="16" fill="#1d2433">the letters of the names explain this</text>
<text x="876" y="60" font-size="14" text-anchor="end" fill="#5b6475">right</text><text x="940" y="60" font-size="14" text-anchor="end" fill="#5b6475">left</text>
"""]
    for n, name in enumerate(best):
        score, known, y = table[name]["score"], table[name]["known"], head + n * row
        bold = ' font-weight="700"' if name in twins else ""
        out.append(f'<text x="{left - 10}" y="{y + 12}" font-size="15" text-anchor="end" fill="#1d2433"{bold}>{html.escape(model_name(name))}</text>'
                   f'<rect x="{left}" y="{y}" width="{known * f:.1f}" height="14" fill="#b8480f"/><rect x="{left + known * f + 2:.1f}" y="{y}" width="{(score - known) * f - 2:.1f}" height="14" rx="3" fill="#b4aea0"/>'
                   f'<text x="876" y="{y + 12}" font-size="15" text-anchor="end" fill="#1d2433"{bold}>{score:.1%}</text><text x="940" y="{y + 12}" font-size="15" text-anchor="end" fill="#1d2433"{bold}>{known:.1%}</text>\n')
    return "".join(out) + "</svg>\n"


if __name__ == "__main__":
    (HOME / "docs").mkdir(exist_ok=True)
    for name, text in (("names", names()), ("models", bars(results("helm")))):
        (HOME / "docs" / f"{name}.svg").write_text(text, encoding="utf-8", newline="\n")
        print(f"docs/{name}.svg: {len(text) / 1000:.0f} kB")
