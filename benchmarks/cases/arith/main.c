#include <stdint.h>
#include <stdio.h>

#ifndef BENCH_N
#define BENCH_N 10000000
#endif

int main(void) {
    int64_t sum = 0;
    for (int64_t i = 0; i < BENCH_N; i++) {
        sum += i * i;
    }
    printf("%lld\n", (long long)sum);
    return 0;
}
