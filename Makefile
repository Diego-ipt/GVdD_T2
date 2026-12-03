CXX      ?= g++
CXXFLAGS ?= -O2 -march=native -std=c++17 -Wall -Wextra
BIN_DIR   = bin

PROGS = $(BIN_DIR)/pcap2bin $(BIN_DIR)/cauchy_intervals $(BIN_DIR)/exact_intervals \
        $(BIN_DIR)/verify $(BIN_DIR)/perfil

.PHONY: all clean test
all: $(PROGS)

# Pruebas deterministas de auditoría (no requieren trazas MAWI; ~1 min):
#   test_unit      pesos, prefijo de k, cancelación, semillas distintas, caché (bordes,
#                  expulsiones, desborde del contador), B=0.
#   test_pipeline  Algoritmo 2 (bordes exactos, intervalos vacíos, Q-2), referencia exacta
#                  consec/cross y Lhat contra una implementación independiente en Python.
test: all $(BIN_DIR)/test_unit $(BIN_DIR)/validar_bin
	./$(BIN_DIR)/test_unit
	@echo "== segundo proceso (determinismo entre procesos: la huella debe coincidir)"
	./$(BIN_DIR)/test_unit | grep huella
	python3 -I tests/test_pipeline.py . "$$(mktemp -d)"

$(BIN_DIR)/test_unit: tests/test_unit.cpp src/*.hpp | $(BIN_DIR)
	$(CXX) $(CXXFLAGS) -Isrc -o $@ $<

$(BIN_DIR)/validar_bin: tests/validar_bin.cpp src/traza.hpp | $(BIN_DIR)
	$(CXX) $(CXXFLAGS) -Isrc -o $@ $<

$(BIN_DIR):
	mkdir -p $(BIN_DIR)

$(BIN_DIR)/pcap2bin: tools/pcap2bin.cpp | $(BIN_DIR)
	$(CXX) $(CXXFLAGS) -o $@ $<

$(BIN_DIR)/%: src/%.cpp src/*.hpp | $(BIN_DIR)
	$(CXX) $(CXXFLAGS) -o $@ $<

clean:
	rm -rf $(BIN_DIR)
