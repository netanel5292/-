#!/usr/bin/env python3
"""Short cut (about 1:27) of the year-one film. Every photo and clip stays in: after a two-shot opening
they flow up the screen as a wall (pairs of portrait tiles, full-width tiles for groups), and the film
comes to rest on the final group photo. The song is shortened by one jump inside the chorus.

usage: wall.py audio <song> <out.wav>          build the shortened song
       wall.py strip <out.jpg>                 the whole wall as one reduced picture, for checking framing
       wall.py stills <out.jpg> t1 t2 ...      full frames at given times
       wall.py render <out.mp4> --audio <wav>  render the film
"""
import math, os, subprocess, sys
import numpy as np, cv2
from PIL import Image, ImageOps, ImageDraw, ImageFont
import edit
from edit import W, H, FPS, HERE, BASE, IMGS, VIDS, local_file, Photo, text_layer, vignette_mask

T0, BAR = 0.27, 2.0
KEEP_BARS, JUMP_TO_BAR, SONG_END = 32, 92, 207.0      # play bars 0-31, then jump to bar 92 (the last chorus)
T_TOTAL = T0 + KEEP_BARS * BAR + (SONG_END - (T0 + JUMP_TO_BAR * BAR))   # 87.0 s
STEP = 18                                            # scroll, pixels per frame (540 px/s)
GAP = 6
N_SCROLL0 = round((T0 + 4 * BAR) * FPS)              # the wall starts moving on bar 4
T_FINAL = T0 + 37 * BAR - 0.5                        # the last picture comes in on bar 37
XF_FINAL = 1.0
BG = (18, 16, 16)


def P(n, kind, fx=.5, fy=.5, z=1.0, **k):
    return dict(p=n, kind=kind, fx=fx, fy=fy, z=z, **k)


def V(n, kind, mid, fx=.5, fy=.5, z=1.0, **k):
    return dict(v=n, kind=kind, mid=mid, fx=fx, fy=fy, z=z, **k)


def D(text):
    return dict(div=text)


# kind 'h' = half-width tile (two side by side), 'w' = full-width tile. mid = the moment of a clip to centre on.
WALL = [
    P(20, 'h', fy=.47), V(2, 'h', 12.2), P(5, 'w'),
    P(16, 'h', fy=.42), P(30, 'h', fy=.38), P(27, 'h', fy=.47), P(28, 'h', fy=.45),
    P(39, 'h', fy=.5), V(6, 'h', 2.6), P(38, 'h', fy=.5), P(42, 'h', fy=.5), P(43, 'w', fy=.42),
    D('דצמבר 2025'),
    P(45, 'h', fy=.45), P(55, 'h', fx=.57), P(47, 'w', crop=(0, .215, 1, .785)),
    P(61, 'h', fy=.42), P(59, 'h', fy=.45), P(62, 'w', fy=.52, z=1.1),
    P(69, 'h', fy=.42), P(67, 'h', fy=.45), P(90, 'w', fy=.56),
    P(85, 'h', fy=.42), P(75, 'h', fy=.45), P(86, 'w', fy=.45),
    P(94, 'h', fx=.55), P(101, 'h', fy=.45), P(98, 'w', fy=.56), P(103, 'w'),
    D('ינואר 2026'),
    P(128, 'h', fy=.37, z=1.3), P(133, 'h', fy=.38), V(11, 'h', 3.15, fy=.6), P(157, 'h', fx=.57),
    P(148, 'w', fy=.45), P(145, 'w', fy=.47), V(18, 'h', 6.15, fy=.45), V(22, 'h', 2.0, fy=.55),
    P(282, 'h', fy=.42), P(300, 'h', fx=.45, fy=.48), P(606, 'w', fy=.45),
    P(287, 'w', fx=.42, fy=.5, z=1.6), P(267, 'w', fy=.44),
    D('פברואר 2026'),
    P(330, 'h', fx=.42, fy=.44, z=1.2), V(34, 'h', 2.0, fy=.55), P(396, 'h', fy=.6, z=1.15), P(398, 'h', fy=.42),
    D('אביב 2026'),
    P(604, 'w', fy=.47), V(41, 'h', 3.35), V(91, 'h', 16.45, fy=.45), P(603, 'w'),
    D('קיץ 2026'),
    P(601, 'w', fy=.57), P(605, 'w'), V(53, 'h', 4.85, fx=.52, fy=.59, z=1.3), P(422, 'h', fx=.57, fy=.56, z=1.1),
    V(56, 'w', 2.25, fy=.6), P(423, 'w', fy=.47), P(424, 'w', fy=.56, h=1000),
    P(426, 'h', fx=.55), P(451, 'h', fx=.46), P(441, 'w', fy=.58),
    D('סתיו 2026'),
    P(602, 'w', fy=.54), P(462, 'h', fx=.35), P(488, 'h', fx=.6, z=1.1),
    V(90, 'h', 12.5, win=(11.5, 13.5)), P(491, 'h', fx=.4, fy=.65, z=1.1),
    D('נובמבר 2026'),
    P(497, 'h', fx=.6, fy=.4, z=1.1), P(503, 'h', fx=.45, fy=.52, z=1.15), P(510, 'w'),
    V(83, 'h', 68.4, fx=.48, fy=.47, z=1.45), P(512, 'h'), P(511, 'w', fy=.64, z=1.25),
    V(81, 'w', 3.25, fy=.58), V(89, 'w', 3.9, fy=.52),
]
INTRO_PHOTO = dict(p=21, f0=(.5, .46, 1.0), f1=(.5, .36, 1.14))
INTRO_CLIP = dict(v=2, ss=0.8)
FINAL = dict(p=435, f0=(.5, .62, 1.33), f1=(.5, .5, 1.0), base='fit', bgk=0.85, ease=True)
HALF_W = (W - GAP) // 2


