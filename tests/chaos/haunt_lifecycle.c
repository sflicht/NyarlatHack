/* NGPL: actual linked-engine lifecycle with absent or failed transport. */
#define _GNU_SOURCE
#include "hack.h"
#include "chaos.h"
#include "chaos_haunt.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
#include "chaos_shadow.h"
#include "chaos_next_use.h"
#include "chaos_next_use_safe.h"
#include "native_rng.h"
#include <fcntl.h>
#include <errno.h>
#include <stdarg.h>

/* Caller-accounting isolation: trial outcomes/faults are controlled, not
 * evidence of real shadow acceptance. Successful parent creation is native. */
extern int n_dgns;
static const char *mode;
static int spends, spawns, warnings, trials, initial_spent, used_fd=-1, report_fd=-1;
static int ismode(const char *s) { return mode && !strcmp(mode,s); }
int __real_chaos_spend_non_effect(struct chaos_state *,int,int) __attribute__((weak));
int __wrap_chaos_spend_non_effect(struct chaos_state *s,int sanity,int who) {
 assert(s!=&u.chaos && who==CHAOS_SPEND_HAUNT); ++spends;
 assert(__real_chaos_spend_non_effect);
 return __real_chaos_spend_non_effect(s,sanity,who);
}
static void unchanged(struct chaos_state before) {
 before.seq=u.chaos.seq;
 assert(!memcmp(&before,&u.chaos,sizeof before));
}
/* pline is intentionally quiet, but must never conceal engine diagnostics.
 * Keep the real paniclog evidence, then fail even if logging itself failed. */
