/* NyarlatHack, NetHack General Public License. Input requests, 2026-12-12.
 * Only the tty tile stream reports this metadata. No hidden game state. */
#ifndef TTY_INPUT_H
#define TTY_INPUT_H
enum tty_request {
    TTY_KEY, TTY_COMMAND, TTY_DIRECTION, TTY_TARGET, TTY_EXTENDED,
    TTY_LINE, TTY_QUESTION, TTY_PAGE, TTY_PICK, TTY_MULTI, TTY_MORE
};
#if defined(CHAOS) && defined(TTY_GRAPHICS)
extern int tty_request_kind, tty_request_arg;
#define TTY_REQUEST(kind, arg) do { tty_request_kind = (kind); tty_request_arg = (arg); } while (0)
#else
#define TTY_REQUEST(kind, arg) ((void)0)
#endif
#endif