def layout():
    """Rows with y positions; heights scaled so the wall ends exactly as the last picture arrives."""
    rows, pend = [], None
    for it in WALL:
        if 'div' in it:
            assert pend is None, it
            rows.append(dict(h=150, tiles=[], div=it['div']))
        elif it['kind'] == 'w':
            assert pend is None, it
            rows.append(dict(h=it.get('h', 690), tiles=[dict(it=it, x=0, w=W)]))
        elif pend is None:
            pend = it
        else:   # the earlier picture of a pair sits on the right (Hebrew reading order)
            rows.append(dict(h=720, tiles=[dict(it=pend, x=W - HALF_W, w=HALF_W), dict(it=it, x=0, w=HALF_W)]))
            pend = None
    assert pend is None
    travel = STEP * (round((T_FINAL + XF_FINAL) * FPS) - N_SCROLL0) + 40
    base = sum(r['h'] for r in rows) + GAP * (len(rows) - 1)
    k = (travel - GAP * (len(rows) - 1)) / (base - GAP * (len(rows) - 1))
    y = 0
    for r in rows:
        r['h'] = int(round(r['h'] * k / 2)) * 2
        r['y'] = y
        y += r['h'] + GAP
    return rows, y - GAP, k


def cover_geom(sw, sh, tw, th, fx, fy, z):
    k = max(tw / sw, th / sh) * z
    nw, nh = max(tw, int(round(sw * k))), max(th, int(round(sh * k)))
    x0 = int(round(min(max(fx * nw - tw / 2, 0), nw - tw)))
    y0 = int(round(min(max(fy * nh - th / 2, 0), nh - th)))
    return nw, nh, x0, y0


def photo_tile(it, tw, th):
    im = ImageOps.exif_transpose(Image.open(local_file(IMGS[it['p']]))).convert('RGB')
    if 'crop' in it:
        l, t, r, b = it['crop']
        im = im.crop((int(l * im.width), int(t * im.height), int(r * im.width), int(b * im.height)))
    nw, nh, x0, y0 = cover_geom(im.width, im.height, tw, th, it['fx'], it['fy'], it['z'])
    im = im.resize((nw, nh), Image.LANCZOS).crop((x0, y0, x0 + tw, y0 + th))
    return cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2BGR)


