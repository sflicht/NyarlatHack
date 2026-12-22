/* NetHack General Public License. The Chaos expects something of the hero.
 * When it is right, the Understudy learns that habit. When it is wrong, they
 * earn a moment it could not foresee. With enough habits learned it comes for
 * them, wearing their face: with two, then three, then four. Beaten, it
 * forgets half. Beaten three times, its story is over.
 *
 * The director only names which habit to expect. The engine counts the habit,
 * sets the number, judges it and owns everything that follows. Nothing here
 * runs unless the launcher enabled it when the game began. Randomness is the
 * game's own rn2(). */
#include "hack.h"
#include "chaos.h"
#include "chaos_haunt.h"

#define STEPS 120       /* an expectation lasts this many of the hero's steps */
#define QUIET 25        /* turns between expectations */
#define LULL 12         /* turns between offers to listen to the director */
#define PREPARE 12      /* turns between its call and its entrance */
#define PATIENCE 40     /* turns it hunts out of reach before it cuts across */
#define TURNING 5       /* prints this close together are one turning back */
#define WAITS 120       /* turns it waits for its cue before coming anyway */
#define SHADOWS 20      /* turns it copies the hero before it strikes */
#define COMPANY 100     /* turns between the times it steps in, between the acts */
#define TRIES 6         /* and looks this often for a place to be seen, 5 turns apart */
#define LAPSE 300       /* turns after which it gives up on an expectation */
#define S (&u.understudy)

static const struct part {
    const char *key, *name, *gift, *seen, *heard, *says;
    int low, high;
} parts[] = {
    { "", "", "", "", "", "", 0, 0 },
    { "hand", "your hand", "No door will keep it from your side.",
      "someone lays a hand on the wall, the way you try a door.",
      "Somewhere near, a hand tries a door the way you would.",
      "I opened the doors the way you do.", 1, 3 },
    { "stride", "your stride", "It will keep up with you.",
      "someone is walking in your footprints.",
      "Behind you, footsteps stop when you stop.",
      "I came in your footprints.  They fit.", 2, 8 },
    { "blow", "your blow", "It will strike as you strike.",
      "someone swings at nothing, the way you swing.",
      "Something cuts the air close by, with your grunt behind it.",
      "I know how you swing it.", 2, 5 },
    { "breath", "your patience", "It will take longer to wear down.",
      "someone stands very still.  You know that stillness.",
      "Close by, someone holds their breath when you hold yours.",
      "I waited.  You taught me how.", 10, 40 },
    { "voice", "your voice", "Magic will serve it, and will not bite it.",
      "someone mouths the last words you said aloud.",
      "Someone whispers the last words you said aloud.  They have the tone right.",
      "I said your prayers for you.", 1, 2 },
    { "retreat", "your way out", "Stairs will not lose it.",
      "someone is looking back over your shoulder.",
      "Someone climbs away from you with your tread, and comes back down.",
      "You always go back.  I got there first.", 1, 1 },
};

static int knows(int part)
{
    int i;
    for (i = 0; i < S->known; ++i) if (S->order[i] == part) return 1;
    return 0;
}

static int known_mask(void)
{
    int i, mask = 0;
    for (i = 0; i < S->known; ++i) mask |= 1 << (S->order[i] - 1);
    return mask;
}

int chaos_understudy_valid(const struct chaos_understudy_state *s)
{
    int i, seen = 0;
    if (s->enabled < 0 || s->enabled > 1 || s->part < 0 || s->part > CHAOS_PARTS
        || s->known < 0 || s->known > CHAOS_PARTS || s->unforeseen < 0
        || s->unforeseen > CHAOS_UNFORESEEN_MAX || s->scene < 0
        || s->scene >= CHAOS_SCENES || s->hp < 0 || s->right < 0 || s->wrong < 0
        || s->entrances < 0 || s->act < 0 || s->act > CHAOS_ACTS
        || s->owed < 0 || s->owed > TRIES || s->held < 0 || s->held > 1 || s->weapon < 0
        || s->weapon >= NUM_OBJECTS || s->need < 0 || s->seen < 0 || s->left < 0
        || (s->part && (s->need < 1 || s->seen >= s->need))
        || s->cued < 0 || s->cued > 1 || s->phase < 0 || s->phase >= CHAOS_PHASES
        || s->script.act < 0 || !chaos_script_valid(&s->script)
        || !chaos_witness_valid(&s->witness))
        return 0;
    for (i = 0; i < CHAOS_PARTS; ++i) if (s->deeds[i] < 0) return 0;
    for (i = 0; i < s->known; ++i) {
        if (s->order[i] < 1 || s->order[i] > CHAOS_PARTS || (seen & (1 << s->order[i])))
            return 0;
        seen |= 1 << s->order[i];
    }
    return 1;
}

