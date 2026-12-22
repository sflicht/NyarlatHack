/* NetHack General Public License. One bounded, opt-in delayed-footstep encounter. */
#define _POSIX_C_SOURCE 200809L
#include "hack.h"
#include "chaos.h"
#include "chaos_haunt.h"
#include "chaos_shadow.h"
#include "chaos_next_use_runtime.h"
#include <errno.h>
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>

static int pending_state, script_error, blocked_move, budget_logged;
static int simple_floor(int x,int y) {
 return isok(x,y) && (levl[x][y].typ==ROOM || levl[x][y].typ==CORR) && !t_at(x,y);
}
/* #194: a square the shadow trial's evasive bot may step onto: the
 * non-door squares an ordinary player walks. Plain floor and corridor;
 * floor-like ground (grass, soil, sand); stairs, ladders and furniture
 * (fountain, forge, throne, sink, grave, altar). Never water, lava, ice, air,
 * or any trap (the old rule; stricter than a player, who would walk onto a
 * trap it has not seen).
 * Doorways are excluded on purpose, although a player can walk through an
 * open one. The bot is one-step greedy (it takes the single step farthest
 * from the hound), so given doorways it parks in one, and the hound, whose
 * own steps stay simple_floor, waits beside it or pins it there. In a paired
 * 200-seed real sweep that raised cornered trials from 3 to 6; without
 * doorways they fell to 2 with no regressions (Sam chose this, 2026-09-30;
 * docs/measurements/194-cornered/). If the player already stands in a
 * doorway, the bot may leave it orthogonally only, as the game allows. The
 * spawn square also keeps simple_floor. Terrain only: no RNG, nothing
 * hidden. */
static int bot_square(int fx,int fy,int x,int y) {
 int t;
 if(!isok(x,y) || t_at(x,y))return 0;
 t=levl[x][y].typ;
 if(!(t==ROOM || t==CORR || t==GRASS || t==SOIL || t==SAND || IS_FURNITURE(t)))return 0;
 if(IS_DOOR(levl[fx][fy].typ) && fx!=x && fy!=y)return 0;
 return 1;
}

static void remember_position(void) {
 struct chaos_haunt_state *h=&u.haunt;int i;
 if(h->count==CHAOS_TRAIL) {
  memmove(h->history,h->history+1,(CHAOS_TRAIL-1)*sizeof h->history[0]);--h->count;
 }
 h->history[h->count].x=u.ux;h->history[h->count].y=u.uy;++h->count;
}
int chaos_haunt_valid(const struct chaos_haunt_state *h) {
 int i;
 if(h->checked<0 || h->checked>1 || h->active<0 || h->active>1 || h->state<0 || h->state>1000000 ||
    h->count<0 || h->count>CHAOS_TRAIL || h->source_len<0 || h->source_len>CHAOS_LUA_SOURCE ||
    h->echo_pending<0 || h->echo_pending>3 || h->echo_delivered<0 || h->echo_delivered>1 ||
    h->last_turn<0 || h->until<0 || h->source[h->source_len] ||
    (h->source_len && memchr(h->source,0,h->source_len)) || (h->active && (!h->target || !h->source_len)))return 0;
 for(i=0;i<h->count;++i)if(!isok(h->history[i].x,h->history[i].y))return 0;
 return 1;
}
/* The one legality check for a scripted step: plain floor, empty, not the player. */
static int legal_step(struct monst *m,int x,int y) {
 (void)m;return simple_floor(x,y) && !m_at(x,y) && (x!=u.ux || y!=u.uy);
}
/* Sam (2026-10-08): pets never attack the echo hound. True only for the
 * admitted hound while its hunt runs, with the identity test the pick uses
 * (same target, turn window and level; a hostile jackal). False with no
 * haunt and in the shadow trial, whose child keeps the game's own rules.
 * Reads state only: no RNG, no message, nothing saved. */
