"""Cuts the music loops in src/music from the stems of a Dead Agent song. Needs numpy and ffmpeg.

    python3 scripts/cut-music-loops.py "<folder of the unpacked remix pack>" [piece ...]

With no piece named it cuts them all.

The trial (issue #201) uses "Subsystem (2020 Remaster)", 110 bpm, from the remix pack of Fight Like A
Robot V2. The pack is not in this repository: it is 1.1 GB, and Edward has it. The bar numbers below are the
ones in the pack's screenshot of the arrangement.

Each district's loop is eight bars of the song with every instrument that plays in them; the Neon Port's is put together
from several bars, after an intro that is played once. Each file holds the intro, if any, and the loop, with a little of its own end before it and a little of its own start after it, so the player can loop the
middle and the join is never at the edge of the file, where MP3 smears (src/music-score.ts has the same
padding).

The pack's two spoken samples and its game-audio sample (tracks 13 to 15) are left out: where they come
from has not been checked. The two effect returns are left out of the loops that start just after one of
those samples, since its echo would be in them.
"""
import subprocess
import sys
from pathlib import Path

import numpy as np

RATE = 44100
TEMPO = 110
BEATS_PER_BAR = 4
BARS = 8
BAR_SECONDS = BEATS_PER_BAR * 60 / TEMPO
# Seconds of the loop's own end before it and of its own start after it. Keep in step with src/music-score.ts.
PAD_SECONDS = 0.1
# Where bars that do not follow each other in the song meet, the last of the one fades into what led up to the
# next in the song, so the join sounds as that bar did. The loop's end meets its own first bar the same way.
JOIN_SECONDS = 0.02
# The highest peak a file may have.
PEAK = 0.97
BITRATE = "128k"
# How much louder than in the song (dB) the bar with the guitar's pickup is where a piece leads up to it, so the
# lone guitar is heard over the cannon.
PICKUP_LIFT = {12: 5.0}

INSTRUMENTS = [
    "1-Group",
    "5-Massive",
    "6-Group",
    "9-Funk Saw Bass",
    "10-Cyclop",
    "11-LuSH-101",
    "12-Chorus & Strings Sweep Pad",
]
RETURNS = ["A-Percussion Hall", "B-Ample Space Delay"]
DRUMS = ["1-Group"]


def bars_from(first, count=BARS):
    return list(range(first, first + count))


# One loop for each district of the route, the warning before the Super Warden, the Super Warden, and the end of a
# cleared run, in the order they are flown: its bars of
# the song, its loudness (LUFS), which climbs along the route (Edward, 2026-12-30: "A mix per district"), and
# whether the effect returns are in it. "drums" takes the drums from other bars than the rest. "intro" is played
# once before the loop, at the loop's gain. "ending" is played once and not looped, at the gain of the piece before
# it. The lengths are in src/music-score.ts too.
LOOPS = {
    # The song's opening, whose drums play a bar and rest a bar, then its riff with drums that do not stop
    # (Edward, 2026-12-31: "it kicks into a version without start-stop drums"; first after four bars, then "Make
    # it 8 bars"). The song has no such bars: its bass and guitar play the riff only in bars 9 to 11 and stop in 12.
    # The riff is two bars long, so bar 10 stands in for 12, over the steady drums of bars 13 to 20.
    "port": {
        "intro": bars_from(5),
        "bars": [9, 10, 11, 10] * 2,
        "drums": bars_from(13),
        "loudness": -18.0,
        "returns": False,
    },
    # The first full statement of the bass line, with the drums.
    "yard": {"bars": bars_from(13), "loudness": -17.5, "returns": True},
    # The strings come in.
    "valley": {"bars": bars_from(37), "loudness": -17.0, "returns": False},
    # No bass: both synth leads, strings, guitar and the busiest drums.
    "reactor": {"bars": bars_from(45), "loudness": -16.5, "returns": True},
    # The second full pass, with everything but the strings.
    "crown": {"bars": bars_from(69), "loudness": -16.0, "returns": True},
    # The Super Warden is coming. An arrangement the song does not have (Edward, 2026-12-31: "whatever gives the most
    # tension", and free to rearrange): the band drops out, a kick starts under what is left, the band builds, and
    # in the last bar everything stops but the guitar's pickup, which leads into the Super Warden's music.
    "warning": {
        "bars": [85, 86, 87, 88, 97, 98, 99, 12],
        "drums": [85, 86, 93, 94, 97, 98, 100, 12],
        "lift": PICKUP_LIFT,
        "loudness": -17.0,
        "returns": True,
    },
    # Everything in the song at once.
    "boss": {"bars": bars_from(101), "loudness": -15.0, "returns": True},
    # The band stops, the guitar plays its pickup alone (Edward's choice), and the song's last hit rings out.
    "clear": {"bars": [12, 109, 110, 111], "lift": PICKUP_LIFT, "ending": True, "returns": True},
}


