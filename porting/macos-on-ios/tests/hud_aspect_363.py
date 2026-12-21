"""Check the port's HUD grouping and draw decisions using synthetic quads."""
import os
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[3]
source = (root / "src/d3d/vk/backend.cpp").read_text()

def section(start, end):
    a = source.index(start)
    return source[a:source.index(end, a)]

fields = section("    struct HudBox {", "    int gauges_now_")
functions = section("static void hud_side(float x0", "void VulkanBackend::TraceFrame(")
draw_start = source.index("            auto same_quad =")
draw = source[draw_start:source.index("            if (pk_.stretched)", draw_start)]
test = r"""
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>
class VulkanBackend {
public:
FIELDS
    uint32_t presents_ = 0;
    uint32_t threed_ = 0, threed_prev_ = 0;
    struct { uint32_t drawn = 0; } st_;
    struct Placement { float edge, x, y; bool hud; };
    Placement place(HudBox b, float original, float shape, bool corrected) {
        const auto [x0, x1, y0, y1, at, glow] = b;
        st_.drawn = at;
        float ax = 360, ay = 240;
        HudPlace(x0, x1, y0, y1, 720, 480, ax, ay, glow);
DRAW
        bool eligible = hud_piece();
        float scaled = corrected && eligible ? shape : original;
        float pivot = corrected && eligible ? picture_anchor(ax, original, scaled) : ax;
        hud_boxes_.push_back(b);
        return {hud_picture_edge_, pivot + (x0 - pivot) * scaled, ay, eligible};
    }
};
FUNCTIONS
static bool close(float a, float b) { return std::fabs(a-b) < .001f; }
static void projectile(float scale, float shaped) {
    VulkanBackend r;
    const VulkanBackend::HudBox icon{604,658,89,125,101,false};
    const VulkanBackend::HudBox glow{584,693,72,142,102,true};
    const VulkanBackend::HudBox two{659,678,97,111,103,false};
    const VulkanBackend::HudBox one{659,668,97,111,103,false};
    r.HudGroup(720,480); // previous screen had no 3D
    assert(!r.place(two, scale, shaped, true).hud);
    r.hud_boxes_.clear(); r.last3d_now_=100; r.threed_=35;
    const auto a=r.place(icon,scale,shaped,true);
    const auto g=r.place(glow,scale,shaped,true);
    const auto b=r.place(two,scale,shaped,true);
    assert(a.hud && g.hud && b.hud);
    assert(a.edge == 658 && g.edge == 658 && b.edge == 658);
    assert(close(b.x-a.x, (two.x0-icon.x0)*shaped));
    assert(close(g.x-a.x, (glow.x0-icon.x0)*shaped));
    assert(close(a.x+(icon.x1-icon.x0)*shaped, 720+(658-720)*scale));
    r.HudGroup(720,480);
    assert(r.hud_elems_.size() == 1 && r.hud_elems_[0].picture_edge == 658);
    r.last3d_now_=100;
    const auto after=r.place(one,scale,shaped,true);
    assert(after.edge == 658 && close(after.x,b.x));
    // Changed projectile drawn immediately after another screen without 3D.
    r.HudGroup(720,480); r.HudGroup(720,480);
    r.last3d_now_=90; r.threed_=31;
    const auto changed=r.place({598,649,88,123,91,false},scale,shaped,true);
    const auto count=r.place({650,674,98,112,92,false},scale,shaped,true);
    assert(changed.hud && count.hud && changed.edge==649 && count.edge==649);
    assert(close(count.x-changed.x, (650-598)*shaped));
    VulkanBackend original;
    original.last3d_now_=100; original.threed_=35;
    const auto uncorrected=original.place(two,1,shaped,false);
    assert(close(uncorrected.x,two.x0)); // original 16:9 shape
    VulkanBackend left;
    left.last3d_now_=100; left.threed_=35;
    assert(left.place({22,240,20,37,101,false},scale,shaped,true).edge < 0);
    assert(left.place({18,174,52,108,102,false},scale,shaped,true).edge < 0);
}
int main() {
    projectile(1,.75f);      // Corrected at 16:9
    projectile(.8f,.60f);   // Corrected + Compact at 16:9
    projectile(.7f,.52f);   // same transform with wide viewport compensation
}
""".replace("FIELDS", fields).replace("FUNCTIONS", functions).replace("DRAW", draw)
with tempfile.TemporaryDirectory() as path:
    p = Path(path)
    (p / "hud.cpp").write_text(test)
    subprocess.run([os.environ.get("CXX", "c++"), "-std=c++20", "-Wall", "-Wextra",
                    "-fsanitize=undefined", "-fno-sanitize-recover=all",
                    str(p / "hud.cpp"), "-o", str(p / "hud")], check=True)
    subprocess.run([str(p / "hud")], check=True)
print("PASS: ammo 10→9, additive glow, first frame after no 3D and weapon switch, Corrected/Compact, original 16:9, left HUD")
