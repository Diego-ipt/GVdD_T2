#!/usr/bin/env python3
"""Genera TODAS las cifras y tablas que cita el informe, a partir de los archivos producidos
por los experimentos (nada se escribe a mano en informe/main.tex).

Uso: python3 scripts/cifras_informe.py [--res resultados] [--trazas trazas]

Lee:  resultados/{verificacion,act21,act22,tablas,tiempos}/*  y  <trazas>/*.pcap2bin.txt
Escribe en resultados/tablas/:
  informe_cifras.tex   un macro por cifra:  \\cifra{clave}  (main.tex lo usa)
  informe_cifras.csv   clave, valor y archivo de origen de cada cifra (para auditar)
  informe_tab_act21.tex, informe_tab_cache.tex, informe_tab_top.tex, informe_tab_perfil.tex

Las afirmaciones de verificación se comprueban aquí (assert): si un dato no las cumple,
el script falla y la cifra correspondiente no se genera, así que el informe no compila.
"""
import argparse
import csv
import glob
import math
import os
import re

import pandas as pd

ap = argparse.ArgumentParser()
ap.add_argument("--res", default="resultados")
ap.add_argument("--trazas", default=os.environ.get("TR", "trazas"))
args = ap.parse_args()
R = args.res
TAB = os.path.join(R, "tablas")
os.makedirs(TAB, exist_ok=True)

K, FUENTE = {}, {}


def put(clave, valor, fuente):
    assert clave not in K, clave
    K[clave], FUENTE[clave] = str(valor), fuente


def num(x, d=0):
    """Número en formato español: miles con punto, decimales con coma ({,} sirve en texto y en math)."""
    s = f"{x:,.{d}f}"
    return s.replace(",", "X").replace(".", "{,}").replace("X", ".")


def mill(x, d=2):
    return num(x / 1e6, d)


def pct(x, d=1):
    return num(100 * x, d)


def sci(x, d=1):
    m, e = f"{x:.{d}e}".split("e")
    return f"{num(float(m), d)}\\cdot10^{{{int(e)}}}"


def P(*partes):
    return os.path.join(R, *partes)


def leer(*partes, **kw):
    return pd.read_csv(P(*partes), **kw)


# ============================================================== trazas (pcap2bin + exacta)
for d, f in [(25, P("act22", "exact_consec_d25_resumen.csv")), (26, P("act21", "exact_d26_resumen.csv")),
             (30, P("act22", "exact_consec_d30_resumen.csv"))]:
    x = pd.read_csv(f)
    put(f"d{d}-paquetes-M", mill(x["paquetes"].iloc[0]), f)
    put(f"d{d}-D", num(x["D_s"].iloc[0], 3), f)
    put(f"d{d}-D6", num(x["D_s"].iloc[0], 6), f)
    if d != 26:
        put(f"d{d}-Q60", int(x.loc[x["T"] == 60, "Q"].iloc[0]), f)
fuera = 0
for d in (25, 26, 30):
    f = os.path.join(args.trazas, f"201801{d}1400.pcap2bin.txt")
    txt = open(f, encoding="utf-8", errors="replace").read()
    put(f"d{d}-ipv6-M", mill(int(re.search(r"IPv6\s*:\s*(\d+)", txt).group(1))), f)
    fuera += int(re.search(r"fuera de orden\s*:\s*(\d+)", txt).group(1))
put("fuera-de-orden", fuera, os.path.join(args.trazas, "*.pcap2bin.txt"))

# ============================================================== Actividad 1: verificación
fv = P("verificacion", "verify.txt")
v = open(fv, encoding="utf-8").read()
assert "TODO OK (0 fallas)" in v, "verify con fallas"
put("mezclar0", re.search(r"Mezclar\(0\) = (0x[0-9A-F]+)", v).group(1), fv)
assert K["mezclar0"] == "0xE220A8397B1DCDAF"
ent = re.findall(r"Entrada\(42,(\d),192\.168\.0\.1\) = (-?[\d.]+)", v)
for j, val in ent:
    put(f"entrada42-{j}", num(float(val), 9), fv)