int chaos_haunt_is_hound(const struct monst *m) {
 const struct chaos_haunt_state *h=&u.haunt;
 return m && h->active && m->m_id==h->target && moves<h->until &&
        u.uz.dnum==h->dnum && u.uz.dlevel==h->dlevel &&
        m->mtyp==PM_JACKAL && !m->mtame && !m->mpeaceful && !chaos_shadow_active();
}
/* Sam 2026-10-08: the hound is between it and the hero. So is the Understudy:
 * a pet knows the face, not which of them is under it. */
int chaos_haunt_truce(const struct monst *m) {
 return chaos_haunt_is_hound(m) || chaos_understudy_is(m);
}
/* The hunt already records the last eight positions and the time it began.
 * A paid pact and a return step use the very same monster and history as
 * the hunt. Neither creates a pet from nothing, or needs a new save field. */
enum pact { PAID, RETURNED, SIGNED };

static enum pact price(void)
{
    const struct chaos_haunt_state *h = &u.haunt;
    struct engr *ep = engr_at(u.ux, u.uy);
    const struct chaos_point *a, *b;
    if (ep && !ep->halu_ward && ward_at(u.ux, u.uy) == ELDER_SIGN
        && num_wards_at(u.ux, u.uy) > 0) return SIGNED;
    /* The main loop records the step BEFORE advancing the world clock.
     * At the next input prompt moves may already be a turn ahead. */
    if (h->count < 3 || h->last_turn < h->until - 58)
        return PAID;
    a = &h->history[h->count - 3];
    b = a + 1;
    if (a->x == u.ux && a->y == u.uy && (b->x != a->x || b->y != a->y)
        && distmin(a->x, a->y, b->x, b->y) == 1
        && b[1].x == a->x && b[1].y == a->y) return RETURNED;
    return PAID;
}

static struct monst *visible_hound(void)
{
    struct monst *m;
    if (!u.haunt.active || Blind || Hallucination || u.uswallow) return 0;
    for (m = fmon; m; m = m->nmon)
        if (!DEADMONSTER(m) && chaos_haunt_is_hound(m) && canseemon(m)
            && !m->msleeping && m->mcanmove) return m;
    return 0;
}

/* Only decorate a monster the map is already showing. The purpose of
 * this cue is to distinguish two otherwise identical 'd' glyphs. */
void chaos_haunt_view(void)
{
    struct monst *m = visible_hound();
    int x = 0, y = 0, fee = 0;
    int effects = chaos_next_use_ring_active() ? 1 : 0;
    if (u.chaos.effects[CHAOS_DOOR].expires > moves) effects |= 2;
    if (u.chaos.effects[CHAOS_HUNGER].expires > moves) effects |= 4;
    if (u.chaos.effects[CHAOS_WARD].expires > moves) effects |= 8;
    if (m) {
        int glyph = glyph_at(m->mx, m->my);
        if (glyph_is_monster(glyph) && glyph_to_mon(glyph) == PM_JACKAL) {
            x = m->mx - 1;
            y = m->my + 1;
            fee = price() == PAID ? 2 : 0;
        }
    }
    if (y || effects || (u.chaos.cosmetic_seen & 1))
        printf("\033[5;%d;%d;%d;%d;%dz", x, y, fee, u.usanity, effects);
    chaos_understudy_view();
}

/* #chat, directed either at the visible hound or back at yourself.
 * A refusal takes no turn. Taming through food or music remains possible. */
