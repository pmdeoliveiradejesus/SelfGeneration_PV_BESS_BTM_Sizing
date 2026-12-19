"""Second price scenario: ENTSO-E TYNDP 2024 National Trends, hourly marginal cost of ES00 (2030, 2040; climate year 2009),
interpolated over 2028-2047 (see construir_futuro.py --tyndp). Runs (same analyses as for the reference forecast): TYNDP optimum; cross-regret with the reference forecast, the
historical and the recent-past (2024) designs (equipment fixed, contracts re-optimized); ablation without battery and
without PV; battery cost 100/150/200/300 US$/kWh. 11 cases, about 1 h. Usage: python correr_tyndp.py
Original header of correr_revision.py follows.
Robustness runs requested in the first review round (all with degradation, battery 125 US$/kWh unless stated).
  1-2  forecast with the 2024 evening bias corrected (--pico=0.766) and with the full 2024 hour-of-day correction
  3    recent-past benchmark: actual 2024 prices repeated 2028-2047 with the same TMY weather as the forecast
  4-6  cross-regret with the recent past (equipment fixed, contracts re-optimized)
  7-10 ablation: optimum without battery and without PV, forecast and historical prices
  11-16 battery-cost sweep 100 / 200 / 300 US$/kWh, forecast and historical prices (150 is in correr_futuro.py)
Usage: python correr_revision.py   (Gurobi; 16 cases of 2-7 min). Finished cases are listed in revision_hechos.json
and skipped on relaunch. Output must not be interrupted: do not click or press keys in the console window."""
import csv, json, os, subprocess, sys

XLSX = 'DATOS Y RESULTADOS modelo articulo publicado.xlsx'
if not os.path.exists(XLSX):
    XLSX = os.path.join('..', 'yusta', XLSX)
TMY = 'tmy_40.428_-3.701_2005_2023.csv'
OMIE = 'omie_2024_spain_localtime.csv'
COM = ['--excesos=l1', '--deg=lin', '--sin-horario']
F = lambda s='futuro_tmy': [s, '--cronologico', '--cbess=125'] + COM
H = ['17years', '--cbess=125'] + COM
FD = 'results_summary_futuro_tmy_excl1_deg_crono_gurobi.csv'
HD = 'results_summary_17years_excl1_deg_cbess125_gurobi.csv'
DONE_F = 'tyndp_hechos.json'
done = json.load(open(DONE_F)) if os.path.exists(DONE_F) else {}


def summ(f):
    return {r['Variable']: r['Value'] for r in csv.DictReader(open(f, encoding='utf-8'))}


def run(name, args):
    if name in done and os.path.exists(done[name]):
        print(f'{name}: already solved -> {done[name]}', flush=True); return done[name]
    print(f'{name}: python pvbess_multianual.py {" ".join(args)}', flush=True)
    r = subprocess.run([sys.executable, 'pvbess_multianual.py'] + args, capture_output=True, text=True)
    out = [l for l in r.stdout.splitlines() if l.startswith('Written results_summary_')]
    if r.returncode or not out:
        sys.exit(f'{name} failed:\n{r.stdout[-2000:]}\n{r.stderr[-2000:]}')
    f = out[-1].split('Written ')[1].strip()
    s = summ(f)
    if not s['Status'].startswith('Optimal'):
        sys.exit(f'{name}: solver did not finish optimally ({s["Status"]}); relaunch, solved cases are skipped.')
    done[name] = f; json.dump(done, open(DONE_F, 'w'), indent=1)
    print(f'    -> {f}  (NPV {float(s["NPV"]):,.0f}, PV {float(s["PV capacity"]):,.0f} kWp, '
          f'BESS {float(s["BESS capacity C"]):,.0f} kWh)', flush=True)
    return f


TY = 'tyndp2024_NT2030_ES00_CY2009.csv,tyndp2024_NT2040_ES00_CY2009.csv'
subprocess.run([sys.executable, 'construir_futuro.py', XLSX, f'--tmy={TMY}', '--anios=20', f'--tyndp={TY}'], check=True)
for f in (FD, HD):
    assert os.path.exists(f), f'{f} missing: run correr_futuro.py first'
T = run('T1 TYNDP optimum', F('futuro_tyndp'))
run('T2 reference-forecast design in TYNDP', F('futuro_tyndp') + [f'--fijar-equipos={FD}'])
run('T3 TYNDP design in reference forecast', F() + [f'--fijar-equipos={T}'])
run('T4 historical design in TYNDP', F('futuro_tyndp') + [f'--fijar-equipos={HD}'])
R24 = 'results_summary_futuro_r2024_excl1_deg_crono_gurobi.csv'
if os.path.exists(R24):
    run('T5 recent-past (2024) design in TYNDP', F('futuro_tyndp') + [f'--fijar-equipos={R24}'])
run('T6 TYNDP, no battery', F('futuro_tyndp') + ['--sin-bess'])
run('T7 TYNDP, no PV', F('futuro_tyndp') + ['--sin-pv'])
for cb in (100, 150, 200, 300):
    run(f'TYNDP, battery {cb}', [a if a != '--cbess=125' else f'--cbess={cb}' for a in F('futuro_tyndp')] + [f'--tag=cbess{cb}'])
print('done')
