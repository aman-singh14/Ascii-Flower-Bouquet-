"""Run with python3 tie.py in a true-color terminal. Ctrl+C exits."""

import math
import shutil
import sys
import time

FPS = 24
CYCLE = 4.8
# Each character encodes both the texture and the light on the hand.
LEFT = (
    "                                  *++              +++:;:,,;++    *+",
    ":,,,,,,,,::;;;;;::;+:..,:..;;++*###**;+:;++*#*######*#%**+++########*+;;#,,++",
    ":,;::;;;;;;;;+;;+;+++;;++;;+++;++;;++;+++++++++++;++*+++:::;;++;+++++:;;;;:;;;:",
    ";:::::::;;;;;;;++;;;;;;+;;;+++*##+*+;;;+;;:;;;;:::,,:::,:,. .   .,... ..,:,::,;",
    ",::::::;;;;+;++++;+++;;+++;+++++++;++++++++*;++:;+*        ,               ..:,",
    "::::,::;;;;+;;;+;;;+;;;+;;;**;;+;;;;;:;+;;+*******###;+;+.,:,      .",
    ",::::;;;;;;+++;;+;;;+++++;++++;++;;;;::,:::;;;+++;***####*+;+.;",
    ",:;;;;;+;;+++;;+;+;+;;;++;;+;+;:;;+++;;++;;,....,,,:;+++;;;+;;+,;",
    "::;;;;;;+;;++++;+;+++;;+;;;;::::,:;+;;+++;+++;;,,   .,,.,,::;;+;;*:;",
    ";+++++;++++++;;++++*++++++;+;;;;:,,,::;+;;+*#+***;+;;,     .:;;+;;;;*.;",
    "+++++++++++++++++++++;++;;;++;++...: :,.,:;+;;+####*+;+.     ,,:;;+;;;++",
    ",:;;::;:;:::;:::::::;;:;::;++*###+*#++#*;;;,.:;+**#+;;:,; , .   .:;;;:::;;",
    ",,::,,::,,::,:::,:::,,::,,::+;;+*#+##*%#+;++:, .:;++;;:,:;;        .,,.,+;;:",
    ",,,,,,::,,::,:::,,::,,,...:;;;;;:;;+**#+;;;+;;+,. ..::;+;;;;,   ,,. .,,,:,:;;",
    "......,........ .. .   .  :;;;;;:..;;;+;+;;++;++;;:..::;;;;+;+,   :,:,.:::..;",
    "                                     ,:::;;+++*++;;+.,,:;;;;;;:,     ,,,,,,,",
    "                                         :;;+;;;;;;;+;,,:;;+;::;:",
    "                                            :+;+;:;+;;;:,:::,,,:;;",
    "                                               :;+;;;::::,:;:::,::;",
    "                                                 :;;+;:,, ;;;;:,.,;",
    "                                                    ,,.,,  :;;:,.,",
)

RIGHT = (
    "                                                           +;;;;,+;;;::;:",
    "                                     +*,,:,,:;++;:+;:;+;+;:;;;;;;;;;;;:;;",
    "                             ++*+:,**###++;;;;;;;;;;+;+;+;;;+;;;:;:;:;:;:",
    "                  *#+:**+;######*+*+*+*+*;;+;;;++;;;;;;+;;:;+;;;;;;;;:;;;",
    "            *;*#**%%++;;++;+;;+;+;;######;;+;;;+;;+;+;;++;;++;;;+::;:::;:",
    "        ***####%#++++:,,:;;;**#######%##+++++;;;+;;+;;;;;+;+;;;;;;;;;;;:;",
    "    *#*###+;+;:,.,:+::,;;*#%####++++++++*###;;;+;;;;+;+;+;;;;;;;+;;;;::;:",
    " :*++++::,.      +#%#######*;+;+++;,,#*#%+%#+;+++;+;;;;;;;;++;;+;;;;;;;::",
    " :;,.,        ,+####+;:;,:,..:;;+*##+###+;+++##*++;+;;+;+:;+;;;;;;;;;;:::",
    "  :.        +#*%#+;;,...   .+*#%*%#+,,;:#;;+#####;;+:;;;;;;;;;;::::::,,,:",
    "        ***#%##++:.    ;+;+#%%%#+;+++:;+,++*+;+;+;;;:::::::::,,,,,.,,...,",
    "       #*%##+;;,     ;##*##+#;;;,;;+*##*#+ +;;:,:,,,,,,,:,,,:,,.,..,,....",
    "     +###++;,       +####+++,.,*%%+*+;;;++ ;:.. ......,.,.......,. .",
    "    *##;;:,  .,    **##+;:. ,+####;+;;::,+ .,",
    "   *+;:;,. . :   *#*##;;,.;+%#%#+;;:,:,,",
    "    ;::,. .     #%##*;;.;%#%#+;+;:,..",
    "        .      *##++;,:#%#++;;:,,,",
    "               *+;;:;;##*;;:,,:",
    "              *#;;::###::::,,",
    "             ,#;,;:,:.::,,:",
    "              ;.,,,,",
)

