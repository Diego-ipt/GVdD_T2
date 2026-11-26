# Auditoría técnica y de reproducibilidad — Tarea 2 (Sketch de Cauchy)

Fecha: 26/11/2026. Commit auditado: `9175860` ("FALTA REVISAR"). Fuente normativa:
`Tarea2_2026_TMGVD.pdf` (secciones 3–9). Estados: **OK** (verificado ejecutando),
**CORREGIDO** (error encontrado y corregido; ver diff), **OBS** (correcto, con una
observación que debe reflejarse en el informe), **PENDIENTE**.

Entorno de la reproducción: AMD Ryzen 7 7735HS (8 núcleos, 16 hilos), 16 GB RAM (7,4 GB
asignados a WSL2), Windows 11 + Ubuntu 26.04.1 LTS en WSL2 (kernel 6.6), g++ 15.2.0,
Python 3.12.16 + numpy 2.1.3 / pandas 2.2.3 / matplotlib 3.9.2 (vía `uv`), TeX Live 2025.
Clon limpio del repositorio en el disco ext4 de WSL, con las trazas en una carpeta aparte
(`TR=...`); el tiempo y el RSS de cada comando quedan en `resultados/tiempos/`.

## 1. Resumen

* **Implementación:** no se encontraron errores en el sketch, la caché, el Algoritmo 2
  ni la referencia exacta. Todos los valores de referencia del enunciado se reproducen.
* **Reproducción:** en un clon limpio, con las trazas descargadas de nuevo y otro
  compilador (g++ 15.2 en vez de 13.3), **todas las salidas numéricas coinciden byte a
  byte** con las versionadas: `verify`, referencia exacta, las 2.025 estimaciones de la
  matriz T×k×semilla, la referencia entre días, los top-20 y los perfiles. Sólo cambian
  los tiempos y el throughput, que dependen del equipo.
* **Fallas de reproducibilidad (corregidas):** `reproducir.sh` no era ejecutable en un
  clon; la URL de descarga respondía 404; el entorno Python fijado no se puede instalar
  con Python 3.14; los scripts tenían CRLF en clones de Windows; dos procesos de 3,3 y
  4,2 GB corrían en paralelo (OOM con 7,4 GB).
* **Informe original:** no compilaba (11 errores `\%` en modo matemático) y tenía cifras
  imprecisas. Se reescribió a partir de los resultados reproducidos.

## 2. Requisitos del enunciado