void chaos_understudy_start(int enabled)
{
    memset(S, 0, sizeof *S);
    S->enabled = !!enabled;
    S->quiet = QUIET;
    S->x = u.ux;
    S->y = u.uy;
}

static int live(void)
{
    return S->enabled && S->act < CHAOS_ACTS && !chaos_shadow_active()
        && !program_state.gameover;
}

/* Two habits for its first entrance, then three, then four. */
int chaos_understudy_need(void) { return S->act + 2; }

/* And a hero worth being. It waits for a level, but not for ever. Returns
 * the level it still waits for, or 0. */
static int worth(void)
{
    static const struct { int level; long turn; } acts[CHAOS_ACTS] = {
        { 3, 500L }, { 5, 1600L }, { 8, 3200L }
    };
    return live() && u.ulevel < acts[S->act].level && moves < acts[S->act].turn
        ? acts[S->act].level : 0;
}

static void note(const char *what, const char *key, int n)
{
    char detail[64];
    Sprintf(detail, "%s:%s:%d", key, what, n);
    chaos_event("expectation", "result", detail);
}

static void play(const char *what, int n)
{
    char detail[64];
    Sprintf(detail, "%s:%d", what, n);
    chaos_event("understudy", "result", detail);
}

/* The script for the act that is still to come, or 0. */
static const struct chaos_script *act_now(void)
{
    return S->script.act == S->act + 1 ? &S->script : 0;
}

static const char *said(int line)
{
    static const char *const plain[CHAOS_LINES] = {
        "", "", "As I said.", "...No.  That is not what you do.", "", ""
    };
    const struct chaos_script *s = act_now();
    return s ? s->line[line] : plain[line];
}

/* Its moment has come, if the hero gives it one. */
static void cue(int which)
{
    if (S->since && act_now() && S->script.cue == which) S->cued = 1;
}

/* A model or a pack wrote an act. The engine checks the file before it says
 * yes, and takes up exactly the bytes it checked. */
static struct chaos_script waiting;
static unsigned long waiting_hash;
int chaos_understudy_script_waiting(int dir)
{
    waiting.act = 0;
    if (!live() || act_now() || S->scene == CHAOS_CALLED || S->scene == CHAOS_ONSTAGE
        || !chaos_script_read(dir, S->act + 1, &waiting, &waiting_hash))
        return 0;
    return waiting.act;
}
void chaos_understudy_script(int act)
{
    char detail[64 + CHAOS_SCRIPT_LINE];
    if (!live() || waiting.act != act || act != S->act + 1) return;
    S->script = waiting;
    waiting.act = 0;
    stop_occupation();
    nomul(0, NULL);
    Sprintf(detail, "script:%d:%d:%d:%08lx:%s", act, S->script.cue, S->script.manner,
            waiting_hash, S->script.about);
    chaos_event("understudy", "result", detail);
}

static struct monst *double_now(void)
{
    struct monst *m;
    if (S->scene != CHAOS_GLIMPSED && S->scene != CHAOS_ONSTAGE) return 0;
    for (m = fmon; m; m = m->nmon)
        if (m->m_id == S->target && !DEADMONSTER(m)) return m;
    return 0;
}

static int is_double(const struct monst *m)
{
    return m && live() && S->target && m->m_id == S->target
        && (S->scene == CHAOS_GLIMPSED || S->scene == CHAOS_ONSTAGE);
}

/* The one that died last. The blow that ends an act isn't over yet. */
static unsigned gone;

/* Either of them goes by the hero's name and is nobody's kill. */
int chaos_understudy_is(const struct monst *m)
{
    return is_double(m) || (m && live() && S->echo && m->m_id == S->echo)
        || (m && gone && m->m_id == gone);
}

static void drop_echo(void)
{
    struct monst *m;
    unsigned id = S->echo;
    S->echo = 0;
    for (m = fmon; id && m; m = m->nmon)
        if (m->m_id == id && !DEADMONSTER(m)) { mongone(m); return; }
}

/* --- What it expects ----------------------------------------------------- */

int chaos_understudy_ready(int part)
{
    return live() && !S->part && part >= 1 && part <= CHAOS_PARTS && !knows(part)
        && S->deeds[part - 1] > 0 && moves >= S->quiet
        && S->known < chaos_understudy_need()
        && S->scene != CHAOS_CALLED && S->scene != CHAOS_ONSTAGE
        && (part != CHAOS_HAND || doorindex)
        && (part != CHAOS_RETREAT || depth(&u.uz) > 1);
}

static const char *times(int n)
{
    static char buf[32];
    if (n == 1) return "once more";
    if (n == 2) return "twice more";
    Sprintf(buf, "%d more times", n);
    return buf;
}

