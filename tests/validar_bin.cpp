// validar_bin.cpp -- valida una traza de 24 B/registro (formato pcap2bin).
// Uso: validar_bin traza.bin
#include "traza.hpp"
#include <cinttypes>
#include <ctime>
#include <sys/stat.h>

int main(int argc, char **argv) {
    struct stat st;
    if (argc < 2 || stat(argv[1], &st)) { std::fprintf(stderr, "uso: validar_bin X.bin\n"); return 2; }
    std::printf("archivo: %s\n  bytes: %lld  (bytes %% 24 = %lld)\n", argv[1], (long long)st.st_size, (long long)(st.st_size % 24));
    LectorTraza rd(argv[1]);
    uint64_t n = 0, t0 = 0, tl = 0, prev = 0, desorden = 0, dst0 = 0, ipv6 = 0, sint = 0, proto[4] = {0};
    uint64_t max_salto = 0;
    for (const Record *r; (r = rd.next());) {
        if (n == 0) t0 = prev = r->ts_us;
        if (r->ts_us < prev) desorden++;
        else max_salto = std::max(max_salto, r->ts_us - prev);
        prev = r->ts_us; tl = r->ts_us;
        dst0 += r->dst == 0;
        ipv6 += (r->flags >> 5) & 1;
        sint += (r->flags >> 4) & 1;
        proto[r->proto == 6 ? 0 : r->proto == 17 ? 1 : r->proto == 1 ? 2 : 3]++;
        n++;
    }
    char a[64], b[64];
    time_t s0 = (time_t)(t0 / 1000000), s1 = (time_t)(tl / 1000000);
    std::strftime(a, sizeof a, "%Y-%m-%d %H:%M:%S UTC", std::gmtime(&s0));
    std::strftime(b, sizeof b, "%Y-%m-%d %H:%M:%S UTC", std::gmtime(&s1));
    std::printf("  registros: %" PRIu64 "\n  primer ts: %" PRIu64 " (%s)\n  último ts: %" PRIu64 " (%s)\n", n, t0, a, tl, b);
    std::printf("  D = %.6f s\n  fuera de orden: %" PRIu64 "  | máximo salto entre paquetes: %.6f s\n", (tl - t0) / 1e6, desorden, max_salto / 1e6);
    std::printf("  dst == 0: %" PRIu64 " | flag IPv6: %" PRIu64 " | flag sintético: %" PRIu64 "\n", dst0, ipv6, sint);
    std::printf("  TCP %" PRIu64 " UDP %" PRIu64 " ICMP %" PRIu64 " otro %" PRIu64 "\n", proto[0], proto[1], proto[2], proto[3]);
    return 0;
}
