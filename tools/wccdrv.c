/*
 * wccdrv: command line front end for the genuine wcBASIC 5 compiler, WCCDLL.DLL.
 *
 *   wccdrv [-s seed salt residue] src.wcc out.wcx
 *
 * It calls the same four exports WCC.EXE calls.  WCCDLL.DLL is not modified on
 * disk and the output file is never touched after the compiler has closed it.
 *
 * The compiler's output is not a function of the source alone.  The header it
 * writes contains
 *   - 32 bytes from rand(), seeded with GetTickCount();
 *   - those bytes are XORed into a stack buffer that was never initialised;
 *   - a dword derived from the installation, also mixed with an uninitialised
 *     stack variable;
 * and the 32 bytes key the encryption of the whole module.  With -s the driver
 * supplies the values that were present when the original was compiled: it hooks
 * the compiler's imports of GetTickCount and ftell, returns the given tick count,
 * and fills those two uninitialised stack areas before the compiler reads them.
 * Without -s nothing is hooked in effect and each run gives a different file.
 */
#define IMP __declspec(dllimport)
#define STD __stdcall
typedef unsigned long DWORD;
typedef unsigned int size_t;
typedef void FILE;

IMP void *STD LoadLibraryA(const char *);
IMP void *STD GetProcAddress(void *, const char *);
IMP DWORD STD GetTickCount(void);
IMP DWORD STD GetLastError(void);
IMP int STD VirtualProtect(void *, size_t, DWORD, DWORD *);
IMP void STD ExitProcess(unsigned);
IMP int __cdecl printf(const char *, ...);
IMP unsigned long __cdecl strtoul(const char *, char **, int);
IMP int __cdecl strcmp(const char *, const char *);
IMP int __cdecl fflush(FILE *);
IMP void *__cdecl memcpy(void *, const void *, size_t);
IMP void *__cdecl memset(void *, int, size_t);
IMP int __cdecl __getmainargs(int *, char ***, char ***, int, int *);

typedef void *(STD *INIT)(void *, int, const char *, const char *, const char *, const char *);
typedef int (STD *PROCESS)(void *, void *);
typedef int (STD *GETERROR)(void *, void *);
typedef void (STD *DONE)(void *);

/* offsets in WCCDLL.DLL, 192,512 bytes; build.py checks its SHA-256 */
#define IAT_GETTICKCOUNT 0x1f004
#define IAT_FTELL        0x1f06c
#define RET_SRAND_TICK   0x8856     /* srand(GetTickCount()) */
#define RET_HEADER_FTELL 0xf8ea     /* ftell() before the header is written */

#define RETADDR() ((unsigned char **)__builtin_frame_address(0) + 1)

static unsigned char *base;
static unsigned seed, salt;
static unsigned char residue[32];
static int pinned;
static long (__cdecl *real_ftell)(FILE *);

static DWORD STD tick_hook(void)
{
    unsigned char **ra = RETADDR();

    if (!pinned)
        return GetTickCount();
    if (*ra == base + RET_SRAND_TICK)
        memcpy((char *)(ra + 1) + 0x47, &salt, 4);
    return seed;
}

static long __cdecl ftell_hook(FILE *f)
{
    unsigned char **ra = RETADDR();

    if (pinned && *ra == base + RET_HEADER_FTELL)
        memcpy((char *)(ra + 1) + 0x54, residue, 32);
    return real_ftell(f);
}

static void hook(unsigned rva, void *p)
{
    DWORD old;

    VirtualProtect(base + rva, 4, 4, &old);
    *(void **)(base + rva) = p;
    VirtualProtect(base + rva, 4, old, &old);
}

static int run(int argc, char **argv)
{
    void *dll = LoadLibraryA("wccdll.dll"), *sc;
    INIT init;
    PROCESS process;
    GETERROR geterror;
    DONE done;
    DWORD info[16] = {0};
    char state[64] = {0};
    union { short code; char b[256]; } e;
    int i = 1, k;

    if (!dll) {
        printf("cannot load wccdll.dll: %lu\n", GetLastError());
        return 9;
    }
    base = dll;
    init = (INIT)GetProcAddress(dll, "_ScriptCompilerInit@24");
    process = (PROCESS)GetProcAddress(dll, "_ScriptCompilerProcess@8");
    geterror = (GETERROR)GetProcAddress(dll, "_ScriptCompilerGetError@8");
    done = (DONE)GetProcAddress(dll, "_ScriptCompilerDone@4");

    if (argc > 4 && !strcmp(argv[1], "-s")) {
        pinned = 1;
        seed = strtoul(argv[2], 0, 16);
        salt = strtoul(argv[3], 0, 16);
        for (k = 0; k < 32; k++) {
            char t[3] = {argv[4][k * 2], argv[4][k * 2 + 1], 0};
            residue[k] = (unsigned char)strtoul(t, 0, 16);
        }
        i = 5;
    }
    if (argc != i + 2) {
        printf("usage: wccdrv [-s seed salt residue] src.wcc out.wcx\n");
        return 2;
    }
    real_ftell = *(void **)(base + IAT_FTELL);
    hook(IAT_GETTICKCOUNT, tick_hook);
    hook(IAT_FTELL, ftell_hook);

    sc = init(info, 500, "0", argv[i], argv[i + 1], 0);
    while (process(sc, state))
        ;
    memset(&e, 0, sizeof e);
    if (geterror(sc, &e)) {
        char *text = *(char **)(e.b + 0xa8);
        printf("%s(%d): error %d: %s\n  %s  [%d]\n", e.b + 0x52, *(short *)(e.b + 0xa2),
               e.code, e.b + 2, text ? text : "", *(short *)(e.b + 0xa4));
        return 1;
    }
    done(sc);
    return 0;
}

void start(void)
{
    int argc, x = 0;
    char **argv, **env;

    __getmainargs(&argc, &argv, &env, 0, &x);
    x = run(argc, argv);
    fflush(0);
    ExitProcess(x);
}
