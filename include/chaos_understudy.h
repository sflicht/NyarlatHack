/* NetHack General Public License. The Understudy: the Chaos expects something
 * of the hero, learns from being right, and sends what it has learned. */
#ifndef CHAOS_UNDERSTUDY_H
#define CHAOS_UNDERSTUDY_H
#include "chaos_script.h"
#include "chaos_witness.h"
struct monst; struct nhcoord;
/* What it can learn, and what the hero does to teach it. */
enum chaos_part {
    CHAOS_HAND = 1,   /* opens doors by hand */
    CHAOS_STRIDE,     /* turns back over fresh prints */
    CHAOS_BLOW,       /* kills beside them with the weapon in hand */
    CHAOS_BREATH,     /* stands still to wait or search */
    CHAOS_VOICE,      /* reads, prays or zaps */
    CHAOS_RETREAT,    /* goes back up */
    CHAOS_PARTS = 6
};
#define CHAOS_UNFORESEEN_MAX 3
#define CHAOS_ACTS 3
enum chaos_scene { CHAOS_OFFSTAGE, CHAOS_GLIMPSED, CHAOS_CALLED, CHAOS_ONSTAGE, CHAOS_SCENES };
enum chaos_phase { CHAOS_PLAIN, CHAOS_SHADOWING, CHAOS_DOUBLED, CHAOS_POACHING, CHAOS_PHASES };
struct chaos_understudy_state {
    int enabled;                  /* fixed when the game begins */
    int deeds[CHAOS_PARTS];       /* lifetime tallies, all the hero's own acts */
    int part, need, seen, left;   /* the live expectation; part 0 is none */
    int weapon;                   /* CHAOS_BLOW: the type it expects, or 0 */
    int order[CHAOS_PARTS], known; /* parts learned, oldest first */
    int unforeseen;               /* moments earned by defying it */
    int right, wrong, entrances;
    int act;                      /* times beaten; CHAOS_ACTS ends its story */
    int scene, hp;                /* hp follows it between levels */
    int owed;                     /* it has something new to practise in view */
    int held;                     /* called, but the hero is too hurt to be */
    unsigned target, echo;        /* it, and the empty one beside it */
    long until, quiet, next;      /* scene end, next expectation, next entrance */
    long spared;                  /* the last moment it did not foresee */
    long last_turn, last_lull, last_print;
    int x, y, dnum, dlevel, depth; /* where the hero stood last turn */
    int dx, dy;                   /* the hero's last step, for it to copy */
    struct chaos_script script;   /* this act, if one was written for it */
    int cued;                     /* the hero has just given it its cue */
    int phase;                    /* enum chaos_phase, while on stage */
    long since;                   /* since when it has been ready to come */
    struct chaos_witness_state witness; /* what it is watching just now */
};
#ifdef CHAOS
void chaos_understudy_start(int);
int chaos_understudy_valid(const struct chaos_understudy_state *);
void chaos_understudy_deed(int);
void chaos_understudy_killed(struct monst *);
void chaos_understudy_event(const char *, const char *);
int chaos_understudy_ready(int);
void chaos_understudy_expect(int);
void chaos_understudy_tick(void);
void chaos_understudy_died(struct monst *);
int chaos_understudy_pick(struct monst *, const struct nhcoord *, int);
int chaos_understudy_is(const struct monst *);
void chaos_understudy_view(void);
/* The Night Market deals in the same goods. */
const char *chaos_understudy_part(int);
int chaos_understudy_wants(int);
int chaos_understudy_newest(void);
int chaos_understudy_need(void);
int chaos_understudy_known(void);
void chaos_understudy_teach(int);
void chaos_understudy_unteach(void);
int chaos_understudy_script_waiting(int dir);
void chaos_understudy_script(int act);
#else
#define chaos_understudy_deed(p) ((void)0)
#define chaos_understudy_killed(m) ((void)0)
#define chaos_understudy_is(m) 0
#endif
#endif
