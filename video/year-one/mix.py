#!/usr/bin/env python3
"""Short cut (1:27) of the year-one film, composed scene by scene on the beat of the shortened song.

Strong or funny photos stand still on the whole screen for two seconds. The rest arrive as collages:
four tiles flying in from the corners with a print dropped on top, grids popping in, prints tossed on
the table, bands sliding in from the sides. Clips play full-screen, one second each.

usage: mix.py ends <out.jpg>                  the last frame of every scene, for checking layouts
       mix.py stills <out.jpg> t1 t2 ...      full frames at given times
       mix.py render <out.mp4> --audio <wav>  render (the audio comes from: wall.py audio)
"""
import math, os, subprocess, sys
import numpy as np, cv2
from PIL import Image, ImageOps
import edit
from edit import W, H, FPS, BASE, IMGS, VIDS, local_file, Photo, Clip, text_layer, vignette_mask
from wall import T0, T_TOTAL, cover_geom

BEAT = 0.5
GAP = 6
HW, HH = (W - GAP) // 2, (H - GAP) // 2            # quadrant tile
PAPER = (236, 242, 245)                           # warm white print border (BGR)


def tb(b):
    return T0 + BEAT * b


def ease(p):
    return 1 - (1 - p) ** 3


def back(p, s=1.5):
    p -= 1
    return 1 + p * p * ((s + 1) * p + s)


def tile(n, tw, th, fx=.5, fy=.5, z=1.0, crop=None):
    im = ImageOps.exif_transpose(Image.open(local_file(IMGS[n]))).convert('RGB')
    if crop:
        l, t, r, b = crop
        im = im.crop((int(l * im.width), int(t * im.height), int(r * im.width), int(b * im.height)))
    nw, nh, x0, y0 = cover_geom(im.width, im.height, tw, th, fx, fy, z)
    im = im.resize((nw, nh), Image.LANCZOS).crop((x0, y0, x0 + tw, y0 + th))
    return cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2BGR)