class ClipTile:
    """A clip cut to the tile's size, lasting as long as the tile is on screen."""

    def __init__(self, idx, it, tw, th):
        m = VIDS[it['v']]
        self.tw, self.th = tw, th
        self.nf = int(math.ceil((H + th) / STEP)) + 2
        dur_need = self.nf / FPS
        lo, hi = it.get('win', (0.0, m['dur'] - 0.05))
        avail = hi - lo
        if avail >= dur_need:
            speed, a = 1.0, min(max(it['mid'] - dur_need / 2, lo), hi - dur_need)
        else:
            speed, a = max(avail / dur_need, 0.5 if 'win' in it else 0.7), lo
        ew, eh = tw + (tw % 2), th + (th % 2)
        nw, nh, x0, y0 = cover_geom(m['w'], m['h'], ew, eh, it['fx'], it['fy'], it['z'])
        nw, nh = nw + (nw % 2), nh + (nh % 2)
        out = f'{BASE}/clips_wall/{idx:03d}.mp4'
        key = repr((it, tw, th, STEP, round(a, 3), speed))
        if not (os.path.exists(out) and os.path.exists(out + '.key') and open(out + '.key').read() == key):
            vf = (f'setpts=PTS/{speed},' if speed != 1.0 else '') + f'fps={FPS},scale={nw}:{nh}:flags=lanczos,crop={ew}:{eh}:{x0}:{y0}'
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{a:.3f}', '-t', f'{min(dur_need * speed + 0.3, hi - a):.3f}',
                            '-i', local_file(m), '-an', '-vf', vf, '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '13',
                            '-g', '1', '-pix_fmt', 'yuv420p', out], check=True)
            open(out + '.key', 'w').write(key)
        self.cap = cv2.VideoCapture(out)
        self.n = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self.pre = max(0, (self.nf - self.n) // 2)       # a short clip holds its first and last frame
        self.pos, self.last = 0, None

    def frame(self, k):
        k = max(0, min(k - self.pre, self.n - 1))
        if k != self.pos:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, k)
            self.pos = k
        ok, fr = self.cap.read()
        self.pos += 1
        if ok:
            self.last = fr[:self.th, :self.tw]
        return self.last