# The title and its menus: sixteen bars that the song does not have, built up from single instruments (Edward,
# 2027-01-02, picked it from three: "Anthem"). The guitar plays over the strings; the bass, the synth and a light kit
# come in at the fifth bar, and the full drums at the ninth. Its harmony is the song's: bars 37 to 43, with bar 40
# again for 44, where the band stops, and then bars 77 to 84.
TITLE_BARS = [37, 38, 39, 40, 41, 42, 43, 40] + bars_from(77)
# The full drums follow bars of their own, for the fills between the parts (Edward, the same day: "consider adding
# some drum fills when we transition between parts"). The kick's build of bar 36 leads into the fifth bar as the
# song has it. The last bar lands on the hit of bar 85, which rings out as the guitar starts again.
TITLE_DRUMS = [85, 37, 38, 36, 41, 42, 43, 84] + bars_from(77)
# The other fills have patterns of their own, so that no two are alike (Edward: "I might vary the fills a little bit
# in terms of the patterns"). Each is played with single hits of the song's drums, a sixteenth to a letter, from the
# bar given: K the kick, S the snare, s the snare softly, R two quick ones, and a dot for the beat as it was.
TITLE_FILLS = {
    # Threes across the beat, into the full drums.
    8.5: "S.KS.KSS",
    # Kick and snare trading, halfway through the full drums.
    12.625: "KsSKSS",
    # A whole bar: trading, then threes, then a roll that grows.
    16: "S.KSK.SKS.KSsSRR",
}
# Where each hit is in the song: its bar and which sixteenth of it, from 0; and how loud it is played (dB).
DRUM_HITS = {"K": (108, 1, 0), "S": (100, 10, 0), "s": (100, 10, -8), "R": (100, 10, -1)}
STEPS = 16
HIT_FADE_SECONDS = 0.01
# How loud each instrument is (dB against its stem), when in the sixteen bars it plays (from, until), and how much
# of it echoes. The echo is the game's own, a dotted eighth apart and from side to side; the pack's returns hold the
# echo of instruments that are left out here.
TITLE = [
    {"stem": "12-Chorus & Strings Sweep Pad", "level": 6, "plays": [(1, 17)], "echo": 0},
    {"stem": "8-Hard Picked Dist Lead Guitar", "level": -1, "plays": [(1, 17)], "echo": 0.25},
    {"stem": "11-LuSH-101", "level": 1, "plays": [(5, 17)], "echo": 0.4},
    {"stem": "9-Funk Saw Bass", "level": 0, "plays": [(5, 17)], "echo": 0},
    {"stem": "2-Burned Kit 09", "level": 1, "plays": [(5, 8.5)], "echo": 0},
    {
        "stem": "1-Group",
        "level": -1,
        "plays": [(1, 2), (4.5, 5), (8.5, 17)],
        "echo": 0,
        "song_bars": TITLE_DRUMS,
        "fills": True,
    },
]
TITLE_LOUDNESS = -18.0
ECHO_SECONDS = 0.75 * 60 / TEMPO
ECHO_KEPT = 0.5
ECHOES = 7
# An instrument comes in and goes out over this long, so that neither clicks.
ENTRY_SECONDS = 0.008


