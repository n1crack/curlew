/* Runs the scripts of a request with QuickJS (src/js/quickjs, unchanged).
 *
 * A script gets no files, no network and no other programs: only the language, what prelude.js gives it, and three
 * checksums. When it asks for another request, curlew_js_run comes back and Curlew sends that request in the meantime.
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#ifdef _WIN32
#include <windows.h>
#undef __SIZEOF_INT128__ /* as in quickjs.c */
#else
#include <pthread.h>
#endif
#include "quickjs/quickjs.h"

#define STACK (1024 * 1024)
#define MEMORY ((size_t)512 * 1024 * 1024)
/* Seconds of work in one go; waiting for a request isn't work */
#define PATIENCE 5

typedef struct Run {
    JSRuntime *rt;
    JSContext *ctx;
    JSValue host;
    /* A promise that failed while nobody waited for it, and why */
    void *lost;
    JSValue reason;
    uint8_t seed[32];
    uint32_t drawn;
    double end;
    int late;
    /* What the next step is given */
    char *script, *text;
    size_t script_len, text_len;
    char *body;
    size_t body_len;
    char *out;
    size_t out_len;
    int started, returns;
} Run;

/* ---------------------------------------------------------------- checksums */

static uint32_t turn_right(uint32_t x, int n) { return x >> n | x << (32 - n); }
static uint32_t turn_left(uint32_t x, int n) { return x << n | x >> (32 - n); }

typedef struct Sum { uint32_t h[8]; uint8_t block[64]; uint64_t len; int md5; } Sum;

static const uint32_t K256[64] = {
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5, 0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da, 0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85, 0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3, 0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2};
static const uint32_t K5[64] = {
    0xd76aa478, 0xe8c7b756, 0x242070db, 0xc1bdceee, 0xf57c0faf, 0x4787c62a, 0xa8304613, 0xfd469501, 0x698098d8, 0x8b44f7af, 0xffff5bb1, 0x895cd7be, 0x6b901122, 0xfd987193, 0xa679438e, 0x49b40821,
    0xf61e2562, 0xc040b340, 0x265e5a51, 0xe9b6c7aa, 0xd62f105d, 0x02441453, 0xd8a1e681, 0xe7d3fbc8, 0x21e1cde6, 0xc33707d6, 0xf4d50d87, 0x455a14ed, 0xa9e3e905, 0xfcefa3f8, 0x676f02d9, 0x8d2a4c8a,
    0xfffa3942, 0x8771f681, 0x6d9d6122, 0xfde5380c, 0xa4beea44, 0x4bdecfa9, 0xf6bb4b60, 0xbebfbc70, 0x289b7ec6, 0xeaa127fa, 0xd4ef3085, 0x04881d05, 0xd9d4d039, 0xe6db99e5, 0x1fa27cf8, 0xc4ac5665,
    0xf4292244, 0x432aff97, 0xab9423a7, 0xfc93a039, 0x655b59c3, 0x8f0ccc92, 0xffeff47d, 0x85845dd1, 0x6fa87e4f, 0xfe2ce6e0, 0xa3014314, 0x4e0811a1, 0xf7537e82, 0xbd3af235, 0x2ad7d2bb, 0xeb86d391};
static const uint8_t R5[16] = {7, 12, 17, 22, 5, 9, 14, 20, 4, 11, 16, 23, 6, 10, 15, 21};

static void sum_start(Sum *s, int md5) {
    static const uint32_t start[8] = {0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19};
    static const uint32_t start5[4] = {0x67452301, 0xefcdab89, 0x98badcfe, 0x10325476};
    memset(s, 0, sizeof *s);
    memcpy(s->h, md5 ? start5 : start, md5 ? sizeof start5 : sizeof start);
    s->md5 = md5;
}

