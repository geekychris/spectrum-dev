// SPDX-License-Identifier: MIT
// Copyright (c) 2026 Chris Collins <chris@hitorro.com>

/*
 * ap_text.c - the original's ap_core.c: the missions' briefings and the names.
 * port: only the front end reads them, so they are in its bank (Makefile BANKED).
 */
#include "ap.h"

const char *const ap_event_names[APE_COUNT] = {
    "none", "fire", "hit", "kill", "gkill", "hurt", "jam", "unjam", "stall", "flak",
    "waypoint", "objective", "homeward", "done", "failed", "down", "crash", "landed",
    "rearmed", "arrive", "bombs", "ally_lost", "edge"
};

const char *const ap_plane_names[PT_COUNT] = { "Swallow", "Heron", "Wasp", "Hornet", "Ox", "Grey Falcon" };

const char *const ap_ground_names[GT_COUNT] = { "hangar", "supply dump", "AA gun", "balloon", "locomotive", "wagon", "lorry" };

const char *const ap_ranks[5] = { "SECOND LIEUTENANT", "LIEUTENANT", "CAPTAIN", "MAJOR", "WING COMMANDER" };

const APMission ap_missions[AP_MISSIONS] = {
    { "DAWN PATROL", "THE SELLEN FRONT",
      { "FLY THE PATROL LINE OVER THE TRENCHES:", "THREE MARKERS, WEST TO EAST.",
        "GRAULAND WASPS ARE ABOUT.", "THEN HOME TO LARKSPUR FIELD." } },
    { "EYES IN THE SKY", "THE SELLEN BEND",
      { "TWO OBSERVATION BALLOONS ARE SPOTTING", "FOR THEIR GUNS BEHIND THE RIVER.",
        "BURN THEM BOTH. THEIR ANTI-AIRCRAFT", "GUNS STAND ROUND THEM." } },
    { "SHEPHERD", "ORME DEPOT",
      { "TWO HERON TWO-SEATERS WILL PHOTOGRAPH", "THE SUPPLY DEPOT AT ORME.",
        "KEEP THE WASPS OFF THEM AND BRING", "AT LEAST ONE HERON HOME." } },
    { "IRON ROAD", "THE KESSIN LINE",
      { "A SUPPLY TRAIN IS RUNNING EAST ON THE", "KESSIN RAILWAY. STOP IT: DESTROY THE",
        "ENGINE AND WAGONS - THREE IN ALL -", "BEFORE IT REACHES THE EAST." } },
    { "HOLD THE LINE", "OUR RESERVE DEPOT",
      { "OX BOMBERS ARE COMING FOR OUR RESERVE", "DEPOT BEHIND THE TRENCHES, A HORNET",
        "WITH THEM. SHOOT DOWN ALL FOUR. IF TWO", "GET THROUGH, THE DEPOT IS LOST." } },
    { "SUPPLY LINES", "ORME DEPOT",
      { "THE ENEMY'S SHELLS AND FUEL ARE", "STACKED AT ORME. DESTROY THE FOUR",
        "SUPPLY DUMPS. LORRIES ON THE ROAD", "ARE WORTH A BURST TOO." } },
    { "HORNETS' NEST", "KESSIN AERODROME",
      { "RAID THE ENEMY AERODROME AT KESSIN,", "FAR BEHIND THE LINES: DESTROY ITS",
        "THREE HANGARS. EXPECT HEAVY GUNS AND", "HORNETS TAKING OFF." } },
    { "THE GREY FALCON", "OVER THE FRONT",
      { "THEIR ACE, THE GREY FALCON, IS UP", "WITH TWO WINGMEN. HE HAS SHOT DOWN",
        "NINE OF OURS THIS MONTH.", "BRING HIM DOWN." } },
};
