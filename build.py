#!/usr/bin/env python3
"""Rebuild Wildcat! Tournament LORD 2.90c (LORD, LORDCHAT, LORDLIB .WCX) and verify.

  1. delete build/ and ref/;
  2. check wtlord29.zip against its pinned hash and extract fresh references
     (the archive is only ever read);
  3. extract the wcBASIC 5 compiler and its .WCH headers from WCBASIC5.ZIP
     (wcbasic.zip -> data1.cab), also only ever read;
  4. build tools/wccdrv.c, the command line front end for WCCDLL.DLL;
  5. compile src/*.WCC with WCCDLL.DLL under wine, in a private prefix;
  6. compare size, SHA-256 and every byte (`cmp -s`) with the references.

The compiler works in a temporary directory that never contains a reference.
See README.md for what HEADER_INPUTS is and why it is needed.

usage: build.py
environment: DEDOS_ROOT, WCBASIC5_ZIP, MFC42_DLL
"""
import hashlib, io, os, shutil, subprocess, sys, tempfile, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / 'tools'))
sys.dont_write_bytecode = True
import iscab

ROOT = Path(os.environ.get('DEDOS_ROOT', HERE.parents[2]))
GAME_ZIP = ROOT / 'research/door-trials/classic-doors/wt-lord/wtlord29.zip'
WCBASIC_ZIP = Path(os.environ.get(
    'WCBASIC5_ZIP', os.path.join(os.environ.get('RETRO_WORKSPACE', '.'), 'addons/WILDCAT/WCBASIC5.ZIP')))
MFC42 = Path(os.environ.get(
    'MFC42_DLL', ROOT / 'research/tri-diff-harness/wine-nt/seed/MFC42.DLL'))