static void sum_block(Sum *s) {
    uint32_t w[64], v[8];
    const uint8_t *p = s->block;
    memcpy(v, s->h, sizeof v);
    if (s->md5) {
        for (int i = 0; i < 16; i++) w[i] = (uint32_t)p[i * 4] | (uint32_t)p[i * 4 + 1] << 8 | (uint32_t)p[i * 4 + 2] << 16 | (uint32_t)p[i * 4 + 3] << 24;
        for (int i = 0; i < 64; i++) {
            uint32_t f;
            int g;
            if (i < 16) f = (v[1] & v[2]) | (~v[1] & v[3]), g = i;
            else if (i < 32) f = (v[3] & v[1]) | (~v[3] & v[2]), g = (5 * i + 1) % 16;
            else if (i < 48) f = v[1] ^ v[2] ^ v[3], g = (3 * i + 5) % 16;
            else f = v[2] ^ (v[1] | ~v[3]), g = 7 * i % 16;
            f += v[0] + K5[i] + w[g];
            v[0] = v[3];
            v[3] = v[2];
            v[2] = v[1];
            v[1] += turn_left(f, R5[i / 16 * 4 + i % 4]);
        }
        for (int i = 0; i < 4; i++) s->h[i] += v[i];
        return;
    }
    for (int i = 0; i < 16; i++) w[i] = (uint32_t)p[i * 4] << 24 | (uint32_t)p[i * 4 + 1] << 16 | (uint32_t)p[i * 4 + 2] << 8 | p[i * 4 + 3];
    for (int i = 16; i < 64; i++)
        w[i] = w[i - 16] + (turn_right(w[i - 15], 7) ^ turn_right(w[i - 15], 18) ^ w[i - 15] >> 3) + w[i - 7] + (turn_right(w[i - 2], 17) ^ turn_right(w[i - 2], 19) ^ w[i - 2] >> 10);
    for (int i = 0; i < 64; i++) {
        uint32_t a = v[7] + (turn_right(v[4], 6) ^ turn_right(v[4], 11) ^ turn_right(v[4], 25)) + ((v[4] & v[5]) ^ (~v[4] & v[6])) + K256[i] + w[i];
        uint32_t b = (turn_right(v[0], 2) ^ turn_right(v[0], 13) ^ turn_right(v[0], 22)) + ((v[0] & v[1]) ^ (v[0] & v[2]) ^ (v[1] & v[2]));
        memmove(v + 1, v, 7 * sizeof *v);
        v[4] += a;
        v[0] = a + b;
    }
    for (int i = 0; i < 8; i++) s->h[i] += v[i];
}

static void sum_add(Sum *s, const void *data, size_t n) {
    const uint8_t *p = data;
    while (n) {
        size_t at = s->len % 64, part = 64 - at < n ? 64 - at : n;
        memcpy(s->block + at, p, part);
        s->len += part;
        p += part;
        n -= part;
        if (s->len % 64 == 0) sum_block(s);
    }
}

/* Returns how many bytes it wrote */
static size_t sum_end(Sum *s, uint8_t *out) {
    uint64_t bits = s->len * 8;
    uint8_t one = 0x80, zero = 0, size[8];
    int md5 = s->md5;
    sum_add(s, &one, 1);
    while (s->len % 64 != 56) sum_add(s, &zero, 1);
    for (int i = 0; i < 8; i++) size[i] = (uint8_t)(bits >> (md5 ? i * 8 : 56 - i * 8));
    sum_add(s, size, 8);
    size_t n = md5 ? 16 : 32;
    for (size_t i = 0; i < n; i++) out[i] = (uint8_t)(s->h[i / 4] >> (md5 ? i % 4 * 8 : 24 - i % 4 * 8));
    return n;
}

static void hmac(const void *key, size_t key_len, const void *text, size_t text_len, uint8_t *out) {
    uint8_t k[64] = {0}, inner[32];
    Sum s;
    if (key_len > 64) {
        sum_start(&s, 0);
        sum_add(&s, key, key_len);
        sum_end(&s, k);
    } else if (key_len) memcpy(k, key, key_len);
    for (int i = 0; i < 64; i++) k[i] ^= 0x36;
    sum_start(&s, 0);
    sum_add(&s, k, 64);
    sum_add(&s, text, text_len);
    sum_end(&s, inner);
    for (int i = 0; i < 64; i++) k[i] ^= 0x36 ^ 0x5c;
    sum_start(&s, 0);
    sum_add(&s, k, 64);
    sum_add(&s, inner, 32);
    sum_end(&s, out);
}