int chaos_haunt_parley(struct monst *target)
{
    struct monst *m = visible_hound();
    enum pact fee;
    int before, pets = 0;
    struct monst *pet;
    if (!m || (target && (target != m || !monnear(m, u.ux, u.uy)))) return -1;
    for (pet = fmon; pet; pet = pet->nmon)
        if (pet->mtame && !DEADMONSTER(pet)) ++pets;
    if (pets >= dog_limit()) {
        pline("Your pack is full. The echo hound keeps its distance.");
        return MOVE_CANCELLED;
    }
    fee = price();
    if (fee == PAID && u.usanity < 52) {
        pline("Step away and straight back, or stand on an Elder Sign.");
        return MOVE_CANCELLED;
    }
    if (yn(fee == SIGNED ? "The Elder Sign pays the toll. Take the echo hound as a pet?"
         : fee == RETURNED ? "Two tracks fit one print. Take the echo hound as a pet for free?"
         : "Tame it for 2 Sanity? Step away and back to pay nothing.") != 'y')
        return MOVE_CANCELLED;
    before = u.usanity;
    if (!tamedog(m, (struct obj *)0)) {
        pline("The echo hound will not come to heel.");
        return MOVE_STANDARD;
    }
    u.haunt.active = 0;
    if (fee == PAID) change_usanity(-2, FALSE);
    chaos_event("haunting", "result", fee == SIGNED ? "bound_ward"
        : fee == RETURNED ? "bound_trail" : "bound_cost");
    pline("The echo hound falls in beside you. For a moment you cast no shadow.");
    if (fee == PAID) pline("Sanity: %d to %d.", before, u.usanity);
    return MOVE_STANDARD;
}

