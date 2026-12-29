/* Linked into the Windows program only (tools/windows.sh): what Clang expects from Microsoft's C library and MinGW's
 * doesn't have.
 */
int _fltused = 1;

/* Touches each page of a large stack frame, so Windows can add them one by one. The size is in rax, and stays there. */
#define PROBE(name) \
    __asm__(".globl " name "\n" name ":\n" \
            "push %rcx\n push %rax\n lea 24(%rsp), %rcx\n" \
            "1: cmp $0x1000, %rax\n jb 2f\n sub $0x1000, %rcx\n orq $0, (%rcx)\n sub $0x1000, %rax\n jmp 1b\n" \
            "2: sub %rax, %rcx\n orq $0, (%rcx)\n pop %rax\n pop %rcx\n ret\n")
PROBE("__chkstk");
PROBE("___chkstk_ms");
