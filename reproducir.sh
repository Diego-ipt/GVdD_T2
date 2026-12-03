#!/usr/bin/env bash
# =============================================================================
# reproducir.sh -- Corre TODOS los experimentos de la Tarea 2 y genera todas las
# tablas y figuras del informe, sin intervención manual.
#
# Requisitos: Linux o WSL con g++ (C++17), make, gzip, curl y Python 3.12 para las
#             figuras: se usa `uv` si está instalado (crea .venv con Python 3.12 y las
#             versiones exactas de requirements.txt); si no, `python3 -m venv` (requiere
#             python3-venv y un Python <= 3.13, porque numpy 2.1.3 no existe para 3.14).
#             También se puede indicar un intérprete ya preparado con PY=/ruta/python.
# Trazas:     trazas/2018012{5,6}1400.pcap.gz y trazas/201801301400.pcap.gz
#             (si no están, se descargan con scripts/descargar_trazas.sh).
# Resultados: resultados/{verificacion,act21,act22,sketches,tablas,figuras}
# Tiempo:     ~1 a1:30 h en un equipo de 16 hilos (ver README.md).
#
# Variables opcionales:
#   SEMILLAS="1 2 3 4 5"   semillas sigma de la Actividad 2.1
#   B=4096                 tamaño de la caché en los experimentos principales
#   K=512                  filas del sketch (k=32 y 128 se obtienen como prefijo)
#   SALTAR_BENCH=1         omite la medición de throughput (la más lenta)
# =============================================================================
set -euo pipefail
export LC_ALL=C
#comprobar dependencias
for c in g++ make gzip lscpu free awk python3; do command -v $c >/dev/null || { echo "ERROR: falta '$c'" >&2; exit 1; }; done
[ -x /usr/bin/time ] || { echo "ERROR: falta GNU time (sudo apt install time)" >&2; exit 1; }


cd "$(dirname "$0")"

SEMILLAS="${SEMILLAS:-1 2 3 4 5}"
B="${B:-4096}"
K="${K:-512}"
TR="${TR:-trazas}"        # carpeta de trazas (configurable para pruebas)
R="${R:-resultados}"      # carpeta de resultados
D25=$TR/201801251400.bin
D26=$TR/201801261400.bin
D30=$TR/201801301400.bin
log() { echo -e "\n[$(date +%H:%M:%S)] === $* ==="; }
# medir NOMBRE comando...: corre el comando y guarda su tiempo y RSS máximo
# (/usr/bin/time -v) en $R/tiempos/NOMBRE.txt; el informe toma de ahí la memoria medida.
medir() {
  local n=$1; shift
  if [ -x /usr/bin/time ]; then /usr/bin/time -v -o "$R/tiempos/$n.txt" "$@"; else "$@"; fi
}
mkdir -p $R/tiempos
# Equipo en que se miden tiempos y throughput (lo cita el informe).
{
  echo "cpu: $(lscpu | sed -n 's/^Model name: *//p' | head -1)"
  echo "nucleos: $(( $(lscpu | sed -n 's/^Core(s) per socket: *//p' | head -1) * $(lscpu | sed -n 's/^Socket(s): *//p' | head -1) ))"
  echo "hilos: $(nproc)"
  echo "ram_bytes: $(free -b | awk '/^Mem:/{print $2}')"
  echo "so: $(. /etc/os-release && echo "$PRETTY_NAME")"
  echo "kernel: $(uname -r)"
  echo "gxx: $(g++ -dumpfullversion)"
  echo "fecha: $(date -Is)"
} > $R/tiempos/equipo.txt

# ---------------------------------------------------------------- 0. compilar
log "Compilando (make)"
make -s all

# Pruebas deterministas pequeñas (sin trazas, ~1 min): pesos, caché, Algoritmo 2 y
# referencia exacta contra una implementación independiente en Python (ver tests/).
log "Pruebas (make test)"
mkdir -p $R/verificacion
make -s test | tee $R/verificacion/tests.txt