int chaos_haunt_pick(struct monst *m,const struct nhcoord *poss,int count) {
 struct chaos_haunt_state *h=&u.haunt;
 struct chaos_lua_context c;struct chaos_lua_intent intent;int i,x,y;
 if(chaos_understudy_is(m))return chaos_understudy_pick(m,poss,count);
 if(!h->active || m->m_id!=h->target || moves>=h->until ||
    u.uz.dnum!=h->dnum || u.uz.dlevel!=h->dlevel)return -2;
 if(m->mtyp!=PM_JACKAL || m->mtame || m->mpeaceful)return -2;
 memset(&c,0,sizeof c);c.mx=m->mx;c.my=m->my;c.state=h->state;c.count=h->count;
 memcpy(c.history,h->history,sizeof c.history);
 pending_state=h->state;
 if(chaos_lua_step(h->source,h->source_len,&c,&intent)) {++script_error;return -1;}
 if(!intent.dx && !intent.dy) {h->state=intent.state;return -1;}
 x=m->mx+intent.dx;y=m->my+intent.dy;
 /* Match the game's own legal candidates; never alter terrain, attack or teleport. */
 for(i=0;i<count;++i)if(poss[i].x==x && poss[i].y==y && legal_step(m,x,y)) {
  pending_state=intent.state;return i;
 }
 /* #190: the requested square is not a legal step: another monster stands
  * on it (in practice the player's pet on the trail), or it is not plain
  * floor (the up stairs the player started on, a doorway, furniture), or
  * the game does not offer it (a diagonal into or out of a doorway).
  * Take the legal candidate nearest to it instead, but only one that is
  * strictly nearer than the hound is now (squared distance), and never one
  * next to the player unless the requested square was. Candidates are only
  * the game's own (mfndpos), so doorway diagonals stay illegal. Ties keep
  * the first in mfndpos order (x ascending, then y). No RNG, nothing the
  * pick did not already see. A request for the player's own square, or no
  * qualifying candidate, stays put, as before. */
 if(isok(x,y) && (x!=u.ux || y!=u.uy)) {
  int best=-1,d,far=distmin(x,y,u.ux,u.uy)>1,bd=dist2(m->mx,m->my,x,y);
  for(i=0;i<count;++i) {
   if(!legal_step(m,poss[i].x,poss[i].y))continue;
   if(far && distmin(poss[i].x,poss[i].y,u.ux,u.uy)<=1)continue;
   d=dist2(poss[i].x,poss[i].y,x,y);
   if(d<bd){bd=d;best=i;}
  }
  if(best>=0){pending_state=intent.state;return best;}
 }
 ++blocked_move;return -1;
}
void chaos_haunt_commit(struct monst *m) {
 if(u.haunt.active && m->m_id==u.haunt.target) {
  u.haunt.state=pending_state;
  if(!chaos_shadow_active() && canseemon(m)){
   chaos_pacing_credit(&u.chaos,CHAOS_PACING_SRC_HAUNT); /* #164: delivered */
   chaos_event("haunt_step","result","");
  }
 }
}
/* Headless callbacks are installed only in the fork child. */
static void quietstr(winid w,int attr,const char *s){(void)w;(void)attr;(void)s;}
static void quietraw(const char *s){(void)s;}
static void quietwin(winid w){(void)w;}
static void quietdisplay(winid w,BOOLEAN_P b){(void)w;(void)b;}
static void quietcurs(winid w,int x,int y){(void)w;(void)x;(void)y;}
static void quietglyph(winid w,XCHAR_P x,XCHAR_P y,int g){(void)w;(void)x;(void)y;(void)g;}
static void quiet(void){}
static int cancelkey(void){return '\033';}
static char cancelyn(const char *q,const char *r,CHAR_P d){(void)q;(void)r;(void)d;return 'n';}
static void cancelline(const char *q,char *b){(void)q;b[0]='\033';b[1]=0;}
static int cancelmenu(winid w,int how,menu_item **p){(void)w;(void)how;*p=NULL;return 0;}
static void headless(void) {
 windowprocs.win_putstr=quietstr;windowprocs.win_raw_print=quietraw;windowprocs.win_raw_print_bold=quietraw;
 windowprocs.win_clear_nhwindow=quietwin;windowprocs.win_display_nhwindow=quietdisplay;
 windowprocs.win_curs=quietcurs;windowprocs.win_print_glyph=quietglyph;
 windowprocs.win_mark_synch=quiet;windowprocs.win_wait_synch=quiet;windowprocs.win_update_inventory=quiet;
 windowprocs.win_nhgetch=cancelkey;windowprocs.win_yn_function=cancelyn;windowprocs.win_getlin=cancelline;
 windowprocs.win_select_menu=cancelmenu;
 flags.pickup=FALSE;iflags.debug_fuzzer=TRUE;
}
struct trial_input {int x,y;};
static struct monst *spawn_hound(int x,int y) {
 struct monst *m=makemon(&mons[PM_JACKAL],x,y,MM_NOGROUP|MM_NOWAIT|NO_MINVENT);
 if(m) {setmangry(m);m=christen_monst(m,"echo hound");}
 return m;
}
static void trial(void *arg,struct chaos_shadow_report *r) {
 struct trial_input *a=arg;struct monst *m;int i,j,before,ox,oy,dx,dy,bx,by,best,score;
 headless();m=spawn_hound(a->x,a->y);
 if(!m || m->mtyp!=PM_JACKAL || m->mtame || m->mpeaceful)return;
 u.haunt.active=1;u.haunt.target=m->m_id;u.haunt.until=moves+65;
 script_error=blocked_move=0;
 for(i=0;i<64;++i) {
  /* Bounded evasive bot: one legal player step, one designated-monster action.
   * This is NOT a full turn-loop or a whole-dungeon safety proof. */
  bx=u.ux;by=u.uy;best=-1;
  for(j=0;j<8;++j) {
   static const int xs[8]={1,1,0,-1,-1,-1,0,1},ys[8]={0,1,1,1,0,-1,-1,-1};
   dx=xs[(j+i)%8];dy=ys[(j+i)%8];
   if(bot_square(u.ux,u.uy,u.ux+dx,u.uy+dy) && !m_at(u.ux+dx,u.uy+dy) &&
      goodpos(u.ux+dx,u.uy+dy,&youmonst,0)) {
    score=dist2(u.ux+dx,u.uy+dy,m->mx,m->my);
    if(score>best){best=score;bx=u.ux+dx;by=u.uy+dy;}
   }
  }
  if(bx!=u.ux || by!=u.uy){u.dx=bx-u.ux;u.dy=by-u.uy;(void)domove();}
  ++moves;++monstermoves;remember_position();
  before=u.uhp;ox=m->mx;oy=m->my;
  (void)m_move(m,0);
  if(m->mx!=ox || m->my!=oy)++r->moved;
  if(distmin(u.ux,u.uy,m->mx,m->my)<=1){++r->contacts;(void)mattacku(m);}
  if(before-u.uhp>r->max_damage)r->max_damage=before-u.uhp;
  ++r->steps;r->blocked=blocked_move;r->script_errors=script_error;
  if(script_error)break;
  if(i>8 && distmin(u.ux,u.uy,m->mx,m->my)>=3)r->escaped=1;
 }
 r->ok=(r->steps==64 && r->moved>0 && r->escaped && !r->script_errors && r->max_damage<=4 && !r->died);
}
static int private_file(int dir,const char *name,int flags) {
 struct stat st;int fd=openat(dir,name,flags|O_NOFOLLOW|O_NONBLOCK,0600);
 if(fd<0)return -1;
 if(fstat(fd,&st) || !S_ISREG(st.st_mode) || st.st_uid!=getuid() || st.st_nlink!=1 || (st.st_mode&077)) {
  close(fd);return -1;
 }
 return fd;
}
static void recollect(void) {
 struct chaos_haunt_state *h=&u.haunt;int woke=h->was_asleep && !u.usleep;
 const char *disabled=getenv("NYARLATHACK_ECHOES");
 h->was_asleep=!!u.usleep;
 if(h->echo_pending && !h->echo_delivered && multi>=0 && (woke || u.usanity<=60 || u.uinsight>0) &&
    windowprocs.name && !strcmp(windowprocs.name,"tty")) {
  static const char *const echoes[]={"",
   "You recall footsteps on a path you never took.",
   "Something in your dream refuses to take shape.",
   "For a moment, you remember dying here."};
  if(!disabled || strcmp(disabled,"0"))tty_chaos_echo(echoes[h->echo_pending]);
  h->echo_delivered=1;
 }
}
/* #201: the starting pet killed most hounds before the player saw them (the
 * pet usually attacks first). A spawn square must be more than
 * CHAOS_HAUNT_PET_CLEARANCE squares from every pet on the level; a steed is
 * under the player and is not counted. When no square qualifies the tick
 * returns before the trial is spent, exactly as for a room with no square 3
 * away, so a later turn retries once the pet has wandered off. No RNG, no new
 * state; the shadow trial and live play share this one placement. */
