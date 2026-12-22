/* NetHack General Public License. One act of the Understudy, as written for
 * it: when it steps out, how it plays the scene and what it says. A model or a
 * hand-written pack proposes it. This is the whole of what they may decide. */
#ifndef CHAOS_SCRIPT_H
#define CHAOS_SCRIPT_H
#include <stddef.h>
#define CHAOS_SCRIPT_LINE 91     /* 1..90 characters, and the end */
#define CHAOS_SCRIPT_BYTES 720   /* the whole file */
enum chaos_cue {                 /* it calls when the hero ... */
    CHAOS_CUE_NONE,              /* (nothing: as soon as it can) */
    CHAOS_CUE_ARRIVE,            /* reaches a floor */
    CHAOS_CUE_KILL,              /* kills something up close */
    CHAOS_CUE_REST,              /* waits or searches */
    CHAOS_CUE_DOOR,              /* opens a door */
    CHAOS_CUE_SPEAK,             /* reads, prays or zaps */
    CHAOS_CUES
};
enum chaos_manner {
    CHAOS_DUEL,                  /* straight at them */
    CHAOS_STALK,                 /* keeps its distance and copies them first */
    CHAOS_AMBUSH,                /* weaker, but already beside them */
    CHAOS_CHORUS,                /* two of it, and one is empty */
    CHAOS_MANNERS
};
enum chaos_line { CHAOS_SAYS_CALL, CHAOS_SAYS_ENTER, CHAOS_SAYS_RIGHT,
    CHAOS_SAYS_WRONG, CHAOS_SAYS_BEATEN, CHAOS_SAYS_WINS, CHAOS_LINES };
struct chaos_script {
    int act;                     /* 1..3; 0 is no script */
    int cue, manner;
    char line[CHAOS_LINES][CHAOS_SCRIPT_LINE];
    char about[CHAOS_SCRIPT_LINE]; /* what the hero did to earn it, or empty */
};
int chaos_script_parse(const char *, size_t, struct chaos_script *);
int chaos_script_valid(const struct chaos_script *);
/* understudy-<act>.txt in an open run directory. 0 when absent or refused. */
int chaos_script_read(int dir, int act, struct chaos_script *, unsigned long *hash);
#endif
