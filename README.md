# Tarea 2 — Sketch de Cauchy para estimar cuánto cambia el tráfico de una red

Tópicos en Grandes Volúmenes de Datos 2026. Implementación del sketch de Cauchy
(Indyk 2000) con una caché de tamaño fijo, una referencia exacta y los experimentos
de las Actividades 1 y 2 sobre trazas MAWI.

## Tarea y objetivo

En la Tarea 1 se estimó la frecuencia de **una IP conocida**. En esta tarea se estima
una cantidad **global**: **cuánto cambió el tráfico** entre dos intervalos de tiempo.
Si **a** es el vector de cuentas (número de paquetes) por IP de destino en un intervalo
y **b** el del otro, el cambio total es la distancia ℓ₁

```
‖a − b‖₁ = Σᵢ |aᵢ − bᵢ|
```

Los paquetes llegan como un *stream* de actualizaciones (IP, +1) y no se pueden guardar
los vectores, que pueden tener millones de IPs distintas. Por eso se implementa el
**sketch de Cauchy** de Indyk (2000): cada intervalo se resume en una lista de `k`
números reales (k = 512 → 4 KiB), cuyo tamaño no depende de cuántas IPs aparezcan. A cada
IP se le asignan `k` pesos de distribución de Cauchy (regenerados con una función hash,
nunca almacenados); al llegar un paquete se suman los pesos de su IP a la lista, y para
comparar dos intervalos se restan sus listas, se toman valores absolutos y se calcula la
**mediana**, que estima ‖a − b‖₁.

Se trabaja con tres trazas de 15 minutos de MAWI (samplepoint-F, 14:00 h, enero de 2018) y
la clave es siempre la **IP de destino**. Lo que se hace:

- **Actividad 1:** implementar el sketch (Actualizar, Comparar), verificar que los pesos
  son deterministas y Cauchy, y añadir una **caché de tamaño fijo** de mapeo directo que
  agrupa paquetes repetidos de una misma IP antes de actualizar el sketch.
- **Actividad 2.1:** estimar la distancia entre intervalos consecutivos de una traza
  (T = 10, 30, 60 y 120 s; k = 32, 128 y 512; cinco semillas) y compararla con la
  **referencia exacta** (tablas hash), además de medir el efecto de la caché en la
  velocidad de procesamiento.
- **Actividad 2.2:** comparar el mismo intervalo entre días distintos (25 vs 26 y 26 vs 30
  de enero) con el sketch y con la referencia exacta, y caracterizar qué IPs explican el
  cambio.

El informe (`informe/`) responde las preguntas de la tarea, y en este README se detallan las instrucciones de reproducibilidad y ejecución de los experimentos.

## Dependencias (versiones usadas)

| Herramienta | Desarrollo | Reproducción de la auditoría |
|---|---|---|
| Linux / WSL2 | Ubuntu 24.04 | Ubuntu 26.04.1 LTS en WSL2 (kernel 6.6) sobre Windows 11 |
| Equipo | — | AMD Ryzen 7 7735HS (8 núcleos, 16 hilos), 16 GB de RAM (7,4 GB asignados a WSL2) |
| g++ (C++17) | 13.3.0 | 15.2.0 |
| GNU make | 4.3 | 4.4.1 |
| Python | 3.12.3 (con `venv`) | 3.12.16 (creado con `uv` 0.13) |
| numpy / pandas / matplotlib | 2.1.3 / 2.2.3 / 3.9.2 | 2.1.3 / 2.2.3 / 3.9.2 (`requirements.txt`) |
| curl, gzip | cualquiera reciente | — |
| GNU time (`/usr/bin/time`) | cualquiera reciente | — |
| `lscpu`, `free`, `awk`, `nproc` | los de Ubuntu (`util-linux`, `procps`, `gawk`, `coreutils`) | — |
| LaTeX (informe) | — | TeX Live 2025 (`texlive-latex-extra`, `texlive-lang-spanish`, `texlive-publishers`) |

