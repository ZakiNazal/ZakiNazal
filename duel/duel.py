"""Samurai vs bugs: a duel that visitors play from the profile README.

A move is a GitHub issue titled "duel: slash", "duel: heavy" or "duel: focus".
The workflow runs `duel.py play`, which plays every open move, then redraws
assets/duel.svg and the README block between the duel markers.

    python duel/duel.py play     play the open issues (needs gh and GH_REPO)
    python duel/duel.py render   redraw from duel/state.json
"""
import json, math, os, random, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATE = os.path.join(ROOT, "duel", "state.json")
README = os.path.join(ROOT, "README.md")
ASSETS = os.path.join(ROOT, "assets")
REPO = "ZakiNazal/ZakiNazal"
START, END = "<!-- duel:start -->", "<!-- duel:end -->"

BG, GRID, CREAM, DIM = "#0d0d14", "#16161f", "#f4ecd8", "#8a8597"
RED, ACCENT, GOLD, GREEN = "#e5484d", "#4fa8ff", "#e0a93b", "#3fb950"
MOVES = ("slash", "heavy", "focus")
MAX_HP = 100
BATCH = 30  # moves played in one run
BOSSES = [("NULL POINTER", "#9d5cff"), ("MERGE CONFLICT", "#e5484d"), ("MEMORY LEAK", "#3fb6a8"),
          ("RACE CONDITION", "#e0a93b"), ("OFF-BY-ONE", "#f06ba8")]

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


def sprite(rows, pal, ox, oy, px, extra=""):
    out = []
    for r, line in enumerate(rows):
        for c, ch in enumerate(line):
            if ch in pal:
                out.append(f'<rect x="{ox + c*px}" y="{oy + r*px}" width="{px}" height="{px}" fill="{pal[ch]}"/>')
    return f"<g {extra}>" + "".join(out) + "</g>"


def cells(pts, color, ox, oy, px, extra=""):
    out = "".join(f'<rect x="{ox + x*px}" y="{oy + y*px}" width="{px}" height="{px}"/>' for x, y in pts)
    return f'<g fill="{color}" {extra}>{out}</g>'


SAMURAI = [
    ".......KK.......",
    "......KHHK......",
    ".....KKHHKK.....",
    "....KHHHHHHK....",
    "...KHHHHHHHHK...",
    "...KWWWWWWWWK...",
    "...KSESSSSHHK.ww",
    "...KSSSSSSHHKw..",
    "....KSSSSSHK....",
    ".....KKSSKK.....",
    "...KKRRWWRRKK...",
    "..KRRRRWWRRRRK..",
    "..KRrRRRWRRrRK..",
    "..KRrRRRRRRrRK..",
    "..KKWWWWWWWWKK..",
    "..KGGGGGGGGGGK..",
    ".KGGgGGGGGGgGGK.",
    ".KGGgGGGGGGgGGK.",
    "KGGGgGGKKGGgGGGK",
    "KGGGGGK..KGGGGGK",
    ".KKKKK....KKKKK.",
    ".KSSK......KSSK.",
    "KKKKK......KKKKK",
]
SPAL = {"K": "#0a0a0f", "H": "#2b2340", "W": CREAM, "w": ACCENT, "S": "#e8b48a", "E": "#0a0a0f",
        "R": "#2f6fdb", "r": "#1b3f8a", "G": "#3b3f58", "g": "#262a3d"}
BLADE, HILT, GUARD, SKIN, SLEEVE = "#dfe6ef", "#e0a93b", "#0a0a0f", "#e8b48a", "#2f6fdb"


