/* NetHack General Public License. No event path draws engine RNG. */
#include "hack.h"
#include "chaos.h"
#include "chaos_next_use_schedule.h"
#include "chaos_io.h"
#include "chaos_haunt.h"
#include "chaos_curio.h"
#include "chaos_next_use.h"
#include "chaos_next_use_io.h"
#include "chaos_next_use_runtime.h"
#include <sys/stat.h>
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <stdint.h>
#include <unistd.h>

int chaos_next_use_on_safe(int, long, int, struct chaos_state *, int, int)
    __attribute__((weak));
void chaos_next_use_safe_bind_run(const char *) __attribute__((weak));
void chaos_next_use_safe_resume(int) __attribute__((weak));
void chaos_next_use_safe_bind_logical(long) __attribute__((weak));
void chaos_next_use_identity_boundary(long, long) __attribute__((weak));
long chaos_next_use_pack_level(int, int) __attribute__((weak));
void chaos_next_use_safe_bind_telegraph(int (*)(void *, const char *), void *)
    __attribute__((weak));
void chaos_next_use_safe_bind_origin(const struct chaos_next_use_origin_ref *,
                                    int) __attribute__((weak));
static struct chaos_io io = { -1, -1, -1, 0, 0 };
static int started, oldsanity, oldinsight;
/* Fail closed for this process; schedule failure must not break observations. */
static int next_use_schedule_failed;
static int observations;
static long observation_root, observation_turn;
static int observation_operation;
/* Positive pending facts are armed; negative ones were taken by their channel.
 * Root binding closes identical-fact reentry ambiguity: an old caller cannot
 * deliver a replacement action's notice. This is not proof of UI delivery. */
static int observation_pending, observation_used, observation_blocked;
static void observation_clear(void) {
    observation_root = observation_turn = 0;
    observation_operation = CHAOS_OBS_OP_NONE;
    observation_pending = observation_used = observation_blocked = 0;
}
static void observation_abort(void) {
    observation_clear();
}
static int observation_ready(void) {
    return observations && started && io.events >= 0 && !io.failed
        && !chaos_shadow_active() && !program_state.gameover;
}
static int observation_current(void) {
    if (observation_turn != moves) observation_clear();
    return observation_ready() && observation_root > 0;
}
static int food_metabolism(void) {
    return !inediate(youracedata) && !uclockwork && !Race_if(PM_INCANTIFIER);
}
static struct {
    int ready, pending;
    int root, notice, end, fact, operation, dnum, dlevel, move;
} next_use_origin[2];
static int next_use_slot_for_operation(int operation)
{
    if (operation == CHAOS_OBS_OP_FOUNTAIN_DRINK) return 1;
    if (operation == CHAOS_OBS_OP_WHISTLING) return 0;
    return -1;
}
static int next_use_warn(void *unused, const char *text)
{
    static int again;
    const char *line;
    (void)unused;
    line = chaos_next_use_player_warning(text);
    if (!line) return 0;
    /* The optional recurrence and mandatory warning arrive synchronously.
     * Ring has only one family. Keep a single full operational warning. */
    if (!strcmp(text, CHAOS_NEXT_USE_AGAIN_RING_W)) {
        again = 1;
        return 1;
    }
    pline("%s%s", again && !strcmp(text, CHAOS_NEXT_USE_RING_W) ? "Again!  " : "", line);
    again = 0;
    return 1;
}
static const char *next_use_engine_fact(int operation, int fact)
{
    if (operation == CHAOS_OBS_OP_WHISTLING
        && fact >= CHAOS_OBS_FACT_SOUND_HIGH
        && fact <= CHAOS_OBS_FACT_SOUND_HUMMING)
        return "ordinary_whistle";
    if (operation == CHAOS_OBS_OP_FOUNTAIN_DRINK
        && fact == CHAOS_OBS_FACT_WATER_REFRESHED)
        return "water_refreshed";
    return 0;
}
long chaos_next_use_game_identity(void)
{
    uint64_t value = 0;
    size_t offset = 0;
    int fd, attempts = 0;
    if (u.chaos_game_token > 0) return u.chaos_game_token;
    if (u.chaos_game_token < 0 || sizeof(long) < sizeof(value)) return 0;
    /* Infrastructure entropy only: do not consume the game's RNG or its
     * fopen-based reseeding stream. A failed read disables admission. */
    fd = open("/dev/urandom", O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC);
    if (fd < 0) return 0;
    while (offset < sizeof value && attempts++ < 4) {
        ssize_t n = read(fd, (char *)&value + offset, sizeof value - offset);
        if (n < 0 && errno == EINTR) continue;
        if (n <= 0) break;
        offset += (size_t)n;
    }
    if (close(fd) || offset != sizeof value) return 0;
    value &= (uint64_t)LONG_MAX;
    if (!value) return 0;
    u.chaos_game_token = (long)value;
    return u.chaos_game_token;
}