# ---------------------------------------------------------------- 1. trazas
# Descarga (si faltan) y convierte .pcap.gz -> .bin (24 B/paquete, sólo IPv4).
for f in 201801251400 201801261400 201801301400; do
  if [ ! -s "$TR/$f.bin" ] && [ ! -s "$TR/$f.pcap.gz" ]; then
    log "Faltan trazas: descargando"
    bash scripts/descargar_trazas.sh "$TR"
    break
  fi
done
log "Convirtiendo trazas con pcap2bin (omite las ya convertidas)"
bash scripts/convertir_trazas.sh "$TR"

# ---------------------------------------------------------------- 2. entorno Python
log "Entorno Python"
if [ -z "${PY:-}" ]; then
  if [ ! -x .venv/bin/python ]; then
    if command -v uv >/dev/null; then
      uv venv -q -p 3.12 .venv
      uv pip install -q -p .venv/bin/python -r requirements.txt
    else
      python3 -m venv .venv || { echo "ERROR: falta python3-venv (sudo apt install python3-venv) o instale uv" >&2; exit 1; }
      .venv/bin/pip install -q -r requirements.txt
    fi
  fi
  PY=.venv/bin/python
fi
$PY -c 'import sys, numpy, pandas, matplotlib; print("Python", sys.version.split()[0], "numpy", numpy.__version__, "pandas", pandas.__version__, "matplotlib", matplotlib.__version__)'

mkdir -p $R/verificacion $R/act21 $R/act22 $R/sketches

# ---------------------------------------------------------------- 3. Actividad 1.2
# Pesos, determinismo, una IP, y caché (B=4096 vs Actualizar por paquete, T=10 s, día 26).
log "Actividad 1.2: verificación"
medir verify ./bin/verify --outdir $R/verificacion --trace $D26 --B 4096 --T 10 | tee $R/verificacion/verify.txt

# ---------------------------------------------------------------- 4. Actividad 1.3 / 2.1
# Referencia exacta (tabla hash) para T = 10, 30, 60, 120 s sobre el día 26.
log "Referencia exacta día 26 (consecutivos)"
medir exact_d26 ./bin/exact_intervals consec --trace $D26 --T 10,30,60,120 \
    --out $R/act21/exact_d26.csv --resumen $R/act21/exact_d26_resumen.csv

# Sketch de Cauchy: una corrida por semilla (en paralelo), todos los T en una pasada.
# k=512 y k'=32,128 como prefijos. La semilla 1 guarda además los sketches por
# intervalo (se reutilizan en la Actividad 2.2), y la semilla 2 también (prueba de
# semillas distintas entre días).
log "Sketch de Cauchy día 26, semillas: $SEMILLAS"
rm -f $R/act21/resumen_d26_s*.csv
for s in $SEMILLAS; do
  extra=""
  if [ "$s" = 1 ] || [ "$s" = 2 ]; then extra="--save-sketches $R/sketches/d26_s$s"; fi
  medir cauchy_d26_s$s ./bin/cauchy_intervals --trace $D26 --T 10,30,60,120 --k $K --seed $s --B $B \
      --kprefix 32,128,512 --out $R/act21/est_d26_s$s.csv \
      --resumen $R/act21/resumen_d26_s$s.csv $extra &
done
wait

# ---------------------------------------------------------------- 5. Actividad 2.2
log "Actividad 2.2: sketches días 25 y 30 (sigma=1, T=60 s)"
medir cauchy_d25_s1 ./bin/cauchy_intervals --trace $D25 --T 60 --k $K --seed 1 --B $B --kprefix $K \
    --save-sketches $R/sketches/d25_s1 &
medir cauchy_d30_s1 ./bin/cauchy_intervals --trace $D30 --T 60 --k $K --seed 1 --B $B --kprefix $K \
    --save-sketches $R/sketches/d30_s1 &
