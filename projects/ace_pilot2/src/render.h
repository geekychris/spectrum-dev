/* render.h - port: the view from the Swallow's cockpit (render.c). */
#ifndef AP_RENDER_H
#define AP_RENDER_H
#include <stdint.h>
#include "ap.h"

/* Layer 2's palette entries */
enum { C_BLACK, C_SKY, C_GROUND, C_FIELD1, C_FIELD2, C_RIVER, C_ROAD, C_RAIL, C_TRENCH, C_RUNWAY,
       C_HILL1, C_HILL2, C_WALL, C_ROOF, C_HOME, C_HOME2, C_ENEMY, C_ENEMY2, C_BALLOON, C_DARK,
       C_WHITE, C_YELLOW, C_RED, C_FLAK, C_COUNT };

void render_palette(void);
/* draw g into Layer 2's back buffer, as the player's pilot sees it */
void render_view(const APGame *g, uint8_t flying);

#endif