/* This marker binds admission transport to the separately saved player token.
 * It is neither a receipt nor save authority. Never adopt an occupied mailbox,
 * repair a missing binding on restore, or overwrite a foreign owner's marker. */
static int next_use_transport_owned(long token, int claim)
{
    static const char owner[] = "next_use-owner";
    static const char *const evidence[] = {
        "events.jsonl", "whispers.jsonl", "next_use-envelope.json",
        "next_use-receipt.jsonl", "next_use.lua", "next_use-used.lua",
        "next_use-schedule.jsonl"
    };
    char expected[32], actual[32];
    struct stat st;
    int fd, i, n, ok;
    ssize_t got;
    if (token <= 0 || io.dir < 0 || io.failed) return 0;
    n = snprintf(expected, sizeof expected, "NUO1:%016lx\n", (unsigned long)token);
    if (n <= 0 || (size_t)n >= sizeof expected) return 0;
    fd = openat(io.dir, owner, O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC);
    if (fd >= 0) {
        ok = !fstat(fd, &st) && S_ISREG(st.st_mode)
            && st.st_uid == getuid() && st.st_nlink == 1 && !(st.st_mode & 077)
            && st.st_size == n;
        got = ok ? read(fd, actual, sizeof actual) : -1;
        ok = ok && got == n && !memcmp(actual, expected, (size_t)n);
        if (close(fd)) ok = 0;
        return ok;
    }
    if (errno != ENOENT || !claim) return 0;
    /* Startup precedes our first event. Only the two empty logs created by
     * chaos_io_open may already exist; old candidate/source/receipt presence
     * is disqualifying even if empty. Errors and symlinks fail closed. */
    for (i = 0; i < (int)(sizeof evidence / sizeof evidence[0]); ++i) {
        if (!fstatat(io.dir, evidence[i], &st, AT_SYMLINK_NOFOLLOW)) {
            if (i >= 2 || !S_ISREG(st.st_mode) || st.st_size != 0
                || st.st_uid != getuid() || st.st_nlink != 1) return 0;
        } else if (errno != ENOENT) return 0;
    }
    fd = openat(io.dir, owner,
                O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC,
                0600);
    if (fd < 0) return 0;
    ok = write(fd, expected, (size_t)n) == n && !fsync(fd);
    if (close(fd)) ok = 0;
    if (fsync(io.dir)) ok = 0;
    /* On failure retain the marker/evidence; never repair or replace it. */
    return ok;
}

static void next_use_bind_owned(void)
{
    struct chaos_next_use_origin_ref origin;
    struct stat st;
    char run[65];
    const char *fact;
    int slot;
    if (chaos_next_use_safe_bind_logical)
        chaos_next_use_safe_bind_logical(
            next_use_transport_owned(u.chaos_game_token, 0)
                ? u.chaos_game_token : 0);
    if (io.dir < 0 || fstat(io.dir, &st)) return;
    if (snprintf(run, sizeof run, "%016llx%016llx%016llx%016llx",
                 (unsigned long long)st.st_dev,
                 (unsigned long long)st.st_ino,
                 (unsigned long long)st.st_dev,
                 (unsigned long long)st.st_ino) != 64)
        return;
    if (chaos_next_use_safe_bind_run)
        chaos_next_use_safe_bind_run(run);
    if (chaos_next_use_safe_bind_telegraph)
        chaos_next_use_safe_bind_telegraph(next_use_warn, 0);
    if (!chaos_next_use_safe_bind_origin)
        return;
    for (slot = 0; slot < 2; ++slot) {
        if (!next_use_origin[slot].ready) continue;
        fact = next_use_engine_fact(next_use_origin[slot].operation,
                                    next_use_origin[slot].fact);
        if (!fact) continue;
        memset(&origin, 0, sizeof origin);
        origin.end_seq = next_use_origin[slot].end;
        strncpy(origin.fact, fact, sizeof origin.fact - 1);
        origin.family = slot == 1 ? CHAOS_NEXT_USE_FAMILY_F
                                  : CHAOS_NEXT_USE_FAMILY_W;
        origin.level_dlevel = next_use_origin[slot].dlevel;
        origin.level_dnum = next_use_origin[slot].dnum;
        origin.move = next_use_origin[slot].move;
        origin.notice_seq = next_use_origin[slot].notice;
        origin.root = next_use_origin[slot].root;
        memcpy(origin.run, run, 65);
        chaos_next_use_safe_bind_origin(&origin, 1);
    }
}
static struct chaos_context context(void) {
    struct chaos_context c;
    c.turn = moves; c.sanity = u.usanity; c.insight = u.uinsight;
    /* Same health selection/clamp as bot2str; no names or RNG calls. */
    c.hp = Upolyd ? u.mh : u.uhp;
    if (c.hp < 0) c.hp = 0;
    c.hp_max = Upolyd ? u.mhmax : u.uhpmax;
    c.power = u.uen; c.power_max = u.uenmax;
    c.ready = c.script = c.doorless = 0;
    c.eligible = program_state.gameover || multi < 0 ? 0 : food_metabolism() ? 1 : 2;
    return c;
}
/* Small engine-only fixtures do not link the stage either. */
#pragma weak doorindex
#pragma weak chaos_understudy_deed
#pragma weak chaos_understudy_event
#pragma weak chaos_understudy_expect
#pragma weak chaos_understudy_ready
#pragma weak chaos_understudy_script
#pragma weak chaos_understudy_script_waiting
#pragma weak chaos_understudy_start
#pragma weak chaos_understudy_tick
/* A choice is presented only once the engine has acknowledged its offer.
 * Small engine-only fixtures do not link the dungeon or its market. */