void chaos_understudy_expect(int part)
{
    char line[BUFSZ];
    int need;
    if (!chaos_understudy_ready(part)) return;
    /* A little less than what they already do in that many steps, so that
     * going on as before proves it right about half the time. */
    need = (int)((S->deeds[part - 1] * 110L + moves / 2) / max(moves, 100L));
    if (need < parts[part].low) need = parts[part].low;
    if (need > parts[part].high) need = parts[part].high;
    S->part = part;
    S->need = need;
    S->seen = 0;
    S->left = STEPS;
    S->quiet = moves + LAPSE;
    S->weapon = 0;
    switch (part) {
    case CHAOS_HAND:
        if (need == 1) Strcpy(line, "You will open a door with your own hand");
        else Sprintf(line, "You will open %d doors with your own hand", need);
        break;
    case CHAOS_STRIDE:
        Sprintf(line, "You will turn back on your own path %s", times(need));
        break;
    case CHAOS_BLOW:
        S->weapon = uwep ? uwep->otyp : 0;
        Sprintf(line, "You will kill %s with your %s", times(need),
                uwep ? singular(uwep, xname) : "bare hands");
        break;
    case CHAOS_BREATH:
        Sprintf(line, "You will stand and wait for %d turns", need);
        break;
    case CHAOS_VOICE:
        Sprintf(line, "You will read, pray or zap %s", times(need));
        break;
    default:
        Strcpy(line, "You will go back up");
        break;
    }
    nomul(0, NULL);
    pline("\"%s.\"", line);
    note("expects", parts[part].key, need);
}

static void rest(void)
{
    S->part = S->need = S->seen = S->left = S->weapon = 0;
    S->quiet = moves + QUIET;
}

static void learn(int part)
{
    if (!part || knows(part) || S->known >= CHAOS_PARTS) return;
    S->order[S->known++] = part;
    S->owed = TRIES;
    if (S->scene == CHAOS_OFFSTAGE) S->next = moves + 15;
}

static void proved_right(void)
{
    int part = S->part;
    rest();
    ++S->right;
    learn(part);
    nomul(0, NULL);
    pline("\"%s\"  It has learned %s.  %s", said(CHAOS_SAYS_RIGHT),
          parts[part].name, parts[part].gift);
    note("right", parts[part].key, S->known);
}

/* The Night Market sells a habit to it, or steals one back. */
const char *chaos_understudy_part(int part)
{
    return part >= 1 && part <= CHAOS_PARTS ? parts[part].name : "";
}
int chaos_understudy_known(void) { return S->known; }
int chaos_understudy_wants(int part)
{
    return live() && part >= 1 && part <= CHAOS_PARTS && !knows(part);
}
int chaos_understudy_newest(void)
{
    return live() && S->known && S->scene != CHAOS_ONSTAGE ? S->order[S->known - 1] : 0;
}
void chaos_understudy_teach(int part)
{
    if (!chaos_understudy_wants(part)) return;
    if (S->part == part) rest();
    learn(part);
    note("taught", parts[part].key, S->known);
}
void chaos_understudy_unteach(void)
{
    int part = chaos_understudy_newest();
    if (!part) return;
    --S->known;
    note("untaught", parts[part].key, S->known);
    if (S->scene == CHAOS_CALLED && S->known < chaos_understudy_need()) {
        S->scene = CHAOS_OFFSTAGE;
        S->next = moves + 30;
    }
}

/* The hero has hardly moved. That settles nothing. */
static void lapsed(void)
{
    note("lapsed", parts[S->part].key, S->left);
    rest();
    pline("\"You are keeping me waiting.  Something else, then.\"");
}

static void proved_wrong(void)
{
    int part = S->part;
    rest();
    ++S->wrong;
    if (S->unforeseen < CHAOS_UNFORESEEN_MAX) ++S->unforeseen;
    pline("\"%s\"", said(CHAOS_SAYS_WRONG));
    if (S->wrong == 1)
        pline("You are unforeseen.  When death comes close, you will have four moves to yourself.");
    else You_feel("unforeseen.");
    note("wrong", parts[part].key, S->unforeseen);
}

void chaos_understudy_deed(int part)
{
    static const int cues[] = { 0, CHAOS_CUE_DOOR, 0, CHAOS_CUE_KILL,
        CHAOS_CUE_REST, CHAOS_CUE_SPEAK, 0 };
    if (!live() || part < 1 || part > CHAOS_PARTS) return;
    if (cues[part]) cue(cues[part]);
    ++S->deeds[part - 1];
    if (S->part != part) return;
    if (++S->seen >= S->need) proved_right();
    else if (S->need - S->seen == 1 || (S->need <= 6))
        pline("\"%d of %d.\"", S->seen, S->need);
}