TONES = dict(zip(" .,:;+*#%", (0, 32, 56, 80, 109, 146, 181, 215, 244)))
IVORY = (246, 240, 220)
MOSS = (92, 148, 117)
JADE = (36, 183, 138)
ONYX = (35, 64, 75)
GOLD = (246, 184, 94)
SILVER = (218, 227, 222)
# Visible half of each strand, from the back of the wrist to the underside.
LIGHT = (MOSS, IVORY, (158, 187, 189), IVORY, MOSS, IVORY, (127, 154, 97))
DARK = (JADE, ONYX, (141, 211, 187), ONYX, JADE, (26, 83, 59), (19, 68, 51))


def mix(a, b, amount):
    return tuple(round(x + (y - x) * amount) for x, y in zip(a, b))


def draw_hand(canvas, rows, origin, top, scale, reach):
    left = rows is LEFT
    for y, line in enumerate(canvas):
        row = round(y / scale - top)
        if not 0 <= row < len(rows):
            continue
        texture = rows[row]
        # The index leads the motion. The curled fingers follow a shorter arc.
        extension = 5 + min(7, row * 0.5) if left else 5 + max(0, row - 9) * 0.55
        stretch = 1 + reach * extension / 56
        wrist = 16 if left else 139
        for x in range(len(line)):
            distance = x / scale - wrist + (6 if left else -6) * reach
            inward = distance > 0 if left else distance < 0
            source = wrist + (distance / stretch if inward else distance)
            column = round(source - origin)
            if not 0 <= column < len(texture):
                continue
            glyph = texture[column]
            light = TONES[glyph]
            if light:
                line[x] = glyph, (light, light, round(light * 0.97))


def draw_bracelet(canvas, beads, cx, top, scale, phase):
    light = beads is LIGHT
    metal = SILVER if light else GOLD
    radius = max(0.58, 1.2 * scale)
    spacing = max(1, 2.16 * scale)
    start = top * scale
    for i, color in enumerate(beads):
        # Slight bow around the wrist, with metal spacers between stones.
        x0 = cx * scale + (1 if light else -1) * (2 - (i - 3) ** 2 / 4) * scale
        y0 = round(start + i * spacing) if scale < 0.8 else start + i * spacing
        spacer = i in ((1, 3, 4, 6) if light else (1, 3, 6))
        for y in range(round(y0 - radius), round(y0 + radius) + 1):
            if not 0 <= y < len(canvas):
                continue
            for x in range(round(x0 - 2 * radius), round(x0 + 2 * radius) + 1):
                if not 0 <= x < len(canvas[y]):
                    continue
                u = (x - x0) / (2 * radius)
                v = (y - y0) / radius
                if spacer and spacing >= 1.8 and y == round(y0 - spacing / 2) and abs(u) < 0.57:
                    canvas[y][x] = '=', mix(metal, (255, 255, 255), 0.6 if u < 0 else 0)
                    continue
                if u*u + v*v > 1.04:
                    continue
                shade = max(0.32, 0.96 - 0.27*v - 0.28*(u*u + v*v) - 0.1*u)
                grain = math.sin(13*u + 4*math.cos(7*v) + i*17)
                tint = color
                if light and grain > 0.53:
                    tint = mix(color, (146, 110, 73) if color == IVORY else IVORY, 0.35)
                rgb = mix((0, 0, 0), tint, min(1, shade))
                glyph = "@" if grain > 0.4 else "#"
                if u*u + v*v > 0.68:
                    glyph = "o"
                canvas[y][x] = glyph, rgb
        # A pinprick reflection keeps even the near-black stones readable.
        y = round(y0 - 0.32 * radius)
        x = round(x0 - 0.55 * radius)
        if radius >= 0.9 and 0 <= y < len(canvas) and 0 <= x < len(canvas[y]):
            glint = 0.58 + 0.27 * math.cos(phase - i)
            canvas[y][x] = '*', mix(color, (255, 255, 246), glint)
    return x0, y0 + radius * 0.6


