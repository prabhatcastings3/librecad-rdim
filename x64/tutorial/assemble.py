# Recording + timeline + voice clips -> FreeCAD-Lite-r19-Tutorial.mp4 (+ chapters list)
import json, os, subprocess
OUT = os.environ.get('TUT_OUT', '/tmp/tut')
tl = json.load(open(os.path.join(OUT, 'timeline.json')))
rec0 = float(open(os.path.join(OUT, 'rec_start')).read().strip())
script = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'script.json')))
chap = dict((s['id'], s['chapter']) for s in script)
start = tl[0]['t'] - rec0 - 0.3
end = tl[-1]['t'] - rec0 + 0.5
inputs, filt, labels = ['-ss', '%.3f' % start, '-to', '%.3f' % end, '-i', os.path.join(OUT, 'rec.mkv')], [], []
k = 1
lines = []
for s in tl[:-1]:
    off = s['t'] - rec0 - start + 0.5
    inputs += ['-i', os.path.join(OUT, s['id'] + '.mp3')]
    filt.append('[%d:a]adelay=%d|%d,aresample=44100[a%d]' % (k, off * 1000, off * 1000, k))
    labels.append('[a%d]' % k)
    m, sec = divmod(int(s['t'] - tl[0]['t']), 60)
    lines.append('%d:%02d %s' % (m, sec, chap.get(s['id'], s['id'])))
    k += 1
filt.append('%samix=inputs=%d:normalize=0:dropout_transition=0,loudnorm=I=-16:TP=-1.5[aout]' % (''.join(labels), k - 1))
out = os.path.join(OUT, 'FreeCAD-Lite-r19-Tutorial.mp4')
cmd = ['ffmpeg', '-y', '-v', 'error', '-stats'] + inputs + ['-filter_complex', ';'.join(filt), '-map', '0:v', '-map', '[aout]',
       '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '24', '-pix_fmt', 'yuv420p', '-r', '25',
       '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', '-shortest', out]
subprocess.check_call(cmd)
open(os.path.join(OUT, 'chapters.txt'), 'w').write('\n'.join(lines) + '\n')
print('\n'.join(lines))
subprocess.check_call(['ffmpeg', '-y', '-v', 'error', '-i', out, '-vf', 'fps=1/12,scale=384:-2,tile=6x6', '-frames:v', '1',
                       '-update', '1', os.path.join(OUT, 'contact.png')])