/* A kill counts when the hero stood beside it. Thrown and fired weapons, pets
 * and a change of weapon are all ways to be someone else. */
void chaos_understudy_killed(struct monst *m)
{
    int held = uwep ? uwep->otyp : 0;
    chaos_witness_killed(m);
    if (!live() || !m || chaos_understudy_is(m)) return;
    if (!u.uswallow && distmin(u.ux, u.uy, m->mx, m->my) > 1) return;
    if (S->part == CHAOS_BLOW && held != S->weapon) {
        cue(CHAOS_CUE_KILL);
        ++S->deeds[CHAOS_BLOW - 1];
        return;
    }
    chaos_understudy_deed(CHAOS_BLOW);
}

/* --- What it becomes ----------------------------------------------------- */

static int stage_ok(void)
{
    return !In_endgame(&u.uz) && !In_sokoban(&u.uz) && !u.uswallow && !Underwater;
}

/* One fair pick among the empty floor squares at that distance, in view. */
static int find_mark(int low, int high, coord *cc)
{
    int x, y, d, n = 0;
    for (x = u.ux - high; x <= u.ux + high; ++x)
        for (y = u.uy - high; y <= u.uy + high; ++y) {
            if (!isok(x, y) || !cansee(x, y) || m_at(x, y) || t_at(x, y)) continue;
            d = distmin(x, y, u.ux, u.uy);
            if (d < low || d > high || !ACCESSIBLE(levl[x][y].typ)
                || !goodpos(x, y, (struct monst *)0, 0)) continue;
            if (!rn2(++n)) { cc->x = x; cc->y = y; }
        }
    return n;
}

/* What it has not learned, it does badly: it lags, its blows are weak and it
 * comes in from the far side of the room. */
static struct monst *dress(int x, int y, int peaceful)
{
    struct monst *m;
    struct obj *copy;
    int share = 45 + 20 * S->act + (knows(CHAOS_BREATH) ? 15 : 0);
    /* Being beside the hero from the start costs it some of its strength. */
    if (!peaceful && act_now() && S->script.manner == CHAOS_AMBUSH) share = share * 3 / 4;
    m = makemon(&mons[u.umonster], x, y,
                NO_MINVENT | MM_NOWAIT | MM_NOGROUP | MM_NOCOUNTBIRTH | MM_ESUM);
    if (!m) return 0;
    m->female = flags.female;
    m->m_lev = max(u.ulevel - 2 + S->act, 1);
    m->mhpmax = max(u.uhpmax * share / 100, 10);
    m->mhp = S->hp > 0 && S->hp < m->mhpmax ? S->hp : m->mhpmax;
    if (!peaceful) {
        m->mspeed = m->permspeed = !knows(CHAOS_STRIDE) ? MSLOW : S->act == 2 ? MFAST : 0;
        /* The first visit is a lesson. The next two are meant. */
        m->encouraged = (knows(CHAOS_BLOW) ? 0 : -2) - (S->act == 0);
        if (knows(CHAOS_VOICE)) give_mintrinsic(m, ANTIMAGIC);
        if (knows(CHAOS_BLOW) && uwep
            && (uwep->oclass == WEAPON_CLASS || is_weptool(uwep))
            && (copy = mksobj(uwep->otyp, MKOBJ_NOINIT))) {
            copy->quan = 1L;
            copy->owt = weight(copy);
            copy->spe = max(0, min(uwep->spe, 3));
            (void)mpickobj(m, copy);
            m->weapon_check = NEED_HTH_WEAPON;
        }
    }
    /* Priests, healers and wizards cast. It does only with their voice. */
    if (!knows(CHAOS_VOICE)) set_mcan(m, TRUE);
    mark_mon_as_summoned(m, (struct monst *)0, peaceful ? 20 : ESUMMON_PERMANENT, 0);
    m = christen_monst(m, plname);
    m->mpeaceful = peaceful;
    m->msleeping = 0;
    set_malign(m);
    S->target = m->m_id;
    newsym(m->mx, m->my);
    return m;
}

/* Between the acts it practises on what the hero is fighting. */
static int fair_game(struct monst *m)
{
    return !DEADMONSTER(m) && !m->mpeaceful && !m->mtame && m->m_lev <= u.ulevel + 1
        && m->data->mmove && canseemon(m) && !m->m_ap_type && !m->mundetected
        && !touch_petrifies(m->data) && !chaos_haunt_is_hound(m);
}