def divider(text, h):
    im = Image.new('RGB', (W, h), BG[::-1])
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype(f'{HERE}/fonts/heebo-300.ttf', 58)
    d.text((W // 2, h // 2), text, font=f, fill=(236, 232, 226), anchor='mm', direction='rtl', language='he')
    bb = d.textbbox((W // 2, h // 2), text, font=f, anchor='mm', direction='rtl', language='he')
    for x0, x1 in ((120, bb[0] - 40), (bb[2] + 40, W - 120)):
        d.line((x0, h // 2 + 2, x1, h // 2 + 2), fill=(92, 88, 84), width=2)
    return cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2BGR)


class Film:
    def __init__(self):
        os.makedirs(BASE + '/clips_wall', exist_ok=True)
        os.makedirs(BASE + '/clips', exist_ok=True)
        self.rows, self.hc, self.k = layout()
        self.nframes = round(T_TOTAL * FPS)
        idx = 0
        for r in self.rows:
            r['n_in'] = N_SCROLL0 + r['y'] // STEP          # first frame on which the row shows
            if 'div' in r:
                r['img'] = divider(r['div'], r['h'])
            for t in r['tiles']:
                it = t['it']
                if 'p' in it:
                    t['img'] = photo_tile(it, t['w'], r['h'])
                else:
                    t['clip'] = ClipTile(idx, it, t['w'], r['h'])
                idx += 1
        self.intro_photo = Photo(dict(INTRO_PHOTO))
        self.t_clip = T0 + 2 * BAR - 0.3                    # lobby clip dissolves in around bar 2
        self.intro_clip = edit.Clip(900, dict(INTRO_CLIP), 8.2)
        self.final = Photo(dict(FINAL))
        self.vig8 = np.repeat((vignette_mask() * 255).astype(np.uint8), 3, axis=2)
        self.caps = []
        rgb, al, y0, y1 = text_layer(['נובמבר 2025'], 1500, [56], [500])
        self.caps.append(dict(t0=0.9, dur=3.0, rgb=rgb, al=al, y0=y0, y1=y1))
        et = edit.END_TEXT
        rgb, al, y0, y1 = text_layer(et['lines'], et['y'], et['sizes'], et['weights'], spacing=et.get('spacing', 22))
        self.caps.append(dict(t0=T_FINAL + et['dt'], dur=1e9, rgb=rgb, al=al, y0=y0, y1=y1, scrim=True))
        ys = np.arange(H, dtype=np.float32)
        self.scrim = (np.clip((ys - 1250) / 420, 0, 1) ** 1.3)[:, None, None]

    def intro(self, t):
        if t < self.t_clip:
            return self.intro_photo.frame(min(t / (self.t_clip + 0.6), 1))
        c = self.intro_clip.frame_at(int(round((t - self.t_clip) * FPS)))
        if t < self.t_clip + 0.6:
            a = (t - self.t_clip) / 0.6
            a = a * a * (3 - 2 * a)
            return cv2.addWeighted(c, a, self.intro_photo.frame(min(t / (self.t_clip + 0.6), 1)), 1 - a, 0)
        return c

    def wall(self, n):
        s = STEP * max(0, n - N_SCROLL0)
        fr = np.empty((H, W, 3), np.uint8)
        fr[:] = BG
        if s < H:
            src = self.intro(n / FPS)
            fr[:H - s] = src[s:]
        top = H - s                                         # screen y of the wall's first row
        for r in self.rows:
            y = top + r['y']
            if y >= H or y + r['h'] <= 0:
                continue
            a, b = max(0, -y), min(r['h'], H - y)           # visible slice of the row
            if 'div' in r:
                fr[y + a:y + b] = r['img'][a:b]
            for t in r['tiles']:
                img = t['img'] if 'img' in t else t['clip'].frame(n - r['n_in'])
                fr[y + a:y + b, t['x']:t['x'] + t['w']] = img[a:b]
        return fr

    def frame(self, n):
        t = n / FPS
        if t < T_FINAL + XF_FINAL:
            fr = self.wall(n)
        if t >= T_FINAL:
            u = min((t - T_FINAL) / (T_TOTAL - T_FINAL), 1)
            fin = self.final.frame(u)
            if t < T_FINAL + XF_FINAL:
                a = (t - T_FINAL) / XF_FINAL
                a = a * a * (3 - 2 * a)
                fr = cv2.addWeighted(fin, a, fr, 1 - a, 0)
            else:
                fr = fin
        fr = cv2.multiply(fr, self.vig8, scale=1 / 255.0)
        for c in self.caps:
            lt = t - c['t0']
            if 0 <= lt <= c['dur']:
                a = min(lt / 0.6, 1.0) * min(max((c['dur'] - lt) / 0.6, 0), 1.0)
                if c.get('scrim'):
                    a = min(lt / 1.2, 1.0)
                    fr[1250:] = (fr[1250:].astype(np.float32) * (1 - 0.55 * a * self.scrim[1250:])).astype(np.uint8)
                al_ = c['al'] * a
                reg = fr[c['y0']:c['y1']].astype(np.float32)
                fr[c['y0']:c['y1']] = (reg * (1 - al_) + c['rgb'] * al_).astype(np.uint8)
        g = 1.0
        if t < 0.9:
            g = t / 0.9
        if t > T_TOTAL - 1.8:
            g = min(g, max((T_TOTAL - t) / 1.8, 0))
        if g < 1.0:
            fr = cv2.convertScaleAbs(fr, alpha=g * g * (3 - 2 * g))
        return fr


def cmd_strip(out, scale=3):
    """The whole wall, reduced, cut into columns side by side."""
    F = Film()
    full = np.empty((F.hc, W, 3), np.uint8)
    full[:] = BG
    for r in F.rows:
        if 'div' in r:
            full[r['y']:r['y'] + r['h']] = r['img']
        for t in r['tiles']:
            img = t['img'] if 'img' in t else t['clip'].frame(t['clip'].nf // 2)
            full[r['y']:r['y'] + r['h'], t['x']:t['x'] + t['w']] = img
    small = cv2.resize(full, (W // scale, F.hc // scale), interpolation=cv2.INTER_AREA)
    colh = 2000
    cols = [small[i:i + colh] for i in range(0, small.shape[0], colh)]
    sheet = np.full((colh, len(cols) * (W // scale + 8), 3), 60, np.uint8)
    for i, c in enumerate(cols):
        sheet[:c.shape[0], i * (W // scale + 8):i * (W // scale + 8) + W // scale] = c
    cv2.imwrite(out, sheet, [cv2.IMWRITE_JPEG_QUALITY, 84])
    print(f'rows {len(F.rows)}, wall height {F.hc}px, scale {F.k:.3f}, film {T_TOTAL:.2f}s, sheet {sheet.shape[1]}x{sheet.shape[0]}')


def cmd_stills(out, times):
    F = Film()
    # video tiles are read in order, so render the times in ascending order
    ims = [cv2.resize(F.frame(round(t * FPS)), (405, 720), interpolation=cv2.INTER_AREA) for t in sorted(times)]
    cv2.imwrite(out, np.hstack(ims), [cv2.IMWRITE_JPEG_QUALITY, 86])


def cmd_render(out, audio):
    F = Film()
    cmd = ['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
           '-i', audio, '-map', '0:v', '-map', '1:a', '-c:a', 'aac', '-b:a', '192k', '-t', f'{T_TOTAL:.3f}',
           '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p',
           '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-movflags', '+faststart', out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for n in range(F.nframes):
        p.stdin.write(F.frame(n).tobytes())
        if n % 300 == 0:
            print(f'{n / FPS:.0f}/{T_TOTAL:.0f}s', flush=True)
    p.stdin.close()
    p.wait()
    print('done', out)


def cmd_audio(song, out):
    """Bars 0-31, then straight into bar 92, joined just before the downbeat's kick."""
    import soundfile as sf
    sr = 44100
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', song, '-f', 'f32le', '-ac', '2', '-ar', str(sr), '-'], capture_output=True).stdout
    x = np.frombuffer(raw, np.float32).reshape(-1, 2)
    mono = x.mean(axis=1)

    def kick(t):   # onset of the low thump nearest to t
        a, b = int((t - 0.09) * sr), int((t + 0.09) * sr)
        seg = mono[a - 2048:b + 2048]
        hop, win = 32, 1024
        e = []
        for i in range(0, len(seg) - win, hop):
            sp = np.abs(np.fft.rfft(seg[i:i + win] * np.hanning(win)))
            e.append(sp[:5].sum())                         # below about 170 Hz
        d = np.diff(np.array(e))
        return (a - 2048 + (int(np.argmax(d)) + 1) * hop + win // 2) / sr

    ka, kb = kick(T0 + KEEP_BARS * BAR), kick(T0 + JUMP_TO_BAR * BAR)
    lead, xf = int(0.014 * sr), int(0.012 * sr)
    ia, ib = int(ka * sr) - lead, int(kb * sr) - lead
    w = np.linspace(0, np.pi / 2, xf, dtype=np.float32)[:, None]
    mid = x[ia - xf:ia] * np.cos(w) + x[ib - xf:ib] * np.sin(w)
    y = np.concatenate([x[:ia - xf], mid, x[ib:]])
    sf.write(out, y, sr, subtype='PCM_16')
    print(f'kick near bar {KEEP_BARS}: {ka:.4f}s, near bar {JUMP_TO_BAR}: {kb:.4f}s; joined at {ia / sr:.4f}s; new length {len(y) / sr:.2f}s')


if __name__ == '__main__':
    c = sys.argv[1]
    if c == 'audio':
        cmd_audio(sys.argv[2], sys.argv[3])
    elif c == 'strip':
        cmd_strip(sys.argv[2])
    elif c == 'stills':
        cmd_stills(sys.argv[2], [float(v) for v in sys.argv[3:]])
    elif c == 'render':
        cmd_render(sys.argv[2], sys.argv[sys.argv.index('--audio') + 1])
