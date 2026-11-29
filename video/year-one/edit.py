#!/usr/bin/env python3
"""Year-one memory film for Jew Jitsu Ashkelon: photo/video compositor.
usage: edit.py preview | render <out.mp4> [--audio song] [--cuts cuts.json]
"""
import json, os, subprocess, sys, math
import numpy as np, cv2
from PIL import Image, ImageOps, ImageDraw, ImageFont, ImageFilter, ImageChops
import pillow_heif
pillow_heif.register_heif_opener()

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.environ.get('JJ_VIDEO_WORK', '/tmp/jj-video')      # media_n/, clips/, sheets/ live here
W, H, FPS = 1080, 1920, 30
MAN = json.load(open(HERE + '/manifest.json'))
IMGS = {m['n']: m for m in MAN if m['kind'] == 'img'}
VIDS = {m['n']: m for m in MAN if m['kind'] == 'vid'}
sys.path.insert(0, HERE)
from shots import SHOTS, CAPTIONS, END_TEXT, SONG  # noqa


def local_file(m):
    return f"{BASE}/media_n/{m['file']}"


# ---------- photos ----------
class Photo:
    def __init__(self, sh):
        m = IMGS[sh['p']]
        im = Image.open(local_file(m))
        im = ImageOps.exif_transpose(im).convert('RGB')
        if 'crop' in sh:
            l, t, r, b = sh['crop']
            im = im.crop((int(l * im.width), int(t * im.height), int(r * im.width), int(b * im.height)))
        w, h = im.size
        base = sh.get('base', 'fill')
        s_fill = max(W / w, H / h)
        s_fit = min(W / w, H / h)
        self.s0 = s_fill if base == 'fill' else s_fit
        self.f0, self.f1 = sh['f0'], sh.get('f1', sh['f0'])
        self.ease = sh.get('ease', False)
        zmax = max(self.f0[2], self.f1[2])
        r = self.s0 * zmax                      # pre-resize so that max zoom is 1:1
        r = min(r, 2.2 * 1.0) if r > 1 else r
        nw, nh = max(2, round(w * r)), max(2, round(h * r))
        im2 = im.resize((nw, nh), Image.LANCZOS)
        self.src = cv2.cvtColor(np.asarray(im2), cv2.COLOR_RGB2BGR)
        self.r = r
        self.w, self.h = w, h
        # blurred background (only needed when the picture does not cover the frame)
        self.bg = None
        if self.s0 * min(self.f0[2], self.f1[2]) < s_fill * 0.999:
            b = im.resize((max(2, round(w * s_fill / 8)), max(2, round(h * s_fill / 8))), Image.BILINEAR)
            bw, bh = b.size
            b = b.crop(((bw - W // 8) // 2, (bh - H // 8) // 2, (bw - W // 8) // 2 + W // 8, (bh - H // 8) // 2 + H // 8))
            b = b.filter(ImageFilter.GaussianBlur(7)).resize((W, H), Image.BICUBIC)
            a = np.asarray(b).astype(np.float32)
            g = a.mean(axis=2, keepdims=True)
            a = (g + (a - g) * 0.7) * sh.get('bgk', 0.42)
            self.bg = cv2.cvtColor(a.clip(0, 255).astype(np.uint8), cv2.COLOR_RGB2BGR)

    def frame(self, u):
        """u in [0,1] across the shot."""
        if self.ease:
            u = 1 - (1 - u) ** 2.2
        fx = self.f0[0] + (self.f1[0] - self.f0[0]) * u
        fy = self.f0[1] + (self.f1[1] - self.f0[1]) * u
        z = self.f0[2] * (self.f1[2] / self.f0[2]) ** u
        k = self.s0 * z / self.r                 # pre-resized px -> output px
        sw, sh_ = self.src.shape[1], self.src.shape[0]
        dw, dh = sw * k, sh_ * k                 # displayed picture size
        cx, cy = fx * sw, fy * sh_
        # clamp or center
        if dw >= W:
            cx = min(max(cx, (W / 2) / k), sw - (W / 2) / k)
        else:
            cx = sw / 2
        if dh >= H:
            cy = min(max(cy, (H / 2) / k), sh_ - (H / 2) / k)
        else:
            cy = sh_ / 2
        M = np.array([[k, 0, W / 2 - k * cx], [0, k, H / 2 - k * cy]], dtype=np.float64)
        if self.bg is None:
            return cv2.warpAffine(self.src, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        pic = cv2.warpAffine(self.src, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        # feathered edges where the picture does not reach the frame border
        ys = np.arange(H, dtype=np.float32)
        y0, y1 = H / 2 - k * cy, H / 2 - k * cy + dh
        ay = np.ones(H, np.float32)
        if y0 > 0:
            ay = np.minimum(ay, np.clip((ys - y0) / 50.0, 0, 1))
        if y1 < H:
            ay = np.minimum(ay, np.clip((y1 - ys) / 50.0, 0, 1))
        xs = np.arange(W, dtype=np.float32)
        x0, x1 = W / 2 - k * cx, W / 2 - k * cx + dw
        ax = np.ones(W, np.float32)
        if x0 > 0:
            ax = np.minimum(ax, np.clip((xs - x0) / 50.0, 0, 1))
        if x1 < W:
            ax = np.minimum(ax, np.clip((x1 - xs) / 50.0, 0, 1))
        al = (ay[:, None] * ax[None, :])[:, :, None]
        al = al * al * (3 - 2 * al)
        return (pic.astype(np.float32) * al + self.bg.astype(np.float32) * (1 - al)).astype(np.uint8)


# ---------- video clips ----------
def clip_path(i):
    return f'{BASE}/clips/{i:03d}.mp4'


def make_clip(i, sh, total):
    """Extract [ss, ss+total] of the source as an intra-only 1080x1920@30 clip."""
    out = clip_path(i)
    key = json.dumps([sh, round(total, 3)], sort_keys=True)
    if os.path.exists(out) and os.path.exists(out + '.key') and open(out + '.key').read() == key:
        return out
    m = VIDS[sh['v']]
    fx, fy = sh.get('fx', 0.5), sh.get('fy', 0.5)
    z = sh.get('z', 1.0)
    speed = sh.get('speed', 1.0)
    vf = []
    if speed != 1.0:
        vf.append(f'setpts={1 / speed}*PTS')
    vf.append(f'fps={FPS}')
    if sh.get('base', 'fill') == 'fill':
        vf.append(f'scale={W}*{z}:{H}*{z}:force_original_aspect_ratio=increase:flags=lanczos')
        vf.append(f'crop={W}:{H}:(iw-{W})*{fx}:(ih-{H})*{fy}')
        fc = ','.join(vf)
    else:  # fit over blurred background
        pre = ','.join(vf)
        fc = (f'{pre},split[a][b];[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},'
              f'gblur=sigma=40,eq=brightness=-0.22:saturation=0.7[bg];'
              f'[b]scale={W}*{z}:-2:flags=lanczos,crop={W}:ih:(iw-{W})*{fx}:0[fg];[bg][fg]overlay=0:(H-h)/2')
    cmd = ['ffmpeg', '-v', 'error', '-y', '-ss', f"{sh['ss']:.3f}", '-t', f'{total * speed + 0.3:.3f}', '-i', local_file(m),
           '-an', '-filter_complex' if 'split' in fc else '-vf', fc, '-t', f'{total + 0.2:.3f}',
           '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '12', '-g', '1', '-pix_fmt', 'yuv420p', out]
    subprocess.run(cmd, check=True)
    open(out + '.key', 'w').write(key)
    return out


class Clip:
    def __init__(self, i, sh, total):
        self.path = make_clip(i, sh, total)
        self.cap = cv2.VideoCapture(self.path)
        self.n = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self.pos = 0
        self.last = None

    def frame_at(self, k):
        k = max(0, min(k, self.n - 1))
        if k != self.pos:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, k)
            self.pos = k
        ok, fr = self.cap.read()
        self.pos += 1
        if ok:
            self.last = fr
        return self.last


# ---------- timeline ----------
def build_timeline(shots, cuts=None):
    """Shot i starts x/2 before its downbeat, so the dissolve is centred on the beat."""
    tl = []
    bars = 0.0
    for i, sh in enumerate(shots):
        x = sh.get('x', 0.0)
        t = 0.0 if i == 0 else SONG['T0'] + SONG['BAR'] * bars - x / 2
        tl.append(dict(sh=sh, t=t, x=x, i=i))
        bars += sh['b']
    for i, e in enumerate(tl):
        nxt = tl[i + 1] if i + 1 < len(tl) else None
        e['d'] = (nxt['t'] if nxt else SONG['END']) - e['t']
        e['total'] = e['d'] + (nxt['x'] if nxt else 0.0)
    return tl, SONG['END']


def text_layer(lines, y, sizes, weights, alpha=255, spacing=18):
    """RGBA overlay with centered RTL text and a soft shadow."""
    lay = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    sh = Image.new('L', (W, H), 0)
    d = ImageDraw.Draw(lay)
    ds = ImageDraw.Draw(sh)
    yy = y
    for line, size, wt in zip(lines, sizes, weights):
        f = ImageFont.truetype(f'{HERE}/fonts/heebo-{wt}.ttf', size)
        kw = dict(font=f, anchor='ma', direction='rtl', language='he')
        ds.text((W // 2, yy + 3), line, fill=235, stroke_width=2, stroke_fill=235, **kw)
        d.text((W // 2, yy), line, fill=(255, 255, 255, alpha), **kw)
        yy += size + spacing
    sh = ImageChops.lighter(sh.filter(ImageFilter.GaussianBlur(3)), sh.filter(ImageFilter.GaussianBlur(14)))
    sh = ImageChops.lighter(sh, sh.filter(ImageFilter.GaussianBlur(30)).point(lambda v: min(255, int(v * 1.6))))
    shadow = Image.merge('RGBA', (Image.new('L', (W, H), 0),) * 3 + (sh,))
    out = Image.alpha_composite(shadow, lay)
    a = np.asarray(out).astype(np.float32)
    rgb = a[:, :, :3][:, :, ::-1].copy()     # BGR
    al = a[:, :, 3:4] / 255.0
    ys = np.where(al.max(axis=(1, 2)) > 0)[0]
    y0, y1 = (int(ys.min()), int(ys.max()) + 1) if len(ys) else (0, 1)
    return rgb[y0:y1], al[y0:y1], y0, y1


def vignette_mask():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) / math.sqrt(2)
    m = 1.0 - 0.20 * np.clip((r - 0.45) / 0.55, 0, 1) ** 2
    return m[:, :, None].astype(np.float32)


class Renderer:
    def __init__(self, shots, cuts=None):
        self.tl, self.T = build_timeline(shots, cuts)
        self.objs = {}
        self.vig = vignette_mask()
        os.makedirs(BASE + '/clips', exist_ok=True); os.makedirs(BASE + '/sheets', exist_ok=True)

    def obj(self, e):
        i = e['i']
        if i not in self.objs:
            sh = e['sh']
            self.objs[i] = Photo(sh) if 'p' in sh else Clip(i, sh, e['total'])
            for k in [k for k in self.objs if k < i - 2]:
                del self.objs[k]
        return self.objs[i]

    def shot_frame(self, e, tau):
        o = self.obj(e)
        if isinstance(o, Photo):
            return o.frame(min(max(tau / e['total'], 0), 1))
        return o.frame_at(int(round(tau * FPS)))

    def frame(self, t):
        act = [e for e in self.tl if e['t'] <= t < e['t'] + e['total']]
        if not act:
            act = [self.tl[-1]]
        fr = self.shot_frame(act[0], t - act[0]['t'])
        for e in act[1:]:
            a = (t - e['t']) / e['x'] if e['x'] > 0 else 1.0
            a = min(max(a, 0), 1)
            a = a * a * (3 - 2 * a)
            f2 = self.shot_frame(e, t - e['t'])
            fr = cv2.addWeighted(f2, a, fr, 1 - a, 0)
        return fr


def run_preview():
    """First & last frame of every shot, small, on contact sheets."""
    R = Renderer(SHOTS)
    F = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 20)
    cw, ch = 250, 444
    cells = []
    for e in R.tl:
        a = R.shot_frame(e, 0.0)
        a = cv2.resize(a, (cw, ch), interpolation=cv2.INTER_AREA)
        b = R.shot_frame(e, max(e['total'] - 1 / FPS, 0))
        b = cv2.resize(b, (cw, ch), interpolation=cv2.INTER_AREA)
        sh = e['sh']
        name = (f"P{sh['p']}" if 'p' in sh else f"V{sh['v']}")
        cells.append((a, f"{e['i']} {name} {e['t']:.1f}s"))
        cells.append((b, f"   b={sh['b']} d={e['d']:.1f}"))
    per = 16
    for s in range(0, len(cells), per):
        sheet = Image.new('RGB', (8 * cw, 2 * ch), (20, 20, 20))
        d = ImageDraw.Draw(sheet)
        for k, (im, lab) in enumerate(cells[s:s + per]):
            x, y = (k % 8) * cw, (k // 8) * ch
            sheet.paste(Image.fromarray(cv2.cvtColor(im, cv2.COLOR_BGR2RGB)), (x, y))
            bb = d.textbbox((x + 4, y + 4), lab, font=F)
            d.rectangle((bb[0] - 3, bb[1] - 3, bb[2] + 3, bb[3] + 3), fill=(0, 0, 0))
            d.text((x + 4, y + 4), lab, font=F, fill=(255, 235, 60))
        sheet.save(f'{BASE}/sheets/prev{s // per + 1:02d}.jpg', quality=82)
    print('total', R.T, 's;', len(R.tl), 'shots;', math.ceil(len(cells) / per), 'sheets')


class Compositor:
    def __init__(self, cuts=None):
        self.R = R = Renderer(SHOTS, cuts)
        self.T = R.T
        self.caps = []
        for c in CAPTIONS:
            e = R.tl[c['shot']]
            rgb, al, y0, y1 = text_layer([c['text']], c.get('y', 1500), [c.get("size", 56)], [c.get("w", 500)])
            self.caps.append(dict(t0=e['t'] + c.get('dt', 0.3), dur=c.get('dur', 3.0), rgb=rgb, al=al, y0=y0, y1=y1))
        e_last = R.tl[-1]
        et = END_TEXT
        rgb, al, y0, y1 = text_layer(et['lines'], et['y'], et['sizes'], et['weights'], spacing=et.get('spacing', 22))
        self.caps.append(dict(t0=e_last['t'] + et['dt'], dur=1e9, rgb=rgb, al=al, y0=y0, y1=y1, scrim=True))
        ys = np.arange(H, dtype=np.float32)
        self.scrim = (np.clip((ys - 1250) / 420, 0, 1) ** 1.3)[:, None, None]
        self.fade_in, self.fade_out = 0.9, 1.8
        self.vig8 = np.repeat((R.vig * 255).astype(np.uint8), 3, axis=2)

    def frame(self, t):
        fr = cv2.multiply(self.R.frame(t), self.vig8, scale=1 / 255.0)
        for c in self.caps:
            lt = t - c['t0']
            if 0 <= lt <= c['dur']:
                a = min(lt / 0.6, 1.0) * min(max((c['dur'] - lt) / 0.6, 0), 1.0)
                if c.get('scrim'):
                    a = min(lt / 1.2, 1.0)
                    low = fr[1250:].astype(np.float32) * (1 - 0.55 * a * self.scrim[1250:])
                    fr[1250:] = low.astype(np.uint8)
                al_ = c['al'] * a
                reg = fr[c['y0']:c['y1']].astype(np.float32)
                fr[c['y0']:c['y1']] = (reg * (1 - al_) + c['rgb'] * al_).astype(np.uint8)
        g = 1.0
        if t < self.fade_in:
            g = t / self.fade_in
        if t > self.T - self.fade_out:
            g = min(g, max((self.T - t) / self.fade_out, 0))
        if g < 1.0:
            fr = cv2.convertScaleAbs(fr, alpha=g * g * (3 - 2 * g))
        return fr


def run_index(out, cols=6, cw=300, ch=533):
    """One numbered thumbnail per shot, so a shot can be pointed at by number."""
    R = Renderer(SHOTS)
    F = ImageFont.truetype(f'{HERE}/fonts/heebo-500.ttf', 44)
    rows = math.ceil(len(R.tl) / cols)
    sheet = Image.new('RGB', (cols * cw, rows * ch), (16, 16, 18))
    d = ImageDraw.Draw(sheet)
    for e in R.tl:
        fr = cv2.resize(R.shot_frame(e, e['total'] / 2), (cw - 6, ch - 6), interpolation=cv2.INTER_AREA)
        k = e['i']
        x, y = (k % cols) * cw + 3, (k // cols) * ch + 3
        sheet.paste(Image.fromarray(cv2.cvtColor(fr, cv2.COLOR_BGR2RGB)), (x, y))
        tm = e['t'] + e['x'] / 2
        lab = f"{k + 1}  {int(tm // 60)}:{int(tm % 60):02d}"
        bb = d.textbbox((x + 10, y + 4), lab, font=F)
        d.rectangle((x, y, bb[2] + 12, bb[3] + 10), fill=(0, 0, 0))
        d.text((x + 10, y + 4), lab, font=F, fill=(255, 225, 60))
    sheet.save(out, quality=84)
    print('index', out, len(R.tl), 'shots')


def run_stills(times, out):
    C = Compositor()
    ims = []
    for t in times:
        t = C.T + t if t < 0 else t
        ims.append(cv2.resize(C.frame(t), (540, 960), interpolation=cv2.INTER_AREA))
    cv2.imwrite(out, np.hstack(ims), [cv2.IMWRITE_JPEG_QUALITY, 88])
    print('T', C.T)


def run_render(out, audio=None, cuts=None, audio_ss=0.0, t0=None, t1=None):
    C = Compositor(cuts)
    T = C.T
    a_start, a_end = (t0 or 0.0), (t1 or T)
    cmd = ['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-']
    if audio:
        cmd += ['-ss', f'{audio_ss + a_start:.3f}', '-i', audio]
        af = f'afade=t=out:st={a_end - a_start - 0.6:.3f}:d=0.6'
        cmd += ['-map', '0:v', '-map', '1:a', '-af', af, '-c:a', 'aac', '-b:a', '192k']
    else:
        cmd += ['-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo', '-map', '0:v', '-map', '1:a', '-c:a', 'aac', '-b:a', '64k']
    cmd += ['-t', f'{a_end - a_start:.3f}', '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p',
            '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-movflags', '+faststart', out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    n0, n1 = int(round(a_start * FPS)), int(round(a_end * FPS))
    for n in range(n0, n1):
        t = n / FPS
        p.stdin.write(C.frame(t).tobytes())
        if n % 300 == 0:
            print(f'{t:.0f}/{T:.0f}s', flush=True)
    p.stdin.close()
    p.wait()
    print('done', out, 'T=', T)


if __name__ == '__main__':
    if sys.argv[1] == 'preview':
        run_preview()
    elif sys.argv[1] == 'index':
        run_index(sys.argv[2])
    elif sys.argv[1] == 'stills':
        run_stills([float(x) for x in sys.argv[3:]], sys.argv[2])
    else:
        import argparse
        ap = argparse.ArgumentParser()
        ap.add_argument('cmd'); ap.add_argument('out'); ap.add_argument('--audio'); ap.add_argument('--cuts')
        ap.add_argument('--audio-ss', type=float, default=0.0)
        ap.add_argument('--t0', type=float); ap.add_argument('--t1', type=float)
        a = ap.parse_args()
        cuts = json.load(open(a.cuts)) if a.cuts else None
        run_render(a.out, a.audio, cuts, a.audio_ss, a.t0, a.t1)