static int poach(void)
{
    static const char *const says[] = {
        "Let me.  I know how you do this.", "Not like that.  Like you.",
        "Rest your hand.  I have another.", "Watch.  Tell me if I get it wrong.",
        "I need the practice.", "This one is mine, I think.",
        "Hold my place.", "You look tired.  I would know."
    };
    struct monst *m, *its;
    coord cc;
    for (m = fmon; m; m = m->nmon)
        if (fair_game(m) && distmin(m->mx, m->my, u.ux, u.uy) <= 3
            && enexto(&cc, m->mx, m->my, &mons[u.umonster])
            && distmin(cc.x, cc.y, m->mx, m->my) == 1 && cansee(cc.x, cc.y)) break;
    if (!m || !(its = dress(cc.x, cc.y, TRUE))) return 0;
    S->scene = CHAOS_GLIMPSED;
    S->phase = CHAOS_POACHING;
    S->until = moves + 9;
    nomul(0, NULL);
    pline("\"%s\"  %s steps in, wearing your face.", says[moves / COMPANY % 8], Monnam(its));
    play("poaching", S->known);
    return 1;
}

/* What it is after: the nearest to it, within a few steps. */
static struct monst *quarry(struct monst *its)
{
    struct monst *m, *best = 0;
    int d, least = 5;
    for (m = fmon; m; m = m->nmon) {
        if (m == its || !fair_game(m)) continue;
        d = distmin(m->mx, m->my, its->mx, its->my);
        if (d < least) { best = m; least = d; }
    }
    return best;
}

static void offstage(long delay);

/* A blow a turn, by the game's own rules. The kill is not the hero's. */
static void practise(struct monst *m)
{
    static const char *const says[] = {
        "Mine.", "Was that right?", "You would have taken longer.", "It felt nothing.  Do you?",
        "Tell them it was you.", "I see why you do it.",
        "It looked at me as if I were you.", "One less thing for you to do."
    };
    struct monst *it = quarry(m);
    if (it && m->mpeaceful && moves < S->until) {
        const char *name = chaos_witness_name(it);
        int hit, was = flags.mon_moving;
        if (distmin(it->mx, it->my, m->mx, m->my) > 1) return;
        flags.mon_moving = TRUE;
        hit = mattackm(m, it);
        flags.mon_moving = was;
        if (!is_double(m) || DEADMONSTER(m) || !(hit & MM_DEF_DIED)) return;
        if (name) chaos_witness_robbed(name);
        pline("\"%s\"  %s is gone.", says[moves / COMPANY % 8], Monnam(m));
        play("poached", S->known);
    } else pline("\"%s\"  %s is gone.", m->mpeaceful ? "Yours, then." : "Not yet.", Monnam(m));
    mongone(m);
    offstage((long)COMPANY);
}

static void offstage(long delay)
{
    S->scene = CHAOS_OFFSTAGE;
    S->target = 0;
    drop_echo();
    S->hp = S->held = S->cued = 0;
    S->phase = CHAOS_PLAIN;
    S->since = 0L;
    S->next = moves + delay;
}

/* When it can come it doesn't dawdle. */
static long between(void)
{
    return S->known >= chaos_understudy_need() && !worth() ? 20L : (long)COMPANY;
}

/* It shows what it has just learned, once, where the hero can see. */
static void glimpse(void)
{
    coord cc;
    /* What it has just learned, or whatever it feels like. */
    int part = S->known ? S->order[moves < S->next + COMPANY ? S->known - 1 : rn2(S->known)] : 0;
    if (!part) { S->owed = 0; return; }
    if (find_mark(4, 9, &cc) && dress(cc.x, cc.y, TRUE)) {
        S->owed = 0;
        S->scene = CHAOS_GLIMPSED;
        S->until = moves + 7;
        nomul(0, NULL);
        pline("Across the room, %s", parts[part].seen);
        play("glimpsed", S->known);
    } else if (--S->owed) S->next = moves + 5;
    else {  /* nowhere to be seen, as in the dark: it is heard instead */
        nomul(0, NULL);
        pline("%s", parts[part].heard);
        play("heard", S->known);
        offstage(between());
    }
}

static void call(void)
{
    S->scene = CHAOS_CALLED;
    S->owed = S->held = 0;
    S->until = moves + PREPARE;
    nomul(0, NULL);
    pline("Someone calls your name.  The voice is yours.");
    if (act_now()) pline("\"%s\"", said(CHAOS_SAYS_CALL));
    play("called", S->known);
}

static void name_parts(char *list, int from)
{
    int i;
    list[0] = 0;
    for (i = from; i < S->known; ++i) {
        if (i > from) Strcat(list, i == S->known - 1 ? " and " : ", ");
        Strcat(list, parts[S->order[i]].name);
    }
}

