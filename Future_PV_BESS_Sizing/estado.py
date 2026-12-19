"""Check the progress of correr_revision.py / correr_tyndp.py without touching the run.
Usage (in another console, same folder): python estado.py
Shows the cases already finished, the Gurobi log being written now, how long ago it changed and its last lines.
If the last change is more than ~10 minutes old and the last lines do not move between two calls, the run is stuck."""
import glob, json, os, time

for f in ('ronda2_hechos.json',):
    if os.path.exists(f):
        d = json.load(open(f))
        print(f'{f}: {len(d)} cases finished')
        for k in d:
            print('   ', k)
logs = sorted(glob.glob('gurobi_*.log'), key=os.path.getmtime)
if logs:
    f = logs[-1]
    age = time.time() - os.path.getmtime(f)
    print(f'\nlog in progress: {f}\nlast change {age / 60:.1f} min ago')
    lines = open(f, encoding='utf-8', errors='ignore').read().splitlines()
    print('\n'.join(lines[-8:]))
    if age > 600:
        print('\n*** no change for more than 10 min: check that the console is not paused (press Enter once in it) ***')
for f in ('ronda2_log.txt',):
    if os.path.exists(f):
        print(f'\n{f} (last lines):')
        print('\n'.join(open(f, encoding='utf-8', errors='ignore').read().splitlines()[-4:]))