#define CHAOS_HAUNT_PET_CLEARANCE 4
static boolean near_pet(int x,int y) {
 struct monst *m;
 for(m=fmon;m;m=m->nmon)
  if(!DEADMONSTER(m) && m->mtame && m!=u.usteed && distmin(m->mx,m->my,x,y)<=CHAOS_HAUNT_PET_CLEARANCE)return TRUE;
 return FALSE;
}
/* Slice 5a: a model-authored candidate is published while the game runs, so
 * the engine's first look at haunting.lua must be a point a replay can find
 * again. A "window" is one (turn, next event seq) pair. The engine looks for
 * the candidate at most once per window: once a look in a window has found
 * nothing, later ticks of that window treat it as absent. Both looks (the
 * budget refusal and the read) go through here, so the window of the first
 * haunting event that concerns the candidate (budget, pre_admitted,
 * rejected, shadow_failed or source_rejected) names the first tick that saw
 * it. A candidate installed before play (footsteps.lua) is seen at the first
 * look, exactly as before. Not saved: a restore's session event starts a new
 * window. No RNG. */
static long empty_turn=-1,empty_seq=-1;
/* Replay binding (like curio-safe): haunting-due holds "<turn> <seq>", the
 * recorded window of that first event. 1: the window has come (at or after
 * it); 0: not yet, the candidate counts as absent; -1: invalid binding.
 * Absent means live play: 1. "At or after", not "exactly": when the first
 * look logged "budget", the read itself comes in a later window. A faithful
 * replay first looks exactly in the recorded window; the host checks that
 * after the game (chaos/hound_director.py verify_replay). */