| # | Requisito (PDF) | Estado | Evidencia (archivo:línea) | Comando / prueba | Resultado | Corrección | Rúbrica |
|---|---|---|---|---|---|---|---|
| 1 | `Mezclar` = splitmix64 mód 2^64 (Alg. 1, l. 1–6) | OK | `src/cauchy.hpp:19-24` | `bin/verify`, `bin/test_unit` | `Mezclar(0)=0xE220A8397B1DCDAF` | — | Sketch 0,70 |
| 2 | `Entrada(σ,j,i)`: s, g=Mezclar(s⊕j), h=Mezclar(g⊕i), u con 52 bits altos, tan | OK | `cauchy.hpp:30-44`, `:55`, `:63` | `verify`; `test_unit` A | −0,889927650 / −2,088573016 / −26,926917514; `Mezclar(g⊕i)`≠`Mezclar(g)⊕i` comprobado; u nunca 0 ni 1 (pesos extremos ±1,98·10^15) | — | 0,70 |
| 3 | No guardar C ni tabla de IPs para los pesos | OK | `cauchy.hpp:47-65` (sólo k semillas de fila) | inspección | — | — | 0,70 |
| 4 | `EstimarDistancia` exige mismo k y σ; mediana | OK | `cauchy.hpp:68-84` | `test_unit` D | lanza excepción con σ o k distintos | — | 0,70 |
| 5 | Prefijo k′ de un sketch de k filas (nota pág. 5) | OK | `cauchy_intervals.cpp:85-86,141` | `test_unit` B | k=512 → primeras 128/32 filas idénticas bit a bit | — | 0,70 |
| 6 | Caché: `InicializarCaché(B)`, `Registrar` O(1), `Vaciar` O(B), memoria O(B), B por CLI | OK | `cauchy.hpp:97-125`; `--B` en `cauchy_intervals.cpp:74` | `test_unit` E/F/G | mapeo directo, O(1) peor caso, 8B bytes; B=0 ⇒ φ=1 | — | Caché 0,30 |
| 7 | Exactitud de la caché (ningún paquete perdido/duplicado) | OK | `cauchy.hpp:110-123` | `test_unit` E (B∈{1,2,3,7,64,100,4096}×3 escenarios), F (desborde 2^32) | diferencias ≤ cota de redondeo; caché vacía tras `Vaciar` | — | 0,30 |
| 8 | Invariante y argumento (informe) | OBS | `informe/main.tex` §I | — | Invariante `S.y = C(x_reg − x_K)` coincide con el código, incluido el caso de desborde (no estaba en el original) | Redactado de nuevo | 0,30 |
| 9 | Verif.: mediana(|C|)≈1 sobre ≥10^6 | OK | `verify.cpp:63-97` | `verify` | 2,5·10^6 pesos (1000 filas × 2000 IPs aleatorias, σ=42 + 100 × 5000 IPs consecutivas, σ=7): 0,99858 | Muestreo descrito en el informe | Verif. 0,60 |
| 10 | Verif.: determinismo | OK | `verify.cpp:100-120` | `verify`, `test_unit` H | 10^5 triples bit a bit; huella de 10^4 pesos igual entre procesos | — | 0,60 |
| 11 | Verif.: una IP con cuenta c ⇒ L̂≈c | OK | `verify.cpp:123-146` | `verify` | media L̂/c = 1,040 / 1,004 / 0,990 (k=32/128/512, 200 casos) | — | 0,60 |
| 12 | Verif.: caché B=4096 vs. por paquete, T=10 s | OK | `verify.cpp:172-210` | `verify --trace d26 --B 4096 --T 10` | dif. rel. 3,93e-12 / 3,63e-12 / 2,93e-13 | — | 0,60 |
| 13 | Referencia exacta con tabla hash por intervalo (N_q, L_q) | OK | `src/exact_intervals.cpp:34-91` | `tests/test_pipeline.py` | igual a implementación Python independiente; ejemplo del enunciado L=10; bordes; intervalos vacíos | — | Ref. 0,90 |
| 14 | Algoritmo 2: intervalos (t0+(q−1)T, t0+qT], borde al intervalo que termina | OK | `cauchy_intervals.cpp:128-156`; `exact_intervals.cpp:58-77,107` | `test_pipeline` 1 | paquete en t0+10 s → q=1; intervalo vacío → L_q=N_{q−1} | — | Consec. 1,20 |
| 15 | Q−2 comparaciones por T; D reportado | OK | `cauchy_intervals.cpp:177` | `act21_duracion.csv` | D=899,927250 s; Q=90/30/15/8; 88/28/13/6 comparaciones | — | 1,20 |
| 16 | Matriz T×k×≥5 semillas: media, p95, desv. vs π/(2√k) | OK | `analisis.py`; `tests/recalc_act21.py` | recálculo sin numpy | coincide (dif ≤ 2·10^-16); casos L_q=0: 0 | Se agregó rango por semilla | 1,20 |
| 17 | Figura r_q, un panel por T | OK | `analisis.py` (fig. `act21_rq.png`) | — | 4 paneles (2×2), σ=1, k=32/128/512 | Formato ajustado al ancho de página | 1,20 |
| 18 | Memoria algoritmo vs. hash exacta | OBS | `analisis.py`; `exact_intervals.cpp:32` | `/usr/bin/time -v` | la memoria hash era una **fórmula**, no una medición; RSS medido 348 MiB (4 T; suma de estimaciones 340 MiB); la implementación guarda además k semillas de fila por sketch | Informe distingue teoría / medición | 1,20 |
| 19 | φ_B y throughput, B∈{256,4096,65536} y sin caché | OBS → CORREGIDO | `reproducir.sh` paso 6 | benchmark | El caso sin caché se medía sólo en el intervalo 1 y los demás en la traza completa (poblaciones distintas). Se agregó la medición de todos los B sobre el mismo intervalo (`bench_intervalo1.csv`) | `reproducir.sh`, `analisis.py` | 1,20 |
| 20 | Entre días 25/26, misma semilla, T=60, por intervalo | OK | `analisis.py:cruzar`; `exact_intervals.cpp:135-158` | diff | idéntico; 14 intervalos cerrados en ambos; emparejamiento por índice q (cada traza con su t0) | — | Días 0,80 |
| 21 | Trazas completas por linealidad (último intervalo vaciado) | OK | `cauchy_intervals.cpp:159-162`; `analisis.py` | `test_pipeline` 2 | suma de sketches = sketch completo (1,7e-14); referencia "todos" | — | 0,80 |
| 22 | r entre días vs. consecutivos; L̂ vs. \|N25−N26\| | OK | `analisis.py` | — | r≈0,9999 vs 0,38; \|ΔN\|=1,50 M vs L=205,7 M | — | 0,80 |
| 23 | Semillas distintas | OK / OBS | `analisis.py` | — | entre días el error sigue bajo **sólo** porque los soportes son disjuntos (anonimización); en el mismo día L̂≈(N_q+N_{q−1})≈2,5 L | Informe lo explica | 0,80 |
| 24 | 26 vs 30, top IPs, protocolos/puertos, qué cambió | OBS | `exact_intervals.cpp:171-226`; `perfil.cpp` | diff | idéntico. Anonimización por traza verificada en la FAQ de MAWI (pregunta 9). Se suavizaron inferencias no respaldadas por el registro (tipo ICMP, "escaneo") | Informe | 0,80 |
| 25 | README (dependencias, trazas, programas, salidas, tiempos) | CORREGIDO | `README.md` | — | URL de descarga, Python 3.12, tiempos y RSS medidos, `make test` | `README.md` | Repro. 0,50 |
| 26 | `reproducir.sh` ejecutable, comentado, sin intervención manual | CORREGIDO | `reproducir.sh` | clon limpio en WSL | ver §3 | ver §3 | 0,50 |
| 27 | Informe ≤ 6 páginas con la estructura de la sección 8 | CORREGIDO | `informe/main.tex` | `pdflatex` ×2 | ver §5 | reescrito | 0,50 |

