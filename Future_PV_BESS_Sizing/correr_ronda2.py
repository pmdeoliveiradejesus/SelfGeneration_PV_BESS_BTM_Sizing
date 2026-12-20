"""Runs requested in the second review round (all with degradation, battery 125 US$/kWh):
  TYNDP checks: scarcity prices capped at 193 EUR/MWh (2024 maximum), PV of the 2009 weather year (TYNDP climate
  year), steps instead of interpolation; missing cells of the regret matrix; export tax 7 % with no
  generation toll (Spanish generators pay no access toll; until 20-Dec-2026 these runs used 0.5 EUR/MWh); evening-corrected reference forecast in the ablation and in the regret matrix.
Usage: python correr_ronda2.py > ronda2_log.txt 2>&1   (15 cases, about 1.5-2 h; finished cases in ronda2_hechos.json)
Header of correr_revision.py, for reference:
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
DONE_F = 'ronda2_hechos.json'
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
B = [sys.executable, 'construir_futuro.py', XLSX, f'--tmy={TMY}', '--anios=20']
for extra in ([], ['--pico=0.766'], [f'--precios={OMIE}'], [f'--tyndp={TY}'], [f'--tyndp={TY}', '--tope=193'],
              [f'--tyndp={TY}', '--pv09'], [f'--tyndp={TY}', '--escalon']):
    subprocess.run(B + extra, check=True)
R24 = 'results_summary_futuro_r2024_excl1_deg_crono_gurobi.csv'
T = 'results_summary_futuro_tyndp_excl1_deg_crono_gurobi.csv'
P = 'results_summary_futuro_tmy_pico_excl1_deg_crono_gurobi.csv'
for f in (FD, HD, R24, T, P):
    assert os.path.exists(f), f'{f} missing: run correr_futuro.py, correr_revision.py and correr_tyndp.py first'
TX = ['--tasa-export=0.07', '--peaje-gen=0']
run('R1 TYNDP, scarcity capped at 193', F('futuro_tyndp_tope'))
run('R2 TYNDP, PV of 2009', F('futuro_tyndp_pv09'))
run('R3 TYNDP, steps 2030/2040', F('futuro_tyndp_esc'))
run('R4 2024 design in historical', H + [f'--fijar-equipos={R24}', '--tag=cbess125'])
run('R5 TYNDP design in historical', H + [f'--fijar-equipos={T}', '--tag=cbess125'])
run('R6 TYNDP design in 2024', F('futuro_r2024') + [f'--fijar-equipos={T}'])
run('R7 reference, export tax', F() + TX)
run('R8 TYNDP, export tax', F('futuro_tyndp') + TX)
run('R9 evening-corrected, no battery', F('futuro_tmy_pico') + ['--sin-bess'])
run('R10 historical design in evening-corrected', F('futuro_tmy_pico') + [f'--fijar-equipos={HD}'])
run('R11 reference design in evening-corrected', F('futuro_tmy_pico') + [f'--fijar-equipos={FD}'])
run('R12 TYNDP design in evening-corrected', F('futuro_tmy_pico') + [f'--fijar-equipos={T}'])
run('R13 2024 design in evening-corrected', F('futuro_tmy_pico') + [f'--fijar-equipos={R24}'])
run('R14 evening-corrected design in reference', F() + [f'--fijar-equipos={P}'])
run('R15 evening-corrected design in TYNDP', F('futuro_tyndp') + [f'--fijar-equipos={P}'])
print('done')
