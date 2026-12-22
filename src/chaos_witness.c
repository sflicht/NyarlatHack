/* NetHack General Public License. Eyes for the Chaos.
 *
 * It notes particulars: what the hero killed and with what, who was beside
 * them when they nearly died, the pet they left on the stairs. The director
 * and the reveal use these to be about this hero and no other.
 *
 * Every note is something the player was shown, under the name they know it
 * by. An unidentified thing keeps its label, a user-given name is never
 * passed on, and something unseen is not named. Nothing here prints, rolls
 * dice or changes the game. */
#include "hack.h"
#include "chaos.h"
#include "chaos_haunt.h"

#define W (&u.understudy.witness)
#define NAME 48

enum { FOUNTAIN_ = 1, SINK_ = 2, THRONE_ = 4, ALTAR_ = 8, GRAVE_ = 16, SHOP_ = 32,
       TEMPLE_ = 64, PLACES = 127 };

extern const struct shclass shtypes[];

int chaos_witness_valid(const struct chaos_witness_state *w)
{
    return w->kind >= 0 && w->kind < NUMMONS && w->near >= 0 && w->near <= 1
        && w->hunger >= 0 && w->hunger <= FAINTED && w->places >= 0 && w->places <= PLACES;
}

/* A note is did, what and how, with colons between. Names bring no others. */
static void note(const char *did, const char *what, const char *how)
{
    char detail[2 * NAME + 32], *p = detail;
    const char *from;
    int i, n;
    Sprintf(p, "%s", did);
    p += strlen(p);
    for (i = 0; i < 2; ++i) {
        from = i ? how : what;
        if (!from || !*from) break;
        *p++ = ':';
        for (n = 0; *from && n < NAME; ++from, ++n)
            *p++ = letter(*from) || digit(*from) || *from == '\'' || *from == '-' ? *from : ' ';
    }
    *p = 0;
    chaos_event("witnessed", "result", detail);
}

static int watching(void)
{
    return u.understudy.enabled && !chaos_shadow_active() && !program_state.gameover;
}

/* The name of a creature the hero can make out, or 0. */
static const char *known_as(struct monst *m)
{
    if (Hallucination || !canspotmon(m)) return 0;
    if (chaos_haunt_is_hound(m)) return "hound";
    if (chaos_understudy_is(m)) return "double";
    return mons[m->mtyp].mname;
}

const char *chaos_witness_name(struct monst *m) { return watching() ? known_as(m) : 0; }
void chaos_witness_robbed(const char *name) { note("robbed", name, 0); }

void chaos_saw(const char *did, const struct obj *obj)
{
    const char *what;
    if (!watching() || !obj || Hallucination) return;
    what = obj->otyp == CORPSE && obj->corpsenm >= 0 && obj->corpsenm < NUMMONS
        ? mons[obj->corpsenm].mname : !obj->dknown ? 0 : simple_typename(obj->otyp);
    if (!what) return;
    note(did, what, obj->otyp == CORPSE ? "corpse" : 0);
}

void chaos_witness_killed(struct monst *m)
{
    const char *name;
    if (!watching() || !m || chaos_understudy_is(m) || !(name = known_as(m))) return;
    note(m->mtame ? "betrayed" : m->mpeaceful ? "murdered" : "killed", name,
         u.uswallow || distmin(u.ux, u.uy, m->mx, m->my) > 1 ? "from a distance"
         : uwep ? simple_typename(uwep->otyp) : "bare hands");
    if (m->m_id == W->pet) W->pet = 0;
}

/* Called for every death, after life-saving. The hero is told of a pet's,
 * and their own hand in it is a kill, noted above. */
void chaos_witness_died(struct monst *m)
{
    if (!watching() || !m || m->m_id != W->pet) return;
    if (flags.mon_moving) note("lost", mons[W->kind].mname, 0);
    W->pet = 0;
}

/* The nearest thing that means the hero harm and that they can see. */
static const char *enemy(int within)
{
    struct monst *m, *best = 0;
    int d, least = within + 1;
    for (m = fmon; m; m = m->nmon) {
        if (DEADMONSTER(m) || m->mpeaceful || m->mtame) continue;
        d = distmin(u.ux, u.uy, m->mx, m->my);
        if (d < least && known_as(m)) { best = m; least = d; }
    }
    return best ? known_as(best) : 0;
}

