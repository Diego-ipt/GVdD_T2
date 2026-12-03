// test_unit.cpp -- Pruebas deterministas EXTRA de auditoría (no exigidas por el enunciado).
// Usa directamente src/cauchy.hpp del repositorio (sin copiar lógica).
// Compilar y correr: make test   (o g++ -O2 -std=c++17 -Isrc tests/test_unit.cpp -o bin/test_unit)
#include "cauchy.hpp"
#include <cinttypes>
#include <cstdio>
#include <cstring>
#include <map>
#include <random>

using namespace cauchy;
static int fallas = 0, total = 0;
static void chk(bool ok, const char *msg) {
    total++;
    std::printf("  [%s] %s\n", ok ? "OK" : "FALLA", msg);
    if (!ok) fallas++;
}

// Diferencia máxima por fila entre dos sketches, normalizada por la cota de redondeo
// sum_i |c_i C_ji| (calculada aparte). Un paquete perdido o duplicado produce una
// diferencia |C_ji| en TODAS las filas, órdenes de magnitud sobre el redondeo.
static double max_abs_diff(const Sketch &a, const Sketch &b) {
    double m = 0;
    for (int j = 0; j < a.k; ++j) m = std::max(m, std::fabs(a.y[j] - b.y[j]));
    return m;
}