PINS = {
    GAME_ZIP: 'fe714162e638444628ae652c793a37c12a127902a24dedcb0df29cc734c2cd0c',
    WCBASIC_ZIP: 'abeec0d16b065ed51a0e9932b00798ea23ebf54955bdce7981be83269859dc7d',
    MFC42: 'b4481037d92e8d7f4615333ec85c46a0c56aaf8f31f57d6a1c8cb80dffbe2c3d',
}
WCCDLL_SHA = 'd0c4a0f7ffff48e885d26dca4fcf33c9721605592f2f52a4ea8b2ad8a8247c0e'
TARGETS = {
    'LORD': (500480, 'f4a940da329d4d4bb4542fcce465b6bc5d827aab2eb336858172801e285e8d22'),
    'LORDCHAT': (74656, '665e4a9d461c2f4c252627f9d73ac8fe7a7c84d718cc67577186c6ef5e57c12f'),
    'LORDLIB': (24896, 'b72f85447da54e7d8a5e34ee9d8f87d7f52644db41594e0d21ebdf644c7f924a'),
}
# Values the compiler took from its environment, not from the source, when the
# originals were built: tick count, header salt, uninitialised stack bytes.
HEADER_INPUTS = {
    'LORD': ('70bebb', 'd93eff',
        'e48c00780800000000000000ffffffff8e38826d0800000051008000c04a3000'),
    'LORDCHAT': ('96a03c', 'a0aeff',
        'ffffffffc0ac00780800000000000000b71e405f08000000757565007c106500'),
    'LORDLIB': ('2c806b', 'c534ff',
        'ffffffff23189f7708000000000000001a13405f080000006187300058223000'),
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def run(cmd, **kw):
    subprocess.run([str(c) for c in cmd], check=True, stdin=subprocess.DEVNULL, **kw)


def toolchain(d):
    """Compiler, headers and driver in one fresh directory."""
    d.mkdir()
    with zipfile.ZipFile(WCBASIC_ZIP) as z:
        inner = next(n for n in z.namelist() if n.lower() == 'wcbasic.zip')
        with zipfile.ZipFile(io.BytesIO(z.read(inner))) as y:
            cab = iscab.extract(y.read('data1.cab'))
    for name, data in cab.items():
        if name.lower() == 'wccdll.dll' or name.lower().endswith('.wch'):
            (d / name.lower()).write_bytes(data)
    if sha((d / 'wccdll.dll').read_bytes()) != WCCDLL_SHA:
        sys.exit('unexpected wccdll.dll')
    shutil.copyfile(MFC42, d / 'mfc42.dll')
    obj = d / 'obj'
    obj.mkdir()
    for lib in ('kernel32', 'msvcrt'):
        run(['llvm-dlltool', '-m', 'i386', '-k', '-d', HERE / 'tools' / (lib + '.def'),
             '-l', obj / (lib + '.lib')])
    run(['clang', '--target=i686-windows-msvc', '-O1', '-fno-omit-frame-pointer',
         '-fno-stack-protector', '-mno-sse', '-ffreestanding', '-fno-builtin', '-c',
         HERE / 'tools/wccdrv.c', '-o', obj / 'wccdrv.obj'])
    run(['lld-link', '/nologo', '/subsystem:console', '/entry:start', '/nodefaultlib',
         '/safeseh:no', '/dynamicbase:no', '/Brepro', '/out:%s' % (d / 'wccdrv.exe'),
         obj / 'wccdrv.obj', obj / 'kernel32.lib', obj / 'msvcrt.lib'])


def main():
    for d in ('build', 'ref'):
        shutil.rmtree(HERE / d, ignore_errors=True)
        (HERE / d).mkdir()
    for path, want in PINS.items():
        if sha(path.read_bytes()) != want:
            sys.exit('unexpected contents: %s' % path)
    with zipfile.ZipFile(GAME_ZIP) as z:
        for m in TARGETS:
            (HERE / 'ref' / (m + '.WCX')).write_bytes(z.read(m + '.WCX'))

    tmp = Path(tempfile.mkdtemp(prefix='wtlord-'))
    env = dict(os.environ, WINEPREFIX=str(tmp / 'prefix'), WINEDEBUG='-all', DISPLAY='',
               WINEDLLOVERRIDES='winedbg.exe=d;mscoree=d;mshtml=d;mfc42=n',
               WCINCLUDE='Z:' + str(tmp / 'tc').replace('/', '\\'))
    env.pop('WAYLAND_DISPLAY', None)
    try:
        toolchain(tmp / 'tc')
        (tmp / 'prefix').mkdir()
        # a detached server, so that no wine process keeps our pipes open
        run(['wineserver', '-p'], env=env, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, start_new_session=True)
        for m in TARGETS:
            out = tmp / 'tc' / (m + '.WCX')
            src = shutil.copyfile(HERE / 'src' / (m + '.WCC'), tmp / 'tc' / (m + '.WCC'))
            with open(tmp / 'log', 'w+b') as log:
                r = subprocess.run(['wine', 'wccdrv.exe', '-s', *HEADER_INPUTS[m],
                                    src.name, out.name], cwd=tmp / 'tc', env=env, timeout=600,
                                   stdin=subprocess.DEVNULL, stdout=log, stderr=log)
                log.seek(0)
                text = log.read().decode('latin1').strip()
            if r.returncode or not out.exists():
                sys.exit('%s: compiler failed (%d)\n%s' % (m, r.returncode, text))
            shutil.copyfile(out, HERE / 'build' / out.name)
    finally:
        if (tmp / 'prefix').exists():
            subprocess.run(['wineserver', '-k'], env=env)
            subprocess.run(['wineserver', '-w'], env=env)
        shutil.rmtree(tmp, ignore_errors=True)

    bad = 0
    for m, (size, want) in TARGETS.items():
        new, old = HERE / 'build' / (m + '.WCX'), HERE / 'ref' / (m + '.WCX')
        rc = subprocess.run(['cmp', '-s', new, old]).returncode
        got = sha(new.read_bytes())
        ok = rc == 0 and got == want == sha(old.read_bytes()) and new.stat().st_size == size
        bad += not ok
        print('%-12s %7d bytes  sha256 %s  cmp -s exit %d  %s' % (
            new.name, new.stat().st_size, got, rc, 'IDENTICAL' if ok else 'DIFFERENT'))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