void chaos_market(int) __attribute__((weak));
struct offer { int stall, part, act; };
static int show(void *arg, int telegraph, int value) {
    struct offer *offer = (struct offer *)arg;
#define MESSAGE(id, text) text,
    static const char *const signals[] = { "", CHAOS_SIGNAL_ROWS(MESSAGE) };
    static const char *const messages[] = { "", CHAOS_AMBIENT_MESSAGE_ROWS(MESSAGE) };
#undef MESSAGE
    int ambient = value;
    if (telegraph == CHAOS_MARKET_SIGNAL) {
        if (!offer || !chaos_market) return 0;
        offer->stall = value;
        ambient = 0;
    } else if (telegraph == CHAOS_EXPECTATION_SIGNAL) {
        if (!offer || !chaos_understudy_expect) return 0;
        offer->part = value;
        ambient = 0;
    } else if (telegraph == CHAOS_SCRIPT_SIGNAL) {
        if (!offer || !chaos_understudy_script) return 0;
        offer->act = value;
        ambient = 0;
    }
    if (telegraph < 1 || telegraph > CHAOS_SIGNAL_COUNT || ambient < 0 || ambient > CHAOS_AMBIENT_MESSAGE_COUNT) return 0;
    pline("%s", signals[telegraph]);
    if (ambient == 1) pline("%s  Something is listening for footsteps.", messages[ambient]);
    else if (ambient) pline("%s", messages[ambient]);
    return 1;
}
int chaos_event_checked(const char *name, const char *phase, const char *detail) {
    struct chaos_context c;
    if (chaos_understudy_event) chaos_understudy_event(name, detail);
    /* Boundaries invalidate attribution even when their event is suppressed. */
    if (!strcmp(name, "session") || !strcmp(name, "level_enter")
        || !strcmp(name, "level_leave") || !strcmp(name, "death"))
        observation_clear();
    if (!started || chaos_shadow_active()) return 0;
    c = context();
    return chaos_io_event(&io, &u.chaos, &c, name, phase, detail);
}
void chaos_event(const char *name, const char *phase, const char *detail) {
    (void)chaos_event_checked(name,phase,detail);
}
/* #164: fixtures that link the engine without the dungeon still link. */
#pragma weak deepest_lev_reached
void chaos_pacing_delivered(int source) {
    chaos_pacing_credit(&u.chaos, source);
}
void chaos_safe(const char *why) {
    struct chaos_context c;
    long before;
    static int busy;
    struct offer offer = { 0, 0, 0 };
    int part;
    if (busy || chaos_shadow_active()) return;
    busy = 1;
    before = u.chaos.safe;
    if (deepest_lev_reached)
        chaos_pacing_level(&u.chaos, deepest_lev_reached(FALSE));
    if (started) {
        c = context();
        for (part = 1; chaos_understudy_ready && part <= CHAOS_PARTS; ++part)
            if (chaos_understudy_ready(part)) c.ready |= 1 << part;
        if (chaos_understudy_script_waiting)
            c.script = chaos_understudy_script_waiting(io.failed ? -1 : io.dir);
        c.doorless = &doorindex && !doorindex;
        chaos_io_safe(&io, &u.chaos, &c, why, show, &offer);
        if (offer.stall && !io.failed) chaos_market(offer.stall);
        if (offer.part && !io.failed) chaos_understudy_expect(offer.part);
        if (offer.act && !io.failed) chaos_understudy_script(offer.act);
    }
    /* Preserve the legacy index/ID/ACK schedule. Expiry needs no transport. */
    chaos_curio_safe(started && !io.failed && !io.busy
                     && u.chaos.safe > before ? io.dir : -1);
    if (started && !io.failed && !io.busy && u.chaos.safe > before) {
        const char *flag = getenv("NYARLATHACK_NEXT_USE_ADMIT");
        if (flag && !strcmp(flag, "1") && chaos_next_use_on_safe
            && !next_use_schedule_failed) {
            next_use_bind_owned();
            (void)chaos_next_use_on_safe(
                io.dir, u.chaos.safe, u.usanity, &u.chaos,
                (int)u.uz.dnum, (int)u.uz.dlevel);
        }
    }
    busy = 0;
}
/* Header incompatibility is a refusal, not permission to delete or overwrite
 * an old save. The caller has closed its descriptor; no partial restore exists. */
