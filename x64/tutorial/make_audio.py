# Voice for each scene (edge-tts, Indian English; espeak-ng if that fails) + durations.json
import json, os, subprocess, sys, asyncio
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get('TUT_OUT', '/tmp/tut')
os.makedirs(OUT, exist_ok=True)
SCRIPT = json.load(open(os.path.join(HERE, 'script.json')))
VOICE = os.environ.get('TUT_VOICE', 'en-IN-PrabhatNeural')


def dur(p):
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                                          '-of', 'csv=p=0', p]).decode().strip())


async def edge(text, path):
    import edge_tts
    await edge_tts.Communicate(text, VOICE, rate='-4%').save(path)

import time
durs = {}
ok = True
for sc in SCRIPT:
    p = os.path.join(OUT, sc['id'] + '.mp3')
    for attempt in range(8):
        try:
            asyncio.run(edge(sc['say'], p))
            assert os.path.getsize(p) > 1000
            break
        except Exception as e:
            print('edge-tts retry', sc['id'], attempt, str(e)[:80])
            time.sleep(4 + attempt * 4)
    else:
        ok = False
        break
    time.sleep(1.5)
if not ok:   # one voice for the whole video: robotic but consistent
    print('edge-tts unavailable, espeak-ng for all scenes')
    for sc in SCRIPT:
        p = os.path.join(OUT, sc['id'] + '.mp3')
        w = p[:-4] + '.wav'
        subprocess.check_call(['espeak-ng', '-v', 'en-gb', '-s', '150', '-w', w, sc['say']])
        subprocess.check_call(['ffmpeg', '-y', '-v', 'error', '-i', w, p])
for sc in SCRIPT:
    durs[sc['id']] = dur(os.path.join(OUT, sc['id'] + '.mp3'))
json.dump(durs, open(os.path.join(OUT, 'durations.json'), 'w'))
print('total voice', round(sum(durs.values())), 's')