def read_stem(folder, name):
    path = folder / f"subsystem {name}.wav"
    command = ["ffmpeg", "-v", "error", "-i", str(path), "-ac", "2", "-ar", str(RATE), "-f", "f32le", "-"]
    raw = subprocess.run(command, capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).astype(np.float64)


def cut_bars(mix, bars, after, lift):
    """The numbered `bars` of `mix` one after another, leading into the bar `after`, with the bars in `lift` louder."""

    def sample_at(bar):
        return round((bar - 1) * BAR_SECONDS * RATE)

    join = round(JOIN_SECONDS * RATE)
    turn = np.linspace(0, np.pi / 2, join)[:, None]
    pieces = []
    for place, (bar, following) in enumerate(zip(bars, bars[1:] + [after])):
        # Lengths follow the bar's place in the loop, so rounding never adds up.
        length = sample_at(place + 2) - sample_at(place + 1)
        piece = mix[sample_at(bar) : sample_at(bar) + length] * 10 ** (lift.get(bar, 0) / 20)
        if following != bar + 1:
            led_in = mix[sample_at(following) - join : sample_at(following)]
            piece[-join:] = piece[-join:] * np.cos(turn) + led_in * np.sin(turn)
        pieces.append(piece)
    return np.concatenate(pieces)


def loudness(samples):
    command = ["ffmpeg", "-hide_banner", "-f", "f32le", "-ar", str(RATE), "-ac", "2", "-i", "-"]
    command += ["-af", "ebur128", "-f", "null", "-"]
    # Twice through, as the game loops it, so the meter's gate sees more than one pass.
    data = np.tile(samples, (2, 1)).astype(np.float32).tobytes()
    report = subprocess.run(command, input=data, capture_output=True, check=True).stderr.decode()
    return float(report.rsplit("I:", 1)[1].split("LUFS")[0])


