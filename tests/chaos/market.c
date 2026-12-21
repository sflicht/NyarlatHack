/* NGPL. Exercise the real stall decisions with controlled player input.
 * The host stubs record calls, not the downstream effects of those calls. */
#include "hack.h"
#include "chaos.h"
#include <assert.h>

void chaos_market(int);
struct Race urace;
struct monst youmonst;
struct you u;
static struct permonst body;
static int prompts, healed, alarms, scans;
static const char *receipt;
static char answer;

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
    /* Every price is shown against what the player has. */
    snprintf(purse, sizeof purse, "%d Sanity", u.usanity);
    assert(strstr(question,purse));
    assert(strstr(question,"Pay 4 of your ") || strstr(question,"Take back 4 "));
    ++prompts;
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
    return 0;
}
