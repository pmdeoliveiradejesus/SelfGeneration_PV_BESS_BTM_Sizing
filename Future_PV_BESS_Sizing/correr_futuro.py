"""Runs every case of the paper on behind-the-meter solar and storage with forecast Spanish prices.
Project life n = 20 years: investment in 2027, operation 2028-2047 (forecast of Naval et al. to 2050).
Battery CAPEX 125 US$/kWh (Ember, 2025); battery fade 1.5 %/yr (71.5 % after 20 years, above end of life 70 %).
Usage: python correr_futuro.py      (Gurobi; 10 cases of 2-7 min on a laptop). Solved cases are skipped.
Cases 9-10 repeat the optima with degradation with a battery CAPEX 20 % higher (150 US$/kWh)."""
import csv, os, subprocess, sys

XLSX = 'DATOS Y RESULTADOS modelo articulo publicado.xlsx'
if not os.path.exists(XLSX):
    XLSX = os.path.join('..', 'yusta', XLSX)          # Dropbox layout: forecast workbook in the yusta folder
TMY = 'tmy_40.428_-3.701_2005_2023.csv'
F = ['futuro_tmy', '--cronologico', '--excesos=l1', '--cbess=125', '--sin-horario']
H = ['17years', '--excesos=l1', '--cbess=125', '--sin-horario', '--tag=cbess125']
DEG = ['--deg=lin']


def summ(f):
    return {r['Variable']: r['Value'] for r in csv.DictReader(open(f, encoding='utf-8'))}


def ok(f):
    return os.path.exists(f) and summ(f)['Status'].startswith('Optimal')


def run(name, args, expect):
    if ok(expect):
        print(f'{name}: already solved -> {expect}', flush=True); return expect
    print(f'{name}: python pvbess_multianual.py {" ".join(args)}', flush=True)
    r = subprocess.run([sys.executable, 'pvbess_multianual.py'] + args, capture_output=True, text=True)
    out = [l for l in r.stdout.splitlines() if l.startswith('Written results_summary_')]
    if r.returncode or not out:
        sys.exit(f'{name} failed:\n{r.stdout[-2000:]}\n{r.stderr[-2000:]}')
    f = out[-1].split('Written ')[1].strip()
    if not ok(f):
        sys.exit(f'{name}: solver did not finish optimally ({summ(f)["Status"]}); relaunch, solved cases are skipped.')
    print(f'    -> {f}  (NPV {float(summ(f)["NPV"]):,.0f})', flush=True)
    return f


subprocess.run([sys.executable, 'construir_futuro.py', XLSX, f'--tmy={TMY}', '--anios=20'], check=True)
run('F   forecast, no degradation', F, 'results_summary_futuro_tmy_excl1_crono_gurobi.csv')
FD = run('Fd  forecast, degradation', F + DEG, 'results_summary_futuro_tmy_excl1_deg_crono_gurobi.csv')
run('H   historical, no degradation', H, 'results_summary_17years_excl1_cbess125_gurobi.csv')
HD = run('Hd  historical, degradation', H + DEG, 'results_summary_17years_excl1_deg_cbess125_gurobi.csv')
run('HF  historical design in forecast, all fixed', F + DEG + [f'--fijar={HD}'],
    'results_summary_futuro_tmy_excl1_deg_crono_fx-17years_excl1_deg_gurobi_gurobi.csv')
run('HFe historical design in forecast, equipment fixed', F + DEG + [f'--fijar-equipos={HD}'],
    'results_summary_futuro_tmy_excl1_deg_crono_eq-17years_excl1_deg_gurobi_gurobi.csv')
run('FH  forecast design in history, all fixed', H + DEG + [f'--fijar={FD}'],
    'results_summary_17years_excl1_deg_fx-futuro_tmy_excl1_deg_crono_gurobi_cbess125_gurobi.csv')
run('FHe forecast design in history, equipment fixed', H + DEG + [f'--fijar-equipos={FD}'],
    'results_summary_17years_excl1_deg_eq-futuro_tmy_excl1_deg_crono_gurobi_cbess125_gurobi.csv')
F150 = [a if a != '--cbess=125' else '--cbess=150' for a in F] + ['--tag=cbess150']
H150 = [a if a != '--tag=cbess125' else '--tag=cbess150' for a in H]
H150 = [a if a != '--cbess=125' else '--cbess=150' for a in H150]
run('Fd150 forecast, degradation, battery 150 US$/kWh', F150 + DEG,
    'results_summary_futuro_tmy_excl1_deg_crono_cbess150_gurobi.csv')
run('Hd150 historical, degradation, battery 150 US$/kWh', H150 + DEG,
    'results_summary_17years_excl1_deg_cbess150_gurobi.csv')
print('done')