m = re.search(r"N = (\d+) entradas, mediana\(\|C\|\) = ([\d.]+)", v)
put("pesos-N", num(int(m.group(1)) / 1e6, 1), fv)
put("pesos-mediana", num(float(m.group(2)), 4), fv)
put("orden-difrel", sci(float(re.search(r"max dif\. relativa ([\d.e+-]+)", v).group(1))), fv)
fq = P("verificacion", "pesos_cuantiles.csv")
q = pd.read_csv(fq)
dif = ((q["empirico"] - q["teorico"]).abs() / q["teorico"])[q["p"] <= 0.99].max()
put("cuantiles-difmax", pct(dif, 1), fq)
put("cuantil999-emp", num(q.loc[q["p"] == 0.999, "empirico"].iloc[0], 0), fq)
put("cuantil999-teo", num(q.loc[q["p"] == 0.999, "teorico"].iloc[0], 0), fq)
fu = P("verificacion", "una_ip.csv")
u = pd.read_csv(fu)
put("unaip-n", int(u.groupby("k").size().iloc[0]), fu)
for k, g in u.groupby("k"):
    put(f"unaip-media-k{k}", num(g["ratio"].mean(), 3), fu)
    put(f"unaip-desv-k{k}", num(g["ratio"].std(), 3), fu)          # muestral
fc = P("verificacion", "cache.csv")
c = pd.read_csv(fc)
ct = c[c["prueba"].str.startswith("traza")]
assert (ct["dif_rel"] < 1e-9).all()
for _, r in ct.iterrows():
    put(f"cache-difrel-k{int(r['k'])}", sci(r["dif_rel"]), fc)
put("cache-paquetes-M", mill(ct["paquetes"].iloc[0]), fc)
put("cache-difrel-max", sci(ct["dif_rel"].max(), 0), fc)
ft = P("verificacion", "tests.txt")
t = open(ft, encoding="utf-8").read()
assert "TODO OK: 32/32" in t and "TODO OK: 19/19" in t, "make test con fallas"
huellas = re.findall(r"huella FNV de 10\^4 pesos = ([0-9a-f]+)", t)
assert len(huellas) >= 2 and len(set(huellas)) == 1, "la huella no coincide entre procesos"
put("huella", huellas[0], ft)
put("cancelacion", sci(float(re.search(r"max \|\(ya-yb\) - C\(a-b\)\| = ([\d.e+-]+)", t).group(1)), 0), ft)

# ============================================================== Actividad 2.1
fr = P("tablas", "act21_resumen.csv")
tab = pd.read_csv(fr)
fd = P("tablas", "act21_duracion.csv")
dq = pd.read_csv(fd)
assert (dq["comparaciones"] == dq["Q"] - 2).all() and (dq["comparaciones"] == dq["comparaciones_exacta"]).all()
for _, r in dq.iterrows():
    put(f"Q-T{int(r['T'])}", int(r["Q"]), fd)
    put(f"comp-T{int(r['T'])}", int(r["comparaciones"]), fd)
fe = P("act21", "exact_d26.csv")
ex = pd.read_csv(fe)
put("casos-L0", int((ex["L_q"] == 0).sum()), fe)
ex["r"] = ex["L_q"] / (ex["N_q"] + ex["N_qm1"])
med = ex.groupby("T")["L_q"].median()
put("Lq-mediana-T10-M", mill(med[10], 2), fe)
put("Lq-mediana-T120-M", mill(med[120], 1), fe)
put("Lq-factor", num(med[120] / med[10], 0), fe)
put("rq-min", num(ex["r"].min(), 2), fe)
put("rq-max", num(ex["r"].max(), 2), fe)
put("rq-T120-min", num(ex.loc[ex["T"] == 120, "r"].min(), 2), fe)
put("rq-T120-max", num(ex.loc[ex["T"] == 120, "r"].max(), 2), fe)
put("rq-T10-max", num(ex.loc[ex["T"] == 10, "r"].max(), 2), fe)
e60 = ex[ex["T"] == 60]
put("Lq-T60-min-M", mill(e60["L_q"].min(), 1), fe)
put("Lq-T60-max-M", mill(e60["L_q"].max(), 1), fe)
dn = (e60["N_q"] - e60["N_qm1"]).abs()
put("dN-T60-min-M", mill(dn.min(), 2), fe)
put("dN-T60-max-M", mill(dn.max(), 2), fe)
s = tab[(tab["T"] == 120) & (tab["k"] == 512)].iloc[0]
put("desvsem-T120-k512-min", num(s["desv_min_semilla"], 3), fr)
put("desvsem-T120-k512-max", num(s["desv_max_semilla"], 3), fr)
for k, g in tab.groupby("k"):
    put(f"desv-k{k}-min", num(g["desv_ratio"].min(), 3 if k == 512 else 2), fr)
    put(f"desv-k{k}-max", num(g["desv_ratio"].max(), 3 if k == 512 else 2), fr)
    put(f"teo-k{k}", num(math.pi / (2 * math.sqrt(k)), 3), "fórmula pi/(2 sqrt k)")
