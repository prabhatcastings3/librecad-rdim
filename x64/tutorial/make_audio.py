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

durs = {}
for sc in SCRIPT:
    p = os.path.join(OUT, sc['id'] + '.mp3')
    try:
        asyncio.run(edge(sc['say'], p))
        assert os.path.getsize(p) > 1000
    except Exception as e:
        print('edge-tts failed, espeak:', e)
        w = p[:-4] + '.wav'
        subprocess.check_call(['espeak-ng', '-v', 'en-gb', '-s', '150', '-w', w, sc['say']])
        subprocess.check_call(['ffmpeg', '-y', '-v', 'error', '-i', w, p])
    durs[sc['id']] = dur(p)
    print(sc['id'], round(durs[sc['id']], 1))
json.dump(durs, open(os.path.join(OUT, 'durations.json'), 'w'))
print('total voice', round(sum(durs.values())), 's')