## 3. Correcciones aplicadas

Todas están en el commit `a0dc1db` de la rama `verificaciones` (subida a GitHub);
`main` queda en el commit auditado `9175860`.

| Archivo | Cambio | Motivo / evidencia |
|---|---|---|
| índice git | `reproducir.sh`, `scripts/*.sh`, `scripts/*.py` pasan de 100644 a 100755 | en un clon limpio, `./reproducir.sh` → `Permission denied` |
| `.gitattributes` (nuevo) | `eol=lf` para `*.sh *.py Makefile *.cpp *.hpp *.tex *.csv` | con `core.autocrlf=true` los scripts quedaban con CRLF ⇒ bash falla en WSL (`$'\r'`) |
| `scripts/descargar_trazas.sh` | host `mawi.nezu.wide.ad.jp` (configurable con `MAWI_BASE_URL`), tamaños y SHA-256 | `https://mawi.wide.ad.jp/mawi/samplepoint-F/2018/*.pcap.gz` → HTTP 404 (26/11/2026) |
| `reproducir.sh` | (a) `make test`; (b) entorno Python con `uv` (Python 3.12) o `python3 -m venv` con mensaje claro, o `PY=`; (c) los dos `exact_intervals cross` en serie; (d) benchmark extra sobre el primer intervalo; (e) `analisis.py --trazas $TR` | (b) numpy 2.1.3 no existe para Python 3.14 y faltaba `python3-venv`; (c) RSS medido 3,26 GB y 4,20 GB: en paralelo no caben en 7,4 GB |
| `scripts/analisis.py` | `--trazas`; política y conteo de L_q=0; rango de la desviación por semilla; cota inferior de φ_B; D de las 3 trazas; tabla `act21_cache_intervalo1`; figuras con tamaño de columna (r_q en 2×2, leyendas sin tapar datos) | requisitos del contexto de auditoría; legibilidad en dos columnas. **Las cifras existentes no cambian** |
| `Makefile` | objetivo `test` (`bin/test_unit`, `bin/validar_bin`, `tests/test_pipeline.py`) | pruebas reproducibles |
| `tests/` (nuevo) | `test_unit.cpp` (32 pruebas), `test_pipeline.py` (19 pruebas, Python estándar), `validar_bin.cpp`, `recalc_act21.py` | pruebas extra (no exigidas por el enunciado) |
| `README.md` | URLs reales, Python 3.12/`uv`, tiempos y RSS medidos, pruebas | — |
| `informe/main.tex` | reescrito (ver §5); **sin cifras escritas a mano**: usa `\cifra{clave}` e `\input` de tablas generadas | no compilaba; cifras imprecisas; rastreabilidad |
| `scripts/cifras_informe.py` (nuevo) | genera las 206 cifras y las 4 tablas del informe desde los resultados, con el archivo de origen de cada una (`informe_cifras.csv`); comprueba con `assert` las afirmaciones de verificación | que ninguna cifra del informe dependa de transcripción manual |
| `reproducir.sh` (además) | `medir`: tiempo y RSS de cada experimento en `resultados/tiempos/`; `equipo.txt`; llama a `cifras_informe.py` | memoria medida y equipo del benchmark trazables |
| `Makefile` (además) | `make test` corre `test_unit` en dos procesos | determinismo entre procesos registrado en `tests.txt` |
| `resultados/tiempos/*.txt`, `informe_cifras.csv`, este archivo | rutas absolutas de la máquina de verificación reemplazadas por rutas relativas (`trazas/…`, `resultados/…`); `cifras_informe.py` ya no escribe rutas absolutas | que el repositorio sea genérico y no contenga rutas personales. Tiempos y RSS medidos sin cambios |

