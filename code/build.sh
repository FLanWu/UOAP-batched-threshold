#!/usr/bin/env bash
# Run from the source root. All dependencies other than GCC/OpenMP and Python are vendored.
set -euo pipefail
mkdir -p build
cxx="${CXX:-g++}"
flags=(-std=c++17 -O3 -DNDEBUG -fopenmp -Isrc -Ivendor -Wall -Wextra)
"$cxx" --version > build/compiler.txt
printf '%s\n' "$cxx ${flags[*]}" >> build/compiler.txt
"$cxx" "${flags[@]}" -c vendor/edlib.cpp -o build/edlib.o
"$cxx" "${flags[@]}" src/main.cpp build/edlib.o -o build/uoap
"$cxx" "${flags[@]}" tests/verify.cpp build/edlib.o -o build/verify
./build/verify | tee build/validation.txt
"${PYTHON:-python3}" tools/theory.py | tee build/theory.txt
exe=build/uoap
if [[ -f "$exe.exe" ]]; then exe="$exe.exe"; fi
"${PYTHON:-python3}" -u tests/pipeline.py "$exe" | tee build/pipeline.txt