def sword_pose(a):
    """Arm and katana for a blade angle in degrees (0 = right, 90 = up, 180 = left)."""
    t = math.radians(a)
    dx, dy = math.cos(t), -math.sin(t)
    sh = (4.0, 11.5)
    hx, hy = sh[0] + 2.6 * dx, sh[1] + 2.6 * dy
    pt = lambda k: (round(hx + k * dx), round(hy + k * dy))
    sleeve = sorted({(round(sh[0] + k * dx), round(sh[1] + k * dy)) for k in (0.3, 1.1, 1.8)})
    hands = sorted({pt(0), pt(-0.6)})
    hilt = sorted({pt(-1.6)})
    guard = sorted({pt(1.2)})
    blade = sorted({pt(k / 2) for k in range(4, 26)})
    return [(sleeve, SLEEVE), (hands, SKIN), (hilt, HILT), (guard, GUARD), (blade, BLADE)]


def chip(label, color):
    """A slim pixel chip: 2px border, pixel label. 30px tall."""
    h, px, pad = 30, 2, 10
    w = pad + text_width(label, px) + pad
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" shape-rendering="crispEdges">'
            f'<rect x="2" y="0" width="{w-4}" height="{h}" fill="{color}"/><rect x="0" y="2" width="{w}" height="{h-4}" fill="{color}"/>'
            f'<rect x="2" y="2" width="{w-4}" height="{h-4}" fill="{BG}"/>' + text(label, pad, 8, px, color) + "</svg>")


# left half of the bug; the right half is its mirror
BUG = [
    "..K.......",
    "..KK......",
    "...KK...KK",
    "....KKKKBB",
    "...KBBBBBB",
    "..KBBBBBBB",
    "..KBWWWBBB",
    "..KBWEEBBB",
    "K.KBWWWBBB",
    "KKKBBBBBBB",
    "..KbBBBBBB",
    "..KbBKKKKK",
    "KKKbBKWKWK",
    "K.KbBBKKKK",
    "..KKbbBBBB",
    "KKKKbbbbbb",
    "K..KKbbbbb",
    "...K.KKKKK",
    "..KK..K...",
    "......KK..",
]


# ---------------------------------------------------------------- rules
def new_state():
    return {"boss": 0, "hp": MAX_HP, "focused": False, "turn": 0, "kills": 0, "log": [], "damage": {}}


def play(state, user, move, rng=random):
    """Play one move and return the line for the log."""
    state["turn"] += 1
    boss = BOSSES[state["boss"] % len(BOSSES)][0]
    dmg, killed = 0, False
    if move == "focus":
        state["focused"] = True
    else:
        if move == "slash":
            dmg = rng.randint(8, 16)
        elif rng.random() >= 0.4:
            dmg = rng.randint(20, 34)
        if state["focused"]:
            dmg *= 2
            state["focused"] = False
        dmg = min(dmg, state["hp"])
        state["hp"] -= dmg
        if dmg:
            state["damage"][user] = state["damage"].get(user, 0) + dmg
        if state["hp"] == 0:
            killed = True
            state["kills"] += 1
            state["boss"] = (state["boss"] + 1) % len(BOSSES)
            state["hp"] = MAX_HP
    entry = {"user": user, "move": move, "dmg": dmg, "boss": boss, "killed": killed}
    state["log"] = ([entry] + state["log"])[:5]
    return entry


def result(e):
    if e["killed"]:
        return f"squashed {e['boss']} with a {e['dmg']}-damage {e['move']}"
    if e["move"] == "focus":
        return "focused: the next hit does double damage"
    return f"{e['move']} hit for {e['dmg']}" if e["dmg"] else f"{e['move']} missed"


