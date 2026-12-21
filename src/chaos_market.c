/* NetHack General Public License. A dream is an invitation. Only a
 * confirmed purchase affects the hero. The usual timers own the boons,
 * including expiry, polymorph and save/restore. */
#include "hack.h"
#include "chaos.h"

/* Sam, 2026-12-15: "Cut the refund to 4". Two purchases cost 8 Sanity and
 * the child returns half, so the price sticks. Never refund above 100. */
#define CHILD_REFUND 4

static void receipt(const char *detail)
{
    chaos_event("apply", "result", detail);
}

void chaos_market(int stall)
{
    const char *scene, *question;
    char prompt[BUFSZ];
    long *timer = 0, duration = 0;
    int heal = 0;

    switch (stall) {
    case 1:
        scene = "A locksmith offers you an eye that fits every keyhole.";
        question = "for 180 turns of automatic searching?";
        timer = &HSearching;
        duration = 180;
        break;
    case 2:
        scene = "A bird seller whistles. Every cage answers, even the empty ones.";
        question = "to sense monsters for 40 turns?";
        timer = &HDetect_monsters;
        duration = 40;
        break;
    case 3:
        scene = "A surgeon unrolls a strip of skin. It bears your scars.";
        heal = Upolyd ? u.mhmax - u.mh : u.uhpmax - u.uhp;
        if (heal > 0) {
            if (heal > 20) heal = 20;
            question = "to heal up to 20 HP before any bonuses?";
        } else {
            timer = &HRegeneration;
            duration = 60;
            question = "for 60 turns of regeneration?";
        }
        break;
    case 4:
        scene = "A lamplighter trims the wick of your shadow.";
        question = "for 80 turns of faster energy recovery?";
        timer = &HEnergy_regeneration;
        duration = 80;
        break;
    case 5:
        scene = "A tailor takes your measure a pace to your left.";
        question = "for 50 turns of displacement?";
        timer = &HDisplaced;
        duration = 50;
        break;
    case 6:
        scene = "A cobbler is selling the steps you took twice.";
        question = "for 40 turns of speed?";
        timer = &HFast;
        duration = 40;
        break;
    case 7:
        scene = "The stalls are shuttered. A child holds out your voice.";
        question = "to alert the monsters on this floor?";
        break;
    default:
        return;
    }

    /* Match you_regen_hp and you_regen_pw. Incantifiers feed on magic,
     * and awake androids cannot use either regeneration timer. An
     * injured android can still buy the surgeon's immediate healing. */
    if ((timer == &HEnergy_regeneration && Race_if(PM_INCANTIFIER))
        || ((timer == &HRegeneration || timer == &HEnergy_regeneration)
            && uandroid && !u.usleep)
        || (stall == 7 ? u.usanity > 100 - CHILD_REFUND : u.usanity < 54)
        || (timer && (*timer & TIMEOUT) >= TIMEOUT - duration)) {
        pline("The stalls are closing. No price changes hands.");
        receipt("market:unavailable");
        return;
    }
    pline("%s", scene);
    /* The price means nothing without the purse. */
    if (stall == 7) Sprintf(prompt, "You have %d Sanity. Take back 4 %s", u.usanity, question);
    else Sprintf(prompt, "Pay 4 of your %d Sanity %s", u.usanity, question);
    if (yn_function(prompt, "yn", 'n') != 'y') {
        pline("You wake with your hands in your pockets.");
        receipt("market:declined");
        return;
    }
    if (stall == 7) {
        change_usanity(CHILD_REFUND, FALSE);
        pline("You hear your own voice calling out where you stand.");
        aggravate();
        receipt("market:collected");
    } else {
        change_usanity(-4, FALSE);
        if (timer) incr_itimeout(timer, duration);
        else healup(heal, 0, FALSE, FALSE);
        if (stall == 2) see_monsters();
        pline("The black sun sets. You wake with %d Sanity.", u.usanity);
        receipt("market:accepted");
    }
}