put("teo-k512-pct", pct(math.pi / (2 * math.sqrt(512)), 0), "fórmula")
put("teo-k32-pct", pct(math.pi / (2 * math.sqrt(32)), 0), "fórmula")
put("k-1pct", num((math.pi / 0.02) ** 2, 0), "fórmula (pi/(2*0,01))^2")
put("filas-100L", num(512 * (1 - 2 / math.pi * math.atan(100)), 1), "fórmula 512 P(|X|>100)")
fsem = sorted(glob.glob(P("act21", "est_d26_s*.csv")))
semillas = sorted(int(re.search(r"_s(\d+)\.csv$", f).group(1)) for f in fsem)
assert len(semillas) >= 5
assert (tab["n"] == tab["T"].map(dict(zip(dq["T"], dq["comparaciones"]))) * len(semillas)).all()
put("semillas-n", len(semillas), P("act21", "est_d26_s*.csv"))
put("semillas-lista", ",".join(map(str, semillas)), P("act21", "est_d26_s*.csv"))
# memoria
kib = dict(zip(tab["k"], tab["mem_sketch_KiB"]))
mib = tab.groupby("T")["mem_hash_MiB"].first()
put("mem-k512-KiB", num(kib[512], 0), fr)
put("mem-hash-min-MiB", num(mib.min(), 0), fr)
put("mem-hash-max-MiB", num(mib.max(), 0), fr)
put("mem-hash-suma-MiB", num(mib.sum(), 0), fr)
put("mem-ratio-min", num(mib.min() * 1024 / kib[512], 0), fr)
put("mem-ratio-max", num(mib.max() * 1024 / kib[512], 0), fr)


def rss_mib(nombre):
    """RSS máximo medido con /usr/bin/time -v (kbytes = KiB), en MiB."""
    f = P("tiempos", f"{nombre}.txt")
    kb = int(re.search(r"Maximum resident set size \(kbytes\): (\d+)", open(f).read()).group(1))
    return kb / 1024, f


x, f = rss_mib("exact_d26")
put("rss-exacta-MiB", num(x, 0), f)
x, f = rss_mib("cauchy_d26_s1")
put("rss-sketch-MiB", num(x, 0), f)
x, f = rss_mib("cross_26_30")
put("rss-cross-GiB", num(x / 1024, 1), f)

# caché: cota inferior de phi y benchmarks
dist = int(e60.sort_values("q")["distintas_qm1"].iloc[0] + e60["distintas_q"].sum())
npk = int(e60.sort_values("q")["N_qm1"].iloc[0] + e60["N_q"].sum())
put("phi-cota", num(dist / npk, 3), fe)
q1 = e60[e60["q"] == 2].iloc[0]          # en la fila q=2, las columnas _qm1 describen el intervalo 1
put("int1-distintas-M", mill(q1["distintas_qm1"], 2), fe)
put("int1-paquetes-M", mill(q1["N_qm1"], 2), fe)
put("phi-cota-int1", num(q1["distintas_qm1"] / q1["N_qm1"], 3), fe)
fp26 = P("act22", "perfil_d26.csv")
p26 = pd.read_csv(fp26, keep_default_na=False, dtype={"clave": str})
g = lambda p, sec, key, col="valor": float(p[(p["seccion"] == sec) & (p["clave"] == key)][col].iloc[0])
put("d26-frac-1pkt", pct(g(p26, "total", "destinos_1_paquete", "frac")), fp26)
put("d26-destinos-M", mill(g(p26, "total", "destinos_distintos"), 1), fp26)