Con ambas versiones de g++ las salidas numéricas fueron idénticas byte a byte.

Instalación de las dependencias del sistema en Ubuntu/Debian/WSL (LaTeX sólo si se quiere
recompilar el informe):

```bash
sudo apt update
sudo apt install g++ make curl gzip time util-linux procps gawk python3 python3-venv
# opcional, para recompilar el informe:
sudo apt install texlive-latex-extra texlive-lang-spanish texlive-publishers
```

Las bibliotecas de Python (`numpy==2.1.3`, `pandas==2.2.3`, `matplotlib==3.9.2`) **no** se
instalan a mano: `reproducir.sh` las instala en un entorno virtual propio (`.venv`) a partir
de `requirements.txt`. `time` es el **GNU time** (`/usr/bin/time`), no el comando interno de
bash: `reproducir.sh` lo usa para medir el tiempo y la memoria de cada experimento.

**Python 3.12.** `requirements.txt` fija numpy 2.1.3, que no existe para Python 3.14
(el `python3` de Ubuntu reciente). `reproducir.sh` usa [`uv`](https://docs.astral.sh/uv/)
si está instalado (crea `.venv` con Python 3.12 y esas versiones exactas); si no, usa
`python3 -m venv`, que requiere el paquete `python3-venv` y un Python ≤ 3.13. También se
puede pasar un intérprete ya preparado con `PY=/ruta/a/python`.

En Windows todo se ejecuta dentro de WSL (`wsl -d Ubuntu`), no desde PowerShell. El
repositorio fija finales de línea LF para scripts y fuentes (`.gitattributes`), así que
también funciona desde un clon hecho en Windows (`/mnt/c/...`), aunque la E/S es
bastante más lenta que en el disco ext4 de WSL.

## Trazas

MAWI samplepoint-F, 2018, 14:00 h. Índice: <https://mawi.wide.ad.jp/mawi/samplepoint-F/2018/>.
Los archivos se descargan desde `mawi.nezu.wide.ad.jp` (la misma ruta en
`mawi.wide.ad.jp` responde 404):

| Archivo (URL) | Día | Bytes | Registros IPv4 (`.bin`) | Uso |
|---|---|---|---|---|
| <https://mawi.nezu.wide.ad.jp/mawi/samplepoint-F/2018/201801251400.pcap.gz> | jue 25 ene 2018 | 2.361.632.695 | 103.704.262 | Act. 2.2 |
| <https://mawi.nezu.wide.ad.jp/mawi/samplepoint-F/2018/201801261400.pcap.gz> | vie 26 ene 2018 | 2.295.397.126 | 102.202.137 | Act. 2.1 y 2.2 |
| <https://mawi.nezu.wide.ad.jp/mawi/samplepoint-F/2018/201801301400.pcap.gz> | mar 30 ene 2018 | 2.066.960.130 | 93.170.763 | Act. 2.2 (contraste) |

**Formato aceptado: sólo `.pcap.gz`**, tal como se descargan de MAWI y con esos nombres
(`201801251400.pcap.gz`, `201801261400.pcap.gz`, `201801301400.pcap.gz`). No hay que
convertirlas a mano ni descomprimirlas: `reproducir.sh` las convierte a `.bin` (24 bytes
por paquete, sólo IPv4; 7,2 GB) con `pcap2bin` (`scripts/convertir_trazas.sh`), y los
programas de C++ trabajan sobre esos `.bin`.

Por defecto deben quedar en la carpeta **`trazas/`** de la raíz del repositorio (ignorada
por git); otra carpeta se indica con `TR=/ruta`. Si faltan, `reproducir.sh` las descarga
(`scripts/descargar_trazas.sh`, 6,7 GB; los SHA-256 están en el script).
`pcap2bin` descarta 4,14 M / 4,25 M / 2,51 M paquetes IPv6 (días 25 / 26 / 30); ninguna
traza tiene paquetes fuera de orden.

**Semillas usadas:** σ ∈ {1, 2, 3, 4, 5} en la Actividad 2.1; σ = 1 para ambos días
en la Actividad 2.2 (y σ = 1 para el día 25 / σ = 2 para el día 26 en la prueba de
semillas distintas; σ = 1 / σ = 2 en minutos consecutivos del día 26).

## Ejecución

```bash
git clone https://github.com/Diego-ipt/GVdD_T2.git && cd GVdD_T2
# (opcional) copiar las trazas .pcap.gz a trazas/, o usar TR=/ruta/a/trazas
./reproducir.sh                    # o: bash reproducir.sh
```

`reproducir.sh` compila (`make`), corre las pruebas (`make test`), descarga las trazas si
faltan y las convierte de `.pcap.gz` a `.bin`, crea `.venv`, corre todos los experimentos y
genera tablas y figuras, sin intervención manual.
Variables opcionales: `SEMILLAS="1 2 3 4 5"`, `B=4096`, `K=512`, `TR=trazas`,
`R=resultados`, `PY=...`, `SALTAR_BENCH=1`.

**Pruebas sin trazas:** `make test` (~1 min) corre `tests/test_unit.cpp` (pesos, prefijo
de k, cancelación, semillas distintas, caché en bordes de capacidad y desborde) y
`tests/test_pipeline.py` (Algoritmo 2 con bordes exactos e intervalos vacíos, referencia
exacta y L̂ contra una implementación independiente en Python estándar).

**Tiempos y memoria medidos** (26/11/2026; 16 hilos, trazas en ext4 de WSL;
`/usr/bin/time -v`):

| Paso | Tiempo | RSS máximo (pico de RAM) |
|---|---|---|
| Conversión `pcap2bin` (por traza) | 0,7–1,0 min | 5 MB |
| `verify` (incluye caché vs. sin caché, T = 10 s) | 0,5 min | 43 MB |
| Referencia exacta día 26 (4 valores de T) | 1,6 min | 348 MB |
| Sketch día 26, 5 semillas en paralelo (+ días 25 y 30) | 21 min | 10 MB por proceso |
| Referencia exacta entre días (`cross`, en serie) | 4,4 + 5,0 min | 3,3 GB / 4,2 GB |
| Perfiles y consecutivos días 25/30 | 3,5 min | ≤ 0,9 GB |
| Benchmark de caché (en serie, traza precargada), traza completa + sin caché | 17 min | 3,2 GB |
| Benchmark extra: todos los B sobre el primer intervalo | 4,5 min | 3,2 GB |
| `analisis.py` (tablas y figuras) + `make test` | ≈ 2 min | — |

Total medido sin descarga: ≈ 1 h 5 min (la descarga de las 3 trazas tomó ≈ 22 min a
≈ 5 MB/s). Se necesitan ≈ 15 GB de disco para trazas (`.pcap.gz` + `.bin`) y ≥ 5 GB de
RAM libres (por eso los dos `cross` se corren en serie).

### Compilación con `make` (opcional)

**No es necesario compilar antes de `reproducir.sh`**: el script ejecuta `make` por su
cuenta como primer paso. Esta sección sólo sirve para compilar y probar el código sin
correr los experimentos (por ejemplo, para revisarlo o ejecutar un programa suelto).

```bash
make          # = make all: compila todos los programas en bin/
make test     # compila y corre las pruebas (~1 min, no requiere trazas)
make clean    # borra bin/
```

Se usa `g++ -O2 -march=native -std=c++17 -Wall -Wextra`. `-march=native` optimiza para la
CPU en que se compila, así que `bin/` no debe copiarse a otra máquina: se recompila con
`make clean && make`.

### Ejecución manual (opcional)

Sirve para correr un experimento por separado, o para probar el código con una traza más
chica en vez de las tres trazas completas. `reproducir.sh` hace exactamente esto, en este
orden y con estos mismos comandos. Se ejecuta desde la raíz del repositorio.

**1. Compilar y preparar las carpetas de resultados.** Los programas **no** crean las
carpetas de salida (si no existen, fallan con «no se pudo crear ...»), por lo que hay que
crearlas antes:

```bash
make
mkdir -p resultados/{verificacion,act21,act22,sketches,tiempos}
```

**2. Convertir las trazas `.pcap.gz` a `.bin`** (con las tres en `trazas/`; se omiten las
que ya están convertidas):

```bash
bash scripts/convertir_trazas.sh trazas
D25=trazas/201801251400.bin; D26=trazas/201801261400.bin; D30=trazas/201801301400.bin
```

**3. Experimentos** (cada línea es independiente; sustituir las trazas y los parámetros
según se necesite):

```bash
# Actividad 1.2 — verificación de pesos, determinismo, una IP y caché (B = 4096, T = 10 s)
./bin/verify --outdir resultados/verificacion --trace $D26 --B 4096 --T 10

# Referencia exacta (tablas hash) de intervalos consecutivos, día 26
./bin/exact_intervals consec --trace $D26 --T 10,30,60,120 \
    --out resultados/act21/exact_d26.csv --resumen resultados/act21/exact_d26_resumen.csv

# Sketch de Cauchy, día 26, semilla 1: k = 512 (y k' = 32, 128 como prefijo), caché B = 4096
./bin/cauchy_intervals --trace $D26 --T 10,30,60,120 --k 512 --seed 1 --B 4096 \
    --kprefix 32,128,512 --out resultados/act21/est_d26_s1.csv \
    --resumen resultados/act21/resumen_d26_s1.csv --save-sketches resultados/sketches/d26_s1

# Actividad 2.2 — referencia exacta entre dos días (25 vs 26), intervalos de 60 s, top-20 de IPs
./bin/exact_intervals cross --a $D25 --b $D26 --T 60 --out resultados/act22/d25_d26_intervalos.csv \
    --total resultados/act22/d25_d26_total.csv --top 20 --top-out resultados/act22/d25_d26_top.csv

# Perfil de una traza (protocolos, puertos, destinos de un solo paquete)
./bin/perfil --trace $D30 --out resultados/act22/perfil_d30.csv

# Benchmark de la caché: traza precargada en RAM; B = 0 es «sin caché» (sólo el primer intervalo)
./bin/cauchy_intervals --trace $D26 --T 60 --k 512 --seed 1 --B 4096 --preload \
    --resumen resultados/act21/bench.csv
./bin/cauchy_intervals --trace $D26 --T 60 --k 512 --seed 1 --B 0 --preload \
    --max-intervals 1 --resumen resultados/act21/bench.csv
```

Opciones principales de `cauchy_intervals`: `--T` (duración(es) del intervalo en
segundos, separadas por comas), `--k` (filas del sketch), `--kprefix` (valores k' < k para
estimar con las primeras k' filas), `--seed` (σ), `--B` (ranuras de la caché; 0 = sin
caché), `--save-sketches` (guarda el sketch de cada intervalo), `--max-intervals`
(procesa sólo los primeros intervalos) y `--preload` (carga la traza en RAM antes de medir
el tiempo). Para comparar dos días con el sketch hay que usar **la misma semilla y k**
(`estimar_distancia` lanza una excepción si difieren).

**4. Tablas y figuras.** Requieren los resultados de **todos** los experimentos anteriores
(es decir, haber corrido `reproducir.sh` o todos los pasos de `reproducir.sh`) y el
entorno de Python:

```bash
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt   # o: uv venv -p 3.12 .venv
.venv/bin/python scripts/analisis.py --res resultados --trazas trazas
.venv/bin/python scripts/cifras_informe.py --res resultados --trazas trazas
```

**Probar con una traza sintética (sin descargar MAWI).** Genera en segundos una traza
pequeña en el mismo formato `.bin` y permite probar los programas del paso 3:

```bash
python3 scripts/traza_sintetica.py /tmp/prueba.bin --paquetes 300000 --dur 300
./bin/exact_intervals consec --trace /tmp/prueba.bin --T 10,30,60 \
    --out resultados/act21/prueba.csv --resumen resultados/act21/prueba_resumen.csv
```

## Programas

| Programa | Fuente | Qué hace |
|---|---|---|
| `bin/pcap2bin` | `tools/pcap2bin.cpp` | Conversor pcap → registros de 24 B (de la Tarea 1, sin cambios). |
| `bin/verify` | `src/verify.cpp` | Actividad 1.2: valores de referencia, distribución y determinismo de los pesos, una IP con cuenta c, caché exacta (B = 4096, T = 10 s). |
| `bin/cauchy_intervals` | `src/cauchy_intervals.cpp` | Algoritmo 2: sketch + caché por intervalos consecutivos; varios T en una pasada; k' = 32, 128 como prefijo de k = 512; guarda sketches por intervalo (`--save-sketches`); mide φ_B y el throughput. |
| `bin/exact_intervals` | `src/exact_intervals.cpp` | Referencia exacta con tablas hash: `consec` (N_q, L_q consecutivos) y `cross` (entre días, por intervalo, traza completa y top IPs con caracterización). |
| `bin/perfil` | `src/perfil.cpp` | Perfil de una traza (protocolos, puertos, destinos de un solo paquete y sus orígenes). Se usa para caracterizar el día 30, porque MAWI anonimiza las IPs con una clave distinta en cada traza diaria y no se pueden emparejar entre días. |
| `bin/test_unit`, `bin/validar_bin` | `tests/*.cpp` | Pruebas unitarias extra y validador de trazas binarias (tamaño múltiplo de 24, orden de timestamps, fechas). |
| `scripts/analisis.py` | — | Tablas (`.tex`/`.csv`), figuras (`.png`) y `resumen.json`. |
| `scripts/cifras_informe.py` | — | **Todas** las cifras y tablas que cita el informe (`resultados/tablas/informe_cifras.tex` e `informe_tab_*.tex`), calculadas desde los resultados; `informe_cifras.csv` indica el archivo de origen de cada cifra. `informe/main.tex` no contiene números escritos a mano: si falta una cifra, no compila. |
| `scripts/traza_sintetica.py` | — | Traza sintética pequeña para probar el pipeline sin MAWI. |
| `tests/recalc_act21.py` | — | Recalcula la tabla de la Act. 2.1 desde los CSV crudos sin numpy (control cruzado). |

Núcleo: `src/cauchy.hpp` (Mezclar, Entrada, Sketch, EstimarDistancia, Cache) y
`src/traza.hpp` (lector de trazas).

## Resultados

| Ruta | Contenido |
|---|---|
| `resultados/verificacion/` | Salida de `verify` y de `make test`, y CSV de las pruebas. |
| `resultados/act21/` | Estimaciones por semilla, referencia exacta, resúmenes y benchmarks de la caché (`bench.csv`: traza completa; `bench_intervalo1.csv`: todos los B sobre el mismo primer intervalo). |
| `resultados/act22/` | Referencia exacta entre días y caracterización de las top IPs. |
| `resultados/sketches/` | Sketches por intervalo (binario, ignorado por git). |
| `resultados/tiempos/` | Tiempo y RSS máximo de cada experimento (`/usr/bin/time -v`) y `equipo.txt` (CPU, RAM, SO, g++). |
| `resultados/tablas/`, `resultados/figuras/` | Tablas y figuras del informe. |
| `informe/` | Informe en LaTeX (`cd informe && pdflatex main.tex` dos veces). |