static JSValue hex(JSContext *ctx, const uint8_t *p, size_t n) {
    char to[65];
    for (size_t i = 0; i < n; i++) snprintf(to + i * 2, 3, "%02x", p[i]);
    return JS_NewStringLen(ctx, to, n * 2);
}

/* ---------------------------------------------------------------- what prelude.js can call */

/* native(what, a, b): "sha256" and "md5" of a, "hmac" with key a of b, 32 random bytes, or the body of the answer */
static JSValue native(JSContext *ctx, JSValueConst self, int argc, JSValueConst *argv) {
    (void)self;
    Run *r = JS_GetContextOpaque(ctx);
    if (argc < 3) return JS_UNDEFINED;
    size_t n, a_len, b_len;
    uint8_t out[32];
    const char *what = JS_ToCStringLen(ctx, &n, argv[0]);
    if (!what) return JS_EXCEPTION;
    char kind = what[0];
    JS_FreeCString(ctx, what);
    if (kind == 'b') return r->body ? JS_NewStringLen(ctx, r->body, r->body_len) : JS_NULL;
    if (kind == 'r') {
        r->drawn++;
        hmac(r->seed, sizeof r->seed, &r->drawn, sizeof r->drawn, out);
        return hex(ctx, out, 32);
    }
    const char *a = JS_ToCStringLen(ctx, &a_len, argv[1]);
    if (!a) return JS_EXCEPTION;
    if (kind == 'h') {
        const char *b = JS_ToCStringLen(ctx, &b_len, argv[2]);
        if (b) hmac(a, a_len, b, b_len, out);
        JS_FreeCString(ctx, a);
        if (!b) return JS_EXCEPTION;
        JS_FreeCString(ctx, b);
        return hex(ctx, out, 32);
    }
    Sum s;
    sum_start(&s, kind == 'm');
    sum_add(&s, a, a_len);
    n = sum_end(&s, out);
    JS_FreeCString(ctx, a);
    return hex(ctx, out, n);
}

/* ---------------------------------------------------------------- running */

static double seconds(void) {
#ifdef _WIN32
    return (double)GetTickCount64() / 1000;
#else
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return (double)t.tv_sec + (double)t.tv_nsec / 1e9;
#endif
}

static int is_late(JSRuntime *rt, void *opaque) {
    (void)rt;
    Run *r = opaque;
    if (seconds() > r->end) r->late = 1;
    return r->late;
}

static char *copy(const uint8_t *p, size_t n) {
    char *to = malloc(n + 1);
    if (to) {
        if (n) memcpy(to, p, n);
        to[n] = 0;
    }
    return to;
}

static void lost(JSContext *ctx, JSValueConst promise, JSValueConst reason, JS_BOOL handled, void *opaque) {
    Run *r = opaque;
    void *it = JS_VALUE_GET_PTR(promise);
    if (!handled && !r->lost) {
        r->lost = it;
        r->reason = JS_DupValue(ctx, reason);
    } else if (handled && r->lost == it) {
        r->lost = NULL;
        JS_FreeValue(ctx, r->reason);
        r->reason = JS_UNDEFINED;
    }
}

static void open_engine(Run *r) {
    r->rt = JS_NewRuntime();
    if (!r->rt) return;
    JS_SetMemoryLimit(r->rt, MEMORY);
    JS_SetMaxStackSize(r->rt, STACK / 2);
    JS_SetInterruptHandler(r->rt, is_late, r);
    JS_SetHostPromiseRejectionTracker(r->rt, lost, r);
    r->ctx = JS_NewContext(r->rt);
    if (r->ctx) JS_SetContextOpaque(r->ctx, r);
}

/* Calls a function of the object that prelude.js gave; `arg` is used up */
static JSValue call(Run *r, const char *name, JSValue arg) {
    JSValue f = JS_GetPropertyStr(r->ctx, r->host, name);
    JSValue v = JS_Call(r->ctx, f, r->host, 1, &arg);
    JS_FreeValue(r->ctx, f);
    JS_FreeValue(r->ctx, arg);
    return v;
}

