#!/usr/bin/env python3
"""Pruebas de auditoría del pipeline (Algoritmo 2, referencia exacta y entre días).

Implementación INDEPENDIENTE en Python puro (sin numpy) de:
  - SplitMix64 / Entrada (Algoritmo 1) y el sketch y = C x por linealidad;
  - asignación de intervalos q(t) = max(1, ceil((t - t0)/T))  [formulación distinta
    del bucle 'while t > t0 + qT' del C++];
  - N_q, L_q exactos, comparaciones emitidas, totales entre días y top por aporte.
Compara contra los binarios del repositorio (bin/exact_intervals, bin/cauchy_intervals).

Uso: python3 tests/test_pipeline.py <repo> <dir_trabajo>      (o bien: make test)
Sólo usa la biblioteca estándar de Python (no requiere numpy ni el .venv).
"""
import csv
import math
import os
import random
import struct
import subprocess
import sys
from collections import Counter, defaultdict

REPO, WORK = sys.argv[1], sys.argv[2]
os.makedirs(WORK, exist_ok=True)
BIN = os.path.join(REPO, "bin")
M64 = (1 << 64) - 1
FALLAS = []
TOTAL = [0]


def chk(ok, msg):
    TOTAL[0] += 1
    print(f"  [{'OK' if ok else 'FALLA'}] {msg}")
    if not ok:
        FALLAS.append(msg)


# ------------------------------------------------------------------ Algoritmo 1
def mezclar(z):
    z = (z + 0x9E3779B97F4A7C15) & M64
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & M64
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & M64
    return z ^ (z >> 31)


def entrada(sigma, j, i):
    s = mezclar(sigma)
    g = mezclar(s ^ j)
    h = mezclar(g ^ i)
    u = ((h >> 12) + 0.5) * 2.0 ** -52
    return math.tan(math.pi * (u - 0.5))


def sketch(counts, k, sigma):
    return [sum(c * entrada(sigma, j, i) for i, c in counts.items()) for j in range(1, k + 1)]