fb = P("act21", "bench.csv")
b = pd.read_csv(fb)
fb1 = P("act21", "bench_intervalo1.csv")
b1 = pd.read_csv(fb1)
assert (b1["paquetes"] == b1["paquetes"].iloc[0]).all()
assert int(b1["paquetes"].iloc[0]) == int(q1["N_qm1"])
t0 = float(b1.loc[b1["B"] == 0, "throughput_pps"].iloc[0])
b1["acel"] = b1["throughput_pps"] / t0
cc = b1[b1["B"] > 0]
put("acel-min", num(cc["acel"].min(), 1), fb1)
put("acel-max", num(cc["acel"].max(), 1), fb1)
put("phi1-max", num(cc["phi"].max(), 2), fb1)
put("phi1-min", num(cc["phi"].min(), 2), fb1)
put("invphi-min", num(1 / cc["phi"].max(), 0), fb1)
put("invphi-max", num(1 / cc["phi"].min(), 1), fb1)
tp1 = dict(zip(b1["B"], b1["throughput_pps"]))
tpc = dict(zip(b["B"], b["throughput_pps"]))
put("tp-int1-4096a65536", pct(tp1[65536] / tp1[4096] - 1, 0), fb1)
put("tp-full-4096a65536", pct(tpc[65536] / tpc[4096] - 1, 0), fb)
put("tp-sincache-a", num(tp1[0], 0), fb1)
put("tp-sincache-b", num(tpc[0], 0), fb)
put("tp-sincache-var", pct(abs(tp1[0] - tpc[0]) / min(tp1[0], tpc[0]), 1), f"{fb}, {fb1}")
bc = b[b["B"] > 0]
put("phi-full-min-pct", pct(bc["phi"].min(), 0), fb)
put("phi-full-max-pct", pct(bc["phi"].max(), 0), fb)
put("full-paquetes-M", mill(bc["paquetes"].iloc[0], 1), fb)

# equipo
fq_ = P("tiempos", "equipo.txt")
eq = dict(l.split(":", 1) for l in open(fq_, encoding="utf-8").read().splitlines() if ":" in l)
eq = {a.strip(): b_.strip() for a, b_ in eq.items()}
put("equipo-cpu", eq["cpu"].replace(" with Radeon Graphics", ""), fq_)
put("equipo-nucleos", eq["nucleos"], fq_)
put("equipo-hilos", eq["hilos"], fq_)
put("equipo-ram", num(int(eq["ram_bytes"]) / 2 ** 30, 1), fq_)
put("equipo-so", eq["so"], fq_)
put("equipo-wsl", "WSL2" if "WSL2" in eq.get("kernel", "") else "Linux", fq_)
put("equipo-gxx", eq["gxx"], fq_)

# ============================================================== Actividad 2.2
fa = P("tablas", "act22_resumen.csv")
a = pd.read_csv(fa).set_index("comparación")
for n, kk in [("d25_d26", "d2526"), ("d26_d30", "d2630"), ("d25_d26_semillas_distintas", "dist")]:
    fi = P("tablas", f"act22_{n}_intervalos.csv")
    di = pd.read_csv(fi)
    put(f"{kk}-intervalos", len(di), fi)
    put(f"{kk}-err-media", pct(di["err_k512"].mean()), fi)
    put(f"{kk}-err-max", pct(di["err_k512"].max()), fi)
    put(f"{kk}-err-p95", pct(di["err_k512"].quantile(0.95)), fi)
    put(f"{kk}-r-min", num(di["r"].min(), 4), fi)
    put(f"{kk}-Lhat-total-M", mill(a.loc[n, "Lhat_total_k512"]), fa)
    put(f"{kk}-L-total-M", mill(a.loc[n, "L_total"]), fa)
    put(f"{kk}-err-total", pct(a.loc[n, "err_total"], 2), fa)
    put(f"{kk}-r-total", num(a.loc[n, "r_total"], 4), fa)
    put(f"{kk}-dN-total-M", mill(a.loc[n, "|NA-NB|_total"]), fa)
