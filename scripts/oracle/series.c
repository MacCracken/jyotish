/* Sums of Fourier and Poisson series over many dates, for theories.py: a measurement in binary64 with libm, never a golden value.
   Built by theories.py with gcc -O2 -ffp-contract=off under build/oracle/. */
#include <math.h>

/* out[slot[i]][j] += t[j]^p[i] (c[i] cos(f[i] t[j]) + s[i] sin(f[i] t[j])) */
void sum_linear(long n, const double *c, const double *s, const double *f, const int *p, const int *slot, long m, const double *t, double *out) {
    for (long j = 0; j < m; j++) {
        double pw[16] = {1.0};
        for (int k = 1; k < 16; k++) pw[k] = pw[k - 1] * t[j];
        for (long i = 0; i < n; i++) {
            double a = f[i] * t[j];
            out[slot[i] * m + j] += pw[p[i]] * (c[i] * cos(a) + s[i] * sin(a));
        }
    }
}

/* The same over 13 polynomial arguments: the angle is sum mult[i][k] arg[k](t). arg is given reduced, m rows of 13. */
void sum_args(long n, const double *c, const double *s, const signed char *mult, const int *p, long m, const double *t, const double *arg, double *out) {
    for (long j = 0; j < m; j++) {
        const double *a = arg + 13 * j;
        double pw[4] = {1.0, t[j], t[j] * t[j], t[j] * t[j] * t[j]};
        for (long i = 0; i < n; i++) {
            const signed char *k = mult + 13 * i;
            double x = 0.0;
            for (int q = 0; q < 13; q++) x += k[q] * a[q];
            out[j] += pw[p[i]] * (c[i] * cos(x) + s[i] * sin(x));
        }
    }
}