static int haunt_due(int dir) {
 char buf[32];ssize_t n;long v[2]={0,0};int fd,i,k=0,digits=0;struct stat st;
 fd=openat(dir,"haunting-due",O_RDONLY|O_NOFOLLOW|O_NONBLOCK);
 if(fd<0)return errno==ENOENT?1:-1;
 if(fstat(fd,&st) || !S_ISREG(st.st_mode) || st.st_uid!=getuid() || st.st_nlink!=1 || (st.st_mode&077)){close(fd);return -1;}
 n=read(fd,buf,sizeof buf);close(fd);
 if(n<3 || n>=(ssize_t)sizeof buf)return -1;
 if(buf[n-1]=='\n')--n;
 for(i=0;i<n;++i) {
  if(buf[i]==' ' && k==0 && digits){k=1;digits=0;continue;}
  if(buf[i]<'0' || buf[i]>'9' || digits>=10 || (digits && v[k]==0))return -1;
  v[k]=v[k]*10+(buf[i]-'0');++digits;
 }
 if(k!=1 || !digits || v[0]<1 || v[1]<1 || v[1]>CHAOS_MAX_COUNTER)return -1;
 return moves>v[0] || (moves==v[0] && u.chaos.seq+1>=v[1]);
}
/* 1: look at the candidate now; 0: absent for this window; -1: bad binding. */
static int candidate_look(int dir) {
 struct stat st;int due;
 if(moves==empty_turn && u.chaos.seq==empty_seq)return 0;
 due=haunt_due(dir);
 if(due<0)return -1;
 if(due && !fstatat(dir,"haunting.lua",&st,AT_SYMLINK_NOFOLLOW))return 1;
 empty_turn=moves;empty_seq=u.chaos.seq;return 0;
}
/* #201: the hunt also ends when the admitted hound dies (in practice the
 * player's pet, or the player, kills it). Called from the engine's own death
 * path (mondead, after life-saving is ruled out), so the event carries the
 * turn of the death the player saw. Logs only; no RNG, nothing new saved:
 * the one existing active flag ends the hunt, as expiry does. A game whose
 * hound never dies logs nothing new. The shadow trial's child logs nothing. */