void __real_paniclog(const char *,const char *);
void __wrap_paniclog(const char *type,const char *reason) {
 __real_paniclog(type,reason);
 fprintf(stderr,"unexpected engine diagnostic: %s: %s\n",type,reason);
 fflush(stdout);fflush(stderr);exit(86);
}
void __wrap_pline(const char *fmt,...) {
 struct chaos_state before=u.chaos;
 if(mode && strstr(fmt,"learned the rhythm")) {
  ++warnings; assert(u.chaos.spent==initial_spent);
  if(ismode("hooks")) chaos_event("read","attempt","");
 }
 unchanged(before);
}
struct monst *__real_makemon(struct permonst *,int,int,int);
struct monst *__wrap_makemon(struct permonst *p,int x,int y,int fl) {
 struct chaos_state before=u.chaos; struct monst *m;
 ++spawns; assert(u.chaos.spent==initial_spent);
 if(ismode("spawnfail")) return NULL;
 m=__real_makemon(p,x,y,fl);
 unchanged(before);
 if(ismode("hooks")) chaos_event("read","attempt","");
 return m;
}
int __wrap_chaos_shadow_run(void (*fn)(void *,struct chaos_shadow_report *),void *arg,struct chaos_shadow_report *r) {
 (void)fn;(void)arg;++trials;memset(r,0,sizeof *r);
 r->ok=!ismode("rejected");r->steps=64;r->moved=1;r->escaped=1;
 return !ismode("trialfail");
}
int __real_openat(int,const char *,int,...);
int __wrap_openat(int dir,const char *name,int fl,...) {
 int fd;
 if((ismode("usedfail") && !strcmp(name,"haunting-used.lua")) ||
    (ismode("reportfail") && !strcmp(name,"dreamlands.json"))) {errno=EIO;return -1;}
 fd=(fl&O_CREAT)?__real_openat(dir,name,fl,0600):__real_openat(dir,name,fl);
 if(!strcmp(name,"haunting-used.lua"))used_fd=fd;
 if(!strcmp(name,"dreamlands.json"))report_fd=fd;
 return fd;
}
int __real_close(int);
int __wrap_close(int fd) {
 if(fd==used_fd)used_fd=-1;if(fd==report_fd)report_fd=-1;
 return __real_close(fd);
}
ssize_t __real_write(int,const void *,size_t);
ssize_t __wrap_write(int fd,const void *buf,size_t n) {
 if((ismode("usedwrite") && fd==used_fd) || (ismode("reportwrite") && fd==report_fd) ||
    (ismode("prefail") && memmem(buf,n,"pre_admitted",12)) ||
    (ismode("finalfail") && memmem(buf,n,"\"detail\":\"accepted\"",19))) {errno=EIO;return -1;}
 return __real_write(fd,buf,n);
}
static void quietglyph(winid w,XCHAR_P x,XCHAR_P y,int g) {(void)w;(void)x;(void)y;(void)g;}
static int admission(const char *which, int prefixed) {
 int x,y,dir,reach,success,count,next;long seq;struct chaos_state before;
 static char visible[ROWNO][COLNO],*rows[ROWNO];
 mode=which;test_rng_control();id_permonst();init_objects();init_gods();
 memset(&u,0,sizeof u);urace=races[str2race("human")];urole=roles[str2role("Wizard")];
 u.umonnum=u.umonster=PM_HUMAN;youmonst.data=&mons[PM_HUMAN];
 u.usanity=100;u.ux=10;u.uy=10;u.ulevel=1;u.uhp=u.uhpmax=20;
 /* Keep native creation out of the otherwise zero-initialized quest. */
 n_dgns=2;dungeons[1].depth_start=1;dungeons[1].num_dunlevs=20;
 u.uz.dnum=1;u.uz.dlevel=1;moves=10;flags.ident=1;
 windowprocs.win_print_glyph=quietglyph;
 for(y=0;y<ROWNO;++y){rows[y]=visible[y];for(x=1;x<COLNO;++x){levl[x][y].typ=ROOM;visible[y][x]=IN_SIGHT|COULD_SEE;}}
 viz_array=rows;chaos_state_init(&u.chaos);u.chaos.safe=1;
 initial_spent=ismode("budget")?1:0;u.chaos.spent=initial_spent;
 if(prefixed) {
  /* Real typed core admission at turn zero; no UI, journal, or RNG claim.
   * Both arms have safe=1 and the same mechanical starting capacity. */
  struct chaos_request ambient={1,1,CHAOS_AMBIENT,1,0,1,1};
  int draw=test_rng_begin();
  assert(chaos_admit(&u.chaos,&ambient,0,100,1)==CHAOS_OK);
  assert(u.chaos.spent==initial_spent && !u.chaos.reserved);
  test_rng_unchanged(draw);
 }
 chaos_start();
 if(ismode("invalid"))u.chaos.reserved=1;
 u.haunt.count=4;u.haunt.backtracks=1;u.haunt.last_turn=moves;
 u.haunt.dnum=1;u.haunt.dlevel=1;
 for(x=0;x<4;++x){u.haunt.history[x].x=10;u.haunt.history[x].y=10;}
 dir=open(getenv("NYARLATHACK_RUN_DIR"),O_RDONLY|O_DIRECTORY);assert(dir>=0);
 /* The player is mid-travel, as after a tap-and-hold in the browser. */
 flags.mv=1;flags.run=8;flags.travel=iflags.travel1=1;multi=20;
 before=u.chaos;test_rng_reset();chaos_haunt_tick(dir);
 count=reseed_count;next=rn2(100000);
 reach=ismode("valid")||ismode("hooks")||ismode("spawnfail")||ismode("finalfail");
 success=reach&&!ismode("spawnfail");
 assert(spawns==reach && warnings==reach);
#ifndef HAUNT_BASELINE
 /* The warning stops them where they can see the hound; nothing else does. */
 assert(multi==(reach?0:20) && flags.run==(reach?0:8));
 assert(flags.mv==!reach && flags.travel==!reach && iflags.travel1==!reach);
#endif
 assert(trials==!(ismode("budget")||ismode("invalid")||ismode("source")||ismode("absent")||ismode("usedfail")||ismode("usedwrite")));
#ifndef HAUNT_BASELINE
 assert(spends==reach);
#endif
 assert(u.chaos.spent==initial_spent+2*success);
 assert(u.chaos.cosmetic_seen==prefixed && u.chaos.cosmetic_last_turn==0);
 assert(u.chaos.last_id==prefixed && u.chaos.safe==1);
 assert(u.haunt.active==success);
 if(success)assert(u.haunt.target && u.haunt.until==moves+60);
 before.spent=u.chaos.spent;unchanged(before);
 seq=u.chaos.seq;chaos_haunt_tick(dir);
 assert(u.chaos.spent==initial_spent+2*success && spawns==reach);
 assert(u.chaos.seq==seq);
 before.spent=u.chaos.spent;unchanged(before);
 printf("mode=%s spent=%d spawns=%d trials=%d rng_count=%d next_draw=%d seq=%ld\n",mode,u.chaos.spent,spawns,trials,count,next,seq);
 close(dir);return 0;
}
/* Use the actual admitted jackal, with a scripted answer at the window port. */
static int questions;
static char reply(const char *query,const char *choices,CHAR_P def) {
 assert(query && *query && choices && strchr(choices,'y') && def=='n');
 assert(strstr(query,questions && ismode("sign-real")?"Elder Sign":
                     questions && ismode("trail")?"free":"2 Sanity"));
 return ++questions==1?'n':'y';
}
static int parley(const char *which) {
 struct chaos_haunt_state *h=&u.haunt,before;
 struct monst *m,*pet;
 int draw,sanity;
 admission("valid",0);mode=which;
 ABASE(A_CON)=10;u.uhprolled=u.uhpmax; /* change_usanity recalculates HP. */
 m=fmon;assert(m && chaos_haunt_is_hound(m));m->msleeping=0;
 pet=__real_makemon(&mons[PM_LITTLE_DOG],u.ux-1,u.uy,MM_NOGROUP|MM_NOWAIT|NO_MINVENT|MM_EDOG);
 assert(pet);initedog(pet);
 windowprocs.win_yn_function=reply;
 before=*h;draw=test_rng_begin();
 ABASE(A_CHA)=3;assert(chaos_haunt_parley(NULL)==MOVE_CANCELLED);ABASE(A_CHA)=12;
 u.usanity=51;assert(chaos_haunt_parley(NULL)==MOVE_CANCELLED && u.usanity==51);u.usanity=100;
 assert(chaos_haunt_parley(pet)==-1 && chaos_haunt_parley(m)==-1); /* hound too far */
 h->active=0;assert(chaos_haunt_parley(NULL)==-1);h->active=1;
 h->until=moves;assert(chaos_haunt_parley(NULL)==-1);h->until=before.until;
 ++u.uz.dlevel;assert(chaos_haunt_parley(NULL)==-1);--u.uz.dlevel;
 HHallucination=1;assert(chaos_haunt_parley(NULL)==-1);HHallucination=0;
 Blinded=1;assert(chaos_haunt_parley(NULL)==-1);Blinded=0;
 u.uswallow=1;assert(chaos_haunt_parley(NULL)==-1);u.uswallow=0;
 m->mcanmove=0;assert(chaos_haunt_parley(NULL)==-1);m->mcanmove=1;
 m->msleeping=1;assert(chaos_haunt_parley(NULL)==-1);m->msleeping=0;
 m->mpeaceful=1;assert(chaos_haunt_parley(NULL)==-1);m->mpeaceful=0;
 viz_array[m->my][m->mx]=0;assert(chaos_haunt_parley(NULL)==-1);
 viz_array[m->my][m->mx]=IN_SIGHT|COULD_SEE;
 assert(!questions && chaos_haunt_parley(NULL)==MOVE_CANCELLED);
 assert(questions==1 && !memcmp(&before,h,sizeof before));
 assert(u.usanity==100 && chaos_haunt_is_hound(m));
 test_rng_unchanged(draw);

 /* Mirror the command loop: step, record, advance time, ask.
  * A refused offer and inventory do not advance time or replace a step. */
 if (ismode("trail")) {
  ++moves;
  flags.move=MOVE_CANCELLED;
  chaos_haunt_tick(-1);
  assert(h->last_turn==moves-1);
  flags.move=MOVE_STANDARD;
  ++u.uy;
  chaos_haunt_tick(-1);
  ++moves;
  flags.move=MOVE_INSTANT;
  chaos_haunt_tick(-1);
  assert(h->last_turn==moves-1);
  flags.move=MOVE_STANDARD;
  --u.uy;
  chaos_haunt_tick(-1);
  ++moves;
 } else {
 /* A return on the first turn still borrows a pre-hunt footprint. */
 if(ismode("early"))h->history[h->count-1].x++;
 else {++moves;chaos_haunt_tick(-1);}
 ++moves;chaos_haunt_tick(-1);
 }
 if(!strncmp(which,"sign-",5)) {
  struct engr *ep;
  make_engr_at(u.ux,u.uy,"",moves+ismode("sign-future"),DUST);
  ep=engr_at(u.ux,u.uy);assert(ep);
  ep->ward_type=DUST;ep->halu_ward=ismode("sign-false");
  ep->ward_id=ep->halu_ward?CERULEAN_SIGN:ELDER_SIGN;
  ep->complete_wards=!ismode("sign-partial");
 }
 remove_monster(m->mx,m->my);place_monster(m,u.ux+1,u.uy);
 if(ismode("floor"))u.usanity=52;
 if(ismode("trail"))u.usanity=51; /* A free pact is still possible below the cutoff. */
 if(ismode("ordinary")) {
  assert(tamedog(m,NULL) && chaos_haunt_parley(NULL)==-1);
  chaos_haunt_tick(-1);
 } else assert(chaos_haunt_parley(ismode("trail")?m:NULL)==MOVE_STANDARD);
 assert(!h->active && h->checked && m->mtame && m->mpeaceful && get_mx(m,MX_EDOG));
 sanity=u.usanity;
 ++moves;chaos_haunt_tick(-1);
 assert(chaos_haunt_parley(NULL)==-1 && chaos_haunt_parley(m)==-1);
 assert(questions==(ismode("ordinary")?1:2));
 assert(u.usanity==sanity && u.chaos.spent==2 && pet->mtame);
 printf("parley sanity=%d\n",sanity);
 return 0;
}
/* #165 recorded rule: first come, first served, no reservation. The real
 * haunt tick and the real production next-use safe-point admission share
 * u.chaos; whichever is admitted first spends it and the other fails closed
 * with the logged `budget` reason. Trial outcome is controlled, as above. */
