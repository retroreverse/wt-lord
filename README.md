# Wildcat! Tournament LORD 2.90c

<!-- RECONSTRUCTION_STATUS -->
## Reconstruction Status

- **Version:** v2.90c
- **Platform & Compiler:** Wildcat! 5 (`wcBASIC 5`, `WCCDLL.DLL` via Wine + `wccdrv.c` deterministic header hook)
- **Byte-Exact Status:** Byte-exact (`cmp -s` exit 0 on all 3 modules: `LORD.WCX`, `LORDCHAT.WCX`, `LORDLIB.WCX`).
- **Humanization Status:** Fully Humanized — all 3 modules (`LORD.WCC`, `LORDCHAT.WCC`, `LORDLIB.WCC`) use idiomatic 1990s wcBASIC 5 naming with 0 remaining `Proc*`, `gXxxNNNN`, `pXxxN`, `TRec*`, `L0xxxx`, or `Unused*` placeholders, 1990s `'` file headers, section banners, and routine docblocks while preserving original `LORDLIB` exports and byte-exact compilation.
<!-- /RECONSTRUCTION_STATUS -->

Source reconstruction of the three wcBASIC 5 modules in `wtlord29.zip`. `./build.py` compiles
them with the original compiler and compares the result with the archive.

| module | source | size |
|---|---|---|
| `LORD.WCX` | `src/LORD.WCC` | 500,480 |
| `LORDCHAT.WCX` | `src/LORDCHAT.WCC` | 74,656 |
| `LORDLIB.WCX` | `src/LORDLIB.WCC` | 24,896 |

`build/` and `ref/` are generated and are deleted at the start of every build.

## Build Requirements & Instructions

### Prerequisites
- **Tools on PATH:** `python3`, `wine`, `clang`, `lld` (`lld-link`), and `llvm-dlltool`
- **Reference & Compiler Inputs** (SHA-256 verified by `build.py`):
  - `wtlord29.zip` — original WT-LORD v2.90c distribution archive (default: `$DEDOS_ROOT/research/door-trials/classic-doors/wt-lord/wtlord29.zip`)
  - `WCBASIC5.ZIP` — Wildcat! 5 wcBASIC compiler package containing `wcbasic.zip -> data1.cab` (`WCCDLL.DLL` + `.WCH` headers); override via `WCBASIC5_ZIP`
  - `MFC42.DLL` — Microsoft Foundation Classes runtime required by `WCCDLL.DLL` (not bundled in `WCBASIC5.ZIP`); override via `MFC42_DLL`

### Building & Verifying
```bash
python3 build.py
```

`build.py` verifies input hashes, extracts the reference `.WCX` files into `ref/`, builds
`tools/wccdrv.c` with `clang`/`lld-link`/`llvm-dlltool`, compiles all three `src/*.WCC`
modules under a private Wine prefix, copies the results into `build/`, and checks byte-exact
equality (`cmp -s`, file size, and SHA-256) for `LORD.WCX`, `LORDCHAT.WCX`, and `LORDLIB.WCX`.

## Compiler inputs that are not in the source

wcBASIC does not give the same file twice for the same source. It encrypts each module with a
key taken from its header, and the header holds random bytes seeded from the tick count, a value
derived from the compiler installation, and leftover stack contents.

`tools/wccdrv.c` calls the unmodified `WCCDLL.DLL` in place of `WCC.EXE` and supplies the values
that were present when the originals were compiled (`HEADER_INPUTS` in `build.py`). It does this
in memory, by hooking the compiler's `GetTickCount` and `ftell` imports. The values were recovered
from the released files. The output file is written by the compiler alone and is not modified
afterwards. Without these values the decrypted program is the same but the file is not.

## What is original and what is not

- The statements, literals, declarations, storage order and control flow are pinned by the
  comparison. Where two spellings compile to the same bytes, the choice is ours.
- The modules keep no source names apart from the `LORDLIB` exports and the record types in
  their signatures (`TWALLINFO`, `MAILINFO`, `PLAYERINFO`, `MONSTERINFO`, `TIGMINFO`). All
  other procedure, variable, record, label, and field names are descriptive replacements
  inferred from the game's prompts and behavior.
- Unused record padding fields (`Pad1`..`PadN`) and unused local/global slots are preserved
  where required for exact record/frame layout, and original control-flow quirks are marked
  with `' (sic)` where helpful.
- The registration checks are in the source as ordinary code because the bytes require them.

## Preservation & Rights Disclaimer

I claim **no ownership, copyright, or rights of any kind** over this software or this reconstructed source code. All rights remain with the original author(s) and rights holder(s).

This full decompilation is shared solely for historical preservation, education, bug fixing, and keeping decades-old software running on modern systems where the original source code is no longer publicly available. With modern LLMs, anyone can already decompile legacy binaries like this on their own—by sharing the finished reconstruction, I hope to save others from repeating the exact same compute-heavy experiments, wasting time, money, and electricity, and driving up power and GPU prices for everyone else.

- **If you are the original rights holder and lost your source code:** You are completely free to take this reconstruction and make it your own.
- **If you are the original rights holder and do not want this code hosted here:** Please contact me and I will gladly remove the reconstructed source code right away. If removed, I will replace it with a deterministic decompiler and script pipeline so that anyone who already owns an original binary can regenerate the code locally without needing an LLM—avoiding the wasted power, money, time, and hardware/energy cost of repeating the work.