put("d2526-L-sobre-dN", num(a.loc["d25_d26", "L_total"] / a.loc["d25_d26", "|NA-NB|_total"], 0), fa)
put("err-total-max", pct(a["err_total"].max(), 2), fa)

rc = {}
for d, f in [(25, P("act22", "exact_consec_d25.csv")), (26, fe), (30, P("act22", "exact_consec_d30.csv"))]:
    cdf = pd.read_csv(f)
    cdf = cdf[cdf["T"] == 60]
    rc[d] = (cdf["L_q"] / (cdf["N_q"] + cdf["N_qm1"])).mean()
    put(f"rconsec-d{d}", num(rc[d], 3), f)
    put(f"rconsec2-d{d}", num(rc[d], 2), f)

fs = P("tablas", "act22_semillas_mismo_dia.csv")
sd = pd.read_csv(fs)
v1, v2 = sd["Lhat_dist/(N_q+N_qm1)"], sd["Lhat_dist/L"]
put("semdist-Nsuma-min", num(v1.min(), 2), fs)
put("semdist-Nsuma-max", num(v1.max(), 2), fs)
put("semdist-Nsuma-media", num(v1.mean(), 2), fs)
put("semdist-L-min", num(v2.min(), 1), fs)
put("semdist-L-max", num(v2.max(), 1), fs)
put("semdist-L-media", num(v2.mean(), 1), fs)
put("semmisma-err-media", pct(sd["err_misma"].mean()), fs)

# top IPs 25/26: el mayor destino de cada día
ftop = P("tablas", "act22_top_d25_d26.csv")
top = pd.read_csv(ftop, keep_default_na=False)


def puertos(sp, n=2):
    return [(int(p), int(c)) for p, c in re.findall(r"(\d+)\((\d+)%\)", sp)[:n]]


for d in ("25", "26"):
    r = top[top["dia"].astype(str) == d].iloc[0]
    put(f"top{d}-ip", r["ip_dst"], ftop)
    put(f"top{d}-paq-M", mill(r["paquetes"], 1), ftop)
    put(f"top{d}-proto", r["proto"], ftop)
    (p1, c1), (p2, c2) = puertos(r["top_sport"])
    put(f"top{d}-puertos", f"{p1}/{p2}", ftop)
    put(f"top{d}-puertos-pct", f"{c1}/{c2}", ftop)
    put(f"top{d}-bytes", num(r["bytes_medios"], 0), ftop)
    put(f"top{d}-src", str(r["src_distintos"]).replace(",", "."), ftop)

# 26 vs 30
ft30 = P("tablas", "act22_top_d26_d30.csv")
t30 = pd.read_csv(ft30, keep_default_na=False)
put("top10-fracL-2630", pct(t30.head(10)["frac_L"].sum()), ft30)
r1 = t30.iloc[0]
put("t30-1-paq-M", mill(r1["paquetes"], 1), ft30)
put("t30-1-fracL", pct(r1["frac_L"]), ft30)
tcp30 = t30[(t30["dia"].astype(str) == "30") & (t30["proto"] == "TCP")]
put("t30-tcp30-max-M", mill(tcp30["paquetes"].max(), 1), ft30)

perf = {}
for d in (25, 26, 30):
    f = P("act22", f"perfil_d{d}.csv")
    perf[d] = (pd.read_csv(f, keep_default_na=False, dtype={"clave": str}), f)
