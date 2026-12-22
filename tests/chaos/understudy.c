/* NGPL. The Understudy's rules with a controlled world around them: what it
 * expects, how it is proved right or wrong, when it dares to come and what it
 * forgets. The stubs record calls. Placement and fighting are the game's own
 * and are played in test_understudy.py. */
#define chaos_script_read real_script_read  /* the file is tested in script.c */
#include "../../src/chaos_script.c"
#undef chaos_script_read
int chaos_script_read(int, int, struct chaos_script *, unsigned long *);
#include "../../src/chaos_understudy.c"
#include <assert.h>
#include <stdarg.h>

struct you u;
struct monst youmonst;
struct flag flags;
struct permonst mons[NUMMONS];
struct objclass objects[NUM_OBJECTS + 1];
struct obj *uwep, *uarm, *uarmh, *uarmu, *ublindf;
struct Race urace;
struct sinfo program_state;
dlevel_t level;
d_level dummy;
struct dgn_topology dungeon_topology;
char **viz_array;
char plname[PL_NSIZ] = "Runa";
long moves;
int doorindex = 2;
boolean forcesight;
boolean sense_by_scent(struct monst *m) { return FALSE; }

static struct monst body, body2;
static struct chaos_script staged;
static char about[CHAOS_SCRIPT_LINE];
static char heard[8192], events[8192];
static int danger, sanity, levels, lulls, stopped, placeable = 1;
static int deep = 2;
static char *grid[ROWNO], cells[ROWNO][COLNO];

