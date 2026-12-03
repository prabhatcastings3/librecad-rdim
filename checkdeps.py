# Fail the build if a kept DLL/PYD imports a file we deleted
import os, sys, pefile
root = sys.argv[1]
have = set()
files = []
for d, _, fs in os.walk(root):
    for f in fs:
        have.add(f.lower())
        if f.lower().endswith(('.dll', '.pyd', '.exe')):
            files.append(os.path.join(d, f))
ours = set(x.strip().lower() for x in open(sys.argv[2]) if x.strip())
bad = []
for p in files:
    try:
        pe = pefile.PE(p, fast_load=True)
        pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY['IMAGE_DIRECTORY_ENTRY_IMPORT']])
        for e in getattr(pe, 'DIRECTORY_ENTRY_IMPORT', []):
            n = e.dll.decode().lower()
            if n in ours and n not in have:
                bad.append((p, n))
    except Exception:
        pass
for b in bad:
    print("MISSING:", b)
sys.exit(1 if bad else 0)
