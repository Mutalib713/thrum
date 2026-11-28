# Builds the whole soundtrack for ad-v3: the voiceover lined up with its shots, a music bed made in code,
# and sound effects placed on the page's own beats (assets/audio/events.json, dumped by render.mjs events).
#   python build_sound.py            -> out/thrum-v3-sound.wav (+ stems in out/stems/)
# Nothing is downloaded and nothing is paid for: every sound except the voice is synthesised here.
import json, os, subprocess, numpy as np
from scipy.signal import butter, sosfilt

SR = 48000
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'out'); os.makedirs(os.path.join(OUT, 'stems'), exist_ok=True)
LEN = 37.0; N = int(LEN * SR)
BEAT = 0.5                      # 120 BPM, the same grid the picture uses (BEAT in ad-v3.html)
EV = json.load(open(os.path.join(HERE, 'assets/audio/events.json')))
def ev(name): return [e['t'] for e in EV if e['name'] == name]
rng = np.random.default_rng(7)

def load(path):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).astype(np.float64)
def filt(x, f, kind, order=2): return sosfilt(butter(order, np.array(f) / (SR / 2), kind, output='sos'), x)
def db(x): return 10 ** (x / 20)
def t_(n): return np.arange(n) / SR
def tone(f, n, f2=None, shape='sin'):
    ph = 2 * np.pi * np.cumsum(np.linspace(f, f2 or f, n)) / SR
    if shape == 'saw': return 2 * ((ph / (2 * np.pi)) % 1) - 1
    if shape == 'tri': return 2 * np.abs(2 * ((ph / (2 * np.pi)) % 1) - 1) - 1
    return np.sin(ph)
def adsr(n, a, d): t = t_(n); return np.minimum(t / max(a, 1e-4), 1) * np.exp(-t / d)
def add(track, x, at, gain=1.0, pan=0.0):
    i = int(at * SR); x = x[:max(0, len(track) - i)]
    if i < 0: x = x[-i:]; i = 0
    l, r = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
    track[i:i + len(x), 0] += x * gain * l * 1.414; track[i:i + len(x), 1] += x * gain * r * 1.414
def blank(): return np.zeros((N, 2))
def norm(x, peak=0.9): return x / (np.abs(x).max() + 1e-9) * peak

# ---- 1. Voiceover: take 1, cut at its own pauses, each sentence placed just after its shot starts ------------------------
# The cut points are the silences ffmpeg's silencedetect found in vo-take1.mp3 (-35 dB, 0.25 s).
VO_SRC = load(os.path.join(HERE, 'assets/audio/vo-take1.mp3'))
VO = [  # (start in take, end in take, where it goes in the ad, line)
    (0.00, 2.95, 0.30, 'Ever feel like your phone only knows one buzz?'),
    (3.40, 7.30, 3.80, 'Meet Thrum. It turns sound into something you can feel.'),
    (7.70, 11.00, 9.00, 'Set an audio file, or even a video, as your ringtone...'),
    (11.26, 14.60, 12.90, '...and when someone calls, your phone vibrates to its beat.'),
    (14.98, 18.66, 17.80, 'Play the songs already on your phone, and feel every beat.'),
    (19.03, 19.97, 23.30, 'Videos too.'),
    (20.35, 22.78, 26.40, 'Pick how it looks, and how it feels.'),
    (23.10, 25.12, 30.40, 'And it all stays on your phone.'),
    (25.54, 26.13, 33.85, 'Thrum.'),
    (26.46, 28.08, 34.70, 'Coming soon to Android.'),
]
vo = blank(); vo_mask = np.zeros(N)
for a, b, at, line in VO:
    seg = VO_SRC[int(a * SR):int(b * SR)].copy(); f = int(0.04 * SR); seg[:f] *= np.linspace(0, 1, f); seg[-f:] *= np.linspace(1, 0, f)
    add(vo, seg, at); vo_mask[int(at * SR):int((at + b - a) * SR)] = 1
    print(f'VO {at:5.2f}-{at + b - a:5.2f}  {line}')
vo = filt(vo.T, 90, 'high').T            # take the rumble out from under the voice
vo = norm(vo, 0.85)