static void say(const char *f, va_list ap) { char b[512]; vsnprintf(b, sizeof b, f, ap); strcat(heard, b); strcat(heard, "\n"); }
void pline(const char *f, ...) { va_list ap; va_start(ap, f); say(f, ap); va_end(ap); }
void You(const char *f, ...) { va_list ap; va_start(ap, f); strcat(heard, "You "); say(f, ap); va_end(ap); }
void You_feel(const char *f, ...) { va_list ap; va_start(ap, f); strcat(heard, "You feel "); say(f, ap); va_end(ap); }
void verbalize(const char *f, ...) { va_list ap; va_start(ap, f); say(f, ap); va_end(ap); }
void chaos_event(const char *n, const char *p, const char *d) { assert(!strcmp(p, "result")); strcat(events, n); strcat(events, " "); strcat(events, d); strcat(events, "\n"); }
void chaos_safe(const char *why) { assert(!strcmp(why, "lull")); ++lulls; }
int chaos_shadow_active(void) { return 0; }
int rn2(int x) { assert(x > 0); return 0; }
/* What it sees is tested in witness.c. */
int chaos_witness_valid(const struct chaos_witness_state *w) { return 1; }
void chaos_witness_tick(void) {}
void chaos_witness_killed(struct monst *m) {}
void chaos_witness_died(struct monst *m) {}
void chaos_witness_leaving(void) {}
const char *chaos_witness_name(struct monst *m) { return "jackal"; }
void chaos_witness_robbed(const char *n) { strcat(events, "robbed "); strcat(events, n); strcat(events, "\n"); }
/* The hero's prey, and the blow that takes it. */
static struct monst jackal;
static int hound;
int chaos_haunt_is_hound(const struct monst *m) { return hound; }
static int blow = MM_MISS;
int mattackm(struct monst *by, struct monst *it)
{
    assert(chaos_understudy_is(by) && it == &jackal && flags.mon_moving);
    if (blow & MM_DEF_DIED) { it->mhp = 0; }
    return blow;
}
boolean enexto(coord *cc, XCHAR_P x, XCHAR_P y, struct permonst *p) { cc->x = x + 1; cc->y = y; return TRUE; }
void chaos_witness_ended(int by_double) { strcat(events, by_double ? "ended by it\n" : "ended\n"); }
int sgn(int n) { return n < 0 ? -1 : n > 0; }
int distmin(int a, int b, int c, int d) { int x = abs(a - c), y = abs(b - d); return x > y ? x : y; }
int dist2(int a, int b, int c, int d) { return (a - c) * (a - c) + (b - d) * (b - d); }
int isok(int x, int y) { return x > 0 && x < COLNO && y >= 0 && y < ROWNO; }
boolean goodpos(int x, int y, struct monst *m, unsigned f) { return placeable; }
struct trap *t_at(int x, int y) { return 0; }
xchar depth(d_level *l) { return deep; }
boolean on_level(d_level *a, d_level *b) { return FALSE; }
int monster_nearby(void) { return danger; }
boolean is_3dwater(int x, int y) { return FALSE; }
boolean is_pool(int x, int y, BOOLEAN_P b) { return FALSE; }
void nomul(int n, const char *s) { ++stopped; }
void stop_occupation(void) {}
void newsym(int x, int y) {}
void set_malign(struct monst *m) {}
void change_usanity(int n, boolean b) { sanity += n; }
void pluslvl(BOOLEAN_P b) { ++levels; }
void give_mintrinsic(struct monst *m, long p) {}
void mark_mon_as_summoned(struct monst *m, struct monst *by, int t, int f) {}
int mpickobj(struct monst *m, struct obj *o) { return 0; }
int weight(struct obj *o) { return 1; }
char *xname(struct obj *o) { return "spear"; }
const char *singular(struct obj *o, char *(*f)(OBJ_P)) { return "spear"; }
char *Monnam(struct monst *m) { return chaos_understudy_is(m) ? "Runa" : "The summoned Runa"; }
void set_mcan(struct monst *m, boolean b) { m->mcan = b; }
struct monst *christen_monst(struct monst *m, const char *n) { assert(!strcmp(n, "Runa")); return m; }
struct obj *mksobj(int t, int f) { static struct obj o; o.otyp = t; return &o; }
/* At most two: the double, and the empty one a chorus brings. */
void mongone(struct monst *m)
{
    assert(m == fmon || m == fmon->nmon);
    if (m == fmon) fmon = m->nmon; else fmon->nmon = 0;
}
struct monst *makemon(struct permonst *p, int x, int y, int f)
{
    struct monst *m = fmon ? &body2 : &body;
    assert(p == &mons[u.umonster] && !(fmon && fmon->nmon));
    memset(m, 0, sizeof *m);
    m->m_id = fmon ? 78 : 77; m->mx = x; m->my = y; m->data = p; m->mhp = 1;
    if (fmon) fmon->nmon = m; else fmon = m;
    return m;
}
int chaos_script_read(int dir, int act, struct chaos_script *out, unsigned long *hash)
{
    if (dir != 5 || staged.act != act) return 0;
    *out = staged; *hash = 0xbeefUL;
    return 1;
}
boolean attacktype(struct permonst *p, int a) { return FALSE; }
boolean dmgtype(struct permonst *p, int a) { return FALSE; }
boolean monnear(struct monst *m, int x, int y) { return distmin(m->mx, m->my, x, y) <= 1; }
int P_SKILL(int skill) { return 0; }
boolean worm_known(struct monst *m) { return FALSE; }

