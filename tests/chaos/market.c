/* NGPL. Exercise the real stall decisions with controlled player input.
 * The host stubs record calls, not the downstream effects of those calls. */
#include "hack.h"
#include "chaos.h"
#include <assert.h>

void chaos_market(int);
struct Race urace;
struct monst youmonst;
struct you u;
dlevel_t level;
static struct permonst body;
static int prompts, healed, alarms, scans;
static const char *receipt;
static char answer;
static int wants, newest, taught, recalled, mapped, knew;

/* The Understudy's side of the bargain. */
int chaos_understudy_wants(int part) { return wants && part >= 1 && part <= 6; }
int chaos_understudy_newest(void) { return newest; }
int chaos_understudy_need(void) { return 2; }
int chaos_understudy_known(void) { return knew; }
char *eos(char *s) { while (*s) ++s; return s; }
const char *chaos_understudy_part(int part) { return part == CHAOS_STRIDE ? "your stride" : "your habit"; }
void chaos_understudy_teach(int part) { assert(receipt && !taught); taught = part; }
void chaos_understudy_unteach(void) { assert(!receipt); recalled = newest; }
void do_mapping(void) { ++mapped; }

void aggravate(void) { ++alarms; }
void see_monsters(void) { ++scans; }
void change_usanity(int n, boolean announce) { assert(prompts == 1); u.usanity += n; }
void healup(int hp, int extra, BOOLEAN_P sick, BOOLEAN_P blind) { healed = hp; }
void incr_itimeout(long *timer, long n) { *timer += n; }
void pline(const char *msg, ...) {}
void chaos_event(const char *ev, const char *phase, const char *detail) {
    assert(!strcmp(ev,"apply") && !strcmp(phase,"result") && !receipt);
    receipt = detail;
}
char yn_function(const char *question, const char *choices, CHAR_P def) {
    assert(def == 'n' && !strcmp(choices,"yn"));
    char purse[24];
    ++prompts;
    if (wants || newest) {
        /* A habit is the price, and what it leads to is said at once. */
        if (wants) assert(strstr(question,"Teach it your ") && strstr(question,
            knew < 2 ? "At 2 it comes." : "It already knows enough to come."));
        else assert(!strcmp(question,"Take back your stride, and wake every monster on this floor?"));
        return answer;
    }
    /* Every price is shown against what the player has. */
    snprintf(purse, sizeof purse, "%d Sanity", u.usanity);
    assert(strstr(question,purse));
    assert(strstr(question,"Pay 4 of your ") || strstr(question,"Take back 4 "));
    return answer;
}
static void setup(int race) {
    memset(&u, 0, sizeof u);
    u.uhpmax = u.uhp = 50;
    u.mhmax = u.mh = 35;
    u.usanity = 100;
    u.uenmax = 70;
    u.uen = 10;
    urace.malenum = body.mtyp = race;
    youmonst.data = &body;
    prompts = healed = alarms = scans = 0;
    wants = newest = taught = recalled = mapped = knew = 0;
    level.flags.nommap = 0;
    receipt = 0;
    answer = 'y';
}
static void check(int stall, const char *event, int delta) {
    int initial = u.usanity;
    chaos_market(stall);
    assert(receipt && !strcmp(receipt,event));
    assert(u.usanity == initial + delta);
    assert(prompts == !!strcmp(event,"market:unavailable"));
    assert(alarms == !strcmp(event,"market:collected"));
    assert(scans == (stall == 2 && delta == -4));
}
int main(void) {
    int i;
    long *timers[] = {&HSearching, &HDetect_monsters, &HRegeneration,
                      &HEnergy_regeneration, &HDisplaced, &HFast};
    int duration[] = {180,40,60,80,50,40};
    for (i = 0; i < 6; ++i) {
        setup(PM_HUMAN);
        *timers[i] = 3;
        check(i+1,"market:accepted",-4);
        assert(*timers[i] == duration[i]+3);
        setup(PM_HUMAN);
        answer = 'n';
        check(i+1,"market:declined",0);
        assert(!*timers[i]);
        setup(PM_HUMAN);
        u.usanity = 53;
        check(i+1,"market:unavailable",0);
        assert(!*timers[i]);
    }
    setup(PM_HUMAN);
    check(7,"market:unavailable",0);
    setup(PM_HUMAN);
    u.usanity = 97;
    check(7,"market:unavailable",0);
    setup(PM_HUMAN);
    u.usanity = 96;
    check(7,"market:collected",4);
    setup(PM_INCANTIFIER);
    check(4,"market:unavailable",0);
    setup(PM_ANDROID);
    check(3,"market:unavailable",0);
    setup(PM_ANDROID);
    check(4,"market:unavailable",0);
    setup(PM_ANDROID);
    u.uhp -= 37;
    check(3,"market:accepted",-4);
    assert(healed == 20);
    setup(PM_HUMAN);
    u.umonnum = body.mtyp = PM_GYNOID;
    u.mh -= 3;
    check(3,"market:accepted",-4);
    assert(healed == 3);

    /* While the Understudy learns, no stall takes Sanity, even from the poor,
     * and each teaches the habit it deals in for a larger boon. */
    {
        int parts[] = {CHAOS_HAND, CHAOS_RETREAT, CHAOS_BREATH,
                       CHAOS_VOICE, CHAOS_BLOW, CHAOS_STRIDE};
        int longer[] = {180,150,200,200,150,120};
        for (i = 0; i < 6; ++i) {
            setup(PM_HUMAN);
            u.usanity = 20;
            wants = 1;
            chaos_market(i+1);
            assert(!strcmp(receipt,"market:taught") && u.usanity == 20);
            assert(prompts == 1 && taught == parts[i] && !alarms);
            assert(mapped == (i == 0));
            assert(*timers[i] == (i == 0 ? 0 : longer[i]));
            setup(PM_HUMAN);
            wants = 1;
            answer = 'n';
            check(i+1,"market:declined",0);
            assert(!taught && !mapped && !*timers[i]);
        }
    }
    setup(PM_HUMAN);
    wants = 1;
    level.flags.nommap = 1;  /* a floor that cannot be mapped: search instead */
    chaos_market(1);
    assert(!mapped && HSearching == 180 && taught == CHAOS_HAND);
    setup(PM_HUMAN);
    wants = 1;
    knew = 2;
    u.uhp = 9;
    chaos_market(3);
    assert(healed == 50 && !HRegeneration && taught == CHAOS_BREATH);
    /* The child gives back the newest habit, at full Sanity too. */
    setup(PM_HUMAN);
    newest = CHAOS_STRIDE;
    chaos_market(7);
    assert(!strcmp(receipt,"market:recalled") && recalled == CHAOS_STRIDE);
    assert(alarms == 1 && u.usanity == 100);
    return 0;
}