static int fcfs_telegraphs;
static int fcfs_warn(void *opaque,const char *text) {(void)opaque;if(!text||!text[0])return 0;++fcfs_telegraphs;return 1;}
/* #196 (C3): this map holds no monsters, so the engine's own companion check
 * would refuse the W program for no_companion_in_view before budget is ever
 * compared. The subject here is budget contention, so a companion is in view. */
static int fcfs_companion(void *opaque) {(void)opaque;return 1;}
static int fcfs(const char *order) {
 int x,y,dir,haunt_first=!strcmp(order,"haunt-first");
 static char visible[ROWNO][COLNO],*rows[ROWNO];
 struct chaos_next_use_origin_ref origin;struct chaos_next_use_safe_result res;
 const char *run=getenv("FCFS_RUN_HEX");
 mode="valid";test_rng_control();id_permonst();init_objects();init_gods();
 memset(&u,0,sizeof u);urace=races[str2race("human")];urole=roles[str2role("Wizard")];
 u.umonnum=u.umonster=PM_HUMAN;youmonst.data=&mons[PM_HUMAN];
 u.usanity=100;u.ux=10;u.uy=10;u.ulevel=1;u.uhp=u.uhpmax=20;
 n_dgns=2;dungeons[1].depth_start=1;dungeons[1].num_dunlevs=20;
 u.uz.dnum=1;u.uz.dlevel=1;moves=monstermoves=10;flags.ident=1;
 windowprocs.win_print_glyph=quietglyph;
 for(y=0;y<ROWNO;++y){rows[y]=visible[y];for(x=1;x<COLNO;++x){levl[x][y].typ=ROOM;visible[y][x]=IN_SIGHT|COULD_SEE;}}
 viz_array=rows;chaos_state_init(&u.chaos);u.chaos.safe=1;initial_spent=0;
 chaos_start();
 u.haunt.count=4;u.haunt.backtracks=1;u.haunt.last_turn=moves;u.haunt.dnum=1;u.haunt.dlevel=1;
 for(x=0;x<4;++x){u.haunt.history[x].x=10;u.haunt.history[x].y=10;}
 dir=open(getenv("NYARLATHACK_RUN_DIR"),O_RDONLY|O_DIRECTORY);assert(dir>=0 && run && strlen(run)==64);
 /* The engine's own delivered W origin, exactly as next_use_bind_owned binds it. */
 chaos_next_use_safe_bind_logical(1750000001L);chaos_next_use_safe_bind_run(run);
 chaos_next_use_safe_bind_telegraph(fcfs_warn,NULL);
 /* "no-companion" leaves the engine's own check live on this empty map. */
 if(strcmp(order,"no-companion"))chaos_next_use_safe_bind_companion(fcfs_companion,NULL);
 memset(&origin,0,sizeof origin);strcpy(origin.fact,"ordinary_whistle");
 origin.family=CHAOS_NEXT_USE_FAMILY_W;origin.level_dnum=1;origin.level_dlevel=1;
 origin.move=10;origin.root=10;origin.notice_seq=11;origin.end_seq=12;memcpy(origin.run,run,65);
 chaos_next_use_safe_bind_origin(&origin,1);
 if(haunt_first) {
  chaos_haunt_tick(dir);assert(u.haunt.active && u.chaos.spent==2 && spawns==1);
  (void)chaos_next_use_on_safe(dir,1,u.usanity,&u.chaos,1,1);
  chaos_next_use_safe_last(&res);
  assert(res.loaded && res.rejected && !res.admitted && res.reasons==CHAOS_NEXT_USE_SAFE_BUDGET);
  assert(u.chaos.spent==2 && u.haunt.active);
 } else if(!strcmp(order,"no-companion")) {
  /* #196 (C3), production check: no companion on screen, so refused before
   * any charge or telegraph; the haunt then gets the budget as usual. */
  (void)chaos_next_use_on_safe(dir,1,u.usanity,&u.chaos,1,1);
  chaos_next_use_safe_last(&res);
  assert(res.loaded && res.rejected && !res.admitted
         && res.reasons==CHAOS_NEXT_USE_SAFE_NO_COMPANION);
  assert(u.chaos.spent==0 && fcfs_telegraphs==0);
 } else {
  (void)chaos_next_use_on_safe(dir,1,u.usanity,&u.chaos,1,1);
  chaos_next_use_safe_last(&res);
  assert(res.admitted && !res.rejected && u.chaos.spent==1);
  chaos_haunt_tick(dir);
  assert(!u.haunt.active && !u.haunt.checked && spawns==0 && trials==0 && spends==0);
  assert(u.chaos.spent==1);
  moves=11;chaos_haunt_tick(dir); /* logged once, never retried as a debit */
  assert(!u.haunt.active && spawns==0 && u.chaos.spent==1);
 }
 printf("order=%s spent=%d telegraphs=%d admitted=%d reasons=%d haunt_active=%d\n",
        order,u.chaos.spent,fcfs_telegraphs,res.admitted,res.reasons,u.haunt.active);
 close(dir);return 0;
}
int main(int argc,char **argv) {
 struct monst m;struct stat target,opened;int fd,closed=0;
 /* Every process runs in its own diagnostic directory; never use a game prefix. */
 fqn_prefix[TROUBLEPREFIX]="./";
 if(argc==2 && !strcmp(argv[1],"--diagnostic-impossible")) {
  impossible("haunt lifecycle diagnostic negative control: impossible");
  puts("diagnostic escaped");return 0;
 }
 if(argc==2 && !strcmp(argv[1],"--diagnostic-paniclog")) {
  paniclog("paniclog","haunt lifecycle diagnostic negative control: paniclog");
  puts("diagnostic escaped");return 0;
 }
 if((argc==3 || argc==4) && !strcmp(argv[1],"--admission")) {
  assert(argc==3 || !strcmp(argv[3],"--ambient-prefix"));
  return admission(argv[2],argc==4);
 }
 if(argc==3 && !strcmp(argv[1],"--fcfs"))return fcfs(argv[2]);
 if(argc==3 && !strcmp(argv[1],"--parley"))return parley(argv[2]);
 memset(&u,0,sizeof u);init_gods();
 urace.malenum=PM_HUMAN;urole.malenum=PM_WIZARD;
 u.umonnum=u.umonster=PM_HUMAN;youmonst.data=&mons[PM_HUMAN];
 u.usanity=80;u.ux=5;u.uy=5;u.ulevel=1;u.uhp=u.uhpmax=20;
 u.uz.dnum=0;u.uz.dlevel=1;moves=10;
 chaos_state_init(&u.chaos); /* state exists, as on restore */
 u.haunt.active=u.haunt.checked=1;u.haunt.target=42;
 u.haunt.until=80;u.haunt.last_turn=10;u.haunt.dnum=0;u.haunt.dlevel=1;
 u.haunt.count=1;u.haunt.history[0].x=5;u.haunt.history[0].y=5;u.haunt.state=7;
 strcpy(u.haunt.source,"return function(c) return {dx=0,dy=0,state=c.state+1} end");
 u.haunt.source_len=strlen(u.haunt.source);assert(chaos_haunt_valid(&u.haunt));
 chaos_start();
 if(argc==2) {
  assert(!stat(argv[1],&target));
  for(fd=3;fd<128;++fd)if(!fstat(fd,&opened) && target.st_dev==opened.st_dev && target.st_ino==opened.st_ino) {
   close(fd);++closed;
  }
  assert(closed==1); /* fault only this fixture's real event descriptor */
  assert(!chaos_event_checked("read","attempt",""));
 }
 memset(&m,0,sizeof m);m.m_id=42;m.mtyp=PM_JACKAL;m.data=&mons[PM_JACKAL];m.mx=4;m.my=5;
 u.ux=6;moves=11;chaos_observe();
 printf("last_turn=%ld history_x=%d player_x=%d\n",u.haunt.last_turn,u.haunt.history[u.haunt.count-1].x,u.ux);fflush(stdout);
 assert(u.haunt.last_turn==11 && u.haunt.history[u.haunt.count-1].x==6);
 assert(u.haunt.active && chaos_haunt_pick(&m,NULL,0)==-1 && u.haunt.state==8);
 u.uz.dlevel=2;moves=12;chaos_observe();assert(!u.haunt.active);
 u.uz.dlevel=1;moves=13;chaos_observe();
 assert(!u.haunt.active && chaos_haunt_pick(&m,NULL,0)==-2 && u.haunt.state==8);
 u.haunt.active=1;u.haunt.until=14;moves=14;chaos_observe();assert(!u.haunt.active);
 puts("history maintained; level expiry permanent; deadline maintained");
 return 0;
}
