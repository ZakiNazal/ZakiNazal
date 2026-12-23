"""Redraws assets/stats.svg with the current contribution count.

Run daily by .github/workflows/stats.yml. Needs the gh command and GH_TOKEN.
"""
import json, os, re, subprocess

USER = "ZakiNazal"
LIVE = "6"  # live apps and sites: change this when you ship another one
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BG, CREAM, DIM, ACCENT = "#0d0d14", "#f4ecd8", "#8a8597", "#4fa8ff"

FONT = {
"A":".###.#...##...#######...##...##...#","B":"####.#...##...#####.#...##...#####.",
"C":".###.#...##....#....#....#...#.###.","D":"####.#...##...##...##...##...#####.",
"E":"######....#....####.#....#....#####","F":"######....#....####.#....#....#....",
"G":".###.#...##....#.####...##...#.####","H":"#...##...##...#######...##...##...#",
"I":".###...#....#....#....#....#...###.","J":"..###...#....#....#....#.#..#..##..",
"K":"#...##..#.#.#..##...#.#..#..#.#...#","L":"#....#....#....#....#....#....#####",
"M":"#...###.###.#.##.#.##...##...##...#","N":"#...##...###..##.#.##..###...##...#",
"O":".###.#...##...##...##...##...#.###.","P":"####.#...##...#####.#....#....#....",
"Q":".###.#...##...##...##.#.##..#..##.#","R":"####.#...##...#####.#.#..#..#.#...#",
"S":".#####....#.....###.....#....#####.","T":"#####..#....#....#....#....#....#..",
"U":"#...##...##...##...##...##...#.###.","V":"#...##...##...##...##...#.#.#...#..",
"W":"#...##...##...##.#.##.#.##.#.#.#.#.","X":"#...##...#.#.#...#...#.#.#...##...#",
"Y":"#...##...#.#.#...#....#....#....#..","Z":"#####....#...#...#...#...#....#####",
" ":"."*35, "/":"....#...#....#...#....#...#...#....",
"·":"."*15+"..#.."+"."*15, ".":"."*30+"..#..", "-":"."*15+".###."+"."*15,
"_":"."*30+"#####",
"0":".###.#...##..###.#.###..##...#.###.","1":"..#...##....#....#....#....#...###.",
"2":".###.#...#....#...#...#...#...#####","3":"####.....#....#.###.....#....#####.",
"4":"...#...##..#.#.#..#.#####...#....#.","5":"######....####.....#....##...#.###.",
"6":".###.#....#....####.#...##...#.###.","7":"#####....#...#...#...#....#....#...",
"8":".###.#...##...#.###.#...##...#.###.","9":".###.#...##...#.####....#....#.###.",
"+":"......#....#..#####..#....#........",
"%":"##...##..#...#...#...#...#..##...##","!":"..#....#....#....#....#.........#..",
":":"......#....#.........#....#........","↑":"..#...###.#.#.#..#....#....#....#..","&":".##..#..#..##...##.##..#.#..#..##.#", ">":".#.....#.....#.....#...#...#...#...",
}


def text(s, x, y, px, color, extra=""):
    """Pixel text. Each glyph is 5x7 cells, advance 6 cells."""
    out = []
    for i, ch in enumerate(s):
        g = FONT[ch]
        assert len(g) == 35, ch
        for k, c in enumerate(g):
            if c == "#":
                cx, cy = k % 5, k // 5
                out.append(f'<rect x="{x + (i*6+cx)*px}" y="{y + cy*px}" width="{px}" height="{px}"/>')
    return f'<g fill="{color}" {extra}>' + "".join(out) + "</g>"


def text_width(s, px):
    return (len(s) * 6 - 1) * px


def draw(count):
    W, H = 680 + 36 * max(0, len(str(count)) - 3), 90  # one more digit is 36px wider
    big = 6
    steps_ = [0, 0.08, 0.21, 0.39, 0.58, 0.74, 0.87, 0.95, 0.99, 1.0]
    frames = [f"{round(count*s):03d}" for s in steps_]
    n = len(frames)
    css, out = [], []
    for i, f in enumerate(frames):
        a, b = i * 100 / n, (i + 1) * 100 / n
        if i == n - 1:
            k = f"0%,{a-0.01:.2f}%{{opacity:0}}{a:.2f}%,100%{{opacity:1}}"
        elif i == 0:
            k = f"0%,{b-0.01:.2f}%{{opacity:1}}{b:.2f}%,100%{{opacity:0}}"
        else:
            k = f"0%,{a-0.01:.2f}%{{opacity:0}}{a:.2f}%,{b-0.01:.2f}%{{opacity:1}}{b:.2f}%,100%{{opacity:0}}"
        css.append(f"@keyframes n{i}{{{k}}}")
        out.append(text(f, 24, 14 + 12, big, ACCENT if i == n - 1 else CREAM,
                        f'style="animation:n{i} 1.6s 1 forwards;animation-timing-function:steps(1)"'))
    nw = text_width(frames[-1], big)
    lx = nw + 28 + 24
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" shape-rendering="crispEdges">',
             "<style>" + "".join(css) + "</style>",
             f'<rect x="4" y="0" width="{W-8}" height="{H}" fill="{BG}"/><rect x="0" y="4" width="{W}" height="{H-8}" fill="{BG}"/>'] + out
    parts.append(text("CONTRIBUTIONS", lx, 30, 3, CREAM))
    parts.append(text("LAST 12 MONTHS", lx, 56, 2, DIM))
    sx = lx + text_width("CONTRIBUTIONS", 3) + 70
    parts.append(f'<rect x="{sx-30}" y="22" width="2" height="48" fill="#3a3a4d"/>')
    parts.append(text(LIVE, sx, 26, big, CREAM))
    parts.append(text("LIVE", sx + text_width(LIVE, big) + 20, 30, 3, CREAM))
    parts.append(text("APPS & SITES", sx + text_width(LIVE, big) + 20, 56, 2, DIM))
    parts.append("</svg>")
    return "".join(parts)


def contributions():
    query = 'query($u:String!){user(login:$u){contributionsCollection{contributionCalendar{totalContributions}}}}'
    raw = subprocess.run(["gh", "api", "graphql", "-f", "query=" + query, "-f", "u=" + USER], check=True, capture_output=True, text=True).stdout
    return int(json.loads(raw)["data"]["user"]["contributionsCollection"]["contributionCalendar"]["totalContributions"])


def save(path, s):
    with open(os.path.join(ROOT, path), "w", encoding="utf-8", newline="\n") as f:
        f.write(s)


if __name__ == "__main__":
    n = contributions()
    save("assets/stats.svg", draw(n))
    readme = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    save("README.md", re.sub(r'alt="[^"]*contributions in the last 12 months[^"]*"', f'alt="{n} contributions in the last 12 months · {LIVE} live apps and sites"', readme))
    print(n, "contributions")