log "Referencia exacta entre días (25 vs 26 y 26 vs 30), con caracterización top-20"
# En serie: cada 'cross' guarda las tablas IP -> cuenta de las dos trazas completas y
# alcanza ~3,3 GB de RSS (medido); dos en paralelo no caben en un WSL con 8 GB de RAM.
medir cross_25_26 ./bin/exact_intervals cross --a $D25 --b $D26 --T 60 --out $R/act22/d25_d26_intervalos.csv \
    --total $R/act22/d25_d26_total.csv --top 20 --top-out $R/act22/d25_d26_top.csv
medir cross_26_30 ./bin/exact_intervals cross --a $D26 --b $D30 --T 60 --out $R/act22/d26_d30_intervalos.csv \
    --total $R/act22/d26_d30_total.csv --top 20 --top-out $R/act22/d26_d30_top.csv
wait   # sketches de los días 25 y 30

# MAWI anonimiza las IPs con una clave distinta en cada traza diaria (Crypto-PAn; ver
# https://mawi.wide.ad.jp/mawi/faq.html), así que las IPs no se pueden emparejar entre
# días. Para caracterizar el día 30 se comparan perfiles (protocolos, puertos, destinos
# de un solo paquete) y el cambio entre minutos consecutivos DENTRO de cada día.
log "Perfil de cada traza y referencia exacta de minutos consecutivos (días 25 y 30)"
for d in 25 26 30; do
  medir perfil_d$d ./bin/perfil --trace $TR/201801${d}1400.bin --out $R/act22/perfil_d$d.csv &
done
for d in 25 30; do
  medir consec_d$d ./bin/exact_intervals consec --trace $TR/201801${d}1400.bin --T 60 \
      --out $R/act22/exact_consec_d$d.csv --resumen $R/act22/exact_consec_d${d}_resumen.csv &
done
wait

# ---------------------------------------------------------------- 6. caché: phi_B y throughput
# T=60 s, k=512. Se corre en serie (sin otros procesos) y con la traza precargada en
# RAM, para que el throughput mida el procesamiento y no la lectura de disco.
# Sin caché (B=0) se mide sólo el primer intervalo, como permite el enunciado.
if [ "${SALTAR_BENCH:-0}" != 1 ]; then
  log "Benchmark de la caché (B = 256, 4096, 65536 y sin caché)"
  rm -f $R/act21/bench.csv
  for b in 256 4096 65536; do
    medir bench_B$b ./bin/cauchy_intervals --trace $D26 --T 60 --k 512 --seed 1 --B $b --preload \
        --resumen $R/act21/bench.csv
  done
  medir bench_B0 ./bin/cauchy_intervals --trace $D26 --T 60 --k 512 --seed 1 --B 0 --preload \
      --max-intervals 1 --resumen $R/act21/bench.csv
  # Comparación justa: los mismos B (y sin caché) sobre el MISMO primer intervalo de
  # 60 s, para no comparar el throughput de poblaciones de paquetes distintas.
  log "Benchmark de la caché sobre el primer intervalo (mismos paquetes para todos los B)"
  rm -f $R/act21/bench_intervalo1.csv
  for b in 256 4096 65536 0; do
    medir bench1_B$b ./bin/cauchy_intervals --trace $D26 --T 60 --k 512 --seed 1 --B $b --preload \
        --max-intervals 1 --resumen $R/act21/bench_intervalo1.csv
  done
fi

# ---------------------------------------------------------------- 7. tablas y figuras
log "Análisis: tablas y figuras"
$PY scripts/analisis.py --res $R --trazas $TR
# Todas las cifras y tablas que cita el informe (informe/main.tex no contiene números
# escritos a mano): resultados/tablas/informe_cifras.{tex,csv} e informe_tab_*.tex.
log "Cifras y tablas del informe"
$PY scripts/cifras_informe.py --res $R --trazas $TR
log "Listo. Tablas en $R/tablas, figuras en $R/figuras, cifras en $R/resumen.json"
log "Informe: cd informe && pdflatex main.tex && pdflatex main.tex"