/* The other one of the two. It strikes like nothing and breaks at a touch. */
static int echo_of(struct monst *m)
{
    coord cc;
    struct monst *echo;
    unsigned real = S->target;
    if (!find_mark(2, 6, &cc) || !(echo = dress(cc.x, cc.y, FALSE))) return 0;
    S->target = real;
    S->echo = echo->m_id;
    echo->mhp = echo->mhpmax = 1;
    echo->m_lev = 0;
    echo->encouraged = -10;
    echo->mspeed = echo->permspeed = m->mspeed;
    set_mcan(echo, TRUE);
    return 1;
}

/* It has copied the hero for long enough, or been found out. */
static void strike(struct monst *m)
{
    S->phase = CHAOS_PLAIN;
    if (canseemon(m)) pline("%s stops copying you.", Monnam(m));
}

/* It is the hero's face. A pet cannot tell whose side to take. */
static void pet_wavers(void)
{
    struct monst *pet;
    for (pet = fmon; pet; pet = pet->nmon)
        if (pet->mtame && !DEADMONSTER(pet) && !pet->msleeping && canseemon(pet)) {
            pline("%s looks from one of you to the other.", Monnam(pet));
            return;
        }
}

static void enter(void)
{
    coord cc;
    struct monst *m;
    char list[BUFSZ];
    int manner = act_now() ? S->script.manner : CHAOS_DUEL, back = S->hp > 0;
    int near = manner == CHAOS_AMBUSH || (knows(CHAOS_HAND) && manner != CHAOS_STALK);
    int hp = Upolyd ? u.mh : u.uhp, most = Upolyd ? u.mhmax : u.uhpmax;
    /* It wants to be the hero at their best. Rest is allowed, and noticed. */
    if (!back && 2 * hp < most) {
        if (!S->held) {
            S->held = 1;
            pline("\"Not like this,\" says your voice.  \"Get well first.\"");
        }
        S->until = moves + 5;
        return;
    }
    if (!find_mark(near ? 1 : 3, near ? 2 : 8, &cc) && !find_mark(1, 8, &cc)) {
        S->until = moves + 3;
        return;
    }
    if (!(m = dress(cc.x, cc.y, FALSE))) { offstage(60L); return; }
    S->scene = CHAOS_ONSTAGE;
    S->since = moves;
    S->held = S->cued = 0;
    S->until = moves + PATIENCE;
    stop_occupation();
    nomul(0, NULL);
    if (back) pline("%s has followed you.", Monnam(m));
    else {
        ++S->entrances;
        name_parts(list, 0);
        if (manner == CHAOS_CHORUS && echo_of(m)) {
            S->phase = CHAOS_DOUBLED;
            pline("%s and %s step into view, wearing your face.  They have %s.",
                  Monnam(m), Monnam(m), list);
        } else {
            if (manner == CHAOS_STALK) S->phase = CHAOS_SHADOWING;
            pline("%s steps into view, wearing your face.  It has %s.", Monnam(m), list);
        }
        verbalize("%s", act_now() ? said(CHAOS_SAYS_ENTER)
                                  : parts[S->order[S->known - 1]].says);
        pet_wavers();
        change_usanity(-3, FALSE);
    }
    play("entered", S->known);
}

/* Called from mondead(), after life-saving. */
void chaos_understudy_died(struct monst *m)
{
    int keep = S->known / 2;
    char list[BUFSZ];
    chaos_witness_died(m);
    if (!chaos_understudy_is(m)) return;
    gone = m->m_id;
    if (S->echo && m->m_id == S->echo) {
        S->echo = 0;
        S->phase = CHAOS_PLAIN;
        if (canseemon(m)) pline("That one was empty.");
        return;
    }
    if (!is_double(m)) return;
    if (S->scene == CHAOS_GLIMPSED) { offstage(20L); return; }
    if (canseemon(m)) {  /* named while it is still in play */
        pline("%s comes apart like a costume.  There is no one inside.", Monnam(m));
        if (act_now() && *S->script.about)
            pline("There is a page, in your own hand: \"I %s.\"", S->script.about);
    }
    ++S->act;
    if (S->unforeseen < CHAOS_UNFORESEEN_MAX) ++S->unforeseen;
    if (S->script.act == S->act) pline("\"%s\"", S->script.line[CHAOS_SAYS_BEATEN]);
    if (S->act == CHAOS_ACTS) {
        S->part = S->known = 0;
        offstage(0L);
        S->unforeseen = CHAOS_UNFORESEEN_MAX;
        pline("You take back everything.  There is only one of you now.");
        change_usanity(20, FALSE);
        pluslvl(FALSE);
        play("unmasked", S->act);
        return;
    }
    name_parts(list, keep);
    You("take back %s.", list);
    pline("It will come back when it has %s of you.", S->act == 1 ? "three parts" : "four parts");
    S->known = keep;
    S->owed = 0;
    offstage(60L);
    play("beaten", S->known);
}

