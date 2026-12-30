/* QuickJS as its authors publish it. Its own build says which version it is. */
#define CONFIG_VERSION "2026-06-04"
#ifdef _WIN32
/* Only Atomics.wait needs threads, and QuickJS refuses it here, because JS_SetCanBlock is never called. So Windows can do
 * without a library for them. Big numbers have 32-bit parts, because Clang's helper for 128-bit division isn't part of
 * Windows; the headers would define that size again, so they come first. */
#include <pthread.h>
#include <time.h>
#undef __SIZEOF_INT128__
#define pthread_mutex_lock(m) ((void)(m))
#define pthread_mutex_unlock(m) ((void)(m))
#define pthread_cond_init(c, a) ((void)(c))
#define pthread_cond_destroy(c) ((void)(c))
#define pthread_cond_signal(c) ((void)(c))
#define pthread_cond_wait(c, m) ((void)(c))
#define pthread_cond_timedwait(c, m, t) ((void)(c), 0)
#define clock_gettime(c, t) ((void)(t))
#endif
#include "quickjs/quickjs.c"
