# Raw screen recording + events.json -> user-friendly tutorial:
#   left: zoomed screen (follows the action), right: step panel (what, where, steps, tip, result)
#   voice per step, subtitles (on/off), chapters inside the MP4, one short clip per tool, PDF quick guide.
import json, os, subprocess, sys, zipfile
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import guide

OUT = os.environ.get('TUT_OUT', '/tmp/tut')
REC = os.environ.get('TUT_REC', os.path.join(OUT, 'rec.mkv'))
VOICE = os.path.join(HERE, 'voice')
NAME = os.environ.get('TUT_NAME', 'FreeCAD-Lite-Tutorial')
FPS = 25
W, H = 1920, 1080
PW = 470                      # panel width
VW, VH = W - PW, H            # video area
SW, SH = int(os.environ.get('TUT_SW', 1920)), int(os.environ.get('TUT_SH', 1080))   # screen size
FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
FONTB = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
AMBER = (240, 150, 20)
BG = (28, 29, 34)
_f = {}


def font(size, bold=False):
    k = (size, bold)
    if k not in _f:
        _f[k] = ImageFont.truetype(FONTB if bold else FONT, size)
    return _f[k]


def wrap(d, text, f, width):
    out = []
    for para in text.split('\n'):
        line = ''
        for w in para.split(' '):
            t = (line + ' ' + w).strip()
            if d.textlength(t, font=f) <= width:
                line = t
            else:
                if line:
                    out.append(line)
                line = w
        out.append(line)
    return out


def text_block(d, x, y, text, f, width, fill, gap=6):
    for ln in wrap(d, text, f, width):
        d.text((x, y), ln, font=f, fill=fill)
        y += f.size + gap
    return y


SC = dict((s['id'], s) for s in guide.SCENES)
TOOLS = [s for s in guide.SCENES if s['n']]


# ---------------------------------------------------------------- panel
_pc = {}


def panel(sid, k, result=None):
    key = (sid, k, result)
    if key in _pc:
        return _pc[key]
    s = SC[sid]
    im = Image.new('RGB', (PW, H), BG)
    d = ImageDraw.Draw(im)
    x, wd = 26, PW - 52
    y = 26
    if s['n']:
        d.text((x, y), 'TOOL %d OF %d' % (s['n'], len(TOOLS)), font=font(20, True), fill=AMBER)
    else:
        d.text((x, y), 'FREECAD LITE', font=font(20, True), fill=AMBER)
    y += 34
    y = text_block(d, x, y, s['title'], font(36, True), wd, (255, 255, 255), 4) + 6
    y = text_block(d, x, y, s['what'], font(21), wd, (200, 202, 210), 4) + 14
    if s['where']:
        d.text((x, y), 'WHERE', font=font(17, True), fill=(150, 152, 160))
        y += 24
        lines = wrap(d, s['where'], font(21, True), wd - 24)
        h = len(lines) * 27 + 16
        d.rounded_rectangle((x, y, x + wd, y + h), 8, fill=(52, 44, 30), outline=AMBER, width=2)
        yy = y + 8
        for ln in lines:
            d.text((x + 12, yy), ln, font=font(21, True), fill=(255, 196, 90))
            yy += 27
        y += h + 18
    d.text((x, y), 'STEPS', font=font(17, True), fill=(150, 152, 160))
    y += 26
    for i, (t, _) in enumerate(s['steps']):
        f = font(21, i == k)
        lines = wrap(d, t, f, wd - 56)
        h = len(lines) * 27 + 14
        if i == k:
            d.rounded_rectangle((x - 6, y - 4, x + wd + 4, y + h - 2), 8, fill=AMBER)
            col, ncol, nfill = (20, 20, 20), (255, 255, 255), (20, 20, 20)
        elif i < k:
            col, ncol, nfill = (140, 142, 150), (30, 30, 30), (110, 170, 120)
        else:
            col, ncol, nfill = (225, 226, 232), (30, 30, 30), (90, 92, 100)
        d.ellipse((x, y + 1, x + 30, y + 31), fill=nfill)
        n = '%d' % (i + 1) if not (i < k) else 'v'
        if i < k:
            d.line((x + 8, y + 16, x + 13, y + 22, x + 23, y + 9), fill=(255, 255, 255), width=3)
        else:
            tw = d.textlength(n, font=font(18, True))
            d.text((x + 15 - tw / 2, y + 5), n, font=font(18, True), fill=ncol)
        yy = y + 3
        for ln in lines:
            d.text((x + 44, yy), ln, font=f, fill=col)
            yy += 27
        y += h + 6
    y += 8
    if result:
        lines = wrap(d, result, font(20, True), wd - 24)
        h = len(lines) * 26 + 40
        if y + h < H - 170:
            d.rounded_rectangle((x, y, x + wd, y + h), 8, fill=(30, 70, 44), outline=(80, 190, 110), width=2)
            d.text((x + 12, y + 8), 'RESULT', font=font(16, True), fill=(140, 230, 160))
            yy = y + 32
            for ln in lines:
                d.text((x + 12, yy), ln, font=font(20, True), fill=(235, 255, 240))
                yy += 26
            y += h + 12
    if s['tip']:
        lines = wrap(d, s['tip'], font(19), wd - 24)
        h = len(lines) * 25 + 40
        top = H - h - 26
        d.rounded_rectangle((x, top, x + wd, top + h), 8, fill=(40, 42, 50))
        d.text((x + 12, top + 8), 'TIP', font=font(16, True), fill=AMBER)
        yy = top + 32
        for ln in lines:
            d.text((x + 12, yy), ln, font=font(19), fill=(220, 222, 228))
            yy += 25
    _pc[key] = im
    return im


