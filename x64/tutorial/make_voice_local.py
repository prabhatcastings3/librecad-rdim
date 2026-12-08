# Run outside CI (edge-tts is blocked on GitHub runners): voice/<id>_<k>.mp3 + voice/durations.json
import asyncio, json, os, subprocess, sys
import edge_tts
import guide
HERE = os.path.dirname(os.path.abspath(__file__))
V = os.path.join(HERE, 'voice')
VOICE = 'en-IN-PrabhatNeural'

def dur(p):
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', p]))

async def one(text, p):
    for a in range(5):
        try:
            await edge_tts.Communicate(text, VOICE, rate='-6%').save(p)
            if os.path.getsize(p) > 1000:
                return
        except Exception as e:
            print('retry', p, e)
        await asyncio.sleep(2)
    raise SystemExit('failed ' + p)

async def main():
    d = {}
    for s in guide.SCENES:
        for k, (_, say) in enumerate(s['steps']):
            p = os.path.join(V, '%s_%d.mp3' % (s['id'], k))
            if not os.path.isfile(p):
                await one(say, p)
            d['%s_%d' % (s['id'], k)] = round(dur(p), 3)
    json.dump(d, open(os.path.join(V, 'durations.json'), 'w'), indent=0)
    print(len(d), 'clips', round(sum(d.values())), 's')
asyncio.run(main())