void chaos_refuse_old_save(void) {
    clearlocks();
    exit_nhwindows("Incompatible save header; save file preserved.");
    program_state.panicking = 1;
    terminate(EXIT_FAILURE);
}

void chaos_start(void) {
    int fresh = u.chaos.version == 0;
    const char *flag;
    struct chaos_context c;
    if (started) return;
    observation_clear();
    if (fresh) {
        chaos_state_init(&u.chaos);
        /* #164 pacing: on by default for every new game, fixed for the whole
         * game (saved). NYARLATHACK_PACING=0 opts a new game out. */
        flag = getenv("NYARLATHACK_PACING");
        u.chaos.pacing = !(flag && !strcmp(flag, "0"));
        /* Likewise the Understudy: chosen by the launcher, then saved. */
        flag = getenv("NYARLATHACK_UNDERSTUDY");
        if (chaos_understudy_start)
            chaos_understudy_start(flag && !strcmp(flag, "1"));
    }
    oldsanity = u.usanity; oldinsight = u.uinsight;
    started = 1;
    (void)chaos_io_open(&io, getenv("NYARLATHACK_RUN_DIR"));
    if (chaos_next_use_safe_resume)
        chaos_next_use_safe_resume(io.failed ? -1 : io.dir);
    flag = getenv("NYARLATHACK_NEXT_USE_ADMIT");
    if (fresh && flag && !strcmp(flag, "1") && io.dir >= 0 && !io.failed)
        (void)next_use_transport_owned(chaos_next_use_game_identity(), 1);
    flag = getenv("NYARLATHACK_OBSERVATIONS");
    observations = flag && !strcmp(flag, "1") && io.events >= 0
        && !io.failed && !chaos_shadow_active() && !program_state.gameover;
    if (observations) {
        c = context();
        observations = chaos_io_observation(&io, &u.chaos, &c,
            CHAOS_OBS_OP_NONE, CHAOS_OBS_STAGE_ENABLED, 0, CHAOS_OBS_FACT_NONE);
    }
    chaos_event("session", "result", fresh ? "new" : "restore");
    if (fresh) {
        chaos_event("level_enter", "result", "");
        chaos_safe("level_enter");
    }
}
void chaos_observe(void) {
    struct chaos_context c;
    int threshold;
    if (!started || chaos_shadow_active()) return;
    if (chaos_next_use_identity_boundary && chaos_next_use_pack_level)
        chaos_next_use_identity_boundary(u.chaos_game_token,
            chaos_next_use_pack_level(u.uz.dnum, u.uz.dlevel));
    c = context();
    chaos_io_expire(&io, &u.chaos, &c);
    threshold = oldsanity / 20 != u.usanity / 20;
    if (oldsanity != u.usanity) chaos_event("sanity", "result", "");
    if (oldinsight != u.uinsight) chaos_event("insight", "result", "");
    oldsanity = u.usanity; oldinsight = u.uinsight;
    if (threshold) chaos_safe("sanity_threshold");
    chaos_haunt_tick(io.failed ? -1 : io.dir);
    if (chaos_understudy_tick) chaos_understudy_tick();
    chaos_next_use_candidate_tick(io.failed ? -1 : io.dir);
}
int chaos_ward_count(int count) {
    return chaos_rule(&u.chaos, CHAOS_WARD, moves, count);
}
long chaos_observation_begin(int operation) {
    struct chaos_context c;
    if (operation == CHAOS_OBS_OP_WHISTLE_ATTENTION) return 0;
    if (!chaos_obs_family(operation)) return 0;
    observation_clear();
    if (!observation_ready()) return 0;
    c = context();
    if (!chaos_io_observation(&io, &u.chaos, &c, operation,
            CHAOS_OBS_STAGE_STARTED, 0, CHAOS_OBS_FACT_NONE)) return 0;
    observation_root = u.chaos.seq;
    observation_turn = moves;
    observation_operation = operation;
    return observation_root;
}

boolean chaos_observation_begin_exclusive(int operation, long *root_out) {
    struct chaos_context c;
    long root;
    if (!root_out) return FALSE;
    if (observation_root != 0) { *root_out = 0; return FALSE; }
    *root_out = 0;
    if (operation != CHAOS_OBS_OP_WHISTLE_ATTENTION) return FALSE;
    if (!observation_ready()) return FALSE;
    c = context();
    if (!chaos_io_observation(&io, &u.chaos, &c,
            CHAOS_OBS_OP_WHISTLE_ATTENTION, CHAOS_OBS_STAGE_STARTED,
            0, CHAOS_OBS_FACT_NONE)) return FALSE;
    root = u.chaos.seq;
    if (root <= 0) { observation_abort(); return FALSE; }
    observation_root = root;
    observation_turn = moves;
    observation_operation = CHAOS_OBS_OP_WHISTLE_ATTENTION;
    observation_pending = observation_used = observation_blocked = 0;
    *root_out = root;
    return TRUE;
}