# ---------------------------------------------------------------- art
def scene(state):
    W, H, P = 880, 280, 5
    name, color = BOSSES[state["boss"] % len(BOSSES)]
    last = state["log"][0] if state["log"] else None
    gy = 226
    p = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" shape-rendering="crispEdges">',
         "<style>"
         "@keyframes lunge{0%,59.9%{transform:translateX(0)}60%,74.9%{transform:translateX(285px)}75%,100%{transform:translateX(0)}}"
         "@keyframes guard{0%,61.9%{opacity:1}62%,74.9%{opacity:0}75%,100%{opacity:1}}"
         "@keyframes cut{0%,61.9%{opacity:0}62%,74.9%{opacity:1}75%,100%{opacity:0}}"
         "@keyframes hit{0%,62.9%{transform:translateX(0)}63%{transform:translateX(14px)}66%{transform:translateX(4px)}69%{transform:translateX(10px)}72%,100%{transform:translateX(0)}}"
         "@keyframes bob{0%,49.9%{transform:translateY(0)}50%,100%{transform:translateY(-5px)}}"
         "@keyframes pop{0%,62.9%{opacity:0;transform:translateY(0)}63%{opacity:1;transform:translateY(0)}85%{opacity:1;transform:translateY(-24px)}88%,100%{opacity:0;transform:translateY(-24px)}}"
         "@keyframes glow{0%,49.9%{opacity:.25}50%,100%{opacity:.6}}"
         ".lunge{animation:lunge 3.6s infinite steps(1)}.guard{animation:guard 3.6s infinite steps(1)}.cut{animation:cut 3.6s infinite steps(1)}"
         ".hit{animation:hit 3.6s infinite steps(1)}.bob{animation:bob 1.2s infinite steps(1)}.pop{animation:pop 3.6s infinite steps(6)}"
         ".glow{animation:glow .8s infinite steps(1)}</style>",
         f'<rect width="{W}" height="{H}" fill="{BG}"/>']
    p.append(f'<g fill="{GRID}">' + "".join(f'<rect x="{x}" y="0" width="1" height="{H}"/>' for x in range(0, W, 40))
             + "".join(f'<rect x="0" y="{y}" width="{W}" height="1"/>' for y in range(0, H, 40)) + "</g>")

    # boss name and health
    p.append(text(name, 24, 20, 3, color))
    hp = f"{state['hp']}/{MAX_HP}"
    p.append(text(hp, W - 24 - text_width(hp, 3), 20, 3, CREAM))
    p.append(f'<rect x="24" y="50" width="{W-48}" height="14" fill="#2a2a38"/>')
    p.append(f'<rect x="26" y="52" width="{round((W-52)*state["hp"]/MAX_HP)}" height="10" fill="{color}"/>')

    p.append(f'<rect x="0" y="{gy}" width="{W}" height="{P}" fill="#2a2a38"/><rect x="0" y="{gy+P}" width="{W}" height="{H-gy-P}" fill="#15151e"/>')

    # samurai: the sprite faces left, so mirror it to face the bug
    sx, sy = 210, gy - 23 * P
    pose = lambda a: "".join(cells(pts, c, 0, 0, P) for pts, c in sword_pose(a))
    fighter = sprite(SAMURAI, SPAL, 0, 0, P) + f'<g class="guard">{pose(135)}</g><g class="cut">{pose(190)}</g>'
    if state["focused"]:
        p.append(f'<rect class="glow" x="{sx-14*P}" y="{gy-P}" width="{12*P}" height="{P}" fill="{GOLD}"/>')
    swings = last and last["move"] != "focus"
    p.append(f'<g class="{"lunge" if swings else ""}"><g transform="translate({sx} {sy}) scale(-1 1)">{fighter}</g></g>'
             if swings else f'<g transform="translate({sx} {sy}) scale(-1 1)">{sprite(SAMURAI, SPAL, 0, 0, P)}{pose(135)}</g>')

    # bug
    landed = swings and last["dmg"]
    dark = "#" + "".join(f"{int(color[i:i+2], 16) * 6 // 10:02x}" for i in (1, 3, 5))
    bug = sprite([r + r[::-1] for r in BUG], {"K": "#2b2340", "B": color, "b": dark, "W": CREAM, "E": "#0a0a0f"}, 560, gy - 20 * P, P)
    p.append(f'<g class="{"hit" if landed else ""}"><g class="bob">{bug}</g></g>')
    if swings:
        label = f"-{last['dmg']}" if landed else "MISS"
        p.append(f'<g class="pop">{text(label, 690, 112, 5, RED if landed else DIM)}</g>')

    # status line
    line = f"{last['user']} · {last['move']}".upper() if last else "PICK A MOVE TO START THE DUEL"
    p.append(text(line, 24, 248, 2, CREAM))
    squashed = f"BUGS SQUASHED: {state['kills']}"
    p.append(text(squashed, W - 24 - text_width(squashed, 2), 248, 2, DIM))
    p.append("</svg>")
    return "".join(p)