# ---- 2. Music, made here. F major, F - C - Dm - Bb, one chord per bar (2 s) ---------------------------------------------
# Sections follow the shots: an intro with one dull buzz (the "one buzz" line), the groove from Meet Thrum, a breakdown
# for "it all stays on your phone", and a riser that lands on the logo.
NOTE = lambda m: 440 * 2 ** ((m - 69) / 12)
CHORDS = [[53, 57, 60], [48, 52, 55], [50, 53, 57], [46, 50, 53]]     # F, C, Dm, Bb (MIDI)
DROP, BREAK, LAND = 4.0, 30.0, 34.0
def chord_at(t): return CHORDS[int(t // 2) % 4]
kick, hats, bass, pad, arp, buzz, fx = blank(), blank(), blank(), blank(), blank(), blank(), blank()

def k_sound():
    n = int(0.45 * SR); return np.sin(2 * np.pi * np.cumsum(np.geomspace(150, 45, n)) / SR) * adsr(n, 0.001, 0.13)
def hat_sound(open_=False):
    n = int((0.18 if open_ else 0.05) * SR); return filt(rng.standard_normal(n), 7000, 'high') * adsr(n, 0.0005, 0.05 if open_ else 0.012)
def clap_sound():
    n = int(0.25 * SR); x = filt(rng.standard_normal(n), [900, 5000], 'band'); e = adsr(n, 0.001, 0.06)
    for d in (0.008, 0.016): e[int(d * SR):] += adsr(n - int(d * SR), 0.0005, 0.05) * 0.6
    return x * e

pump = np.ones(N)                         # sidechain: everything ducks a little on each kick
for i in range(int(LEN / BEAT)):
    t = i * BEAT
    if DROP <= t < BREAK or LAND <= t < LAND + 2.5:
        add(kick, k_sound(), t); s = int(t * SR); n = int(0.3 * SR); pump[s:s + n] = np.minimum(pump[s:s + n], 1 - 0.55 * np.exp(-t_(n) / 0.09))
        add(hats, hat_sound(i % 2 == 1), t + BEAT / 2, 0.35 if i % 2 else 0.22, pan=0.25)
        if i % 2 == 1: add(hats, clap_sound(), t, 0.5, pan=-0.1)
    if DROP <= t < BREAK or LAND <= t < LAND + 2.5:     # bass: root on the beat, octave on the off-beat
        r = chord_at(t)[0] - 12; n = int(0.45 * SR)
        add(bass, tone(NOTE(r), n, shape='tri') * adsr(n, 0.005, 0.25), t, 0.9)
        n2 = int(0.2 * SR); add(bass, tone(NOTE(r + 12), n2, shape='tri') * adsr(n2, 0.003, 0.08), t + BEAT / 2, 0.35)
for bar in range(int(LEN // 2) + 1):      # pad: soft detuned saws, low-passed, whole bar
    t = bar * 2.0; n = int(2.1 * SR); x = np.zeros(n)
    for m in chord_at(t):
        for det in (-0.12, 0.12): x += tone(NOTE(m + det), n, shape='saw')
    x = filt(x, 1400 if t < DROP else 2400, 'low') * np.minimum(np.minimum(t_(n) / 0.25, 1), np.minimum((2.1 - t_(n)) / 0.3, 1))
    add(pad, x, t, 0.12, pan=0)
step = BEAT / 4                           # arp: 16th-note plucks over the chord, only in the groove
for i in range(int(LEN / step)):
    t = i * step
    if not (DROP + 2.0 <= t < BREAK or LAND <= t < LAND + 2.0): continue
    m = chord_at(t)[[0, 1, 2, 1][i % 4]] + 12 + (12 if (i // 8) % 2 else 0); n = int(0.18 * SR)
    add(arp, filt(tone(NOTE(m), n, shape='saw'), 3200, 'low') * adsr(n, 0.002, 0.05), t, 0.22, pan=0.35 if i % 2 else -0.35)
# the one dull buzz: a flat 170 Hz rattle under the first line, cut dead when the phone flies out
n = int(2.6 * SR); bz = filt(np.sign(np.sin(2 * np.pi * 170 * t_(n))) * (0.6 + 0.4 * np.sin(2 * np.pi * 4 * t_(n)) ** 2), 900, 'low')
for on in (0.4, 1.3):                     # two flat buzzes, like a phone on a table
    m = int(0.55 * SR); add(buzz, bz[:m] * np.minimum(np.minimum(t_(m) / 0.01, 1), np.minimum((0.55 - t_(m)) / 0.02, 1)), on, 0.5)
# calls: the phone vibrating to the beat (a low rumble on each kick while the call rings)
for t in ev('beat'):
    if 13.0 <= t < 17.5:
        m = int(0.22 * SR); add(buzz, filt(rng.standard_normal(m), [60, 220], 'band') * adsr(m, 0.004, 0.07) * 3, t, 0.5)

music = (kick * 0.9 + hats * 0.6 + bass * 0.8 + arp + buzz) + pad * pump[:, None]
music[:, 0] *= pump ** 0.5; music[:, 1] *= pump ** 0.5
# duck the music under the voice (about 7 dB, eased in and out so it breathes, not pumps)
w = int(0.25 * SR); cs = np.concatenate([np.zeros(w // 2 + 1), np.cumsum(vo_mask), np.full(w // 2, vo_mask.sum())])
duck = (cs[w:w + N] - cs[:N]) / w        # a moving average done with a running sum (np.convolve here took minutes)
music *= db(-7 * np.clip(duck, 0, 1))[:, None]
fade = np.ones(N); e = int(36.0 * SR); fade[e:] = np.linspace(1, 0, N - e) ** 2
music *= fade[:, None]

# ---- 3. Sound effects on the page's own beats ------------------------------------------------------------------------
def whoosh(dur, lo, hi):
    n = int(dur * SR); x = rng.standard_normal(n); out = np.zeros(n); seg = 512
    for i in range(0, n - seg, seg // 2):
        u = i / n; f = lo + (hi - lo) * np.sin(np.pi * u); out[i:i + seg] += filt(x[i:i + seg], [max(f * 0.6, 40), min(f * 1.5, 20000)], 'band') * np.hanning(seg)
    return out * np.sin(np.pi * np.arange(n) / n) ** 2
def pop(f=620, f2=200, d=0.035): n = int(0.2 * SR); return tone(f, n, f2) * adsr(n, 0.002, d)
def tick(f=1900): n = int(0.06 * SR); return filt(rng.standard_normal(n), [2500, 9000], 'band') * adsr(n, 0.0005, 0.006) + tone(f, n) * adsr(n, 0.0005, 0.012) * 0.6
def soft_hit(f=110): n = int(1.0 * SR); return tone(f, n, 40) * adsr(n, 0.002, 0.22)
def riser(d=2.5): n = int(d * SR); u = np.arange(n) / n; return (filt(rng.standard_normal(n), [800, 7000], 'band') * 0.5 + tone(220, n, 880) * 0.3) * u ** 2.6
def place(x, at, gain_db, align='peak', pan=0.0):
    if align == 'peak': at -= np.argmax(np.abs(x)) / SR
    elif align == 'end': at -= len(x) / SR
    add(fx, x, at, db(gain_db), pan)
place(norm(whoosh(0.7, 300, 3500)), ev('phone-in')[0], -24)                     # the phone flies out
place(norm(soft_hit(95)), ev('burst')[0], -14); place(norm(pop(900, 300, 0.05)), ev('burst')[0], -20)   # the opening burst
place(norm(whoosh(0.6, 400, 4000)), 8.35, -27)                                    # the push to My Haptics
for i, t in enumerate(ev('file-land')): place(norm(pop(700 + 120 * i, 260)), t, -18, pan=-0.2 + 0.4 * i)  # the two files land
place(norm(tick(1700)), 10.6, -24); place(norm(tick(2100)), 11.7, -22)          # tap the menu, pick "Set as ringtone"
place(norm(soft_hit(80)), ev('ring-flood')[0], -15)                               # the bell's ring floods dark
fl = ev('flood')
place(norm(pop(520, 180, 0.05)), fl[0], -19)                                      # into the songs
place(norm(tick(2000)), ev('tap')[0], -21); place(norm(whoosh(0.7, 500, 3000)), ev('tap')[0] + 0.75, -28)   # tap a song, it grows into the player
place(norm(whoosh(0.9, 250, 2600)), ev('turn')[0] + 0.45, -25)                    # the card turns into the video
place(norm(pop(640, 220, 0.05)), fl[1], -19)                                      # make it yours
for i in range(3): place(norm(whoosh(0.4, 600, 5000)), fl[1] + 0.5 + i * 0.5, -31, pan=(-0.4, 0.4, 0)[i])  # the styles fly out
place(norm(soft_hit(70)), fl[2], -17)                                             # nothing leaves your phone
place(norm(riser(2.6)), ev('logo')[0], -20, align='end')                          # riser lands on the logo
place(norm(soft_hit(55)), ev('logo')[0], -11); place(norm(pop(980, 440, 0.08)), ev('logo')[0], -22)

# ---- 4. Mix: voice on top, music about 10 dB under, effects between --------------------------------------------------
mix = vo * db(-3) + norm(music, 0.9) * db(-12) + norm(fx, 0.9) * db(-9)
mix = np.tanh(mix * 1.2) / 1.2                                                     # gentle safety limiter
def wav(path, x):
    x = np.clip(x, -1, 1); p = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 's16le', '-ar', str(SR), '-ac', '2', '-i', '-', path], input=(x * 32767).astype(np.int16).tobytes()); p.check_returncode()
wav(os.path.join(OUT, 'stems', 'voice.wav'), vo); wav(os.path.join(OUT, 'stems', 'music.wav'), norm(music)); wav(os.path.join(OUT, 'stems', 'sfx.wav'), norm(fx))
wav(os.path.join(OUT, 'thrum-v3-sound.wav'), mix)
print('peak', round(20 * np.log10(np.abs(mix).max()), 1), 'dBFS ->', os.path.join(OUT, 'thrum-v3-sound.wav'))
