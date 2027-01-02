/* The state's hash every 100 ticks of the title's flight (mission 1, seed 1, the autopilot), to compare with
   what the Next logs (test.py builds and runs this). */
#include <stdio.h>
#include <stdlib.h>
#include "ap.h"

static APGame g;

int main(int argc, char **argv)
{
    int t, n = argc > 1 ? atoi(argv[1]) : 1000;
    ap_new_game(&g, 1, 1);
    for (t = 1; t <= n; t++) {
        ap_tick(&g, ap_bot(&g));
        g.nev = 0;
        if (!(t % 100)) printf("tick=%d hash=%08lX score=%ld phase=%d hp=%d\n", t, (unsigned long)ap_state_hash(&g),
                               (long)g.score, (int)g.phase, (int)g.p[0].hp);
    }
    return 0;
}