int main() {
    std::printf("A. Valores de referencia (repetición independiente)\n");
    std::printf("  Mezclar(0) = 0x%016" PRIX64 "\n", mezclar(0));
    chk(mezclar(0) == 0xE220A8397B1DCDAFull, "Mezclar(0) == 0xE220A8397B1DCDAF");
    for (int j = 1; j <= 3; ++j) std::printf("  Entrada(42,%d,0xC0A80001) = %.12f\n", j, entrada(42, j, 0xC0A80001u));
    // Orden de operaciones: Mezclar(g ^ i) != Mezclar(g) ^ i
    {
        uint64_t g = semilla_fila(42, 1);
        double correcto = cauchy_desde_hash(mezclar(g ^ 0xC0A80001ull));
        double erroneo = cauchy_desde_hash(mezclar(g) ^ 0xC0A80001ull);
        std::printf("  Mezclar(g^i) -> %.9f ; Mezclar(g)^i -> %.9f\n", correcto, erroneo);
        chk(correcto == entrada(42, 1, 0xC0A80001u) && correcto != erroneo, "Entrada usa Mezclar(g ^ i), no Mezclar(g) ^ i");
    }
    // u extremos: h=0 y h=2^64-1 dan u en (0,1) y tan finito
    {
        double lo = cauchy_desde_hash(0), hi = cauchy_desde_hash(~0ull);
        std::printf("  C(h=0) = %.6e ; C(h=2^64-1) = %.6e\n", lo, hi);
        chk(std::isfinite(lo) && std::isfinite(hi) && lo < 0 && hi > 0, "u nunca es 0 ni 1 (pesos extremos finitos)");
    }

    std::printf("B. Prefijo de k (Nota de implementación del Algoritmo 1)\n");
    {
        std::mt19937_64 rng(11);
        Sketch S512(512, 77), S128(128, 77), S32(32, 77);
        for (int t = 0; t < 20000; ++t) {
            uint32_t ip = (uint32_t)(rng() % 3000);
            S512.actualizar(ip, 1); S128.actualizar(ip, 1); S32.actualizar(ip, 1);
        }
        bool ok = std::memcmp(S512.y.data(), S128.y.data(), 128 * 8) == 0 &&
                  std::memcmp(S512.y.data(), S32.y.data(), 32 * 8) == 0;
        chk(ok, "primeras 128/32 filas de k=512 == sketch con k=128/32 (bit a bit)");
    }

    std::printf("C. Linealidad y cancelación (ejemplo 3.2 del enunciado: a-b=(3,3,-4), L=10)\n");
    {
        Sketch A(512, 5), Bk(512, 5), D(512, 5), V(512, 5);
        for (int t = 0; t < 5; ++t) A.actualizar(1, 1);
        for (int t = 0; t < 3; ++t) A.actualizar(2, 1);
        for (int t = 0; t < 2; ++t) Bk.actualizar(1, 1);
        for (int t = 0; t < 4; ++t) Bk.actualizar(3, 1);
        D.actualizar(1, 3); D.actualizar(2, 3); D.actualizar(3, -4);
        double m = 0;
        for (int j = 0; j < 512; ++j) m = std::max(m, std::fabs((A.y[j] - Bk.y[j]) - D.y[j]));
        std::printf("  max |(ya-yb) - C(a-b)| = %.3e ; Lhat(A,B) = %.4f (exacto 10)\n", m, estimar_distancia(A, Bk));
        chk(m < 1e-9, "ya - yb == C(a-b) salvo redondeo (la IP compartida se cancela)");
        Sketch A2(512, 5);
        for (int t = 0; t < 5; ++t) A2.actualizar(1, 1);
        for (int t = 0; t < 3; ++t) A2.actualizar(2, 1);
        chk(estimar_distancia(A, A2) == 0.0, "intervalos idénticos (mismo orden) => Lhat == 0 exacto");
        chk(estimar_distancia(V, V) == 0.0, "dos sketches vacíos => Lhat == 0");
    }

    std::printf("D. Semillas o k distintos se rechazan\n");
    {
        Sketch a(64, 1), b(64, 2), c(32, 1);
        bool t1 = false, t2 = false;
        try { estimar_distancia(a, b); } catch (const std::exception &) { t1 = true; }
        try { estimar_distancia(a, c); } catch (const std::exception &) { t2 = true; }
        chk(t1, "EstimarDistancia lanza excepción con sigma distinta");
        chk(t2, "EstimarDistancia lanza excepción con k distinto");
    }

    std::printf("E. Caché: exactitud en bordes de capacidad y política de expulsión\n");
    for (uint32_t B : {1u, 2u, 3u, 7u, 64u, 100u, 4096u}) {
        for (int escenario = 0; escenario < 3; ++escenario) {
            std::mt19937_64 rng(1000 + B * 7 + escenario);
            Sketch Sc(256, 3), Sd(256, 3);
            Cache K(B);
            std::map<uint32_t, uint64_t> cuenta;
            uint64_t n = 0;
            // 0: pocas IPs (<= B); 1: muchas IPs (>> B, Zipf-like); 2: ráfagas alternadas de 2 IPs que colisionan
            uint32_t distintas = escenario == 0 ? std::max<uint32_t>(1, B) : 50000;
            for (int t = 0; t < 60000; ++t) {
                uint32_t ip;
                if (escenario == 2) ip = (t / 3) % 2 ? 0xAAAA0001u : 0xBBBB0002u;
                else ip = 0x0A000000u + (uint32_t)(std::pow((double)(rng() % 1000000 + 1), 0.6)) % distintas;
                K.registrar(Sc, ip);
                Sd.actualizar(ip, 1);
                cuenta[ip]++; n++;
            }
            K.vaciar(Sc);
            bool vacia = true;
            for (uint32_t r = 0; r < B; ++r) vacia &= K.c[r] == 0;
            double cota = 0;  // cota del redondeo acumulado
            for (int j = 0; j < 256; ++j) {
                double s = 0;
                for (auto &kv : cuenta) s += kv.second * std::fabs(entrada(3, j + 1, kv.first));
                cota = std::max(cota, s);
            }
            double d = max_abs_diff(Sc, Sd);
            char msg[200];
            std::snprintf(msg, sizeof msg, "B=%u esc=%d: %zu IPs, %llu paquetes, llamadas=%llu (phi=%.3f), max|dy|=%.2e (cota %.1e), caché vacía tras Vaciar",
                          B, escenario, cuenta.size(), (unsigned long long)n, (unsigned long long)Sc.llamadas,
                          (double)Sc.llamadas / n, d, cota * 1e-10);
            chk(vacia && d <= cota * 1e-10 && Sc.llamadas <= n && Sc.llamadas >= cuenta.size(), msg);
        }
    }

    std::printf("F. Caché: desborde del contador de 32 bits\n");
    {
        Sketch Sc(64, 9), Sd(64, 9);
        Cache K(16);
        uint32_t ip = 12345;
        K.registrar(Sc, ip);
        uint32_t r = K.ranura(ip);
        K.c[r] = UINT32_MAX - 2;               // simula 2^32-3 paquetes acumulados
        K.registrar(Sc, ip);                   // -> UINT32_MAX-1
        K.registrar(Sc, ip);                   // -> UINT32_MAX: descarga y deja 0
        K.registrar(Sc, ip);                   // -> nueva ranura (ip,1)
        K.vaciar(Sc);
        Sd.actualizar(ip, (double)UINT32_MAX + 1.0);  // total = (2^32-1) + 1
        double rel = max_abs_diff(Sc, Sd) / std::fabs(Sd.y[0]);
        std::printf("  total esperado 2^32 paquetes; dif rel = %.2e\n", rel);
        chk(rel < 1e-12, "el desborde del contador descarga sin perder ni duplicar paquetes");
    }

    std::printf("G. Sin caché (B=0): phi = 1\n");
    {
        Sketch S(32, 1);
        Cache K(0);
        for (uint32_t t = 0; t < 1000; ++t) K.registrar(S, t % 7);
        K.vaciar(S);
        chk(S.llamadas == 1000, "B=0: exactamente una llamada a Actualizar por paquete");
    }

    std::printf("H. Determinismo entre procesos: hash de 10^4 pesos (comparar entre ejecuciones)\n");
    {
        uint64_t h = 0xcbf29ce484222325ull;
        for (uint64_t s = 1; s <= 10; ++s)
            for (uint64_t j = 1; j <= 10; ++j)
                for (uint32_t i = 0; i < 100; ++i) {
                    double v = entrada(s, j, i * 2654435761u);
                    uint64_t b; std::memcpy(&b, &v, 8);
                    h = (h ^ b) * 0x100000001b3ull;
                }
        std::printf("  huella FNV de 10^4 pesos = %016" PRIx64 "\n", h);
    }

    std::printf("%s: %d/%d pruebas OK\n", fallas ? "HAY FALLAS" : "TODO OK", total - fallas, total);
    return fallas ? 1 : 0;
}
