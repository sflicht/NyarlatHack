/* NGPL. The only words a model may put in the Understudy's mouth. */
#include "chaos_script.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

#define GOOD "act 2 cue 3 manner 1\n" LINES
#define LINES "One.\nTwo.\nThree.\nFour.\nFive.\nSix.\nleft a kitten behind.\n"

static int takes(const char *raw)
{
    struct chaos_script s;
    memset(&s, 7, sizeof s);
    if (!chaos_script_parse(raw, strlen(raw), &s)) {
        assert(s.act == 0x07070707);  /* untouched on refusal */
        return 0;
    }
    assert(chaos_script_valid(&s));
    return 1;
}

int main(void)
{
    static const char *const bad[] = {
        "", "\n", "act 2 cue 3 manner 1", "act 2 cue 3 manner 1\n",
        "act 0 cue 3 manner 1\n" LINES, "act 4 cue 3 manner 1\n" LINES,
        "act 2 cue 6 manner 1\n" LINES, "act 2 cue 3 manner 4\n" LINES,
        "act 2 cue 3 manner -\n" LINES, "Act 2 cue 3 manner 1\n" LINES,
        "act 2 cue 3 manner 1 \n" LINES, "act 2 cue 3 manner 1\r\n" LINES,
        GOOD "Eight.\n", GOOD "\n", GOOD " ",
        "act 2 cue 3 manner 1\nOne.\nTwo.\nThree.\nFour.\nFive.\nSix.\n-",
        "act 2 cue 3 manner 1\nOne.\n\nThree.\nFour.\nFive.\nSix.\n-\n",
        "act 2 cue 3 manner 1\n One.\nTwo.\nThree.\nFour.\nFive.\nSix.\n-\n",
        "act 2 cue 3 manner 1\nOne. \nTwo.\nThree.\nFour.\nFive.\nSix.\n-\n",
        "act 2 cue 3 manner 1\nOne.\nTwo.\nThree.\nFour.\nFive.\n--More--\n-\n",
        "act 2 cue 3 manner 1\nOne.\nTwo.\nThree.\nFour.\nFive.\nSix.\n", /* about nothing says so */
        "act 2 cue 3 manner 1\nOne.\nTwo.\nThree.\nFour.\nFive.\nSix.\n\n",
        "act 2 cue 3 manner 1\nOne.\nTwo.\nThree.\nFour.\nFive.\nSix.\nsaid \"hi\"\n",
        "act 2 cue 3 manner 1\nSay \"hi\".\nTwo.\nThree.\nFour.\nFive.\nSix.\n-\n",
        "act 2 cue 3 manner 1\nPay? [yn]\nTwo.\nThree.\nFour.\nFive.\nSix.\n-\n",
        "act 2 cue 3 manner 1\n%s%n\nTwo.\nThree.\nFour.\nFive.\nSix.\n-\n",
        "act 2 cue 3 manner 1\nOne\033[2J\nTwo.\nThree.\nFour.\nFive.\nSix.\n-\n",
        "act 2 cue 3 manner 1\nCaf\303\251.\nTwo.\nThree.\nFour.\nFive.\nSix.\n-\n",
    };
    char raw[CHAOS_SCRIPT_BYTES + 200];
    struct chaos_script s;
    size_t i, n;
    assert(chaos_script_parse(GOOD, sizeof GOOD - 1, &s));
    assert(s.act == 2 && s.cue == CHAOS_CUE_REST && s.manner == CHAOS_STALK);
    assert(!strcmp(s.line[CHAOS_SAYS_CALL], "One.") && !strcmp(s.line[CHAOS_SAYS_WINS], "Six."));
    assert(!strcmp(s.about, "left a kitten behind."));
    for (i = 0; i < sizeof bad / sizeof *bad; ++i) assert(!takes(bad[i]));
    assert(!chaos_script_parse(GOOD "\0", sizeof GOOD, &s));
    for (n = CHAOS_SCRIPT_LINE - 1; n <= CHAOS_SCRIPT_LINE; ++n) {
        memset(raw, 'a', sizeof raw);
        i = (size_t)sprintf(raw, "act 1 cue 0 manner 0\n");
        raw[i] = 'a';
        strcpy(raw + i + n, "\nTwo.\nThree.\nFour.\nFive.\nSix.\n-\n");
        assert(takes(raw) == (n < CHAOS_SCRIPT_LINE));
    }
    assert(chaos_script_parse(raw, 0, &s) == 0);
    strcpy(raw, "act 1 cue 0 manner 0\nOne.\nTwo.\nThree.\nFour.\nFive.\nSix.\n-\n");
    assert(chaos_script_parse(raw, strlen(raw), &s) && !*s.about);
    /* A save may hold no script, or a whole one. */
    memset(&s, 0, sizeof s);
    assert(chaos_script_valid(&s));
    s.act = 1;
    assert(!chaos_script_valid(&s));
    puts("ok");
    return 0;
}