El código C++ de `src/` y `tools/` **no se modificó**.

Regresión: después de los cambios, `make test` (19/19 + 32/32), `bash -n` de todos los
scripts y `py_compile` de `analisis.py` y `cifras_informe.py` pasan. Un clon limpio de la
rama `verificaciones` tiene `reproducir.sh` ejecutable, scripts con LF y `make test` OK.

## 4. Resultados reproducidos frente a los versionados

| Salida | Comparación |
|---|---|
| Trazas `.bin` | 103.704.262 / 102.202.137 / 93.170.763 registros (= versionado); tamaño múltiplo de 24; 0 fuera de orden; D = 900,053905 / 899,927250 / 899,932373 s; fechas 25, 26 y 30/01/2018 14:00 (JST) |
| `resultados/verificacion/*.csv` | idénticos |
| `resultados/act21/exact_d26*.csv`, `est_d26_s{1..5}.csv` | idénticos byte a byte |
| `resultados/act21/resumen_d26_s*.csv` | idénticos salvo `t_proceso_s` y `throughput_pps` (dependen del equipo y de la carga paralela) |
| `resultados/act22/*.csv` (15 archivos) | idénticos byte a byte |
| `resultados/act21/bench.csv` | φ_B y llamadas idénticos (27.253.798 / 21.480.163 / 18.958.600 / 6.916.468); throughput distinto por cambio de equipo (AMD Ryzen 7 7735HS): 313.206 / 396.181 / 474.966 / 116.019 paq/s frente a 158.143 / 238.347 / 242.530 / 68.089 originales; cociente B=4096 / sin caché 3,41 frente a 3,50 |
| `resultados/act21/bench_intervalo1.csv` (nuevo) | primer intervalo (6.916.468 paquetes) para todos los B: φ = 0,250 / 0,201 / 0,182 / 1; 328.820 / 375.885 / 380.435 / 112.044 paq/s (aceleración 2,93 / 3,35 / 3,40). Dos mediciones sin caché: 112.044 y 116.019 (variación ≈ 3,5 %) |
| `resultados/tablas/*.csv` | idénticas salvo `act21_cache` (tiempos) y `act21_resumen` (columnas nuevas de rango por semilla; las demás columnas iguales). Recalculadas también sin numpy con `tests/recalc_act21.py` (dif ≤ 2,2·10^-16) |
| `resultados/resumen.json` | claves anteriores iguales salvo `bench`; claves nuevas: `casos_L0_excluidos` (0), `phi_cota_inferior_T60` (0,1678), `duracion_trazas`, `bench_intervalo1` |
| figuras | regeneradas con los mismos datos; sólo cambia el formato (tamaño de columna, r_q en 2×2, leyendas fuera de los datos, rango por semilla en la Fig. de error vs k) |
| `resultados/verificacion/tests.txt` (nuevo) | salida de `make test`: 32/32 y 19/19 OK |

