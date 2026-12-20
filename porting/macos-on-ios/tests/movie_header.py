"""Exercise the port's movie read and status hooks with synthetic SFD headers."""
import os
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[3]
with tempfile.TemporaryDirectory() as directory:
    tmp = Path(directory)
    movies = tmp / "movie"
    movies.mkdir()
    (movies / "empty.sfd").touch()
    (movies / "short.sfd").write_bytes(bytes.fromhex("00 00 01"))
    (movies / "wrong.SFD").write_bytes(bytes.fromhex("00 00 01 BB"))
    (movies / "valid.sfd").write_bytes(bytes.fromhex("00 00 01 BA"))
    (movies / "2_VI_WIDE_B.sfd").write_bytes(bytes.fromhex("00 00 01 BA"))
    (movies / "ignored.sfd.bak").touch()
    # Stub the guest register/memory ABI. Compile the actual source, including
    # its unchanged normal-play branch and the original completion return.
    (tmp / "recomp_funcs.h").write_text("""
#include <stdint.h>
extern uint32_t eax, ecx, esp, esi, g_seh_ebp, memory[];
#define MEM32(addr) memory[(addr) / 4]
#define PUSH32(sp, value) do { (sp) -= 4; MEM32(sp) = (value); } while (0)
#define POP32(sp, value) do { (value) = MEM32(sp); (sp) += 4; } while (0)
#define RECOMP_ENTRY(addr) ((void)(addr))
#define RECOMP_ABI_CALL(addr, fn) fn()
#define CMP_EQ(a,b) ((a) == (b))
#define CMP_NE(a,b) ((a) != (b))
#define CMP_GE(a,b) ((a) >= (b))
#define SET_LO8(r,b) ((r) = ((r) & ~255u) | (b))
void sub_00346900(void);
void sub_00346CB0(void);
void sub_0034E4B0(void);
void sub_001A4580(void);
void sub_00331940(void);
""")
    (tmp / "test.c").write_text("""
#include "recomp_funcs.h"
#include <assert.h>
#include <stdlib.h>
uint32_t eax, ecx, esp, esi, g_seh_ebp, memory[256];
static int playing, calls, decoder, skip_setting, button;
extern int ngb_skip_intro;
void ngb_movie_read(const char *path);
void sub_00344BE0(void);
void ngb_movie_playing(int active) { playing = active; }
int ngb_pc_setting(int which) { assert(which == 34); return skip_setting; }
int ngb_skip_button(void) { return button; }
void sub_00346900(void) { abort(); }
void sub_00346CB0(void) { abort(); }
void sub_001A4580(void) { abort(); }
void sub_00331940(void) { abort(); }
void sub_0034E4B0(void) { ++calls; eax = decoder; esp += 4; }

static void expect(int status, int result, int active, int decoder_calls)
{
    calls = 0;
    playing = -1;
    esp = 100;
    MEM32(esp + 4) = 200;
    MEM32(200) = 1;
    MEM32(204) = status;
    sub_00344BE0();
    assert(esp == 104 && eax == (unsigned)result);
    assert(playing == active && calls == decoder_calls);
}

int main(void)
{
    decoder = 4;
    ngb_movie_read("./movie/valid.sfd");
    expect(1, 1, 1, 0);
    expect(2, 2, 1, 1);
    decoder = 0;
    expect(2, 1, 1, 1);
    expect(3, 3, 0, 0);
    decoder = 4;

    ngb_movie_read("./movie/empty.sfd");
    expect(0, 0, 0, 0);
    expect(1, 3, 0, 0);
    expect(1, 1, 1, 0);  // pending skip was consumed once
    ngb_movie_read("./movie/short.sfd");
    expect(2, 3, 0, 0);
    ngb_movie_read("./movie/wrong.SFD");
    ngb_movie_read("./movie/ignored.sfd.bak");
    expect(1, 3, 0, 0);

    ngb_movie_read("./movie/wrong.SFD");
    ngb_movie_read("./movie/valid.sfd");
    expect(2, 2, 1, 1);
    ngb_movie_read("./movie/wrong.SFD");
    ngb_movie_read("./movie/missing.sfd");
    expect(1, 1, 1, 0);

    ngb_skip_intro = 1;
    ngb_movie_read("./movie/2_VI_WIDE_B.sfd");
    expect(2, 3, 1, 0);
    ngb_skip_intro = 0;
    skip_setting = 1;
    ngb_movie_read("./movie/valid.sfd");
    expect(2, 2, 1, 1);
    button = 1;
    expect(2, 3, 1, 0);
    return 0;
}
""")
    exe = tmp / "test"
    subprocess.run(
        [os.environ.get("CC", "cc"), "-std=c11", "-DNGB_IOS_KOREAN=1",
         "-fsanitize=undefined", "-fno-sanitize-recover=all",
         "-I", str(tmp), str(root / "src/movie_skip.c"), str(tmp / "test.c"),
         "-o", str(exe)], check=True,
    )
    subprocess.run([str(exe)], cwd=tmp, check=True)
print("PASS: invalid and truncated SFD headers use PLAYEND; valid movies, natural end and existing skip controls retain their paths")
