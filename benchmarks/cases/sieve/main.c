#include <stdint.h>
#include <stdio.h>

#ifndef BENCH_N
#define BENCH_N 1000000
#endif

static int64_t sieve[BENCH_N];

int main(void) {
    int64_t count = 0;
    for (int64_t i = 2; i < BENCH_N; i++) {
        if (sieve[i] == 0) {
            count++;
            for (int64_t j = i; j < BENCH_N; j += i) {
                sieve[j] = 1;
            }
        }
    }
    printf("%lld\n", (long long)count);
    return 0;
}