/* In a glimpse it copies the hero's last step. On stage it uses the game's
 * own hunting, with the speed and strength it has learned. */
int chaos_understudy_pick(struct monst *m, const struct nhcoord *poss, int count)
{
    int i, x, y, d, now, best = -1, score = 0;
    if (!is_double(m)
        || (S->scene != CHAOS_GLIMPSED && S->phase != CHAOS_SHADOWING)) return -2;
    if (S->phase == CHAOS_POACHING) {
        struct monst *it = quarry(m);
        now = it ? distmin(m->mx, m->my, it->mx, it->my) : 0;
        for (i = 0; it && now > 1 && i < count; ++i)
            if ((d = distmin(poss[i].x, poss[i].y, it->mx, it->my)) < now) { best = i; now = d; }
        return best;
    }
    now = distmin(m->mx, m->my, u.ux, u.uy);
    if (S->scene == CHAOS_ONSTAGE && (now < 3 || now > 6)) {
        /* Keep to the far side of the room, but in it. */
        for (i = 0; i < count; ++i) {
            d = distmin(poss[i].x, poss[i].y, u.ux, u.uy);
            if (now < 3 ? d > now && d > score : d < now && d >= 3 && (best < 0 || d < score)) {
                best = i;
                score = d;
            }
        }
        return best;
    }
    x = m->mx + S->dx;
    y = m->my + S->dy;
    if (x == m->mx && y == m->my) return -1;
    for (i = 0; i < count; ++i)
        if (poss[i].x == x && poss[i].y == y && distmin(x, y, u.ux, u.uy) > 1) return i;
    return -1;
}

/* It never waits on an abandoned level. It follows, or it goes back to
 * practising. */
static void left_level(void)
{
    struct monst *m = double_now();
    int hp = m ? m->mhp : 0, staged = S->scene == CHAOS_ONSTAGE;
    if (m) mongone(m);
    drop_echo();
    S->phase = CHAOS_PLAIN;
    if (staged && hp > 0 && knows(CHAOS_RETREAT)) {
        S->scene = CHAOS_CALLED;
        S->target = 0;
        S->hp = hp;
        S->until = moves + 5;
        pline("Footsteps behind you.  They are yours.");
        play("followed", S->known);
    } else if (S->scene != CHAOS_OFFSTAGE && S->scene != CHAOS_CALLED) {
        if (staged) play("escaped", S->known);
        offstage(staged ? 90L + rn2(60) : 50L);
    }
}

void chaos_understudy_event(const char *name, const char *detail)
{
    if (!S->enabled) return;
    if (!strcmp(name, "level_leave")) chaos_witness_leaving();
    if (!strcmp(name, "level_enter")) cue(CHAOS_CUE_ARRIVE);
    if (!strcmp(name, "backtrack")) {
        /* The walk back is one deed, however many prints it covers. */
        if (moves - S->last_print >= TURNING) chaos_understudy_deed(CHAOS_STRIDE);
        S->last_print = moves;
    }
    else if (!strcmp(name, "read") || !strcmp(name, "zap")
             || (!strcmp(name, "pray") && !strcmp(detail, "confirmed")))
        chaos_understudy_deed(CHAOS_VOICE);
    else if (!strcmp(name, "level_leave") && live()) left_level();
    else if (!strcmp(name, "death") && !chaos_shadow_active()) {
        struct monst *m = double_now();
        /* Whatever struck the blow. */
        int won = m && S->scene == CHAOS_ONSTAGE && !strcmp(detail, "died");
        if (!strcmp(detail, "died")) chaos_witness_ended(won);
        if (won && act_now()) pline("\"%s\"", said(CHAOS_SAYS_WINS));
        /* It never waits in the bones for someone else's hero. */
        if (m) mongone(m);
        drop_echo();
        S->scene = CHAOS_OFFSTAGE;
        if (won) play("replaced", S->known);
    }
}

