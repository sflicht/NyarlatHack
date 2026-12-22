/* NGPL. What the Chaos may note about the hero, with a controlled world
 * around them. Real games are in test_understudy.py. */
#include "hack.h"
#undef canspotmon
#define canspotmon(m) (!(m)->minvis)  /* sight is the game's own business */
#include "../../src/chaos_witness.c"
#include <assert.h>
#include <stdarg.h>

struct you u;
struct monst youmonst;
const char *killer;
int name_to_mon(const char *s) { return !strcmp(s, "jackal") ? PM_JACKAL : NON_PM; }
boolean dmgtype(struct permonst *p, int a) { return FALSE; }
struct flag flags;
struct sinfo program_state;
dlevel_t level;
struct permonst mons[NUMMONS];
struct objclass objects[NUM_OBJECTS + 1];
struct Role urole;
struct Race urace;
struct obj *uwep;
struct mkroom rooms[(MAXNROFROOMS + 1) * 2];
dungeon dungeons[MAXDUNGEON];
const struct symdef defsyms[MAXPCHARS] = { [S_bear_trap] = { 0, "bear trap", 0 } };
const struct shclass shtypes[] = { { "general store" } };

static char events[4096];
static int deep = 1, shadow, holy;
static struct trap snare;
static struct monst pet, foe;