boolean chaos_observation_finish(long root, int stage, long *end_seq_out) {
    struct chaos_context c;
    long end_seq;
    if (!end_seq_out) return FALSE;
    *end_seq_out = 0;
    if (root <= 0) return FALSE;
    if (root != observation_root) return FALSE;
    if (stage != CHAOS_OBS_STAGE_COMPLETED &&
        stage != CHAOS_OBS_STAGE_BLOCKED) return FALSE;
    if (observation_operation != CHAOS_OBS_OP_WHISTLE_ATTENTION ||
        observation_turn != moves) return FALSE;
    c = context();
    if (!chaos_io_observation(&io, &u.chaos, &c,
            CHAOS_OBS_OP_WHISTLE_ATTENTION, stage, root,
            CHAOS_OBS_FACT_NONE)) {
        observation_abort();
        return FALSE;
    }
    end_seq = u.chaos.seq;
    if (end_seq <= root) { observation_abort(); return FALSE; }
    *end_seq_out = end_seq;
    observation_clear();
    return TRUE;
}
void chaos_observation_end(long root) {
    struct chaos_context c;
    if (observation_operation == CHAOS_OBS_OP_WHISTLE_ATTENTION) return;
    if (root <= 0 || root != observation_root) return;
    if (observation_current()) {
        c = context();
        (void)chaos_io_observation(&io, &u.chaos, &c, observation_operation,
            observation_blocked ? CHAOS_OBS_STAGE_BLOCKED : CHAOS_OBS_STAGE_COMPLETED,
            root, CHAOS_OBS_FACT_NONE);
        if (!observation_blocked) {
            int slot = next_use_slot_for_operation(observation_operation);
            if (slot >= 0 && next_use_origin[slot].pending
                && next_use_origin[slot].root == (int)root
                && next_use_engine_fact(observation_operation,
                                        next_use_origin[slot].fact)) {
                next_use_origin[slot].end = u.chaos.seq;
                next_use_origin[slot].pending = 0;
                next_use_origin[slot].ready = !next_use_schedule_failed
                    && !io.failed && chaos_next_use_note_origin(
                    io.dir, slot == 0 ? "W" : "F",
                    next_use_origin[slot].move,
                    next_use_origin[slot].dnum,
                    next_use_origin[slot].dlevel,
                    next_use_origin[slot].root,
                    next_use_origin[slot].notice,
                    next_use_origin[slot].end);
                if (!next_use_origin[slot].ready) next_use_schedule_failed = 1;
            }
        }
    }
    observation_clear();
}
/* #1 door_reluctance: halves only the threshold of the hero's own attempt to
 * open a closed door. The caller's rnl(20) draw is made either way. */
int chaos_door(int threshold) {
    return chaos_rule(&u.chaos, CHAOS_DOOR, moves, threshold);
}
/* #1 door_open observation: one root per closed-door attempt by the hero,
 * noticed only through the native "The door opens."/"The door resists!"
 * message that follows. Returns its argument, so the caller's rnl(20) test
 * is unchanged. Excluded from the next-use lookback and episode summary. */