void chaos_haunt_died(struct monst *m) {
 chaos_understudy_died(m);
 if(!u.haunt.active || m->m_id!=u.haunt.target || chaos_shadow_active())return;
 u.haunt.active=0;chaos_event("haunting","result","killed");
}
void chaos_haunt_tick(int dir) {
 struct chaos_haunt_state *h=&u.haunt;int i,x,y,fd,found=0,back=0,look;ssize_t n;
 struct trial_input where={0,0};struct chaos_shadow_report report;char receipt[512];
 if(chaos_shadow_active())return;
 /* Food and music can make a friend before a bargain is struck. */
 if (h->active && h->dnum==u.uz.dnum && h->dlevel==u.uz.dlevel) {
  struct monst *m;
  for(m=fmon;m;m=m->nmon)
   if(m->m_id==h->target && m->mtame && !DEADMONSTER(m) && canseemon(m) && !Hallucination) {
    h->active=0;
    chaos_event("haunting","result","befriended");
    break;
   }
 }
 /* Admitted behavior and its lifecycle must not depend on transport health. */
 if(h->active && (moves>=h->until || h->dnum!=u.uz.dnum || h->dlevel!=u.uz.dlevel)) {
  /* #165: the lifecycle end is logged; the event carries no game state. */
  h->active=0;chaos_event("haunting","result","expired");
 }
 /* Inventory, cancelled questions and other instant actions do not
  * leave footprints. In particular, declining the toll must not use up
  * the slot for the next actual step on this same turn. */
 if(h->last_turn!=moves && !(h->active && (flags.move & (MOVE_CANCELLED|MOVE_INSTANT))
     && h->count && h->history[h->count-1].x==u.ux
     && h->history[h->count-1].y==u.uy)) {
  if(h->dnum!=u.uz.dnum || h->dlevel!=u.uz.dlevel)h->count=0;
  if(h->count && (h->history[h->count-1].x!=u.ux || h->history[h->count-1].y!=u.uy))
   for(i=0;i<h->count-1;++i)if(h->history[i].x==u.ux && h->history[i].y==u.uy)back=1;
  h->dnum=u.uz.dnum;h->dlevel=u.uz.dlevel;h->last_turn=moves;
  remember_position();
  if(back){h->backtracks=1;chaos_event("backtrack","result","");}
 }
 recollect();
 if(dir<0 || h->checked || !h->backtracks || h->count<4 || !chaos_state_valid(&u.chaos) || multi<0)return;
 if(chaos_budget(&u.chaos,u.usanity)<CHAOS_COST_HAUNT) {
  /* #165 first come, first served: another spender got the budget first.
   * Log the existing reason once per session, only for an installed
   * candidate; nothing is consumed, so a later budget may still admit it. */
  if(!budget_logged && candidate_look(dir)==1) {
   budget_logged=1;chaos_event("haunting","result","budget");
  }
  return;
 }
 for(y=u.uy-5;y<=u.uy+5&&!found;++y)for(x=u.ux-5;x<=u.ux+5;++x)
  if(simple_floor(x,y) && cansee(x,y) && !m_at(x,y) && distmin(x,y,u.ux,u.uy)>=3 &&
     !near_pet(x,y) && goodpos(x,y,NULL,0)){where.x=x;where.y=y;found=1;break;}
 if(!found)return;
 look=candidate_look(dir);
 if(look<0){h->checked=1;chaos_event("haunting","result","source_rejected");return;}
 if(!look)return;
 fd=private_file(dir,"haunting.lua",O_RDONLY);if(fd<0)return;
 n=read(fd,h->source,CHAOS_LUA_SOURCE+1);close(fd);
 if(n<1 || n>CHAOS_LUA_SOURCE || memchr(h->source,0,n)){
  memset(h->source,0,sizeof h->source);h->source_len=0;h->checked=1;
  chaos_event("haunting","result","source_rejected");return;
 }
 h->source[n]=0;h->source_len=(int)n;h->checked=1;
 fd=private_file(dir,"haunting-used.lua",O_WRONLY|O_CREAT|O_EXCL);
 if(fd<0)return;
 if(write(fd,h->source,n)!=n || fsync(fd)){close(fd);return;}close(fd);
 if(!chaos_shadow_run(trial,&where,&report)){chaos_event("haunting","result","shadow_failed");return;}
 snprintf(receipt,sizeof receipt,"{\"accepted\":%d,\"sandboxed\":%d,\"steps\":%d,\"moved\":%d,\"blocked\":%d,\"contacts\":%d,\"died\":%d,\"script_errors\":%d,\"escaped\":%d,\"max_damage\":%d}\n",
  report.ok,report.sandboxed,report.steps,report.moved,report.blocked,report.contacts,report.died,report.script_errors,report.escaped,report.max_damage);
 fd=private_file(dir,"dreamlands.json",O_WRONLY|O_CREAT|O_EXCL);
 if(fd<0)return;
 n=strlen(receipt);if(write(fd,receipt,n)!=n || fsync(fd)){close(fd);return;}close(fd);
 if(report.steps || report.died || report.script_errors)h->echo_pending=report.died?3:report.script_errors?2:1;
 if(report.ok) {
  struct monst *m;struct chaos_state charged;
  if(!chaos_event_checked("haunting","result","pre_admitted"))return;
  charged=u.chaos;
  if(chaos_spend_non_effect(&charged,u.usanity,CHAOS_SPEND_HAUNT)!=CHAOS_OK)return;
  /* Travel and runs would otherwise carry on past the warning, and the hound
   * could come and go before the player's next look at the map. */
  nomul(0,NULL);
  pline("Something has learned the rhythm of your footsteps.");
  m=spawn_hound(where.x,where.y);
  /* Native spawn may emit events; never restore the whole staged state.
   * A failed spawn discards its debit, without refunding or retrying. */
  if(m){
   h->target=m->m_id;h->active=1;h->until=moves+60;
   chaos_commit_charge(&u.chaos,&charged);
   chaos_event("haunting","result","accepted");
   if (visible_hound())
    pline("Echo hound! While you see it, #chat with yourself to bargain.");
  }
  else chaos_event("haunting","result","spawn_failed");
 } else chaos_event("haunting","result","rejected");
 recollect();
}