static void keep_out(Run *r, JSValue v) {
    size_t n;
    const char *s = JS_IsException(v) ? NULL : JS_ToCStringLen(r->ctx, &n, v);
    free(r->out);
    r->out = s ? copy((const uint8_t *)s, n) : NULL;
    r->out_len = r->out ? n : 0;
    if (s) JS_FreeCString(r->ctx, s);
    JS_FreeValue(r->ctx, v);
}

/* Reads the script, and runs it unless `flags` say not to. One with a `return` of its own is the inside of a function, on the same lines */
static JSValue start(Run *r, int flags) {
    static const char open[] = "(async()=>{", shut[] = "\n})()";
    JSContext *ctx = r->ctx;
    JSValue v = JS_Eval(ctx, r->script, r->script_len, "script", JS_EVAL_TYPE_GLOBAL | JS_EVAL_FLAG_ASYNC | flags);
    if (!JS_IsException(v)) return v;
    JSValue e = JS_GetException(ctx), text = JS_GetPropertyStr(ctx, e, "message");
    const char *why = JS_ToCString(ctx, text);
    r->returns = why && strstr(why, "return not in a function");
    if (why) JS_FreeCString(ctx, why);
    JS_FreeValue(ctx, text);
    char *all = r->returns ? malloc(r->script_len + sizeof open + sizeof shut) : NULL;
    if (!all) return JS_Throw(ctx, e);
    JS_FreeValue(ctx, e);
    size_t n = sizeof open - 1;
    memcpy(all, open, n);
    memcpy(all + n, r->script, r->script_len);
    memcpy(all + n + r->script_len, shut, sizeof shut);
    v = JS_Eval(ctx, all, n + r->script_len + sizeof shut - 1, "script", JS_EVAL_TYPE_GLOBAL | flags);
    free(all);
    return v;
}

static void begin(Run *r, const char *prelude) {
    JSContext *ctx = r->ctx;
    JSValue make = JS_Eval(ctx, prelude, strlen(prelude), "curlew", JS_EVAL_TYPE_GLOBAL);
    JSValue args[2] = {JS_NewCFunction(ctx, native, "native", 3), JS_NewStringLen(ctx, r->text, r->text_len)};
    r->host = JS_Call(ctx, make, JS_UNDEFINED, 2, args);
    for (int i = 0; i < 2; i++) JS_FreeValue(ctx, args[i]);
    JS_FreeValue(ctx, make);
    if (JS_IsException(r->host)) return;
    JSValue all = start(r, 0);
    JS_FreeValue(ctx, JS_IsException(all) ? call(r, "failed", JS_GetException(ctx)) : call(r, r->returns ? "judge" : "follow", all));
}

/* One step: from the start, or from the answer of a request, to the end or to the next request */
static void step(Run *r, const char *prelude) {
    if (!r->ctx) open_engine(r);
    if (!r->ctx) return;
    JS_UpdateStackTop(r->rt);
    r->end = seconds() + PATIENCE;
    if (!r->started) {
        r->started = 1;
        begin(r, prelude);
        if (JS_IsException(r->host)) return;
    } else JS_FreeValue(r->ctx, call(r, "reply", JS_NewStringLen(r->ctx, r->text, r->text_len)));
    JSContext *ctx;
    while (!r->late && JS_ExecutePendingJob(r->rt, &ctx) > 0) {}
    if (!r->late && r->lost) {
        r->lost = NULL;
        JSValue why = r->reason;
        r->reason = JS_UNDEFINED;
        JS_FreeValue(r->ctx, call(r, "failed", why));
    }
    if (!r->late) keep_out(r, call(r, "report", JS_UNDEFINED));
}

static void check(Run *r, const char *prelude) {
    (void)prelude;
    open_engine(r);
    if (!r->ctx) return;
    r->end = seconds() + 1;
    JSValue v = start(r, JS_EVAL_FLAG_COMPILE_ONLY);
    if (JS_IsException(v)) {
        JSValue e = JS_GetException(r->ctx);
        JSValue line = JS_GetPropertyStr(r->ctx, e, "stack"), text = JS_GetPropertyStr(r->ctx, e, "message");
        const char *a = JS_ToCString(r->ctx, line), *b = JS_ToCString(r->ctx, text);
        if (a && b) {
            const char *at = strstr(a, "script:");
            size_t n = strlen(b) + 16;
            r->out = malloc(n);
            if (r->out) r->out_len = (size_t)snprintf(r->out, n, "%d %s", at ? atoi(at + 7) : 0, b);
        }
        if (a) JS_FreeCString(r->ctx, a);
        if (b) JS_FreeCString(r->ctx, b);
        JS_FreeValue(r->ctx, line);
        JS_FreeValue(r->ctx, text);
        JS_FreeValue(r->ctx, e);
    }
    JS_FreeValue(r->ctx, v);
}

