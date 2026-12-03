#!/usr/bin/env python3
"""Recalcula, SIN numpy/pandas, las cifras de la Act. 2.1 a partir de los CSV crudos
(est_d26_s*.csv + exact_d26.csv) y las compara con resultados/tablas/act21_resumen.csv.
Uso: python3 recalc_act21.py <dir_resultados>"""
import csv, glob, math, os, statistics as st, sys

R = sys.argv[1]
A = os.path.join(R, "act21")
ex = {(float(r["T"]), int(r["q"])): r for r in csv.DictReader(open(os.path.join(A, "exact_d26.csv")))}
filas = []
for f in sorted(glob.glob(os.path.join(A, "est_d26_s*.csv"))):
    s = int(os.path.basename(f).split("_s")[1].split(".")[0])
    for r in csv.DictReader(open(f)):
        e = ex[(float(r["T"]), int(r["q"]))]
        assert (r["N_q"], r["N_qm1"]) == (e["N_q"], e["N_qm1"]), "N_q no coincide"
        for k in (32, 128, 512):
            filas.append((float(r["T"]), k, s, int(r["q"]), int(e["L_q"]), float(r[f"Lhat_k{k}"])))
semillas = sorted({f[2] for f in filas})
print(f"semillas: {semillas}; filas (T,k,semilla,q): {len(filas)}")
L0 = sum(1 for f in filas if f[4] == 0)
print(f"casos con L_q = 0 (error relativo indefinido): {L0}")


def p95(v):  # percentil lineal (mismo método por defecto que numpy.percentile)
    v = sorted(v); h = (len(v) - 1) * 0.95; lo = math.floor(h)
    return v[lo] + (h - lo) * (v[min(lo + 1, len(v) - 1)] - v[lo])


ref = {(float(r["T"]), int(r["k"])): r for r in csv.DictReader(open(os.path.join(R, "tablas", "act21_resumen.csv")))}
print(f"{'T':>4} {'k':>4} {'n':>4} {'err_med':>8} {'p95':>7} {'sd(L^/L)':>9} {'teo':>6} | sd por semilla (min-max) | dif vs tabla")
maxdif = 0
for T in (10, 30, 60, 120):
    for k in (32, 128, 512):
        g = [f for f in filas if f[0] == T and f[1] == k and f[4] > 0]
        err = [abs(f[5] - f[4]) / f[4] for f in g]
        rat = [f[5] / f[4] for f in g]
        sd = st.stdev(rat)  # muestral (ddof=1), como pandas .std()
        sds = [st.stdev([f[5] / f[4] for f in g if f[2] == s]) for s in semillas]
        t = ref[(T, k)]
        d = max(abs(st.mean(err) - float(t["err_medio"])), abs(p95(err) - float(t["p95"])), abs(sd - float(t["desv_ratio"])))
        maxdif = max(maxdif, d)
        print(f"{T:>4g} {k:>4} {len(g):>4} {st.mean(err):8.4f} {p95(err):7.4f} {sd:9.4f} {math.pi/(2*math.sqrt(k)):6.3f} | {min(sds):.3f}-{max(sds):.3f} | {d:.1e}")
print(f"máxima diferencia con resultados/tablas/act21_resumen.csv: {maxdif:.2e}")

# cota inferior de phi: cada IP distinta de cada intervalo cuesta >= 1 llamada (la caché se vacía al cerrar)
for T in (10, 60):
    rows = sorted([r for r in ex.values() if float(r["T"]) == T], key=lambda r: int(r["q"]))
    dist = int(rows[0]["distintas_qm1"]) + sum(int(r["distintas_q"]) for r in rows)
    N = int(rows[0]["N_qm1"]) + sum(int(r["N_q"]) for r in rows)
    print(f"T={T}: sum_q |supp(x_q)| / N sobre intervalos cerrados = {dist}/{N} = {dist/N:.4f}")
r60 = [r for r in ex.values() if float(r["T"]) == 60]
dn = [abs(int(r["N_q"]) - int(r["N_qm1"])) for r in r60]
Lq = [int(r["L_q"]) for r in r60]
print(f"T=60: |N_q-N_q-1| en [{min(dn):,}, {max(dn):,}]; L_q en [{min(Lq):,}, {max(Lq):,}]; r medio = "
      f"{st.mean(int(r['L_q'])/(int(r['N_q'])+int(r['N_qm1'])) for r in r60):.4f}")