Artefacto huérfano: `resultados/tablas/act22_protocolos.{csv,tex}` no lo genera ninguna
versión actual del código (sus cifras coinciden con `act22_perfil.csv`). No se borró.

## 5. Informe

`informe/main.tex` original: no compilaba (11 × `! Incompatible glue units` por `\,\%`
dentro de `$…$` con babel-spanish); ignorando errores, 4 páginas.

Nueva versión: **5 páginas**, 0 errores, sin `Overfull \hbox`, sin marcas pendientes
(`cd informe && pdflatex main.tex && pdflatex main.tex`, TeX Live 2025). Sigue el orden de la
sección 8 del enunciado (encabezado, implementación, consecutivos, entre días, preguntas 1–4,
conclusiones en un párrafo) y todas las cifras provienen de los resultados reproducidos.
Cifras corregidas o precisadas respecto del original:

* "L_q crece de ~1,5 M a ~15 M" → mediana 0,85 M (T=10 s) a 10,5 M (T=120 s).
* Pregunta 2: "0,01–4 %" de la Tarea 1 → 0,006–11,9 % (Tabla II de la Tarea 1), y se aclara
  que mide otra cosa (frecuencia de una IP).
* "recibe respuestas" (ICMP) y "escaneo DNS": el registro de 24 B no incluye el tipo ICMP;
  se presentan como patrones compatibles, no como hechos.
* "los 15 intervalos de cada día" → 16 el día 25 (D = 900,054 s > 900 s) y 15 el día 26.
* Día 30: "el cambio no es mayor" → "con estos datos no se puede afirmar que el cambio
  entre días sea mayor": r = 0,9983 frente a 0,9989, pero ambos están saturados en r ≈ 1
  por la anonimización, así que esa comparación no informa sobre el tráfico real. Lo que sí
  se afirma con cifras es el cambio dentro de la traza del día 30.
* Detectadas al generar las cifras desde el pipeline (antes estaban transcritas a mano):
  memoria de la referencia exacta "348 MB" → 348 MiB; semillas distintas
  L̂/(N_q+N_{q−1}) "0,89–1,09" → 0,89–1,08; filas para 1 % de error "≈ 25.000" → ≈ 24.674.
* Se quitó la comparación del throughput con la ejecución original (no la puede regenerar
  el pipeline; queda en §4 de este documento).
* Se agregan: muestreo de los 10^6 pesos, política para L_q=0, rango por semilla, memoria
  medida frente a la estimada, D de las tres trazas, benchmark sobre el mismo intervalo,
  equipo de medición, tabla de top destinos 26/30 y URL completas de las trazas.

**Rastreabilidad.** `informe/main.tex` no contiene cifras experimentales escritas a mano:
cada una es `\cifra{clave}`, definida en `resultados/tablas/informe_cifras.tex`, y las
tablas se incluyen desde `resultados/tablas/informe_tab_*.tex`; ambos los genera
`scripts/cifras_informe.py` a partir de los resultados. `informe_cifras.csv` indica el
archivo de origen de cada una de las 206 cifras. Si falta una, el informe no compila.
Portada confirmada: Diego Pérez, Antonia Montero y Angie Ramírez;
`https://github.com/Diego-ipt/GVdD_T2`.

## 6. Riesgos restantes (por probabilidad de perder puntaje)

1. La rama `verificaciones` aún no está integrada en `main` (pull request pendiente).
2. La comparación entre días está dominada por la anonimización de MAWI: es una
   limitación de los datos, explicada en el informe con evidencia, no un error del código.
3. `Docs/*.html` repite cifras y frases del informe original (p. ej. "1,5 M a 15 M"); no
   se actualizó.