def median(v):
    v = sorted(v)
    n = len(v)
    return v[n // 2] if n % 2 else 0.5 * (v[n // 2 - 1] + v[n // 2])


def lhat(ya, yb, k):
    return median([abs(a - b) for a, b in zip(ya[:k], yb[:k])])


# ------------------------------------------------------------------ trazas
REC = struct.Struct("<QIIHHHBB")


def escribir(path, pkts):
    """pkts: lista de (ts_us, dst[, src, sport, dport, len, proto, flags])"""
    with open(path, "wb") as f:
        for p in pkts:
            t, d = p[0], p[1]
            src, sp, dp, ln, pr, fl = (p[2:] + (0, 0, 0, 60, 6, 0)[len(p) - 2:]) if len(p) > 2 else (0, 0, 0, 60, 6, 0)
            f.write(REC.pack(t, src, d, sp, dp, ln, pr, fl))


def intervalos(pkts, T_us):
    t0 = pkts[0][0]
    xs = defaultdict(Counter)
    for p in pkts:
        q = max(1, math.ceil((p[0] - t0) / T_us))   # (t0+(q-1)T, t0+qT]
        xs[q][p[1]] += 1
    D = pkts[-1][0] - t0
    Q = max(1, math.ceil(D / T_us))
    return xs, Q, D


def l1(a, b):
    return sum(abs(a.get(i, 0) - b.get(i, 0)) for i in set(a) | set(b))


def esperado_consec(pkts, T_s):
    T_us = int(round(T_s * 1e6))
    xs, Q, D = intervalos(pkts, T_us)
    filas = []
    for q in range(2, Q):                 # el último (Q) nunca se cierra
        a, b = xs.get(q, Counter()), xs.get(q - 1, Counter())
        filas.append((q, sum(a.values()), sum(b.values()), l1(a, b), len(a), len(b)))
    return filas, Q, D / 1e6, xs


def leer_csv(path):
    with open(path) as f:
        return list(csv.DictReader(f))


def run(*args):
    r = subprocess.run([str(a) for a in args], capture_output=True, text=True)
    if r.returncode:
        print(r.stdout, r.stderr)
    return r


# ================================================================== 1. bordes
print("1. Trazas con bordes exactos, intervalo vacío e IP compartida (T=10 s)")
t0 = 1_516_975_200_000_000
S = 1_000_000
A, B_, C, D_ = 0x0A000001, 0x0A000002, 0x0A000003, 0x0A000004
bordes = [(t0, A), (t0 + 3 * S, A), (t0 + 5 * S, B_), (t0 + 10 * S, C),          # q1 (10 s exacto -> q1)
          (t0 + 10 * S + 1, A), (t0 + 12 * S, A), (t0 + 20 * S - 1, D_),          # q2
          # q3 vacío
          (t0 + 35 * S, A), (t0 + 40 * S, A),                                     # q4 (40 s exacto -> q4)
          (t0 + 40 * S + 1, B_), (t0 + 45 * S, C)]                                # q5 abierto
tb = os.path.join(WORK, "bordes.bin")
escribir(tb, bordes)
exp, Q, D, _ = esperado_consec(bordes, 10)
print(f"  esperado (a mano y por Python): D={D} s, Q={Q}, filas={exp}")
chk(exp == [(2, 3, 4, 3, 2, 3), (3, 0, 3, 3, 0, 2), (4, 2, 0, 2, 1, 0)], "valores calculados a mano: L2=3, L3=3 (vacío), L4=2")
out = os.path.join(WORK, "bordes_exact.csv")
res = os.path.join(WORK, "bordes_exact_res.csv")
run(f"{BIN}/exact_intervals", "consec", "--trace", tb, "--T", "10", "--out", out, "--resumen", res)
got = [(int(r["q"]), int(r["N_q"]), int(r["N_qm1"]), int(r["L_q"]), int(r["distintas_q"]), int(r["distintas_qm1"]))
       for r in leer_csv(out)]
chk(got == exp, f"exact_intervals consec coincide: {got}")
rr = leer_csv(res)[0]
chk(int(rr["Q"]) == Q and int(rr["comparaciones"]) == Q - 2, f"exact: Q={rr['Q']} comparaciones={rr['comparaciones']} (Q-2={Q-2})")
for Bc in (0, 1, 4096):
    oc = os.path.join(WORK, f"bordes_est_B{Bc}.csv")
    rc = os.path.join(WORK, f"bordes_est_B{Bc}_res.csv")
    if os.path.exists(rc):
        os.remove(rc)
    run(f"{BIN}/cauchy_intervals", "--trace", tb, "--T", "10", "--k", "64", "--seed", "3", "--B", Bc,
        "--kprefix", "64", "--out", oc, "--resumen", rc)
    e = leer_csv(oc)
    r = leer_csv(rc)[0]
    okN = [(int(x["q"]), int(x["N_q"]), int(x["N_qm1"])) for x in e] == [(q, a, b) for q, a, b, *_ in exp]
    chk(okN and int(r["comparaciones"]) == Q - 2 and int(r["Q"]) == Q,
        f"cauchy_intervals B={Bc}: mismos q, N_q, N_q-1 y {r['comparaciones']} comparaciones")

# ================================================================== 2. aleatoria
print("2. Traza aleatoria con saltos (intervalos vacíos), varios T, Lhat vs implementación Python")
rng = random.Random(2026)
pk = []
t = t0
ips = [0x0A000000 + i for i in range(300)] + [0xC0A80000 + i for i in range(50)]
while len(pk) < 60000:
    t += 8 * rng.choice([1, 3, 20, 500, 4000])
    if len(pk) == 25000:
        t += 75 * S                           # salto de 75 s: varios intervalos vacíos
    w = [1.0 / (1 + i) ** 1.1 for i in range(len(ips))]
    pk.append((t, rng.choices(ips, w)[0] if rng.random() < .9 else rng.randrange(1 << 32)))
tr = os.path.join(WORK, "aleatoria.bin")
escribir(tr, pk)
Ts = [10, 30, 60, 120]
out = os.path.join(WORK, "al_exact.csv")
res = os.path.join(WORK, "al_exact_res.csv")
run(f"{BIN}/exact_intervals", "consec", "--trace", tr, "--T", "10,30,60,120", "--out", out, "--resumen", res)
ge = leer_csv(out)
ok_all = True
xs_by_T = {}
for T in Ts:
    exp, Q, D, xs = esperado_consec(pk, T)
    xs_by_T[T] = (xs, Q)
    got = [(int(r["q"]), int(r["N_q"]), int(r["N_qm1"]), int(r["L_q"]), int(r["distintas_q"]), int(r["distintas_qm1"]))
           for r in ge if float(r["T"]) == T]
    vacios = sum(1 for f in exp if f[1] == 0)
    ok = got == exp
    ok_all &= ok
    chk(ok, f"T={T}: exact consec = Python ({len(exp)} comparaciones, Q={Q}, {vacios} intervalos vacíos)")
print(f"  D = {D:.6f} s")
k, sigma = 32, 7
oc = os.path.join(WORK, "al_est.csv")
rc = os.path.join(WORK, "al_est_res.csv")
for f in (rc,):
    if os.path.exists(f):
        os.remove(f)
pref = os.path.join(WORK, "al_sk")
run(f"{BIN}/cauchy_intervals", "--trace", tr, "--T", "10,30,60,120", "--k", k, "--seed", sigma, "--B", 16,
    "--kprefix", "8,32", "--out", oc, "--resumen", rc, "--save-sketches", pref)
ce = leer_csv(oc)
maxrel = 0.0
n_cmp = 0
for T in Ts:
    xs, Q = xs_by_T[T]
    for r in [r for r in ce if float(r["T"]) == T]:
        q = int(r["q"])
        ya = sketch(xs.get(q, {}), k, sigma)
        yb = sketch(xs.get(q - 1, {}), k, sigma)
        for kp in (8, 32):
            ref = lhat(ya, yb, kp)
            got = float(r[f"Lhat_k{kp}"])
            maxrel = max(maxrel, abs(got - ref) / max(ref, 1e-9))
            n_cmp += 1
chk(maxrel < 1e-6, f"Lhat de cauchy_intervals (B=16, k'=8,32) = Python independiente en {n_cmp} casos; max dif rel {maxrel:.2e} (CSV con 6 decimales)")
# sketches guardados: incluyen el último intervalo, y su suma = sketch de la traza completa
for T in (60,):
    data = open(f"{pref}_T{T}.sk", "rb").read()
    assert data[:4] == b"CSK1"
    kk, = struct.unpack_from("<I", data, 4)
    off, rec = 24, 13 + 8 * kk
    filas = []
    while off + rec <= len(data):
        q, cer, N = struct.unpack_from("<IBQ", data, off)
        y = struct.unpack_from(f"<{kk}d", data, off + 13)
        filas.append((q, cer, N, y))
        off += rec
    xs, Q = xs_by_T[T]
    chk([f[0] for f in filas] == list(range(1, Q + 1)) and [f[1] for f in filas] == [1] * (Q - 1) + [0],
        f"T={T}: .sk tiene q=1..{Q}, todos cerrados salvo el último (abierto, vaciado)")
    chk(sum(f[2] for f in filas) == len(pk), "suma de N en .sk = paquetes totales")
    ysum = [sum(f[3][j] for f in filas) for j in range(kk)]
    full = sketch(Counter(p[1] for p in pk), kk, sigma)
    rel = max(abs(a - b) / max(1.0, abs(b)) for a, b in zip(ysum, full))
    chk(rel < 1e-9, f"suma de sketches por intervalo = sketch de la traza completa (linealidad), dif rel {rel:.2e}")

# ================================================================== 3. entre días
print("3. Modo cross: dos trazas con t0 distintos (emparejamiento por índice q)")
# Ejemplo 3.2 del enunciado en el intervalo 1: lunes IP1x5, IP2x3; martes IP1x2, IP3x4 -> L=10
d1 = t0
d2 = t0 + 86400 * S + 123457                    # otro día, otro t0
A1 = [(d1 + i * 1000, 1) for i in range(5)] + [(d1 + 9000 + i, 2) for i in range(3)]
B1 = [(d2 + i * 1000, 1) for i in range(2)] + [(d2 + 9000 + i, 3) for i in range(4)]
# intervalos 2..4 (T=60): tráfico aleatorio; A termina en q=4 (abierto); B termina en q=3 (abierto)
rngx = random.Random(5)
A2 = sorted((d1 + rngx.randrange(60 * S + 1, 200 * S), rngx.randrange(1, 40)) for _ in range(5000))
B2 = sorted((d2 + rngx.randrange(60 * S + 1, 150 * S), rngx.randrange(1, 40)) for _ in range(5000))
PA, PB = A1 + A2, B1 + B2
ta, tbp = os.path.join(WORK, "diaA.bin"), os.path.join(WORK, "diaB.bin")
escribir(ta, PA)
escribir(tbp, PB)
xa, Qa, _ = intervalos(PA, 60 * S)
xb, Qb, _ = intervalos(PB, 60 * S)
chk(l1(xa[1], xb[1]) == 10, "intervalo 1 reproduce el ejemplo del enunciado: ||a-b||_1 = 10")
exp_int = [(q, sum(xa[q].values()), sum(xb[q].values()), l1(xa[q], xb[q])) for q in range(1, min(Qa, Qb))]
cA, cB = Counter(p[1] for p in PA), Counter(p[1] for p in PB)
cAc = Counter(p[1] for p in PA if max(1, math.ceil((p[0] - PA[0][0]) / (60 * S))) < Qa)
cBc = Counter(p[1] for p in PB if max(1, math.ceil((p[0] - PB[0][0]) / (60 * S))) < Qb)
oi, ot, otop = (os.path.join(WORK, n) for n in ("cross_int.csv", "cross_tot.csv", "cross_top.csv"))
run(f"{BIN}/exact_intervals", "cross", "--a", ta, "--b", tbp, "--T", "60", "--out", oi, "--total", ot,
    "--top", "5", "--top-out", otop)
gi = [(int(r["q"]), int(r["NA_q"]), int(r["NB_q"]), int(r["L_q"])) for r in leer_csv(oi)]
chk(gi == exp_int, f"cross por intervalo (solo cerrados en ambas, q<{min(Qa, Qb)}): {gi}")
gt = {r["alcance"]: r for r in leer_csv(ot)}
chk(int(gt["todos"]["L"]) == l1(cA, cB) and int(gt["todos"]["NA"]) == len(PA) and int(gt["todos"]["NB"]) == len(PB),
    f"cross traza completa: L={gt['todos']['L']} (Python {l1(cA, cB)})")
chk(int(gt["cerrados"]["L"]) == l1(cAc, cBc), f"cross solo cerrados: L={gt['cerrados']['L']} (Python {l1(cAc, cBc)})")
ap = sorted(((abs(cA.get(i, 0) - cB.get(i, 0)), i) for i in set(cA) | set(cB)), reverse=True)[:5]
gtop = leer_csv(otop)
chk(sorted(int(r["aporte"]) for r in gtop[::2]) == sorted(a for a, _ in ap), "top-5 por aporte |a_i-b_i| coincide (valores)")

print(f"{'HAY FALLAS' if FALLAS else 'TODO OK'}: {TOTAL[0] - len(FALLAS)}/{TOTAL[0]} pruebas OK")
for f in FALLAS:
    print("  FALLA:", f)
sys.exit(1 if FALLAS else 0)
