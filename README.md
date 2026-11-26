# Tarea 2 — Sketch de Cauchy para estimar cuánto cambia el tráfico de una red

Tópicos en Grandes Volúmenes de Datos 2026. Implementación del sketch de Cauchy
(Indyk 2000) con una caché de tamaño fijo, una referencia exacta y los experimentos
de las Actividades 1 y 2 sobre trazas MAWI.

La documentación explicativa (qué pide la tarea, teoría, diseño de la caché, código,
resultados y respuestas) está en [`Docs/index.html`](Docs/index.html). La auditoría de
cumplimiento y reproducibilidad está en [`AUDITORIA_TAREA2.md`](AUDITORIA_TAREA2.md).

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
| LaTeX (informe) | — | TeX Live 2025 (`texlive-latex-extra`, `texlive-lang-spanish`, `texlive-publishers`) |

Con ambas versiones de g++ las salidas numéricas fueron idénticas byte a byte.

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

Por defecto deben quedar en la carpeta **`trazas/`** de la raíz del repositorio (ignorada
por git); otra carpeta se indica con `TR=/ruta`. `reproducir.sh` las descarga si faltan
(`scripts/descargar_trazas.sh`, 6,7 GB; los SHA-256 están en el script) y las convierte a
`*.bin` (24 bytes por paquete, sólo IPv4; 7,2 GB) con `pcap2bin` (`scripts/convertir_trazas.sh`).
`pcap2bin` descarta 4,14 M / 4,25 M / 2,51 M paquetes IPv6 (días 25 / 26 / 30); ninguna
traza tiene paquetes fuera de orden.

**Semillas usadas:** σ ∈ {1, 2, 3, 4, 5} en la Actividad 2.1; σ = 1 para ambos días
en la Actividad 2.2 (y σ = 1 para el día 25 / σ = 2 para el día 26 en la prueba de
semillas distintas; σ = 1 / σ = 2 en minutos consecutivos del día 26).

## Ejecución

```bash
git clone https://github.com/Diego-ipt/GVdD_T2.git && cd GVdD_T2
# (opcional) copiar las trazas .pcap.gz o .bin a trazas/, o usar TR=/ruta/a/trazas
./reproducir.sh                    # o: bash reproducir.sh
```

`reproducir.sh` compila, corre las pruebas (`make test`), descarga y convierte las trazas
si hace falta, crea `.venv`, corre todos los experimentos y genera tablas y figuras.
Variables opcionales: `SEMILLAS="1 2 3 4 5"`, `B=4096`, `K=512`, `TR=trazas`,
`R=resultados`, `PY=...`, `SALTAR_BENCH=1`.

**Pruebas sin trazas:** `make test` (~1 min) corre `tests/test_unit.cpp` (pesos, prefijo
de k, cancelación, semillas distintas, caché en bordes de capacidad y desborde) y
`tests/test_pipeline.py` (Algoritmo 2 con bordes exactos e intervalos vacíos, referencia
exacta y L̂ contra una implementación independiente en Python estándar).

**Tiempos y memoria medidos** (auditoría, 26/11/2026; 16 hilos, trazas en ext4 de WSL;
`/usr/bin/time -v`):

| Paso | Tiempo | RSS máximo |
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