# ---------------------------------------------------------------- title cards (intro / outro)
def toc_card(title, sub):
    im = Image.new('RGB', (VW, VH), (22, 23, 28))
    d = ImageDraw.Draw(im)
    d.text((70, 60), title, font=font(54, True), fill=AMBER)
    d.text((72, 132), sub, font=font(26), fill=(220, 222, 230))
    half = (len(TOOLS) + 1) // 2
    for i, s in enumerate(TOOLS):
        cx = 72 + (i // half) * 680
        cy = 210 + (i % half) * 70
        d.rounded_rectangle((cx, cy, cx + 46, cy + 46), 8, fill=AMBER)
        n = str(s['n'])
        tw = d.textlength(n, font=font(22, True))
        d.text((cx + 23 - tw / 2, cy + 10), n, font=font(22, True), fill=(20, 20, 20))
        d.text((cx + 62, cy + 2), s['title'], font=font(24, True), fill=(255, 255, 255))
        d.text((cx + 62, cy + 31), s['where'].split('>')[-1].strip(), font=font(15), fill=(150, 152, 162))
    return im


# ---------------------------------------------------------------- events -> timeline
ev = json.load(open(os.path.join(OUT, 'events.json')))
DPR = ev.get('dpr', 1.0)
E = ev['events']
rec0 = float(open(os.path.join(OUT, 'rec_start')).read().strip())
T0 = E[0]['t']
t_end = [e for e in E if e['kind'] == 'end'][0]['t'] + 0.5
LEN = t_end - T0
SKIP = T0 - rec0                 # seconds into the recording where the video starts

scenes, steps, focus, infos = [], [], [], []
cur = None
for e in E:
    t = e['t'] - T0
    if e['kind'] == 'scene':
        cur = e['id']
        scenes.append((t, cur))
    elif e['kind'] == 'step':
        steps.append((t, e['id'], e['k']))
    elif e['kind'] == 'focus':
        focus.append((t, e['rect']))
    elif e['kind'] == 'info':
        infos.append((t, cur, e['text'].replace('\n', '  ')))
scene_end = {}
for i, (t, sid) in enumerate(scenes):
    scene_end[sid] = scenes[i + 1][0] if i + 1 < len(scenes) else LEN


def at(lst, t, default=None):
    r = default
    for item in lst:
        if item[0] <= t:
            r = item
        else:
            break
    return r


# focus rect -> padded rect with the video area's shape
A = VW / float(VH)


def shape(r):
    x, y, w, h = r
    pad = 50
    x, y, w, h = x - pad, y - pad, w + 2 * pad, h + 2 * pad
    w, h = max(w, 860), max(h, 860 / A)
    if w / h < A:
        nw = h * A
        x -= (nw - w) / 2
        w = nw
    else:
        nh = w / A
        y -= (nh - h) / 2
        h = nh
    if w > SW:
        w, h = SW, SW / A
    if h > SH:
        h = SH
        w = min(SW, h * A)
    x = min(max(0, x), SW - w)
    y = min(max(0, y), SH - h)
    return (x, y, w, h)


FULL = shape((0, 0, SW, SH))
F = [(t, shape(r)) for t, r in focus]


def ease(f):
    return f * f * (3 - 2 * f)


def crop_at(t):
    prev, nxt = None, None
    for i, (ft, r) in enumerate(F):
        if ft <= t:
            prev = i
    if prev is None:
        return FULL
    t1, r1 = F[prev]
    r0 = F[prev - 1][1] if prev > 0 else FULL
    f = min(1.0, (t - t1) / 0.7)
    f = ease(f)
    return tuple(a + (b - a) * f for a, b in zip(r0, r1))


# ---------------------------------------------------------------- audio
def build_audio():
    inputs, filt, labels = [], [], []
    for i, (t, sid, k) in enumerate(steps):
        p = os.path.join(VOICE, '%s_%d.mp3' % (sid, k))
        if not os.path.isfile(p):
            continue
        n = len(labels)
        inputs += ['-i', p]
        ms = int(t * 1000)
        filt.append('[%d:a]adelay=%d|%d,aresample=44100,aformat=channel_layouts=stereo[a%d]' % (n, ms, ms, n))
        labels.append('[a%d]' % n)
    filt.append('%samix=inputs=%d:normalize=0:dropout_transition=0,apad,atrim=0:%.2f,loudnorm=I=-16:TP=-1.5[aout]'
                % (''.join(labels), len(labels), LEN))
    out = os.path.join(OUT, 'voice.m4a')
    fs = os.path.join(OUT, 'audio_filter.txt')
    open(fs, 'w').write(';'.join(filt))
    subprocess.check_call(['ffmpeg', '-y', '-v', 'error'] + inputs + ['-filter_complex_script', fs, '-map', '[aout]',
                           '-c:a', 'aac', '-b:a', '128k', out])
    return out


# ---------------------------------------------------------------- subtitles + chapters
def ts(t, comma=True):
    h, r = divmod(max(0.0, t), 3600)
    m, s = divmod(r, 60)
    return '%02d:%02d:%06.3f' % (h, m, s) if not comma else ('%02d:%02d:%06.3f' % (h, m, s)).replace('.', ',')


SUBS = []


def split_say(say, mx=110):
    import re
    parts = [x.strip() for x in re.split(r'(?<=[.!?])\s+', say) if x.strip()]
    out = []
    for p in parts:
        while len(p) > mx:
            cut = max(p.rfind(', ', 0, mx), p.rfind(' ', 0, mx) if p.rfind(', ', 0, mx) < mx // 2 else -1)
            if cut <= 0:
                cut = p.rfind(' ', 0, mx)
            out.append(p[:cut + 1].strip())
            p = p[cut + 1:].strip()
        out.append(p)
    merged = []
    for c in out:
        if merged and (len(c) < 25 or len(merged[-1]) < 25) and len(merged[-1]) + len(c) < mx + 20:
            merged[-1] += ' ' + c
        else:
            merged.append(c)
    return merged


def build_srt():
    dur = json.load(open(os.path.join(VOICE, 'durations.json')))
    out, n = [], 1
    for t, sid, k in steps:
        say = SC[sid]['steps'][k][1]
        d = dur.get('%s_%d' % (sid, k), 3.0)
        chunks = split_say(say)
        total = sum(len(c) for c in chunks)
        st = t
        for c in chunks:
            ln = d * len(c) / float(total)
            out.append('%d\n%s --> %s\n%s\n' % (n, ts(st), ts(st + ln), c))
            SUBS.append((st, st + ln, c))
            n += 1
            st += ln
    p = os.path.join(OUT, NAME + '.srt')
    open(p, 'w', encoding='utf-8').write('\n'.join(out))
    return p


def chapters():
    lines = [';FFMETADATA1', 'title=FreeCAD Lite tutorial: DXF and shop tools']
    txt = []
    for i, (t, sid) in enumerate(scenes):
        s = SC[sid]
        name = ('%d. %s' % (s['n'], s['title'])) if s['n'] else s['title']
        end = scene_end[sid]
        lines += ['[CHAPTER]', 'TIMEBASE=1/1000', 'START=%d' % int(t * 1000), 'END=%d' % int(end * 1000), 'title=' + name]
        m, sec = divmod(int(t), 60)
        txt.append('%d:%02d %s' % (m, sec, name))
    p = os.path.join(OUT, 'chapters.ffmeta')
    open(p, 'w').write('\n'.join(lines) + '\n')
    open(os.path.join(OUT, 'chapters.txt'), 'w').write('\n'.join(txt) + '\n')
    return p


# ---------------------------------------------------------------- frames
_sc = {}


def draw_sub(frame, text):
    if text not in _sc:
        f = font(32, True)
        d0 = ImageDraw.Draw(frame)
        lines = wrap(d0, text, f, VW - 260)
        wmax = max(d0.textlength(l, font=f) for l in lines)
        bw, bh = int(wmax) + 44, len(lines) * 42 + 22
        im = Image.new('RGBA', (bw, bh), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((0, 0, bw - 1, bh - 1), 10, fill=(0, 0, 0, 190))
        y = 10
        for l in lines:
            tw = d.textlength(l, font=f)
            d.text(((bw - tw) / 2, y), l, font=f, fill=(255, 255, 120))
            y += 42
        _sc[text] = im
    im = _sc[text]
    frame.paste(im, ((VW - im.width) // 2, VH - im.height - 36), im)


def compose():
    dec = subprocess.Popen(['ffmpeg', '-v', 'error', '-ss', '%.3f' % SKIP, '-i', REC, '-t', '%.3f' % LEN,
                            '-vf', 'fps=%d,scale=%d:%d' % (FPS, SW, SH), '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                           stdout=subprocess.PIPE, bufsize=10 ** 8)
    vout = os.path.join(OUT, 'video_only.mp4')
    enc = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H),
                            '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '22',
                            '-pix_fmt', 'yuv420p', vout], stdin=subprocess.PIPE)
    intro = toc_card('FreeCAD Lite', 'DXF workbench + shop tools: every tool, step by step')
    outro = toc_card('Thank you for watching', 'Jump to any tool with the chapters. Keep the PDF quick guide at the machine.')
    shots = {}
    want = dict((sid, scene_end[sid] - 1.0) for _, sid in scenes)
    n = int(LEN * FPS)
    size = SW * SH * 3
    i = 0
    while i < n:
        raw = dec.stdout.read(size)
        if len(raw) < size:
            break
        t = i / float(FPS)
        sc = at(scenes, t)
        sid = sc[1] if sc else scenes[0][1]
        st = at([x for x in steps if x[1] == sid], t)
        k = st[2] if st else 0
        inf = at([x for x in infos if x[1] == sid], t)
        frame = Image.new('RGB', (W, H), (14, 14, 16))
        if sid in ('intro', 'outro'):
            frame.paste(intro if sid == 'intro' else outro, (0, 0))
        else:
            src = Image.frombuffer('RGB', (SW, SH), raw, 'raw', 'RGB', 0, 1)
            x, y, w, h = crop_at(t)
            s = min(VW / w, VH / h)
            ow, oh = int(w * s), int(h * s)
            view = src.resize((ow, oh), Image.BILINEAR, box=(x, y, x + w, y + h))
            frame.paste(view, ((VW - ow) // 2, (VH - oh) // 2))
            if sid in want and t >= want[sid] and sid not in shots:
                shots[sid] = view.copy()
        sub = [c for a, b, c in SUBS if a <= t < b]
        if sub:
            draw_sub(frame, sub[0])
        frame.paste(panel(sid, k, inf[2] if inf else None), (VW, 0))
        enc.stdin.write(frame.tobytes())
        i += 1
        if i % 500 == 0:
            print('frame', i, '/', n, flush=True)
    enc.stdin.close()
    enc.wait()
    dec.kill()
    return vout, shots


# ---------------------------------------------------------------- PDF quick guide
def pdf(shots):
    pw, ph = 1240, 1754
    pages = []
    cover = Image.new('RGB', (pw, ph), 'white')
    d = ImageDraw.Draw(cover)
    d.rectangle((0, 0, pw, 200), fill=BG)
    d.text((70, 50), 'FreeCAD Lite: quick guide', font=font(56, True), fill=AMBER)
    d.text((72, 128), 'DXF workbench + shop tools. One page per tool.', font=font(26), fill='white')
    y = 260
    for s in TOOLS:
        d.text((80, y), '%2d.' % s['n'], font=font(26, True), fill=(200, 110, 0))
        d.text((140, y), s['title'], font=font(26, True), fill=(20, 20, 20))
        d.text((560, y + 3), s['where'], font=font(20), fill=(90, 90, 90))
        d.text((pw - 140, y), 'p.%d' % (s['n'] + 1), font=font(22), fill=(90, 90, 90))
        y += 56
    pages.append(cover)
    for s in TOOLS:
        p = Image.new('RGB', (pw, ph), 'white')
        d = ImageDraw.Draw(p)
        d.rectangle((0, 0, pw, 150), fill=BG)
        d.text((60, 30), 'TOOL %d OF %d' % (s['n'], len(TOOLS)), font=font(22, True), fill=AMBER)
        d.text((60, 62), s['title'], font=font(50, True), fill='white')
        y = 180
        y = text_block(d, 60, y, s['what'], font(28), pw - 120, (30, 30, 30)) + 10
        if s['where']:
            d.rounded_rectangle((60, y, pw - 60, y + 60), 10, fill=(255, 243, 222), outline=AMBER, width=3)
            d.text((80, y + 15), 'Where:  ' + s['where'], font=font(25, True), fill=(140, 70, 0))
            y += 85
        shot = shots.get(s['id'])
        if shot is not None:
            sw = pw - 120
            sh = int(shot.height * sw / shot.width)
            if sh > 640:
                sh = 640
                sw = int(shot.width * sh / shot.height)
            p.paste(shot.resize((sw, sh), Image.LANCZOS), ((pw - sw) // 2, y))
            d.rectangle(((pw - sw) // 2 - 1, y - 1, (pw + sw) // 2, y + sh), outline=(180, 180, 180), width=2)
            y += sh + 30
        d.text((60, y), 'Steps', font=font(30, True), fill=(20, 20, 20))
        y += 48
        for i, (t, _) in enumerate(s['steps']):
            d.ellipse((60, y, 100, y + 40), fill=AMBER)
            n = str(i + 1)
            tw = d.textlength(n, font=font(24, True))
            d.text((80 - tw / 2, y + 6), n, font=font(24, True), fill='white')
            y = text_block(d, 120, y + 4, t, font(26), pw - 200, (25, 25, 25)) + 14
        if s['tip']:
            y += 10
            lines = wrap(d, s['tip'], font(24), pw - 180)
            h = 60 + 32 * len(lines)
            d.rounded_rectangle((60, y, pw - 60, y + h), 10, fill=(238, 240, 245))
            d.text((84, y + 14), 'Tip', font=font(24, True), fill=(200, 110, 0))
            yy = y + 48
            for ln in lines:
                d.text((84, yy), ln, font=font(24), fill=(40, 40, 40))
                yy += 32
        d.text((60, ph - 60), 'FreeCAD Lite by A.S.P.   Video chapter %d' % s['n'], font=font(18), fill=(130, 130, 130))
        pages.append(p)
    out = os.path.join(OUT, NAME + '-Quick-Guide.pdf')
    pages[0].save(out, save_all=True, append_images=pages[1:], resolution=150)
    return out


# ---------------------------------------------------------------- main
def main():
    audio = build_audio()
    srt = build_srt()
    meta = chapters()
    vout, shots = compose()
    final = os.path.join(OUT, NAME + '.mp4')
    subprocess.check_call(['ffmpeg', '-y', '-v', 'error', '-i', vout, '-i', audio, '-i', meta,
                           '-map', '0:v', '-map', '1:a', '-map_metadata', '2', '-map_chapters', '2',
                           '-c:v', 'copy', '-c:a', 'copy',
                           '-metadata:s:a:0', 'language=eng', '-shortest', '-movflags', '+faststart', final])
    # one short clip per tool
    zp = os.path.join(OUT, NAME + '-Clips.zip')
    with zipfile.ZipFile(zp, 'w', zipfile.ZIP_STORED) as z:
        for t, sid in scenes:
            s = SC[sid]
            if not s['n']:
                continue
            c = os.path.join(OUT, '%02d-%s.mp4' % (s['n'], s['title'].replace(' ', '-').replace(':', '')))
            subprocess.check_call(['ffmpeg', '-y', '-v', 'error', '-ss', '%.2f' % t, '-i', final, '-t', '%.2f' % (scene_end[sid] - t),
                                   '-map', '0:v', '-map', '0:a', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '23',
                                   '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', c])
            z.write(c, os.path.basename(c))
            os.remove(c)
    g = pdf(shots)
    subprocess.check_call(['ffmpeg', '-y', '-v', 'error', '-i', final, '-vf', 'fps=1/15,scale=480:-2,tile=6x6',
                           '-frames:v', '1', '-update', '1', os.path.join(OUT, 'contact.png')])
    print(open(os.path.join(OUT, 'chapters.txt')).read())
    for p in (final, zp, g, srt):
        print(os.path.basename(p), os.path.getsize(p))


if __name__ == '__main__':
    main()