/* The caller's stack can be small, so the engine gets one of its own */
typedef struct Work { void (*f)(Run *, const char *); Run *r; const char *prelude; } Work;

#ifdef _WIN32
static DWORD WINAPI work(void *p) {
    Work *w = p;
    w->f(w->r, w->prelude);
    return 0;
}

static int apart(Work w) {
    HANDLE t = CreateThread(NULL, STACK, work, &w, STACK_SIZE_PARAM_IS_A_RESERVATION, NULL);
    if (!t) return 0;
    WaitForSingleObject(t, INFINITE);
    CloseHandle(t);
    return 1;
}
#else
static void *work(void *p) {
    Work *w = p;
    w->f(w->r, w->prelude);
    return NULL;
}

static int apart(Work w) {
    pthread_t t;
    pthread_attr_t a;
    if (pthread_attr_init(&a)) return 0;
    int ok = !pthread_attr_setstacksize(&a, STACK) && !pthread_create(&t, &a, work, &w);
    pthread_attr_destroy(&a);
    if (ok) pthread_join(t, NULL);
    return ok;
}
#endif

static void drop(Run *r, const char *prelude) {
    (void)prelude;
    if (r->ctx) {
        JS_UpdateStackTop(r->rt);
        JS_FreeValue(r->ctx, r->host);
        JS_FreeValue(r->ctx, r->reason);
        JS_FreeContext(r->ctx);
    }
    if (r->rt) JS_FreeRuntime(r->rt);
}

/* ---------------------------------------------------------------- what Curlew calls */

/* `seed` is 32 random bytes and `body` the answer's, if there is one. 0 when there's no memory */
int64_t curlew_js_new(const uint8_t *script, size_t script_len, const uint8_t *body, size_t body_len, const uint8_t *seed, size_t seed_len) {
    Run *r = calloc(1, sizeof *r);
    if (!r) return 0;
    r->host = JS_UNDEFINED;
    r->reason = JS_UNDEFINED;
    r->script = copy(script, script_len);
    r->script_len = script_len;
    r->body = copy(body, body_len);
    r->body_len = body_len;
    memcpy(r->seed, seed, seed_len < 32 ? seed_len : 32);
    return (int64_t)(intptr_t)r;
}

/* Goes on with `text`: the scene at first, later the answer that was asked for. 0 when there is something to take, 1 when it took too long, 2 when it broke */
int32_t curlew_js_run(int64_t run, const uint8_t *prelude, size_t prelude_len, const uint8_t *text, size_t text_len) {
    Run *r = (Run *)(intptr_t)run;
    char *p = copy(prelude, prelude_len);
    r->text = copy(text, text_len);
    r->text_len = text_len;
    int ok = p && r->text && r->script && r->body && apart((Work){step, r, p});
    free(p);
    free(r->text);
    r->text = NULL;
    return r->late ? 1 : ok && r->out ? 0 : 2;
}

/* What is wrong with a script, like "3 unexpected token": 0 for nothing, else there is something to take */
int32_t curlew_js_check(int64_t run) {
    Run *r = (Run *)(intptr_t)run;
    return r->script && apart((Work){check, r, NULL}) && r->out;
}

/* Copies what there is; gives its whole length */
int64_t curlew_js_take(int64_t run, uint8_t *to, size_t n) {
    Run *r = (Run *)(intptr_t)run;
    if (r->out && n) memcpy(to, r->out, n < r->out_len ? n : r->out_len);
    return (int64_t)r->out_len;
}

void curlew_js_free(int64_t run) {
    Run *r = (Run *)(intptr_t)run;
    if (!r) return;
    apart((Work){drop, r, NULL});
    free(r->script);
    free(r->body);
    free(r->out);
    free(r);
}
