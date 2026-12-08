#include <stdint.h>
#include <stdio.h>

#ifndef BENCH_N
#define BENCH_N 96
#endif

static int64_t a[BENCH_N][BENCH_N];
static int64_t b[BENCH_N][BENCH_N];
static int64_t c[BENCH_N][BENCH_N];

int main(void) {
    for (int64_t i = 0; i < BENCH_N; i++) {
        for (int64_t j = 0; j < BENCH_N; j++) {
            a[i][j] = (i + j) % 3;
            b[i][j] = (i * j) % 7;
        }
    }

    for (int64_t i = 0; i < BENCH_N; i++) {
        for (int64_t j = 0; j < BENCH_N; j++) {
            int64_t sum = 0;
            for (int64_t k = 0; k < BENCH_N; k++) {
                sum += a[i][k] * b[k][j];
            }
            c[i][j] = sum;
        }
    }

    int64_t sum = 0;
    for (int64_t i = 0; i < BENCH_N; i++) {
        for (int64_t j = 0; j < BENCH_N; j++) {
            sum += c[i][j];
        }
    }

    printf("%lld\n", (long long)sum);
    return 0;
}