static int share(int part)  /* the hero has at most 1/part of their health */
{
    int hp = Upolyd ? u.mh : u.uhp, most = Upolyd ? u.mhmax : u.uhpmax;
    return hp > 0 && hp * part <= most;
}

void chaos_witness_leaving(void)
{
    const char *who;
    if (watching() && share(2) && (who = enemy(2))) note("ran", who, 0);
}

/* How the hero died, if it was something with a name. For their next life. */
void chaos_witness_ended(int by_double)
{
    char by[BUFSZ], *named;
    int which = NON_PM;
    if (!u.understudy.enabled || chaos_shadow_active()) return;
    by[0] = 0;
    if (killer) strncat(by, killer, sizeof by - 1);
    if ((named = strstr(by, " called ")) != 0) *named = 0;
    if (!strcmp(by, "starvation")) { note("starved", 0, 0); return; }
    if (by[0] && !by_double) which = name_to_mon(by);
    note("died", by_double ? "double" : which >= LOW_PM && which < NUMMONS
         ? mons[which].mname : 0, 0);
}

static void place(int kind, const char *name)
{
    if (W->places & kind) return;
    W->places |= kind;
    note("stood", name, 0);
}

static void look_around(void)
{
    int room = *u.ushops ? *u.ushops - ROOMOFFSET : -1;
    struct trap *t = t_at(u.ux, u.uy);
    if (IS_FOUNTAIN(levl[u.ux][u.uy].typ)) place(FOUNTAIN_, "fountain");
    if (IS_SINK(levl[u.ux][u.uy].typ)) place(SINK_, "sink");
    if (IS_THRONE(levl[u.ux][u.uy].typ)) place(THRONE_, "throne");
    if (IS_ALTAR(levl[u.ux][u.uy].typ)) place(ALTAR_, "altar");
    if (IS_GRAVE(levl[u.ux][u.uy].typ)) place(GRAVE_, "grave");
    if (room >= 0 && rooms[room].rtype >= SHOPBASE)
        place(SHOP_, shtypes[rooms[room].rtype - SHOPBASE].name);
    if (temple_occupied(u.urooms)) place(TEMPLE_, "temple");
    if (t && t->tseen && u.utrap)
        note("caught", defsyms[trap_to_defsym(t->ttyp)].explanation, 0);
}

static void companion(int arrived)
{
    struct monst *m, *other = 0;
    for (m = fmon; m; m = m->nmon) {
        if (DEADMONSTER(m) || !m->mtame || get_mx(m, MX_ESUM)) continue;
        if (m->m_id == W->pet) return;
        if (!other) other = m;
    }
    if (W->pet && arrived && !other) note("left", mons[W->kind].mname, 0);
    W->pet = other ? other->m_id : 0;
    W->kind = other ? other->mtyp : 0;
}

void chaos_witness_tick(void)
{
    static const char *const hungers[] = { "", "", "hungry", "weak with hunger",
        "fainting from hunger", "fainting from hunger" };
    int arrived, hunger = (int)u.uhs;
    if (!watching()) return;
    arrived = W->dnum != u.uz.dnum || W->dlevel != u.uz.dlevel;
    if (arrived || !W->x) {
        char floor[16];
        if (!W->x) note("began", flags.female && urole.name.f ? urole.name.f
                                 : urole.name.m, urace.adj);
        Sprintf(floor, "%d", (int)depth(&u.uz));
        note("reached", floor, dungeons[u.uz.dnum].dname);
        W->places = 0;
    }
    companion(arrived && W->x);
    if (arrived || W->x != u.ux || W->y != u.uy) look_around();
    W->x = u.ux;
    W->y = u.uy;
    W->dnum = u.uz.dnum;
    W->dlevel = u.uz.dlevel;
    if (!W->near && share(3)) {
        W->near = 1;
        note("bled", enemy(1), 0);
    } else if (W->near && !share(2)) W->near = 0;
    if (hunger < HUNGRY) W->hunger = 0;
    else if (hunger > W->hunger && hunger <= FAINTED) {
        W->hunger = hunger;
        note("went", hungers[hunger], 0);
    }
}