def draw_bond(canvas, start, end, sag, phase):
    ax, ay = start
    bx, by = end
    sag = min(sag, len(canvas) - 1 - max(ay, by) + 0.4 * abs(ay - by))
    previous = round(ay)
    for x in range(round(ax), round(bx) + 1):
        t = (x - round(ax)) / max(1, round(bx) - round(ax))
        y = ay + (by - ay) * t + sag * (4*t*(1-t)) ** 0.76
        row = round(y)
        green = mix((191, 255, 195), (7, 111, 77), t)
        shine = (0.5 + 0.5 * math.cos(19*t - phase)) ** 22
        color = mix(green, (229, 255, 232), 0.85 * shine)
        glyph = '_' if y > row else '-'
        if row != previous:
            glyph = '\\' if row > previous else '/'
        if shine > 0.94:
            glyph = '*'
        for gap in range(min(row, previous) + 1, max(row, previous)):
            if gap < len(canvas):
                canvas[gap][x] = "|", color
        if 0 <= row < len(canvas):
            canvas[row][x] = glyph, color
        previous = row


def frame(width, height, seconds):
    scale = min((width - 1) / 155, (height - 1) / 37)
    cols = round(155 * scale) + 1
    canvas = [[None] * cols for _ in range(height)]
    top = (height - 37 * scale) / (2 * scale)
    phase = math.tau * seconds / CYCLE
    reach = ((1 - math.cos(phase)) / 2) ** 1.6
    draw_hand(canvas, LEFT, 0, top + 7 - reach, scale, reach)
    draw_hand(canvas, RIGHT, 82, top + 1 + reach, scale, reach)
    a = draw_bracelet(canvas, LIGHT, 16 - 6 * reach, top + 8 - reach, scale, phase * 2)
    b = draw_bracelet(canvas, DARK, 139 + 6 * reach, top + 2 + reach, scale, phase * 2)
    draw_bond(canvas, a, b, (17 - 14 * reach) * scale, phase * 3)
    charm = ("  o  ", " /|  ", "<' `>") if scale >= 0.85 else ("o", "V")
    for j, line in enumerate(charm):
        y = round(b[1]) + j + 1
        x = round(b[0] + math.sin(phase) * j * 0.5) - len(line) // 2
        if y < height:
            for k, glyph in enumerate(line):
                if glyph != " " and 0 <= x + k < cols:
                    canvas[y][x + k] = glyph, GOLD
    return canvas


def render(canvas, margin):
    parts = ["\033[H"]
    last = None
    for y, line in enumerate(canvas):
        parts.append(f"\033[{y+1};{margin+1}H")
        for cell in line:
            if cell is None:
                parts.append(" ")
                continue
            glyph, color = cell
            if color != last:
                r, g, b = color
                parts.append(f"\033[38;2;{r};{g};{b}m")
                last = color
            parts.append(glyph)
    return "".join(parts)


def main():
    start = time.monotonic()
    size = None
    try:
        sys.stdout.write("\033[?1049h\033[?25l\033[40m")
        while True:
            now = time.monotonic()
            width, height = shutil.get_terminal_size()
            if size != (width, height):
                sys.stdout.write("\033[2J")
                size = width, height
            if width >= 40 and height >= 16:
                canvas = frame(width, height, now - start)
                sys.stdout.write(render(canvas, (width - len(canvas[0])) // 2))
            else:
                sys.stdout.write("\033[HResize to 40 x 16")
            sys.stdout.flush()
            time.sleep(max(0, now + 1 / FPS - time.monotonic()))
    except KeyboardInterrupt:
        pass
    finally:
        sys.stdout.write("\033[0m\033[?25h\033[?1049l")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