static void begin(int enabled)
{
    int x, y;
    memset(&u, 0, sizeof u); memset(&program_state, 0, sizeof program_state);
    memset(&level, 0, sizeof level); memset(&body, 0, sizeof body);
    for (x = 0; x < COLNO; ++x) for (y = 0; y < ROWNO; ++y) { levl[x][y].typ = ROOM; levl[x][y].lit = 1; }
    for (y = 0; y < ROWNO; ++y) { grid[y] = cells[y]; memset(cells[y], IN_SIGHT | COULD_SEE, sizeof cells[y]); }
    viz_array = grid;
    youmonst.data = &mons[1];
    fmon = 0; uwep = 0;
    u.umonster = u.umonnum = 1; u.ux = 40; u.uy = 10; u.uhp = u.uhpmax = 40; u.ulevel = 5; u.uz.dnum = 1; u.uz.dlevel = 2;
    heard[0] = events[0] = 0;
    danger = sanity = levels = lulls = stopped = 0; placeable = 1; moves = 1; doorindex = 2; deep = 2;
    chaos_understudy_start(enabled);
}
/* One turn; the hero takes a step unless told to stand still. */
static void turn(int step) { ++moves; if (step) u.ux += (moves & 1) ? 1 : -1; chaos_understudy_tick(); }
static void turns(int n, int step) { while (n--) turn(step); }
static int logged(const char *s) { return strstr(events, s) != 0; }
static void learn_two(void)
{
    turns(30, 1);
    chaos_understudy_teach(CHAOS_BLOW);
    chaos_understudy_teach(CHAOS_STRIDE);
}
static void summon_it(void)
{
    int i;
    for (i = 0; i < 120 && S->scene != CHAOS_ONSTAGE; ++i) turn(1);
    assert(S->scene == CHAOS_ONSTAGE && fmon && chaos_understudy_is(fmon));
}
static void take_up(int cue, int manner)
{
    memset(&staged, 0, sizeof staged);
    staged.act = S->act + 1; staged.cue = cue; staged.manner = manner;
    strcpy(staged.line[CHAOS_SAYS_CALL], "I am nearly you."); strcpy(staged.line[CHAOS_SAYS_ENTER], "Hold still.");
    strcpy(staged.line[CHAOS_SAYS_RIGHT], "Of course."); strcpy(staged.line[CHAOS_SAYS_WRONG], "Who was that?");
    strcpy(staged.line[CHAOS_SAYS_BEATEN], "Again."); strcpy(staged.line[CHAOS_SAYS_WINS], "Mine now.");
    strcpy(staged.about, about);
    assert(chaos_script_valid(&staged) && chaos_understudy_script_waiting(5) == staged.act);
    chaos_understudy_script(staged.act);
    assert(act_now() && chaos_understudy_valid(S) && !chaos_understudy_script_waiting(5));
}
static void beat_it(void) { struct monst *m = fmon; m->mhp = 0; chaos_understudy_died(m); fmon = 0; }