for d, (p, f) in perf.items():
    put(f"perf{d}-udp-pct", pct(g(p, "proto", "udp", "frac")), f)
    put(f"perf{d}-tcp-M", mill(g(p, "proto", "tcp"), 1), f)
    put(f"perf{d}-destinos-M", mill(g(p, "total", "destinos_distintos"), 1), f)
    put(f"perf{d}-udp53-pct", pct(g(p, "dport_udp", "53", "frac")), f)
    put(f"perf{d}-1pkt-udp53", mill(g(p, "unicos_dport", "17/53"), 2) if d == 30
        else num(g(p, "unicos_dport", "17/53"), 0), f)
    put(f"perf{d}-1pkt-icmp-M", mill(g(p, "unicos_proto", "1"), 1), f)
    us = p[p["seccion"] == "unicos_src"]
    put(f"perf{d}-src1-ip", us.iloc[0]["clave"], f)
    put(f"perf{d}-src1-M", mill(float(us.iloc[0]["valor"]), 1), f)
    put(f"perf{d}-src2-ip", us.iloc[1]["clave"], f)
    put(f"perf{d}-src2-M", mill(float(us.iloc[1]["valor"]), 2), f)
# el origen ICMP de cada día aparece también como destino ICMP con >= 10^6 orígenes (top de L)
for d, ftp in [(25, ftop), (26, ftop), (30, ft30)]:
    tp = pd.read_csv(ftp, keep_default_na=False)
    src = K[f"perf{d}-src1-ip"]
    fila = tp[(tp["ip_dst"] == src) & (tp["dia"].astype(str) == str(d))]
    assert len(fila) and fila.iloc[0]["proto"] == "ICMP" and str(fila.iloc[0]["src_distintos"]).startswith(">="), \
        f"día {d}: el origen {src} no aparece como destino ICMP con >= 10^6 orígenes"

# ============================================================== tablas del informe
def escribir(nombre, lineas):
    with open(os.path.join(TAB, nombre), "w", encoding="utf-8") as fo:
        fo.write("% Generado por scripts/cifras_informe.py; no editar a mano.\n" + "\n".join(lineas) + "\n")


L = [r"\begin{tabular}{rrrrrrrr}", r"\toprule",
     r"$T$ (s) & $k$ & $n$ & media & p95 & desv. & rango/semilla & $\frac{\pi}{2\sqrt k}$ \\", r"\midrule"]
for _, r in tab.iterrows():
    L.append(f"{int(r['T'])} & {int(r['k'])} & {int(r['n'])} & {num(r['err_medio'], 3)} & {num(r['p95'], 3)} & "
             f"{num(r['desv_ratio'], 3)} & {num(r['desv_min_semilla'], 3)}--{num(r['desv_max_semilla'], 3)} & "
             f"{num(r['pi/(2sqrt k)'], 3)} \\\\")
fx = pd.read_csv(P("act21", "exact_d26_resumen.csv")).set_index("T")
L += [r"\midrule",
      r"\multicolumn{8}{l}{Memoria del algoritmo: " + " / ".join(num(kib[k], 1) for k in (32, 128, 512))
      + r"~KiB para $k=32/128/512$.}\\",
      r"\multicolumn{8}{l}{Tabla hash exacta (2 intervalos): " + " / ".join(num(mib[T], 1) for T in (10, 30, 60, 120))
      + r"~MiB}\\",
      r"\multicolumn{8}{l}{\quad para $T=10/30/60/120$ (" + " / ".join(mill(fx.loc[T, "max_distintas"], 2) for T in (10, 30, 60, 120))
      + r"~M IPs/intervalo).}\\", r"\bottomrule", r"\end{tabular}"]
escribir("informe_tab_act21.tex", L)

L = [r"\begin{tabular}{lrrrr}", r"\toprule", r"$B$ & memoria & $\phi_B$ & paquetes/s & aceleración \\", r"\midrule",
     r"\multicolumn{5}{l}{\emph{Primer intervalo: los mismos " + mill(b1["paquetes"].iloc[0]) + r"~M paquetes para todos}}\\"]
mem = lambda B: "0" if B == 0 else (f"{B * 8 // 1024}~KiB")
for B in (0, 256, 4096, 65536):
    r = b1[b1["B"] == B].iloc[0]
    L.append(f"{'sin caché' if B == 0 else B} & {mem(B)} & {num(r['phi'], 3)} & {num(r['throughput_pps'], 0)} & "
             f"{num(r['acel'], 2)} \\\\")
L += [r"\midrule", r"\multicolumn{5}{l}{\emph{Traza completa (" + mill(bc["paquetes"].iloc[0], 1) + r"~M paquetes)}}\\"]
for B in (256, 4096, 65536):
    r = b[b["B"] == B].iloc[0]
    L.append(f"{B} & {mem(B)} & {num(r['phi'], 3)} & {num(r['throughput_pps'], 0)} & \\\\")