static long door_root;
int chaos_door_attempt(int opened) {
    if (opened && chaos_understudy_deed) chaos_understudy_deed(CHAOS_HAND);
    door_root = chaos_observation_begin(CHAOS_OBS_OP_DOOR_OPEN);
    if (door_root > 0)
        chaos_observation_arm(CHAOS_OBS_OP_DOOR_OPEN,
            opened ? CHAOS_OBS_FACT_OPENED : CHAOS_OBS_FACT_RESISTED);
    return opened;
}
void chaos_door_attempt_end(void) {
    long root = door_root;
    door_root = 0;
    chaos_observation_disarm();
    if (root > 0) chaos_observation_end(root);
}
int chaos_food(int amount) {
    return food_metabolism() ? chaos_rule(&u.chaos, CHAOS_HUNGER, moves, amount) : amount;
}
void chaos_observation_arm(int operation, int fact) {
    observation_pending = 0;
    if (!observation_current() || observation_used
        || operation != observation_operation) return;
    if (!chaos_obs_fact(operation, fact)) return;
    observation_pending = fact;
}
void chaos_observation_disarm(void) {
    observation_pending = 0;
}
static struct chaos_observation_token observation_take(int channel) {
    struct chaos_observation_token token = {0L, CHAOS_OBS_FACT_NONE};
    const struct chaos_obs_fact_info *fact;
    if (!observation_current() || observation_used || observation_pending <= 0) return token;
    fact = chaos_obs_fact(observation_operation, observation_pending);
    if (!fact || fact->channel != channel) return token;
    token.root = observation_root;
    token.fact = observation_pending;
    observation_pending = -token.fact;
    return token;
}
struct chaos_observation_token chaos_observation_take_message(void) {
    return observation_take(CHAOS_OBS_CHANNEL_MESSAGE);
}
struct chaos_observation_token chaos_observation_take_map(void) {
    return observation_take(CHAOS_OBS_CHANNEL_MAP);
}
static void observation_notice(const struct chaos_obs_fact_info *fact) {
    struct chaos_context c = context();
    observation_pending = 0;
    observation_used = 1;
    if (fact->implies_blocked) observation_blocked = 1;
    (void)chaos_io_observation(&io, &u.chaos, &c, observation_operation,
        CHAOS_OBS_STAGE_NOTICE, observation_root, fact->id);
    if (next_use_engine_fact(observation_operation, fact->id)
        && monstermoves >= 0L && monstermoves <= 2147483547L) {
        int slot = next_use_slot_for_operation(observation_operation);
        if (slot >= 0) {
            next_use_origin[slot].pending = 1;
            next_use_origin[slot].ready = 0;
            next_use_origin[slot].root = (int)observation_root;
            next_use_origin[slot].notice = u.chaos.seq;
            next_use_origin[slot].end = 0;
            next_use_origin[slot].fact = fact->id;
            next_use_origin[slot].operation = observation_operation;
            next_use_origin[slot].dnum = (int)u.uz.dnum;
            next_use_origin[slot].dlevel = (int)u.uz.dlevel;
            next_use_origin[slot].move = (int)monstermoves;
        }
    }
}
static void observation_deliver(struct chaos_observation_token token, int channel) {
    const struct chaos_obs_fact_info *fact;
    /* Wrong-root tokens must not trigger current()'s expiry side effect. */
    if (token.root <= 0 || token.root != observation_root
        || !observation_current() || observation_used) return;
    fact = chaos_obs_fact(observation_operation, token.fact);
    if (!fact || fact->channel != channel || observation_pending != -token.fact) return;
    observation_notice(fact);
}
void chaos_observation_delivered(struct chaos_observation_token token) {
    observation_deliver(token, CHAOS_OBS_CHANNEL_MESSAGE);
}
void chaos_observation_map_delivered(struct chaos_observation_token token) {
    observation_deliver(token, CHAOS_OBS_CHANNEL_MAP);
}
void chaos_observation_blocked(void) {
    const struct chaos_obs_family_info *family;
    if (!observation_current()) return;
    family = chaos_obs_family(observation_operation);
    if (family && family->allow_blocked) observation_blocked = 1;
}

boolean chaos_whistle_attention_message(struct chaos_whistle_witness *witness) {
    long before_seq;
    if (!witness || !witness->active || witness->root <= 0
        || witness->manifestation_delivered) return FALSE;
    witness->message_token.root = witness->root;
    witness->message_token.fact = CHAOS_OBS_FACT_ATTENTION;
    if (witness->message_token.root != witness->root
        || witness->message_token.fact != CHAOS_OBS_FACT_ATTENTION)
        return FALSE;
    if (!chaos_presentation_message_supported()) return FALSE;
    before_seq = u.chaos.seq;
    chaos_observation_arm(CHAOS_OBS_OP_WHISTLE_ATTENTION,
                          CHAOS_OBS_FACT_ATTENTION);
    pline("The whistle's echo sharpens your visible companion's attention.");
    chaos_observation_disarm();
    if (u.chaos.seq != before_seq + 1) return FALSE;
    witness->notice_seq = u.chaos.seq;
    chaos_next_use_manifestation_notice(witness->root, witness->notice_seq);
    witness->manifestation_delivered = TRUE;
    return TRUE;
}

void chaos_whistle_witness_finalize(struct monst *mtmp,
                                    struct chaos_whistle_witness *witness) {
    boolean published = FALSE;
    int stage;
    long end_seq = 0;
    if (witness && witness->active && !witness->finalized) {
        witness->finalized = TRUE;
        /* #196 (A2): any companion with dog data, not only a little dog. */
        if (!mtmp || DEADMONSTER(mtmp)
            || !mtmp->mtame || !get_mx(mtmp, MX_EDOG)
            || mtmp == u.usteed || mtmp == u.urider
            || mon_attacktype(mtmp, AT_EXPL) || !isok(mtmp->mx, mtmp->my)) {
            witness->invalid = TRUE;
        } else {
            witness->newx = mtmp->mx;
            witness->newy = mtmp->my;
            witness->post_glyph = glyph_at(mtmp->mx, mtmp->my);
            witness->displaced = witness->oldx != witness->newx
                || witness->oldy != witness->newy;
            if (witness->manifestation_delivered && witness->displaced
                && witness->pre_public && !Hallucination && !u.uswallow
                && canseemon(mtmp))
                published = chaos_presentation_publish(
                    &witness->presentation, witness->root, mtmp)
                    == CHAOS_PRESENTATION_DELIVERED;
        }
        chaos_presentation_cancel(&witness->presentation);
        stage = published ? CHAOS_OBS_STAGE_COMPLETED
                          : CHAOS_OBS_STAGE_BLOCKED;
        if (!chaos_observation_finish(witness->root, stage, &end_seq)) {
            witness->invalid = TRUE;
            chaos_next_use_manifestation_complete(witness, 0, FALSE);
            return;
        }
        chaos_next_use_manifestation_complete(witness, end_seq, published);
    }
}