def write_mp3(path, intro, loop, ending):
    pad = round(PAD_SECONDS * RATE)
    before, behind = (np.zeros((pad, 2)),) * 2 if ending else (loop[-pad:], loop[:pad])
    padded = np.concatenate([before, intro, loop, behind]).astype(np.float32)
    command = ["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(RATE), "-ac", "2", "-i", "-"]
    command += ["-c:a", "libmp3lame", "-b:a", BITRATE, "-map_metadata", "-1", str(path)]
    subprocess.run(command, input=padded.tobytes(), check=True)


def drum_hit(stem, letter, length):
    """A single hit of the song's drums, or for R two in the same time, `length` samples long."""
    bar, step, level = DRUM_HITS[letter]
    start = round((bar - 1 + step / STEPS) * BAR_SECONDS * RATE)
    times = 2 if letter == "R" else 1
    hit = stem[start : start + length // times] * 10 ** (level / 20)
    fade = round(HIT_FADE_SECONDS * RATE)
    hit[-fade:] *= np.linspace(1, 0, fade)[:, None]
    return np.concatenate([hit, hit, np.zeros((length - 2 * len(hit), 2))]) if times == 2 else hit


def play_fills(stem, played):
    """Puts the fills' hits in place of what `played`, the drums of the title, has there."""
    for first, pattern in TITLE_FILLS.items():
        for place, letter in enumerate(pattern):
            if letter == ".":
                continue
            start, end = (round((first - 1 + at / STEPS) * BAR_SECONDS * RATE) for at in (place, place + 1))
            played[start:end] = drum_hit(stem, letter, end - start)


def title_layer(stem, level, plays, echo, song_bars=TITLE_BARS, fills=False):
    """One instrument of the title through its sixteen bars. Its echo runs on from the loop's end into its start."""
    played = cut_bars(stem, song_bars, song_bars[0], {})
    if fills:
        play_fills(stem, played)
    gate = np.zeros(len(played))
    for start, end in plays:
        gate[round((start - 1) * BAR_SECONDS * RATE) : round((end - 1) * BAR_SECONDS * RATE)] = 10 ** (level / 20)
    turn = round(ENTRY_SECONDS * RATE)
    around = np.concatenate([gate[-turn:], gate, gate[:turn]])
    played = played * np.convolve(around, np.ones(turn) / turn, "same")[turn:-turn, None]
    apart = round(ECHO_SECONDS * RATE)
    echoes = [np.roll(played[:, ::-1] if i % 2 else played, i * apart, axis=0) for i in range(1, ECHOES + 1)]
    return played + echo * sum(heard * ECHO_KEPT ** (i + 1) for i, heard in enumerate(echoes))


def cut_title(folder, out):
    layers = []
    for part in TITLE:
        settings = {key: value for key, value in part.items() if key != "stem"}
        layers.append(title_layer(read_stem(folder, part["stem"]), **settings))
    mix = sum(layers)
    highest = np.abs(mix).max()
    gain = min(10 ** ((TITLE_LOUDNESS - loudness(mix)) / 20), PEAK / highest)
    write_mp3(out / "title.mp3", np.zeros((0, 2)), mix * gain, False)
    size = (out / "title.mp3").stat().st_size // 1024
    print(f"title: {loudness(mix * gain):.1f} LUFS, peak {highest * gain:.2f}, {size} KB")


def main():
    folder = Path(sys.argv[1])
    wanted = sys.argv[2:] or ["title", *LOOPS]
    unknown = [name for name in wanted if name != "title" and name not in LOOPS]
    if unknown:
        sys.exit(f"no such piece: {', '.join(unknown)}")
    if "clear" in wanted and "boss" not in wanted:
        sys.exit("clear is set at the boss's gain: name boss too")
    out = Path(__file__).resolve().parent.parent / "src" / "music"
    out.mkdir(exist_ok=True)
    if "title" in wanted:
        cut_title(folder, out)
    if wanted == ["title"]:
        return
    stems = {name: read_stem(folder, name) for name in INSTRUMENTS + RETURNS}
    for name, plan in LOOPS.items():
        if name not in wanted:
            continue
        parts = INSTRUMENTS + (RETURNS if plan["returns"] else [])
        drums = sum(stems[part] for part in parts if part in DRUMS)
        others = sum(stems[part] for part in parts if part not in DRUMS)
        bars, drum_bars = plan["bars"], plan.get("drums", plan["bars"])
        ending = plan.get("ending", False)
        after, drums_after = (bars[-1] + 1,) * 2 if ending else (bars[0], drum_bars[0])
        lift = plan.get("lift", {})
        loop = cut_bars(others, bars, after, lift) + cut_bars(drums, drum_bars, drums_after, lift)
        intro_bars = plan.get("intro", [])
        intro = np.zeros((0, 2))
        if intro_bars:
            intro = cut_bars(others, intro_bars, bars[0], {}) + cut_bars(drums, intro_bars, drum_bars[0], {})
        highest = max(np.abs(loop).max(), np.abs(intro).max(initial=0))
        if not ending:
            gain = min(10 ** ((plan["loudness"] - loudness(loop)) / 20), PEAK / highest)
        write_mp3(out / f"{name}.mp3", intro * gain, loop * gain, ending)
        size = (out / f"{name}.mp3").stat().st_size // 1024
        print(f"{name}: {loudness(loop * gain):.1f} LUFS, peak {highest * gain:.2f}, {size} KB")
        if intro_bars:
            print(f"  intro: {loudness(intro * gain):.1f} LUFS")


if __name__ == "__main__":
    main()