static void scene(void)
{
    struct monst *m = double_now();
    switch (S->scene) {
    case CHAOS_OFFSTAGE:
        if (moves < S->next || !stage_ok()) break;
        if (S->owed) glimpse();
        else if (S->known >= chaos_understudy_need() && !worth()) {
            if (!S->since) S->since = moves;
            if (!act_now() || !S->script.cue || S->cued || moves >= S->since + WAITS) call();
        } else {
            S->since = 0L;
            /* It doesn't spoil its own count of the hero's kills. */
            if (S->known && S->part != CHAOS_BLOW && !poach() && moves >= S->next + 2 * COMPANY)
                S->owed = 1;    /* nothing to practise on: it shows itself anyway */
        }
        break;
    case CHAOS_GLIMPSED:
        if (m && S->phase == CHAOS_POACHING) { practise(m); break; }
        if (m && moves < S->until && canspotmon(m)
            && distmin(m->mx, m->my, u.ux, u.uy) > 2) break;
        if (m) {
            boolean seen = canseemon(m);
            mongone(m);
            if (seen) pline("You look again.  No one is there.");
        }
        offstage(between());
        break;
    case CHAOS_CALLED:
        if (moves >= S->until && stage_ok()) enter();
        break;
    case CHAOS_ONSTAGE:
        if (!m) { offstage(90L); break; }
        if (S->phase != CHAOS_PLAIN && S->hp && m->mhp < S->hp) {
            if (S->phase == CHAOS_SHADOWING) strike(m);
            S->phase = CHAOS_PLAIN;
        } else if (S->phase == CHAOS_SHADOWING
                   && (moves >= S->since + SHADOWS || distmin(m->mx, m->my, u.ux, u.uy) < 2))
            strike(m);
        S->hp = m->mhp;
        if (distmin(m->mx, m->my, u.ux, u.uy) <= 2) S->until = moves + PATIENCE;
        else if (moves >= S->until && !canseemon(m)) {
            /* Shut out, stuck or lost: it finds another way in. */
            mongone(m);
            drop_echo();
            S->phase = CHAOS_PLAIN;
            S->scene = CHAOS_CALLED;
            S->target = 0;
            S->until = moves + 3;
            play("lost", S->known);
        }
        break;
    }
}

/* The hero is close to death with something beside them. */
static void unforeseen(void)
{
    int hp = Upolyd ? u.mh : u.uhp, most = Upolyd ? u.mhmax : u.uhpmax;
    if (!S->unforeseen || HTimeStop || moves < S->spared + 20) return;
    if (hp <= 0 || hp * 3 > most || !monster_nearby()) return;
    --S->unforeseen;
    S->spared = moves;
    HTimeStop += 4;
    stop_occupation();
    nomul(0, NULL);
    pline("It did not foresee this.  For four moves, the world stands still.");
    play("unforeseen", S->unforeseen);
}

void chaos_understudy_tick(void)
{
    int moved;
    if (!S->enabled || chaos_shadow_active() || program_state.gameover) return;
    chaos_witness_tick();
    if (moves != S->last_turn) {
        int same = S->dnum == u.uz.dnum && S->dlevel == u.uz.dlevel;
        moved = same && (S->x != u.ux || S->y != u.uy);
        if (S->last_turn && !same && depth(&u.uz) < S->depth)
            chaos_understudy_deed(CHAOS_RETREAT);
        if (moved && S->part && --S->left <= 0) proved_wrong();
        if (S->part && moves >= S->quiet) lapsed();
        S->last_turn = moves;
    }
    unforeseen();
    if (live()) scene();
    S->dx = S->dy = 0;
    if (S->dnum == u.uz.dnum && S->dlevel == u.uz.dlevel) {
        S->dx = sgn(u.ux - S->x);
        S->dy = sgn(u.uy - S->y);
    }
    S->x = u.ux;
    S->y = u.uy;
    S->dnum = u.uz.dnum;
    S->dlevel = u.uz.dlevel;
    S->depth = depth(&u.uz);
    /* A chance to be spoken to while the moment is fresh, not only when the
     * hero happens to change level. */
    if (moves - S->last_lull >= LULL && moves >= QUIET) {
        char detail[120];
        S->last_lull = moves;
        /* It asks for a habit to expect, and for its script until it has one. */
        if (live() && !S->part && moves >= S->quiet
            && (S->known < chaos_understudy_need() || !act_now())
            && S->scene != CHAOS_CALLED && S->scene != CHAOS_ONSTAGE) {
            Sprintf(detail, "hand=%d stride=%d blow=%d breath=%d voice=%d retreat=%d known=%d",
                    S->deeds[0], S->deeds[1], S->deeds[2], S->deeds[3], S->deeds[4],
                    S->deeds[5], known_mask());
            chaos_event("habits", "result", detail);
        }
        chaos_safe("lull");
    }
}

/* One line for the browser: what it expects, what it knows, where it is. */
void chaos_understudy_view(void)
{
    struct monst *m = double_now();
    int x = 0, y = 0;
    if (!S->enabled) return;
    /* Of two, it is not going to say which. */
    if (m && canspotmon(m) && S->phase != CHAOS_DOUBLED) { x = m->mx - 1; y = m->my + 1; }
    printf("\033[7;%d;%d;%d;%d;%d;%d;%d;%d;%d;%d;%dz", S->part, S->seen, S->need, S->left,
           S->act < CHAOS_ACTS ? chaos_understudy_need() : 0, known_mask(), S->unforeseen,
           S->held ? CHAOS_SCENES : S->scene, x, y, worth());
}