L += [r"\bottomrule", r"\end{tabular}"]
escribir("informe_tab_cache.tex", L)

L = [r"\begin{tabular}{rlrrrlrl}", r"\toprule",
     r"\# & destino & día & paq. & \% $L$ & proto. & orígenes & puertos de origen (\%) \\", r"\midrule"]
for _, r in t30.head(5).iterrows():
    src = str(r["src_distintos"])
    src = r"$\ge10^6$" if src.startswith(">=") else src.replace(",", ".")
    pts = ", ".join(f"{p} ({c})" for p, c in puertos(r["top_sport"]) if c >= 1) if r["proto"] != "ICMP" else "---"
    L.append(f"{int(r['rank'])} & {r['ip_dst']} & {r['dia']} & {mill(r['paquetes'], 1)}~M & {pct(r['frac_L'])} & "
             f"{r['proto']} & {src} & {pts} \\\\")
L += [r"\bottomrule", r"\end{tabular}"]
escribir("informe_tab_top.tex", L)

fpf = P("tablas", "act22_perfil.csv")
pf = pd.read_csv(fpf).set_index("día")
fila = lambda nombre, fn: nombre + " & " + " & ".join(fn(d) for d in (25, 26, 30)) + r" \\"
L = [r"\begin{tabular}{lrrr}", r"\toprule", r" & día 25 & día 26 & día 30 \\", r"\midrule",
     fila("paquetes IPv4", lambda d: mill(pf.loc[d, "paquetes"], 1) + "~M"),
     fila(r"TCP / UDP / ICMP (\%)", lambda d: "/".join(num(pf.loc[d, c], 1) for c in ("TCP_%", "UDP_%", "ICMP_%"))),
     fila("destinos distintos", lambda d: mill(pf.loc[d, "destinos"]) + "~M"),
     fila("destinos de 1~paq.", lambda d: mill(pf.loc[d, "dest_1pkt"]) + "~M"),
     fila(r"\quad de ellos ICMP", lambda d: mill(pf.loc[d, "1pkt_ICMP"]) + "~M"),
     fila(r"\quad de ellos UDP/53", lambda d: (mill(pf.loc[d, "1pkt_UDP53"]) + "~M") if pf.loc[d, "1pkt_UDP53"] > 1e5
          else num(pf.loc[d, "1pkt_UDP53"], 0)),
     fila(r"UDP/53 sobre UDP (\%)", lambda d: num(pf.loc[d, "UDP53_%UDP"], 1)),
     fila(r"$r$ medio, minutos consec.", lambda d: num(rc[d], 3)),
     r"\bottomrule", r"\end{tabular}"]
escribir("informe_tab_perfil.tex", L)

# ============================================================== salida
with open(os.path.join(TAB, "informe_cifras.tex"), "w", encoding="utf-8") as fo:
    fo.write("% Generado por scripts/cifras_informe.py a partir de los resultados; no editar a mano.\n")
    for k_, v_ in K.items():
        fo.write(f"\\expandafter\\def\\csname cifra@{k_}\\endcsname{{{v_}}}\n")
def fuente_generica(p):
    """Ruta de origen sin rutas absolutas de la máquina: las trazas como trazas/<archivo>
    y los resultados relativos a la raíz del repositorio."""
    p = str(p)
    tr = os.path.abspath(args.trazas)
    if os.path.abspath(p).startswith(tr + os.sep) or p.startswith(args.trazas):
        return "trazas/" + os.path.basename(p)
    return os.path.relpath(p) if os.path.isabs(p) or os.path.exists(p) else p


with open(os.path.join(TAB, "informe_cifras.csv"), "w", encoding="utf-8", newline="") as fo:
    w = csv.writer(fo)
    w.writerow(["clave", "valor", "fuente"])
    for k_ in K:
        w.writerow([k_, K[k_], fuente_generica(FUENTE[k_])])
print(f"{len(K)} cifras y 4 tablas del informe en {TAB}")
