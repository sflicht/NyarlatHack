/* NetHack General Public License. What the Chaos has seen the hero do: only
 * things the player saw too, in the words the game would use. */
#ifndef CHAOS_WITNESS_H
#define CHAOS_WITNESS_H
struct monst; struct obj;
struct chaos_witness_state {
    unsigned pet;            /* the companion it is watching, or 0 */
    int kind;                /* and what that is */
    int near;                /* the hero is close to death, and it was noted */
    int hunger;              /* the worst hunger noted since the last meal */
    int x, y, dnum, dlevel;  /* where the hero stood when it last looked */
    int places;              /* kinds of place noted on this floor */
};
#ifdef CHAOS
int chaos_witness_valid(const struct chaos_witness_state *);
void chaos_witness_tick(void);
void chaos_witness_killed(struct monst *);
void chaos_witness_died(struct monst *);
const char *chaos_witness_name(struct monst *);  /* as the hero knows it, or 0 */
void chaos_witness_robbed(const char *name);
void chaos_witness_leaving(void);
void chaos_witness_ended(int by_double);
void chaos_saw(const char *did, const struct obj *);
#else
#define chaos_saw(did, obj) ((void)0)
#endif
#endif