void chaos_event(const char *n, const char *p, const char *d)
{
    assert(!strcmp(n, "witnessed") && !strcmp(p, "result"));
    strcat(events, d);
    strcat(events, "\n");
}
int chaos_shadow_active(void) { return shadow; }
int chaos_haunt_is_hound(const struct monst *m) { return 0; }
int chaos_understudy_is(const struct monst *m) { return m->m_id == 99; }
int distmin(int a, int b, int c, int d) { int x = abs(a - c), y = abs(b - d); return x > y ? x : y; }
struct trap *t_at(int x, int y) { return snare.ttyp && snare.tx == x && snare.ty == y ? &snare : 0; }
char temple_occupied(char *s) { return holy; }
xchar depth(d_level *l) { return deep; }
void *get_mx(struct monst *m, int kind) { return 0; }
char *simple_typename(int otyp)
{
    return otyp == SPEAR ? "spear" : otyp == SCR_IDENTIFY ? "scroll labeled HOW: \"X\"" : "?";
}
boolean letter(CHAR_P c) { return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z'); }
boolean digit(CHAR_P c) { return c >= '0' && c <= '9'; }

static int noted(const char *row)
{
    char line[256], *at;
    sprintf(line, "%s\n", row);
    at = strstr(events, line);
    if (!at || (at != events && at[-1] != '\n')) return 0;
    memmove(at, at + strlen(line), strlen(at + strlen(line)) + 1);
    return 1;
}
#define QUIET_NOW() assert(!events[0])

int main(void)
{
    static char *room = u.ushops;
    struct obj thing, spear;
    struct chaos_witness_state bad;
    int x, y;
    memset(&thing, 0, sizeof thing);
    memset(&spear, 0, sizeof spear);
    spear.otyp = SPEAR;
    for (x = 0; x < COLNO; ++x) for (y = 0; y < ROWNO; ++y) levl[x][y].typ = ROOM;
    mons[PM_KITTEN].mname = "kitten";
    mons[PM_JACKAL].mname = "jackal";
    urole.name.m = "Priest"; urole.name.f = "Priestess"; urace.adj = "elven";
    strcpy(dungeons[0].dname, "The Dungeons of Doom");
    flags.female = 1;
    u.ux = 10; u.uy = 5; u.uhp = u.uhpmax = 30; u.uhs = NOT_HUNGRY;
    pet.m_id = 7; pet.mtame = 10; pet.mpeaceful = 1; pet.mtyp = PM_KITTEN; pet.mx = 11; pet.my = 5;
    foe.m_id = 8; foe.mtyp = PM_JACKAL; foe.mx = 11; foe.my = 6; foe.mhp = pet.mhp = 5;
    fmon = &pet;
    youmonst.data = &mons[PM_HUMAN];

    /* Off, it sees nothing. In the trial of a dream it sees nothing either. */
    chaos_witness_tick(); chaos_witness_killed(&foe); chaos_saw("read", &thing);
    u.understudy.enabled = 1; shadow = 1;
    chaos_witness_tick(); chaos_witness_killed(&foe);
    shadow = 0;
    QUIET_NOW();

    chaos_witness_tick();
    assert(noted("began:Priestess:elven") && noted("reached:1:The Dungeons of Doom"));
    chaos_witness_tick(); ++u.ux; chaos_witness_tick();
    QUIET_NOW();

    /* Kills, by what did it. Nothing unseen or dreamed is named. */
    chaos_witness_killed(&foe);
    assert(noted("killed:jackal:bare hands"));
    uwep = &spear;
    chaos_witness_killed(&foe);
    assert(noted("killed:jackal:spear"));
    foe.mx = 20; chaos_witness_killed(&foe); foe.mx = 11;
    assert(noted("killed:jackal:from a distance"));
    foe.mpeaceful = 1; chaos_witness_killed(&foe); foe.mpeaceful = 0;
    assert(noted("murdered:jackal:spear"));
    foe.m_id = 99; chaos_witness_killed(&foe); foe.m_id = 8;
    HHallucination = 1; chaos_witness_killed(&foe); HHallucination = 0;
    foe.minvis = 1; chaos_witness_killed(&foe); foe.minvis = 0;
    QUIET_NOW();

    /* Things go by the name the hero knows, and no name can add a field. */
    thing.otyp = SCR_IDENTIFY;
    chaos_saw("read", &thing); QUIET_NOW();
    thing.dknown = 1;
    chaos_saw("read", &thing); assert(noted("read:scroll labeled HOW   X "));
    thing.otyp = CORPSE; thing.corpsenm = PM_JACKAL;
    chaos_saw("ate", &thing); assert(noted("ate:jackal:corpse"));
    chaos_saw("ate", (struct obj *)0); QUIET_NOW();

    /* Close to death: said once, until they have recovered. */
    pet.nmon = &foe;
    u.uhp = 10; chaos_witness_tick(); assert(noted("bled:jackal"));
    u.uhp = 5; chaos_witness_tick(); QUIET_NOW();
    foe.m_id = 99; chaos_witness_leaving(); assert(noted("ran:double")); foe.m_id = 8;
    u.uhp = 20; chaos_witness_tick(); u.uhp = 9; pet.nmon = 0;
    chaos_witness_tick(); assert(noted("bled"));
    pet.nmon = &foe;
    chaos_witness_leaving(); assert(noted("ran:jackal"));
    u.uhp = 30; chaos_witness_tick(); chaos_witness_leaving(); QUIET_NOW();

    /* A pet left on the last floor, or dead, or killed by the hero. */
    ++u.uz.dlevel; deep = 2; fmon = 0;
    chaos_witness_tick();
    assert(noted("reached:2:The Dungeons of Doom") && noted("left:kitten"));
    pet.nmon = 0; fmon = &pet;
    chaos_witness_tick(); QUIET_NOW();
    flags.mon_moving = 1; chaos_witness_died(&pet); flags.mon_moving = 0;
    assert(noted("lost:kitten"));
    chaos_witness_tick();
    chaos_witness_died(&pet); chaos_witness_killed(&pet);
    assert(noted("betrayed:kitten:spear"));
    chaos_witness_robbed("jackal"); assert(noted("robbed:jackal"));
    fmon = 0; chaos_witness_tick(); QUIET_NOW();

    /* Places, once a floor. A trap only when it holds them. */
    levl[u.ux + 1][u.uy].typ = FOUNTAIN;
    ++u.ux; chaos_witness_tick(); assert(noted("stood:fountain"));
    --u.ux; chaos_witness_tick(); ++u.ux; chaos_witness_tick(); QUIET_NOW();
    rooms[0].rtype = SHOPBASE; room[0] = ROOMOFFSET;
    ++u.ux; chaos_witness_tick(); assert(noted("stood:general store")); room[0] = 0;
    holy = ROOMOFFSET; ++u.ux; chaos_witness_tick(); assert(noted("stood:temple")); holy = 0;
    snare.ttyp = BEAR_TRAP; snare.tx = u.ux + 1; snare.ty = u.uy; snare.tseen = 1;
    ++u.ux; chaos_witness_tick(); QUIET_NOW();
    --u.ux; chaos_witness_tick(); ++u.ux; u.utrap = 4;
    chaos_witness_tick(); assert(noted("caught:bear trap"));

    /* Hunger, as the status line says it. */
    u.uhs = HUNGRY; chaos_witness_tick(); chaos_witness_tick(); assert(noted("went:hungry"));
    u.uhs = WEAK; chaos_witness_tick(); assert(noted("went:weak with hunger"));
    u.uhs = HUNGRY; chaos_witness_tick(); QUIET_NOW();
    u.uhs = NOT_HUNGRY; chaos_witness_tick(); u.uhs = HUNGRY; chaos_witness_tick();
    assert(noted("went:hungry"));
    QUIET_NOW();

    /* How it ended, for their next life. Even now no typed name gets out. */
    program_state.gameover = 1;
    killer = "jackal called Rex, while praying"; chaos_witness_ended(0); assert(noted("died:jackal"));
    killer = "priestess called Runa"; chaos_witness_ended(1); assert(noted("died:double"));
    killer = "starvation"; chaos_witness_ended(0); assert(noted("starved"));
    killer = "kicking Rex's grave"; chaos_witness_ended(0); assert(noted("died"));
    killer = 0; chaos_witness_ended(0); assert(noted("died"));
    QUIET_NOW();

    assert(chaos_witness_valid(W));
    bad = *W; bad.kind = NUMMONS; assert(!chaos_witness_valid(&bad));
    bad = *W; bad.near = 2; assert(!chaos_witness_valid(&bad));
    bad = *W; bad.hunger = -1; assert(!chaos_witness_valid(&bad));
    bad = *W; bad.places = PLACES + 1; assert(!chaos_witness_valid(&bad));
    puts("ok");
    return 0;
}