/* #196 (A2): a companion a next-use whistle may bind. Any tame monster with
 * dog data; every other guard is the one the little-dog rule used. */
static boolean companion_qualifies(struct monst *mtmp) {
    return mtmp && !DEADMONSTER(mtmp) && mtmp->mtame && get_mx(mtmp, MX_EDOG)
        && mtmp != u.usteed && mtmp != u.urider
        && !mtmp->mleashed && !get_mx(mtmp, MX_ESUM)
        && !mon_attacktype(mtmp, AT_EXPL)
        && !Conflict && !mtmp->mberserk;
}

/* On screen only: the map shows this monster's own pet glyph at its square,
 * in a projectable TTY map cell. Nothing the player cannot see. */
static boolean companion_on_screen(struct monst *mtmp) {
    if (DEADMONSTER(mtmp) || !canseemon(mtmp) || !isok(mtmp->mx, mtmp->my))
        return FALSE;
    return glyph_is_pet(glyph_at(mtmp->mx, mtmp->my))
        && chaos_presentation_snapshot(mtmp->mx, mtmp->my, mtmp->mtyp, 0);
}

/* #196 (B1): the qualifying companion in view nearest the player (squared
 * distance); ties go to the top row, then the leftmost column. Squares are
 * unique, so the monster-list order and m_id never decide. No RNG. When none
 * qualifies, *reason_out says whether any tame companion was in view. */
struct monst *chaos_next_use_companion_pick(int *reason_out) {
    struct monst *mtmp, *best = (struct monst *) 0;
    int seen = 0, d, best_d = 0;

    if (!Hallucination && !u.uswallow)
        for (mtmp = fmon; mtmp; mtmp = mtmp->nmon) {
            if (!companion_on_screen(mtmp)) continue;
            ++seen;
            if (!companion_qualifies(mtmp)) continue;
            d = dist2(mtmp->mx, mtmp->my, u.ux, u.uy);
            if (!best || d < best_d
                || (d == best_d
                    && (mtmp->my < best->my
                        || (mtmp->my == best->my && mtmp->mx < best->mx)))) {
                best = mtmp;
                best_d = d;
            }
        }
    if (reason_out)
        *reason_out = best ? CHAOS_W_SUPPRESSED_UNRECORDED
                    : seen ? CHAOS_W_SUPPRESSED_NOT_ELIGIBLE
                           : CHAOS_W_SUPPRESSED_NONE_IN_VIEW;
    return best;
}

/* #196 (C3): the safe-point admission check. chaos_next_use_safe.c refers to
 * it weakly, so objects linked without the game (episode-scope fixtures)
 * never pull in the map/monster symbols this needs. */
int chaos_next_use_companion_in_view(void *opaque) {
    (void)opaque;
    return chaos_next_use_companion_pick((int *) 0) != (struct monst *) 0;
}

/* Ring guards: public state only, read at the whistle. The first that holds
 * is recorded; any holding guard leaves the program waiting (no effect).
 * Adjacent monsters count only when the player can spot them; water and lava
 * count only as the player's remembered map glyph, never hidden terrain. */
static int ring_guard(void) {
    struct monst *mtmp;
    int x, y, glyph, cmap;
    if (Confusion) return CHAOS_RING_GUARD_CONFUSED;
    if (Stunned) return CHAOS_RING_GUARD_STUNNED;
    if (Hallucination) return CHAOS_RING_GUARD_HALLUCINATING;
    if (u.uswallow) return CHAOS_RING_GUARD_ENGULFED;
    if (Upolyd ? u.mh * 3 <= u.mhmax : u.uhp * 3 <= u.uhpmax)
        return CHAOS_RING_GUARD_LOW_HP;
    for (mtmp = fmon; mtmp; mtmp = mtmp->nmon) {
        if (DEADMONSTER(mtmp) || mtmp->mtame || distmin(u.ux, u.uy,
                mtmp->mx, mtmp->my) > 1 || !canspotmon(mtmp)) continue;
        if (!mtmp->mpeaceful) return CHAOS_RING_GUARD_HOSTILE_ADJACENT;
    }
    for (mtmp = fmon; mtmp; mtmp = mtmp->nmon) {
        if (DEADMONSTER(mtmp) || mtmp->mtame || distmin(u.ux, u.uy,
                mtmp->mx, mtmp->my) > 1 || !canspotmon(mtmp)) continue;
        if (mtmp->mpeaceful) return CHAOS_RING_GUARD_PEACEFUL_ADJACENT;
    }
    for (y = u.uy - 1; y <= u.uy + 1; ++y)
        for (x = u.ux - 1; x <= u.ux + 1; ++x) {
            if (!isok(x, y) || (x == u.ux && y == u.uy)) continue;
            glyph = glyph_at(x, y);
            if (!glyph_is_cmap(glyph)) continue;
            cmap = glyph_to_cmap(glyph);
            if (cmap == S_pool || cmap == S_lava || cmap == S_water)
                return CHAOS_RING_GUARD_WATER_ADJACENT;
        }
    return CHAOS_RING_GUARD_NONE;
}

