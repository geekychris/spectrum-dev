/* The state's hash every 100 ticks of the title's flight (seed 1, the autopilot, the mission started again
   when it ends: front.c's ST_TITLE), to compare with what the Next logs. test.py builds and runs this.

     trace [ticks [mission]] */
#include <stdio.h>
#include <stdlib.h>
#include "ap.h"

static APGame g;

int main(int argc, char **argv)
{
    int t, n = argc > 1 ? atoi(argv[1]) : 1000;
    int mission = argc > 2 ? atoi(argv[2]) : 1;
    ap_new_game(&g, 1, mission);
    for (t = 1; t <= n; t++) {
        ap_tick(&g, ap_bot(&g));
        g.nev = 0;
        if (!(g.tick % 100)) printf("tick=%ld hash=%08lX score=%ld phase=%d hp=%d\n", (long)g.tick,
                                    (unsigned long)ap_state_hash(&g), (long)g.score, (int)g.phase, (int)g.p[0].hp);
        if (g.phase >= PH_DONE || g.over) ap_new_game(&g, 1, mission);
    }
    return 0;
}