def as_print(img, rot, border=16):
    """White border, a small tilt and a soft shadow. Returns colour and alpha."""
    img = cv2.copyMakeBorder(img, border, border, border, border, cv2.BORDER_CONSTANT, value=PAPER)
    hh, ww = img.shape[:2]
    pad = 44
    rad = math.radians(rot)
    c, s = abs(math.cos(rad)), abs(math.sin(rad))
    nw, nh = int(ww * c + hh * s) + 2 * pad, int(ww * s + hh * c) + 2 * pad
    M = cv2.getRotationMatrix2D((ww / 2, hh / 2), rot, 1.0)
    M[0, 2] += nw / 2 - ww / 2
    M[1, 2] += nh / 2 - hh / 2
    col = cv2.warpAffine(img, M, (nw, nh), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    a = cv2.warpAffine(np.full((hh, ww), 255, np.uint8), M, (nw, nh), flags=cv2.INTER_LINEAR, borderValue=0)
    af = a.astype(np.float32) / 255
    sh = cv2.GaussianBlur(af, (0, 0), 13) * 0.6
    sh = np.roll(np.roll(sh, 12, axis=0), 5, axis=1)
    out_a = af + sh * (1 - af)
    colf = col.astype(np.float32) * (af / np.maximum(out_a, 1e-4))[..., None]
    return colf.clip(0, 255).astype(np.uint8), (out_a * 255).astype(np.uint8)


def blit(canvas, img, a, cx, cy, scale=1.0, alpha=1.0):
    if scale != 1.0:
        img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_LINEAR)
        if a is not None:
            a = cv2.resize(a, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_LINEAR)
    h, w = img.shape[:2]
    x0, y0 = int(round(cx - w / 2)), int(round(cy - h / 2))
    xa, ya, xb, yb = max(0, x0), max(0, y0), min(W, x0 + w), min(H, y0 + h)
    if xa >= xb or ya >= yb:
        return
    src = img[ya - y0:yb - y0, xa - x0:xb - x0]
    if a is None and alpha >= 1.0:
        canvas[ya:yb, xa:xb] = src
        return
    if a is None:
        al = np.full(src.shape[:2] + (1,), int(alpha * 255), np.uint16)
    else:
        al = ((a[ya - y0:yb - y0, xa - x0:xb - x0].astype(np.uint16) * int(alpha * 256)) >> 8)[..., None]
    dst = canvas[ya:yb, xa:xb].astype(np.uint16)
    canvas[ya:yb, xa:xb] = ((dst * (255 - al) + src.astype(np.uint16) * al + 127) // 255).astype(np.uint8)


# ---------- scenes ----------
class Still:
    """One picture on the whole screen, not moving."""

    def __init__(self, n, fx=.5, fy=.5, z=1.0, fit=False, bgk=0.55):
        sh = dict(p=n, f0=(fx, fy, z), f1=(fx, fy, z))
        if fit:
            sh.update(base='fit', bgk=bgk)
        self.img = Photo(sh).frame(0.0)

    def render(self, tau):
        return self.img


class Play:
    """A clip on the whole screen."""
    count = 0

    def __init__(self, v, ss, beats, z=1.0, fx=.5, fy=.5, extra=0.0, speed=1.0, flash=False):
        Play.count += 1
        self.flash = flash                      # a short white flash on the cut that ends this clip
        self.clip = Clip(1000 + Play.count, dict(v=v, ss=ss, z=z, fx=fx, fy=fy, speed=speed), beats * BEAT + extra)

    def render(self, tau):
        return self.clip.frame_at(int(round(tau * FPS)))


class Collage:
    def __init__(self, items):
        self.items = items
        self.prev = None          # (scene, tau of its last frame); set by the film
        self.bg0 = self.bg1 = None

    def backdrop(self, tau):
        if self.bg0 is None:
            src = self.prev[0].render(self.prev[1]) if self.prev else np.zeros((H, W, 3), np.uint8)
            self.bg0 = src.copy()
            small = cv2.resize(src, (W // 8, H // 8), interpolation=cv2.INTER_AREA)
            small = cv2.GaussianBlur(small, (0, 0), 6).astype(np.float32)
            g = small.mean(axis=2, keepdims=True)
            small = (g + (small - g) * 0.75) * 0.34
            self.bg1 = cv2.resize(small.clip(0, 255).astype(np.uint8), (W, H), interpolation=cv2.INTER_CUBIC)
        p = min(tau / 0.22, 1.0)
        return self.bg1.copy() if p >= 1 else cv2.addWeighted(self.bg1, p, self.bg0, 1 - p, 0)

    def render(self, tau):
        fr = self.backdrop(tau)
        for it in self.items:
            if tau < it['t']:
                continue
            p = min((tau - it['t']) / it['dur'], 1.0)
            if p >= 1.0:
                blit(fr, it['img'], it['a'], it['cx'], it['cy'])
            elif it['kind'] == 'slide':
                e = ease(p)
                blit(fr, it['img'], it['a'], it['cx'] + it['dx'] * (1 - e), it['cy'] + it['dy'] * (1 - e))
            elif it['kind'] == 'pop':
                blit(fr, it['img'], it['a'], it['cx'], it['cy'], scale=0.5 + 0.5 * back(p), alpha=min(p / 0.3, 1.0))
            else:   # 'drop': a print tossed in from a corner
                e = ease(p)
                blit(fr, it['img'], it['a'], it['cx'] + it['dx'] * (1 - e), it['cy'] + it['dy'] * (1 - e),
                     scale=1 + 0.16 * (1 - e), alpha=min(p / 0.25, 1.0))
        return fr


def corners(tr, tl, br, bl, centre, cw=520, ch=660, crot=-4.0):
    """Four tiles fly in from the four corners, then a print lands in the middle."""
    items = []
    spots = [(tr, W - HW / 2, HH / 2, 1, -1), (tl, HW / 2, HH / 2, -1, -1),
             (br, W - HW / 2, H - HH / 2, 1, 1), (bl, HW / 2, H - HH / 2, -1, 1)]
    for k, (spec, cx, cy, sx, sy) in enumerate(spots):
        items.append(dict(img=tile(spec[0], HW, HH, **spec[1]), a=None, cx=cx, cy=cy, kind='slide',
                          dx=sx * (HW + 40), dy=sy * (HH + 40), t=k * 0.5, dur=0.42))
    img, a = as_print(tile(centre[0], cw, ch, **centre[1]), crot)
    items.append(dict(img=img, a=a, cx=W / 2, cy=860, kind='pop', t=2.0, dur=0.45))
    return Collage(items)


def grid6(specs, tw=HW, th=(H - 2 * GAP) // 3):
    """Two columns, three rows; tiles slide in from their own side, one a beat."""
    items = []
    for k, spec in enumerate(specs):
        col, row = k % 2, k // 2                     # first of each row on the right
        cx = W - tw / 2 if col == 0 else tw / 2
        cy = th / 2 + row * (th + GAP)
        items.append(dict(img=tile(spec[0], tw, th, **spec[1]), a=None, cx=cx, cy=cy, kind='slide',
                          dx=(tw + 40) * (1 if col == 0 else -1), dy=0, t=k * 0.5, dur=0.4))
    return Collage(items)


def stack3(specs, step=0.25):
    """Three full-width bands sliding in from alternate sides."""
    th = (H - 2 * GAP) // 3
    items = []
    for k, spec in enumerate(specs):
        items.append(dict(img=tile(spec[0], W, th, **spec[1]), a=None, cx=W / 2, cy=th / 2 + k * (th + GAP),
                          kind='slide', dx=(W + 40) * (1 if k % 2 == 0 else -1), dy=0, t=k * step, dur=0.4))
    return Collage(items)


def trio(top, right, left, top_h=760):
    """A wide band on top, two tall tiles below."""
    bh = H - top_h - GAP
    return Collage([
        dict(img=tile(top[0], W, top_h, **top[1]), a=None, cx=W / 2, cy=top_h / 2, kind='slide', dx=0, dy=-(top_h + 40), t=0.0, dur=0.4),
        dict(img=tile(right[0], HW, bh, **right[1]), a=None, cx=W - HW / 2, cy=top_h + GAP + bh / 2, kind='slide', dx=HW + 40, dy=bh + 40, t=0.25, dur=0.4),
        dict(img=tile(left[0], HW, bh, **left[1]), a=None, cx=HW / 2, cy=top_h + GAP + bh / 2, kind='slide', dx=-(HW + 40), dy=bh + 40, t=0.5, dur=0.4),
    ])


def prints(slots, step=0.5, times=None):
    """Prints tossed onto the table. slot = (photo, crop, cx, cy, w, h, tilt)."""
    items = []
    for k, (n, kw, cx, cy, w, h, rot) in enumerate(slots):
        img, a = as_print(tile(n, w, h, **kw), rot)
        items.append(dict(img=img, a=a, cx=cx, cy=cy, kind='drop', dx=(700 if cx > W / 2 else -700),
                          dy=(900 if cy > H / 2 else -900), t=times[k] if times else k * step, dur=0.5))
    return Collage(items)


PORTRAIT4 = [(305, 470, 600, 800, -5.0), (775, 560, 600, 800, 4.0), (300, 1350, 600, 800, 3.5), (780, 1440, 600, 800, -4.0)]
PORTRAIT6 = [(290, 345, 500, 640, -4.0), (790, 385, 500, 640, 5.0), (300, 955, 500, 640, 3.0),
             (790, 995, 500, 640, -3.0), (285, 1565, 500, 640, -5.0), (795, 1595, 500, 640, 4.0)]
PORTRAIT5 = [(290, 345, 500, 610, -4.0), (790, 375, 500, 610, 4.5), (290, 1545, 500, 610, 3.5),
             (790, 1575, 500, 610, -4.0), (540, 960, 620, 650, -2.0)]      # the last one lands in the middle
QUICK4 = [0.0, 0.0, 0.5, 1.0]                     # drop times for a four-print scene that lasts three seconds
MIXED4 = [(290, 410, 540, 720, -5.0), (790, 450, 540, 720, 4.0), (500, 1095, 860, 645, 3.0), (585, 1585, 860, 645, -3.5)]


def with_slots(specs, slots):
    return [(n, kw) + s for (n, kw), s in zip(specs, slots)]


def build():
    """(beats, scene, date caption) in order, from beat 12 (bar 3)."""
    P = lambda n, **kw: (n, kw)
    return [
        (4, Still(20), None),
        # the hall before the work, slowed a touch so the finger snap lands on the downbeat that follows
        (8, Play(6, 0.03, 8, speed=0.9375, flash=True), None),
        (8, corners(P(16, fy=.42), P(30, fy=.40), P(27), P(28, fy=.45), P(42, fy=.42)), None),
        (4, Still(39, fy=.45), None),
        (8, prints(with_slots([P(38, fy=.45), P(25, fy=.36), P(34, fy=.42), P(43, fx=.62, fy=.45),
                               P(36, fy=.365)], PORTRAIT5)), None),
        (8, grid6([P(45, fy=.42), P(55, fx=.57), P(47, fx=.45, crop=(0, .215, 1, .785)),
                   P(59, fy=.40), P(69, fy=.40), P(67, fy=.45)]), 'דצמבר 2025'),
        (4, Still(87), None),
        (8, prints(with_slots([P(61, fy=.38), P(85, fy=.40), P(75, fy=.45), P(84, fy=.38),
                               P(94, fx=.55), P(101)], PORTRAIT6)), None),
        (4, Still(90, fy=.62, z=1.15), None),
        (4, stack3([P(62, fy=.52, z=1.1), P(98, fy=.56), P(103)]), None),
        (2, Play(11, 2.5, 2), 'ינואר 2026'),
        (2, Play(18, 5.5, 2), None),
        (8, corners(P(128, fy=.38, z=1.5), P(133, fy=.36), P(157, fx=.57), P(145, fy=.47, z=1.5), P(148), cw=620, ch=465, crot=3.5), None),
        (2, Play(22, 1.5, 2), None),
        (2, Still(282, fy=.40), None),
        (4, Still(606, fx=.44, fy=.42, z=1.45, fit=True), None),
        (4, stack3([P(286, fy=.5), P(267, fy=.44), P(300, fy=.5)]), None),
        (2, Play(34, 1.2, 2), 'פברואר 2026'),
        (2, Play(91, 15.8, 2), None),
        (4, Still(396, fy=.62, z=1.3), None),
        (6, prints(with_slots([P(330, fx=.42, fy=.44, z=1.15), P(398, fy=.42), P(604), P(603)], MIXED4), times=QUICK4), 'אביב 2026'),
        (4, Play(41, 1.3, 4), None),
        (2, Play(53, 3.8, 2, z=1.45, fx=.55, fy=.8), None),
        (4, Still(601, fx=.46), 'קיץ 2026'),
        (4, stack3([P(605), P(423, fy=.47), P(441, fy=.6)]), None),
        (4, trio(P(451, fy=.45), P(422, fx=.57), P(426, fx=.55)), None),
        (2, Play(56, 1.8, 2), None),
        (2, Play(89, 2.5, 2), None),
        (4, Still(424, fit=True, bgk=0.6), None),
        (4, Still(602, fx=.42, z=1.05), 'סתיו 2026'),
        (8, corners(P(462, fx=.35), P(488, fx=.6, z=1.1), P(491, fx=.38, fy=.68, z=1.15), P(497, fx=.6, fy=.42, z=1.1),
                    P(479, fy=.52), cw=640, ch=480, crot=-3.5), None),
        (2, Play(90, 12.2, 2), 'נובמבר 2026'),
        (2, Play(83, 67.6, 2, z=1.6, fx=.45, fy=.42), None),
        (6, prints(with_slots([P(503, fx=.45, z=1.1), P(512), P(510), P(511, fy=.62, z=1.25)], MIXED4), times=QUICK4), None),
        (2, Play(81, 2.5, 2, extra=0.7), None),
    ]


class Film:
    def __init__(self):
        os.makedirs(BASE + '/clips', exist_ok=True)
        self.sign = Photo(dict(p=21, f0=(.5, .46, 1.0), f1=(.5, .38, 1.10)))
        self.t_lobby = tb(6)
        self.lobby = Clip(990, dict(v=2, ss=0.8), 2.4)
        self.hall = Still(5)
        self.segs, self.caps = [], []
        b = 12
        prev = (self.hall, 0.0)
        for beats, sc, cap in build():
            if isinstance(sc, Collage):
                sc.prev = prev
            self.segs.append((tb(b), tb(b + beats), sc))
            if cap:
                self.add_cap(cap, tb(b) + 0.25, 2.3)
            prev = (sc, beats * BEAT - 1 / FPS)
            b += beats
        self.t_final = tb(b) - 0.5
        self.flashes = [t1 for t0, t1, sc in self.segs if getattr(sc, 'flash', False)]
        self.final = Photo(dict(p=435, f0=(.5, .62, 1.33), f1=(.5, .5, 1.0), base='fit', bgk=0.85, ease=True))
        self.add_cap('נובמבר 2025', 0.9, 2.2)
        et = edit.END_TEXT
        rgb, al, y0, y1 = text_layer(et['lines'], et['y'], et['sizes'], et['weights'], spacing=et.get('spacing', 22))
        self.caps.append(dict(t0=self.t_final + 1.5, dur=1e9, rgb=rgb, al=al, y0=y0, y1=y1, scrim=True))
        self.vig8 = np.repeat((vignette_mask() * 255).astype(np.uint8), 3, axis=2)
        ys = np.arange(H, dtype=np.float32)
        self.scrim = (np.clip((ys - 1250) / 420, 0, 1) ** 1.3)[:, None, None]
        self.nframes = round(T_TOTAL * FPS)
        print(f'{len(self.segs)} scenes, wall ends at {tb(b):.2f}s, last picture from {self.t_final:.2f}s, film {T_TOTAL:.2f}s')

    def add_cap(self, text, t0, dur):
        rgb, al, y0, y1 = text_layer([text], 1500, [56], [500])
        self.caps.append(dict(t0=t0, dur=dur, rgb=rgb, al=al, y0=y0, y1=y1))

    def body(self, t):
        if t < self.t_lobby:
            fr = self.sign.frame(min(t / (self.t_lobby + 0.25), 1))
            if t > self.t_lobby - 0.25:                     # short dissolve into the lobby walk
                a = (t - (self.t_lobby - 0.25)) / 0.5
                fr = cv2.addWeighted(self.lobby.frame_at(int(round((t - self.t_lobby + 0.25) * FPS))), a, fr, 1 - a, 0)
            return fr
        if t < tb(10):
            if t < self.t_lobby + 0.25:
                a = (t - (self.t_lobby - 0.25)) / 0.5
                return cv2.addWeighted(self.lobby.frame_at(int(round((t - self.t_lobby + 0.25) * FPS))), a,
                                       self.sign.frame(1.0), 1 - a, 0)
            return self.lobby.frame_at(int(round((t - self.t_lobby + 0.25) * FPS)))
        if t < tb(12):
            return self.hall.render(0)
        for t0, t1, sc in self.segs:
            if t < t1:
                return sc.render(t - t0)
        t0, t1, sc = self.segs[-1]
        return sc.render(t - t0)

    def frame(self, n):
        t = n / FPS
        fr = None
        if t < self.t_final + 1.0:
            fr = self.body(t)
        if t >= self.t_final:
            fin = self.final.frame(min((t - self.t_final) / (T_TOTAL - self.t_final), 1))
            if fr is not None:
                a = (t - self.t_final) / 1.0
                a = a * a * (3 - 2 * a)
                fr = cv2.addWeighted(fin, a, fr, 1 - a, 0)
            else:
                fr = fin
        for tf in self.flashes:
            lt = t - tf
            if 0 <= lt < 0.2:
                a = 0.5 * (1 - lt / 0.2) ** 2
                fr = cv2.addWeighted(fr, 1 - a, np.full_like(fr, 255), a, 0)
        fr = cv2.multiply(fr, self.vig8, scale=1 / 255.0)
        for c in self.caps:
            lt = t - c['t0']
            if 0 <= lt <= c['dur']:
                a = min(lt / 0.5, 1.0) * min(max((c['dur'] - lt) / 0.5, 0), 1.0)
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


def cmd_ends(out):
    F = Film()
    ims = []
    for t0, t1, sc in F.segs:
        fr = F.frame(int((t1 - 0.05) * FPS))
        fr = cv2.resize(fr, (216, 384), interpolation=cv2.INTER_AREA)
        cv2.putText(fr, f'{t0:.1f}', (6, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 5)
        cv2.putText(fr, f'{t0:.1f}', (6, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (60, 235, 255), 2)
        ims.append(fr)
    cols = 9
    while len(ims) % cols:
        ims.append(np.zeros_like(ims[0]))
    cv2.imwrite(out, np.vstack([np.hstack(ims[i:i + cols]) for i in range(0, len(ims), cols)]), [cv2.IMWRITE_JPEG_QUALITY, 86])


def cmd_stills(out, times, size=(405, 720)):
    F = Film()
    ims = [cv2.resize(F.frame(round(t * FPS)), size, interpolation=cv2.INTER_AREA) for t in sorted(times)]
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


if __name__ == '__main__':
    c = sys.argv[1]
    if c == 'ends':
        cmd_ends(sys.argv[2])
    elif c == 'stills':
        cmd_stills(sys.argv[2], [float(v) for v in sys.argv[3:]])
    elif c == 'render':
        cmd_render(sys.argv[2], sys.argv[sys.argv.index('--audio') + 1])
