/* Linked into the release programs only (tools/release.sh), around musl's malloc.
 *
 * musl gives every block of 128 KB or more back to Linux at once and asks for a new one the next time.
 * Linux then has to clear each page again, which tripled the time of a large download. So the last few
 * freed blocks are kept here and handed out again. At most SLOTS * MOST bytes wait here.
 */
#include <malloc.h>
#include <stdatomic.h>
#include <stddef.h>

#define SLOTS 4
#define LEAST (128 * 1024)
#define MOST (1024 * 1024)

void *__real_malloc(size_t);
void __real_free(void *);

static _Atomic(void *) kept[SLOTS];

void *__wrap_malloc(size_t n) {
    if (n >= LEAST && n <= MOST) {
        for (int i = 0; i < SLOTS; i++) {
            if (!atomic_load_explicit(&kept[i], memory_order_relaxed)) continue;
            /* Taking it out first makes it ours alone, so its size can be read safely */
            void *p = atomic_exchange(&kept[i], NULL);
            if (!p) continue;
            size_t have = malloc_usable_size(p);
            if (have >= n && have / 2 <= n) return p;
            __real_free(p);
        }
    }
    return __real_malloc(n);
}

void __wrap_free(void *p) {
    if (p) {
        size_t have = malloc_usable_size(p);
        if (have >= LEAST && have <= MOST) {
            for (int i = 0; i < SLOTS; i++) {
                void *empty = NULL;
                if (atomic_compare_exchange_strong(&kept[i], &empty, p)) return;
            }
        }
    }
    __real_free(p);
}