# ---------------------------------------------------------------- README
def block(state):
    boss = BOSSES[state["boss"] % len(BOSSES)][0]
    url = f"https://github.com/{REPO}/issues/new?title=duel%3A+{{}}&body=Press+the+green+button+to+play+this+move.+The+README+updates+in+about+a+minute."
    tips = {"slash": "Slash: 8 to 16 damage, always hits", "heavy": "Heavy: 20 to 34 damage, misses 4 times in 10",
            "focus": "Focus: the next hit does double damage"}
    out = [START, '<p align="center">',
           f'  <img src="assets/duel.svg?v={state["turn"]}" alt="Pixel-art duel: a samurai fights a bug named {boss}, which has {state["hp"]} of {MAX_HP} health left." width="100%">',
           "</p>", "", '<p align="center">']
    out.append("&nbsp;\n".join(f'  <a href="{url.format(m)}" title="{tips[m]}"><img src="assets/move-{m}.svg" alt="{m.capitalize()}" height="30"></a>' for m in MOVES))
    out += ["</p>", "", "<details>", "<summary><b>How to play, and who is winning</b></summary>", "<br>", "",
            "Pick a move, then submit the issue it opens. Everyone fights the same bug.", "",
            "| Move | Effect |", "|---|---|"]
    out += [f"| {m.capitalize()} | {tips[m].split(': ')[1]} |" for m in MOVES]
    if state["log"]:
        out += ["", "**Last moves**", ""]
        out += [f"- [{e['user']}](https://github.com/{e['user']}) {result(e)}" for e in state["log"]]
    top = sorted(state["damage"].items(), key=lambda t: -t[1])[:5]
    if top:
        out += ["", "**Most damage**", ""] + [f"{i}. [{u}](https://github.com/{u}): {d}" for i, (u, d) in enumerate(top, 1)]
    return "\n".join(out + ["", "</details>", END])


def write(path, s):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(s)


def render(state):
    write(os.path.join(ASSETS, "duel.svg"), scene(state))
    for m, c in zip(MOVES, (ACCENT, RED, GOLD)):
        write(os.path.join(ASSETS, f"move-{m}.svg"), chip(m.upper(), c))
    readme = open(README, encoding="utf-8").read()
    a, b = readme.index(START), readme.index(END) + len(END)
    write(README, readme[:a] + block(state) + readme[b:])


def open_moves():
    """Open issues that are a valid move, oldest first. Titles and logins are untrusted."""
    raw = subprocess.run(["gh", "issue", "list", "--state", "open", "--limit", "200",
                          "--json", "number,title,author"], check=True, capture_output=True, text=True, encoding="utf-8").stdout
    return parse_moves(json.loads(raw))


def parse_moves(issues):
    found = []
    for i in sorted(issues, key=lambda i: i["number"]):
        m = re.fullmatch(r"duel: (slash|heavy|focus)", i["title"].strip().lower())
        user = i["author"]["login"]
        if m and re.fullmatch(r"[A-Za-z0-9-]{1,39}", user):
            found.append((int(i["number"]), user, m[1]))
    return found[:BATCH]


def main():
    state = json.load(open(STATE, encoding="utf-8")) if os.path.exists(STATE) else new_state()
    if sys.argv[1:] == ["play"]:
        done = [{"number": n, "text": f"{user} {result(play(state, user, move))}"} for n, user, move in open_moves()]
        write(os.path.join(os.environ["RUNNER_TEMP"], "played.json"), json.dumps(done))
    write(STATE, json.dumps(state, indent=2) + "\n")
    render(state)


if __name__ == "__main__":
    main()
