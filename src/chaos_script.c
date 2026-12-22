/* NetHack General Public License. Read one act for the Understudy. Exact
 * grammar, no RNG, no allocation: a header line, one line of speech for each
 * moment, in the order of enum chaos_line, and what the act is about ("-" for
 * nothing). All of it is only ever printed inside quotation marks, as
 * something the Understudy says or wrote down. */
#define _POSIX_C_SOURCE 200809L
#include "chaos_script.h"
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

/* Printable, and nothing that could pass for the game's own voice: quotes
 * would close its speech, brackets and --More-- belong to prompts. */
static int speech(const char *s, size_t n)
{
    size_t i;
    if (!n || n >= CHAOS_SCRIPT_LINE || s[0] == ' ' || s[n - 1] == ' ') return 0;
    for (i = 0; i < n; ++i) {
        unsigned char c = (unsigned char)s[i];
        if (c < 32 || c > 126 || strchr("\"\\[]{}<>|%", c)) return 0;
        if (c == '-' && i && s[i - 1] == '-') return 0;
    }
    return 1;
}

int chaos_script_valid(const struct chaos_script *s)
{
    int i;
    if (!s->act) return 1;
    if (s->act < 1 || s->act > 3 || s->cue < 0 || s->cue >= CHAOS_CUES
        || s->manner < 0 || s->manner >= CHAOS_MANNERS) return 0;
    for (i = 0; i < CHAOS_LINES; ++i) {
        const char *end = memchr(s->line[i], 0, CHAOS_SCRIPT_LINE);
        if (!end || !speech(s->line[i], (size_t)(end - s->line[i]))) return 0;
    }
    {
        const char *end = memchr(s->about, 0, CHAOS_SCRIPT_LINE);
        return end && (end == s->about || speech(s->about, (size_t)(end - s->about)));
    }
}

int chaos_script_parse(const char *raw, size_t n, struct chaos_script *out)
{
    static const char head[] = "act 0 cue 0 manner 0";
    struct chaos_script s;
    size_t at = sizeof head - 1, end;
    int i;
    memset(&s, 0, sizeof s);
    if (n > CHAOS_SCRIPT_BYTES || n < sizeof head || memchr(raw, 0, n)) return 0;
    for (i = 0; i < (int)at; ++i)
        if (head[i] == '0' ? raw[i] < '0' || raw[i] > '9' : raw[i] != head[i]) return 0;
    s.act = raw[4] - '0';
    s.cue = raw[10] - '0';
    s.manner = raw[19] - '0';
    if (!s.act || raw[at++] != '\n') return 0;
    for (i = 0; i <= CHAOS_LINES; ++i, at = end + 1) {
        for (end = at; end < n && raw[end] != '\n'; ++end) {}
        if (end == n || !speech(raw + at, end - at)) return 0;
        if (i < CHAOS_LINES) memcpy(s.line[i], raw + at, end - at);
        else if (end - at > 1 || raw[at] != '-') memcpy(s.about, raw + at, end - at);
    }
    if (at != n || !chaos_script_valid(&s)) return 0;
    *out = s;
    return 1;
}

int chaos_script_read(int dir, int act, struct chaos_script *out, unsigned long *hash)
{
    char name[32], raw[CHAOS_SCRIPT_BYTES + 1];
    struct stat st;
    struct chaos_script s;
    size_t used = 0, i;
    ssize_t n;
    int fd;
    if (dir < 0 || act < 1 || act > 3) return 0;
    snprintf(name, sizeof name, "understudy-%d.txt", act);
    fd = openat(dir, name, O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC);
    if (fd < 0) return 0;
    if (fstat(fd, &st) || !S_ISREG(st.st_mode) || st.st_uid != getuid()
        || st.st_nlink != 1 || (st.st_mode & 077)) {
        close(fd);
        return 0;
    }
    while (used < sizeof raw && (n = read(fd, raw + used, sizeof raw - used)) > 0)
        used += (size_t)n;
    close(fd);
    if (!chaos_script_parse(raw, used, &s) || s.act != act) return 0;
    *hash = 2166136261UL;
    for (i = 0; i < used; ++i)
        *hash = ((*hash ^ (unsigned char)raw[i]) * 16777619UL) & 0xffffffffUL;
    *out = s;
    return 1;
}