/* Ring: deliver after the runtime recorded it: the line, then the native
 * confusion path; its end is the native "You feel less confused now." The
 * felt record is the runtime's RING_DELIVERED row (journal felt receipt). */
static void ring_deliver(void) {
    pline("Your whistle's note goes on ringing inside your head.");
    make_confused(HConfusion + CHAOS_NEXT_USE_RING_MOVES, FALSE);
}

void chaos_next_use_whistle_completed(struct obj *obj, long completed_root) {
    struct obj *otmp;
    struct monst *candidate, *resident, *id_owner;
    boolean tool_member, valid_whistle, current_member, captured;
    unsigned captured_id;
    int reason, id_count;

    if (!obj || completed_root <= 0) return;
    tool_member = FALSE;
    for (otmp = invent; otmp; otmp = otmp->nobj)
        if (otmp == obj) { tool_member = TRUE; break; }
    /* C (broad next-use): a broad program also answers a magic whistle.
     * A single-use program keeps the tin whistle only. */
    valid_whistle = tool_member && invent
        && obj->where == OBJ_INVENT
        && (obj->otyp == WHISTLE
            || (obj->otyp == MAGIC_WHISTLE && chaos_next_use_broad_active()))
        && obj->known && !obj->oartifact && obj->quan == 1L;
    if (valid_whistle && chaos_next_use_ring_active()
        && chaos_next_use_action_preflight(CHAOS_NEXT_USE_FAMILY_W,
                                            completed_root)) {
        /* Ring (Q3): no companion pick. The guards run after the callback
         * so a quiet or delay intent never reads them. */
        if (chaos_next_use_on_action(CHAOS_NEXT_USE_FAMILY_W,
                                     completed_root, 0)
            && chaos_next_use_whistle_ring(completed_root, ring_guard()))
            ring_deliver();
    } else if (valid_whistle
        && chaos_next_use_action_preflight(CHAOS_NEXT_USE_FAMILY_W,
                                            completed_root)) {
        candidate = chaos_next_use_companion_pick(&reason);
        if (!candidate) {
            chaos_next_use_whistle_suppressed(completed_root, reason);
        } else if (chaos_next_use_on_action(CHAOS_NEXT_USE_FAMILY_W,
                                            completed_root, 0)) {
            current_member = FALSE;
            for (resident = fmon; resident; resident = resident->nmon)
                if (resident == candidate && !DEADMONSTER(resident)) {
                    current_member = TRUE;
                    break;
                }
            captured = FALSE;
            if (current_member && companion_qualifies(candidate)) {
                captured_id = candidate->m_id;
                id_count = 0;
                id_owner = (struct monst *) 0;
                if (captured_id)
                    for (resident = fmon; resident; resident = resident->nmon)
                        if (!DEADMONSTER(resident)
                            && resident->m_id == captured_id) {
                            ++id_count;
                            id_owner = resident;
                        }
                if (captured_id && id_count == 1 && id_owner == candidate) {
                    chaos_next_use_capture_whistle(completed_root,
                                                   captured_id, monstermoves);
                    captured = TRUE;
                }
            }
            if (!captured)
                chaos_next_use_whistle_suppressed(
                    completed_root, CHAOS_W_SUPPRESSED_RECHECK_FAILED);
        }
    }
}

boolean chaos_next_use_fountain_contact(long completed_root,
                                        struct chaos_fountain_token *token_out) {
    if (!token_out) return FALSE;
    if (completed_root <= 0) return FALSE;
    token_out->root = 0;
    token_out->active = 0;
    token_out->remap = 0;
    token_out->consumed = 0;
    token_out->active = chaos_next_use_on_action(
        CHAOS_NEXT_USE_FAMILY_F, completed_root, token_out) ? 1 : 0;
    return token_out->active;
}

void chaos_next_use_fountain_clear(struct chaos_fountain_token *token) {
    if (!token) return;
    memset(token, 0, sizeof *token);
}