int main(void)
{
    int i;
    struct chaos_understudy_state bad;

    /* Off, it hears nothing, says nothing and offers no safe point. */
    begin(0);
    for (i = 1; i <= CHAOS_PARTS; ++i) { chaos_understudy_deed(i); assert(!chaos_understudy_ready(i)); }
    turns(200, 1);
    assert(!heard[0] && !events[0] && !lulls && !chaos_understudy_wants(1));

    /* It only expects what it has seen, on a floor where it could happen. */
    begin(1);
    turns(30, 1);
    assert(lulls && logged("habits hand=0"));
    for (i = 1; i <= CHAOS_PARTS; ++i) assert(!chaos_understudy_ready(i));
    chaos_understudy_deed(CHAOS_HAND);
    assert(chaos_understudy_ready(CHAOS_HAND));
    doorindex = 0; assert(!chaos_understudy_ready(CHAOS_HAND)); doorindex = 2;
    chaos_understudy_deed(CHAOS_RETREAT);
    deep = 1; assert(!chaos_understudy_ready(CHAOS_RETREAT)); deep = 2;

    /* Its number comes from the hero's own rate, within bounds. */
    begin(1);
    turns(99, 0);
    for (i = 0; i < 9; ++i) chaos_understudy_deed(CHAOS_BREATH);
    chaos_understudy_expect(CHAOS_BREATH);
    assert(S->need == 10 && S->left == STEPS && logged("expectation breath:expects:10"));
    assert(strstr(heard, "\"You will stand and wait for 10 turns.\""));
    assert(!chaos_understudy_ready(CHAOS_BREATH) && !chaos_understudy_ready(CHAOS_HAND));
    /* Standing still never proves it wrong. */
    turns(LAPSE - 1, 0);
    assert(S->part == CHAOS_BREATH && S->left == STEPS);
    for (i = 0; i < 9; ++i) chaos_understudy_deed(CHAOS_BREATH);
    assert(S->part && S->seen == 9 && !S->known);
    chaos_understudy_deed(CHAOS_BREATH);
    assert(!S->part && S->known == 1 && S->right == 1 && logged("breath:right:1"));
    assert(strstr(heard, "It has learned your patience."));

    /* Defied for long enough, it is wrong, and the hero keeps a moment. */
    begin(1);
    turns(30, 1);
    chaos_understudy_deed(CHAOS_VOICE);
    for (i = 1; i <= 5; ++i) {
        chaos_understudy_expect(CHAOS_VOICE);
        assert(S->need == 1);
        turns(STEPS, 1);
        assert(!S->part && S->wrong == i && !S->known);
        assert(S->unforeseen == min(i, CHAOS_UNFORESEEN_MAX));
        turns(QUIET, 1);
    }
    /* That moment comes unasked, one crisis at a time. */
    u.uhp = 13;
    turn(1); assert(!HTimeStop);              /* no enemy beside them */
    danger = 1; u.uhp = 14;
    turn(1); assert(!HTimeStop);              /* not close enough to death */
    u.uhp = 13;
    turn(1); assert(HTimeStop == 4 && S->unforeseen == 2);
    HTimeStop = 0;
    turns(19, 1); assert(!HTimeStop && S->unforeseen == 2);
    turn(1); assert(HTimeStop == 4 && S->unforeseen == 1);

    /* The walk back is one deed, however many prints it covers. */
    begin(1);
    turns(30, 1);
    for (i = 0; i < 4; ++i) { ++moves; chaos_understudy_event("backtrack", ""); }
    assert(S->deeds[CHAOS_STRIDE - 1] == 1);
    moves += TURNING;
    chaos_understudy_event("backtrack", "");
    assert(S->deeds[CHAOS_STRIDE - 1] == 2);
    chaos_understudy_event("pray", "cancelled");
    assert(!S->deeds[CHAOS_VOICE - 1]);
    chaos_understudy_event("pray", "confirmed");
    assert(S->deeds[CHAOS_VOICE - 1] == 1);

    /* A different weapon, or a kill from afar, is someone else's blow. */
    {
        struct monst prey;
        struct obj spear, bow;
        memset(&prey, 0, sizeof prey); memset(&spear, 0, sizeof spear); memset(&bow, 0, sizeof bow);
        spear.otyp = SPEAR; bow.otyp = BOW;
        begin(1);
        uwep = &spear;
        turns(30, 1);
        prey.mx = u.ux + 1; prey.my = u.uy;
        chaos_understudy_killed(&prey);
        chaos_understudy_expect(CHAOS_BLOW);
        assert(S->need == 2 && strstr(heard, "\"You will kill twice more with your spear.\""));
        prey.mx = u.ux + 2;
        chaos_understudy_killed(&prey);
        assert(!S->seen);
        prey.mx = u.ux + 1;
        uwep = &bow;
        chaos_understudy_killed(&prey);
        assert(!S->seen);
        uwep = &spear;
        chaos_understudy_killed(&prey);
        assert(S->seen == 1 && strstr(heard, "\"1 of 2.\""));
        chaos_understudy_killed(&prey);
        assert(!S->part && S->known == 1);
    }

    /* Three acts. It needs one more habit each time, and forgets half. It
     * also waits for a hero worth being, and expects nothing more until then. */
    begin(1);
    u.ulevel = 2;
    learn_two();
    chaos_understudy_deed(CHAOS_HAND);
    assert(S->known == 2 && chaos_understudy_need() == 2 && worth() == 3);
    turns(200, 1);
    assert(S->scene == CHAOS_OFFSTAGE && !logged("called"));
    assert(!chaos_understudy_ready(CHAOS_HAND) && logged("known=6"));  /* it wants a script */
    moves = 500;
    assert(!worth());  /* it has waited long enough */
    moves = 231;
    u.ulevel = 5;
    summon_it();
    assert(sanity == -3 && !fmon->mpeaceful && fmon->mhpmax == 18 && fmon->m_lev == 3
           && fmon->encouraged == -1 && fmon->mcan);
    assert(logged("understudy glimpsed:2") && logged("understudy called:2"));
    assert(strstr(heard, "steps into view, wearing your face.  It has your blow and your stride."));
    assert(!chaos_understudy_ready(CHAOS_BREATH) && !chaos_understudy_newest());
    beat_it();
    assert(S->act == 1 && S->known == 1 && S->order[0] == CHAOS_BLOW && S->unforeseen == 1);
    assert(strstr(heard, "You take back your stride.") && chaos_understudy_need() == 3);
    chaos_understudy_teach(CHAOS_HAND);
    turns(200, 1);
    assert(S->scene != CHAOS_CALLED && S->scene != CHAOS_ONSTAGE);
    chaos_understudy_teach(CHAOS_VOICE);
    summon_it();
    assert(fmon->mhpmax == 26 && fmon->m_lev == 4 && fmon->mspeed == MSLOW && fmon->encouraged == 0
           && !fmon->mcan);  /* it casts with your voice, and only then */
    beat_it();
    assert(S->act == 2 && S->known == 1 && chaos_understudy_need() == 4);
    for (i = CHAOS_STRIDE; i <= CHAOS_VOICE; ++i) chaos_understudy_teach(i);
    assert(S->known == 4 && worth() == 8);
    turns(100, 1);
    assert(S->scene == CHAOS_OFFSTAGE);
    u.ulevel = 8;
    summon_it();
    assert(fmon->mhpmax == 40 && fmon->m_lev == 8 && fmon->mspeed == MFAST);
    heard[0] = 0;
    beat_it();
    assert(strstr(heard, "Runa comes apart") && !strstr(heard, "summoned"));  /* to the last */
    assert(S->act == 3 && !S->known && levels == 1 && S->unforeseen == CHAOS_UNFORESEEN_MAX);
    assert(logged("understudy unmasked:3") && chaos_understudy_valid(S));
    events[0] = 0;
    chaos_understudy_deed(CHAOS_HAND);
    i = lulls;
    turns(300, 1);
    assert(!events[0] && lulls > i && !chaos_understudy_wants(CHAOS_HAND));
    danger = 1; u.uhp = 1; turn(1); assert(HTimeStop == 4);   /* these still count */

    /* It waits until the hero is worth being. */
    begin(1);
    learn_two();
    for (i = 0; i < 100 && S->scene != CHAOS_CALLED; ++i) turn(1);
    u.uhp = 19;
    turns(100, 1);
    assert(S->scene == CHAOS_CALLED && S->held && !fmon && strstr(heard, "Get well first."));
    u.uhp = 20;
    turns(6, 1);
    assert(S->scene == CHAOS_ONSTAGE && !S->held);

    /* Leaving shakes it off, unless it knows the way out. */
    chaos_understudy_event("level_leave", "");
    assert(!fmon && S->scene == CHAOS_OFFSTAGE && logged("understudy escaped:2"));
    begin(1);
    turns(30, 1);
    chaos_understudy_teach(CHAOS_BLOW);
    chaos_understudy_teach(CHAOS_RETREAT);
    summon_it();
    fmon->mhp = 5;
    chaos_understudy_event("level_leave", "");
    assert(!fmon && S->scene == CHAOS_CALLED && S->hp == 5);
    summon_it();
    assert(fmon->mhp == 5 && S->entrances == 1 && strstr(heard, "has followed you."));

    /* Out of reach and out of sight for too long, it finds another way in. */
    fmon->mx = u.ux + 20;
    for (i = 0; i < ROWNO; ++i) memset(cells[i], 0, sizeof cells[i]);
    turns(PATIENCE + 2, 0);
    assert(S->scene == CHAOS_CALLED && logged("understudy lost:2"));

    /* The child can take back the newest habit, and with it the visit. */
    begin(1);
    learn_two();
    for (i = 0; i < 100 && S->scene != CHAOS_CALLED; ++i) turn(1);
    assert(chaos_understudy_newest() == CHAOS_STRIDE);
    chaos_understudy_unteach();
    assert(S->known == 1 && S->scene == CHAOS_OFFSTAGE && logged("stride:untaught:1"));

    /* If it wins, the record says whose face it is wearing. */
    begin(1);
    learn_two();
    summon_it();
    fmon->mx = u.ux + 1; fmon->my = u.uy;
    chaos_understudy_event("death", "died");
    assert(logged("ended by it") && logged("understudy replaced:2") && !fmon); /* and it leaves no bones */
    begin(1);
    turns(30, 1);
    chaos_understudy_teach(CHAOS_BLOW);
    for (i = 0; i < 60 && S->scene != CHAOS_GLIMPSED; ++i) turn(1);
    assert(fmon && fmon->mpeaceful);
    chaos_understudy_event("death", "died");
    assert(!fmon && !logged("replaced"));

    {                                              /* a pet cannot tell them apart */
        struct monst dog;
        memset(&dog, 0, sizeof dog);
        dog.mtame = 10; dog.m_id = 5; dog.mx = u.ux; dog.my = u.uy + 1; dog.mhp = 5; dog.data = &mons[2];
        begin(1);
        learn_two();
        for (i = 0; i < 120 && S->scene != CHAOS_CALLED; ++i) turn(1);
        assert(!fmon);
        fmon = &dog;
        for (i = 0; i < 40 && S->scene == CHAOS_CALLED; ++i) turn(1);
        assert(S->scene == CHAOS_ONSTAGE && strstr(heard, "looks from one of you to the other."));
        dog.mtame = 0; fmon = 0;
    }
    begin(1);                                      /* giving up is not losing to it */
    learn_two();
    summon_it();
    chaos_understudy_event("death", "quit");
    assert(!fmon && !logged("replaced") && !logged("ended"));

    /* --- An act written for it: when it steps out ... */
    begin(1);
    assert(!chaos_understudy_script_waiting(-1) && !chaos_understudy_script_waiting(4));
    take_up(CHAOS_CUE_KILL, CHAOS_DUEL);
    assert(logged("understudy script:1:2:0:0000beef:\n"));
    learn_two();
    events[0] = 0;
    turns(24, 1); assert(!logged("known=6"));      /* it has one: nothing left to ask */
    turns(126, 1);
    assert(S->scene == CHAOS_OFFSTAGE && S->since && !S->cued);
    chaos_understudy_deed(CHAOS_BREATH);
    turn(1); assert(S->scene == CHAOS_OFFSTAGE);   /* the wrong cue */
    chaos_understudy_deed(CHAOS_BLOW);
    turn(1); assert(S->scene == CHAOS_CALLED && strstr(heard, "\"I am nearly you.\""));
    summon_it();
    assert(strstr(heard, "Hold still.") && !strstr(heard, "They fit."));
    beat_it();
    assert(strstr(heard, "\"Again.\"") && !act_now());   /* one act, one script */
    assert(!strstr(heard, "in your own hand"));
    begin(1);                                      /* and it says what it was about */
    strcpy(about, "left a kitten behind on the first floor");
    take_up(CHAOS_CUE_NONE, CHAOS_DUEL);
    assert(logged("understudy script:1:0:0:0000beef:left a kitten behind on the first floor\n"));
    learn_two();
    summon_it();
    beat_it();
    assert(strstr(heard, "There is a page, in your own hand: \"I left a kitten behind on the first floor.\""));
    about[0] = 0;
    begin(1);                                      /* without its cue it comes late */
    take_up(CHAOS_CUE_ARRIVE, CHAOS_DUEL);
    learn_two();
    while (!S->since) turn(1);
    turns(WAITS - 1, 1); assert(S->scene == CHAOS_OFFSTAGE);
    turn(1); assert(S->scene == CHAOS_CALLED);
    begin(1);
    take_up(CHAOS_CUE_ARRIVE, CHAOS_DUEL);
    learn_two();
    while (!S->since) turn(1);
    chaos_understudy_event("level_enter", "");
    turn(0); assert(S->scene == CHAOS_CALLED);

    /* ... what it says when it is right or wrong ... */
    begin(1);
    turns(30, 1);
    take_up(CHAOS_CUE_NONE, CHAOS_DUEL);
    chaos_understudy_deed(CHAOS_VOICE);
    chaos_understudy_expect(CHAOS_VOICE);
    chaos_understudy_deed(CHAOS_VOICE);
    assert(strstr(heard, "\"Of course.\"  It has learned your voice."));

    /* ... and how it plays the scene. */
    begin(1);
    take_up(CHAOS_CUE_NONE, CHAOS_STALK);
    learn_two();
    summon_it();
    assert(S->phase == CHAOS_SHADOWING);
    {
        struct nhcoord poss[2];
        poss[0].x = u.ux + 4; poss[0].y = u.uy; poss[1].x = u.ux + 2; poss[1].y = u.uy;
        fmon->mx = u.ux + 3; fmon->my = u.uy; S->dx = 1; S->dy = 0;
        assert(chaos_understudy_pick(fmon, poss, 2) == 0);   /* it copies a step */
        S->dx = 0;
        assert(chaos_understudy_pick(fmon, poss, 2) == -1);  /* and a pause */
        poss[0].x = u.ux + 3; poss[1].x = u.ux + 1; fmon->mx = u.ux + 2;
        assert(chaos_understudy_pick(fmon, poss, 2) == 0);   /* too close: it backs off */
        poss[0].x = u.ux + 8; poss[1].x = u.ux + 6; fmon->mx = u.ux + 7;
        assert(chaos_understudy_pick(fmon, poss, 2) == 1);   /* too far: it closes */
        fmon->mx = u.ux + 4;
        turns(SHADOWS - 1, 0); assert(S->phase == CHAOS_SHADOWING);
        turn(0); assert(S->phase == CHAOS_PLAIN && strstr(heard, "stops copying you."));
        assert(chaos_understudy_pick(fmon, poss, 2) == -2);  /* now it hunts */
    }
    begin(1);
    take_up(CHAOS_CUE_NONE, CHAOS_STALK);
    learn_two();
    summon_it();
    turn(0);
    --fmon->mhp;
    turn(0); assert(S->phase == CHAOS_PLAIN);                /* a wound ends the game */

    begin(1);
    take_up(CHAOS_CUE_NONE, CHAOS_AMBUSH);
    learn_two();
    summon_it();
    assert(fmon->mhpmax == 13 && distmin(fmon->mx, fmon->my, u.ux, u.uy) <= 2);

    begin(1);
    take_up(CHAOS_CUE_NONE, CHAOS_CHORUS);
    learn_two();
    summon_it();
    assert(S->phase == CHAOS_DOUBLED && fmon->nmon && fmon->nmon->mhp == 1 && fmon->mhp == 18);
    assert(is_double(fmon) && !is_double(fmon->nmon) && chaos_understudy_is(fmon->nmon));
    assert(strstr(heard, "Runa and Runa step into view"));
    i = S->act;
    { struct monst *e = fmon->nmon; e->mhp = 0; chaos_understudy_died(e); fmon->nmon = 0; }
    assert(S->act == i && S->phase == CHAOS_PLAIN && strstr(heard, "That one was empty."));
    beat_it();
    assert(S->act == 1);
    begin(1);                                      /* beating the real one ends both */
    take_up(CHAOS_CUE_NONE, CHAOS_CHORUS);
    learn_two();
    summon_it();
    { struct monst *m = fmon; m->mhp = 0; fmon = m->nmon; chaos_understudy_died(m); }
    assert(!fmon && S->act == 1 && !S->echo);
    begin(1);                                      /* and neither follows or stays */
    take_up(CHAOS_CUE_NONE, CHAOS_CHORUS);
    learn_two();
    summon_it();
    chaos_understudy_event("level_leave", "");
    assert(!fmon && !S->echo && S->phase == CHAOS_PLAIN);
    begin(1);
    take_up(CHAOS_CUE_NONE, CHAOS_CHORUS);
    learn_two();
    summon_it();
    chaos_understudy_event("death", "died");
    assert(!fmon && strstr(heard, "\"Mine now.\""));

    /* While it waits for a hero worth being it takes their kills. */
    begin(1);
    u.ulevel = 1;
    learn_two();
    turns(60, 1);
    assert(worth() && !fmon && logged("glimpsed:2") && !logged("poaching"));
    memset(&jackal, 0, sizeof jackal);
    jackal.mhp = 3; jackal.mx = u.ux + 2; jackal.my = u.uy; jackal.data = &mons[PM_JACKAL];
    mons[PM_JACKAL].mmove = 12;
    fmon = &jackal;
    for (i = 0; i < COMPANY + 20 && S->phase != CHAOS_POACHING; ++i) turn(1);
    assert(S->phase == CHAOS_POACHING && logged("poaching:2") && fmon->nmon && fmon->nmon->mpeaceful);
    assert(strstr(heard, "\"  Runa steps in, wearing your face."));
    turns(3, 0);
    assert(jackal.mhp && !logged("robbed"));       /* it misses, as anyone may */
    jackal.mx += 3;                                /* and goes after what gets away */
    { struct nhcoord to[2] = {{ 0, 0 }, { 0, 0 }};
      struct monst *m = fmon->nmon;
      to[0].x = m->mx - 1; to[0].y = to[1].y = m->my; to[1].x = m->mx + 1;
      assert(chaos_understudy_pick(m, to, 2) == 1);
      m->mx = jackal.mx - 1;
      assert(chaos_understudy_pick(m, to, 2) == -1); }
    blow = MM_HIT | MM_DEF_DIED;
    turn(0);
    assert(!jackal.mhp && !fmon->nmon && logged("robbed jackal") && logged("poached:2"));
    assert(strstr(heard, "\"  Runa is gone.") && S->scene == CHAOS_OFFSTAGE && !flags.mon_moving);
    jackal.mhp = 3; jackal.mx = u.ux + 2; blow = MM_MISS;
    turns(COMPANY - 2, 1);
    assert(!fmon->nmon);                           /* not more often than that */
    turns(4, 1);
    assert(fmon->nmon);
    jackal.mpeaceful = 1;
    turn(0);
    assert(!fmon->nmon && strstr(heard, "\"Yours, then.\""));
    jackal.mpeaceful = 0;
    for (i = 0; i < COMPANY + 9 && S->phase != CHAOS_POACHING; ++i) turn(1);
    fmon->nmon->mpeaceful = 0;                     /* the hero struck it */
    turn(0);
    assert(!fmon->nmon && jackal.mhp && strstr(heard, "\"Not yet.\""));
    begin(1);                                      /* nor the Chaos's own */
    u.ulevel = 1;
    learn_two();
    jackal.mpeaceful = 0;
    fmon = &jackal; hound = 1;
    turns(250, 1);
    assert(!logged("poaching") && worth());
    fmon = 0; hound = 0;
    begin(1);                                      /* nor what might beat it */
    u.ulevel = 1;
    learn_two();
    turns(60, 1);
    jackal.mpeaceful = 0; jackal.m_lev = 3;
    fmon = &jackal;
    events[0] = 0;
    turns(3 * COMPANY + 20, 1);                    /* but it shows itself all the same */
    assert(!logged("poaching") && logged("glimpsed:2") && worth());
    fmon = 0;
    u.ulevel = 3;
    events[0] = 0;
    summon_it();                                   /* and now they are */
    begin(1);                                      /* in the dark it is heard, and still comes */
    placeable = 0;
    learn_two();
    u.ulevel = 3;
    turns(15 + 5 * TRIES, 1);
    assert(!logged("glimpsed") && logged("heard:2") && !S->owed);
    assert(strstr(heard, "Behind you, footsteps stop when you stop."));
    turns(21, 1);
    assert(logged("called:2"));

    begin(1);                                      /* it keeps its own count of kills honest */
    u.ulevel = 1;
    learn_two();
    chaos_understudy_unteach();
    chaos_understudy_unteach();
    chaos_understudy_teach(CHAOS_STRIDE);
    chaos_understudy_deed(CHAOS_BLOW);
    chaos_understudy_expect(CHAOS_BLOW);
    jackal.mhp = 3; jackal.mx = u.ux + 2; jackal.m_lev = 0;
    fmon = &jackal;
    turns(LAPSE - 1, 0);
    assert(S->part == CHAOS_BLOW && !logged("poaching"));
    turn(0);                                       /* and does not wait for ever */
    assert(!S->part && !S->wrong && logged("blow:lapsed:120") && strstr(heard, "keeping me waiting"));
    turn(0);
    assert(logged("poaching:1"));
    fmon = 0;

    /* A damaged save is refused. */
    begin(1);
    learn_two();
    assert(chaos_understudy_valid(S));
#define REFUSE(change) bad = *S; bad.change; assert(!chaos_understudy_valid(&bad))
    REFUSE(enabled = 2); REFUSE(known = 7); REFUSE(order[1] = CHAOS_BLOW); REFUSE(order[0] = 0);
    REFUSE(part = 7); REFUSE(part = 1); REFUSE(unforeseen = 4); REFUSE(act = 4);
    REFUSE(scene = CHAOS_SCENES); REFUSE(deeds[2] = -1); REFUSE(hp = -1); REFUSE(held = 2);
    REFUSE(weapon = NUM_OBJECTS); REFUSE(owed = -1); REFUSE(phase = CHAOS_PHASES);
    REFUSE(script.act = 4); REFUSE(script.act = 1); REFUSE(cued = 2);
    puts("ok");
    return 0;
}
