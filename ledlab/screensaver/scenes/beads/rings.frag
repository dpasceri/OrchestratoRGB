// The pool's rings, part 2: one landing's train of rings at this place of the pool,
// as the slope it gives the surface (added to every other landing's).
// Behind a front that runs out at RING_SPEED come a few crests, each lower than the
// one before; they grow longer and lower as they run, and the middle falls calm.
#include "pool.glsl"
flat in vec4 vRing;
flat in vec2 vAt;
in vec2 vMap;
out vec4 color;
void main() {
    float z = 1.0 / vMap.y;
    vec2 q = vec2(vMap.x * z, z) - vAt;
    float rho = length(q), since = vRing.x, r = vRing.y;
    float wave = RING_WAVE * (0.5 + 0.5 * r / 0.06) * (1.0 + 0.22 * since);       // a crest to the next
    float front = RING_SPEED * since + r;
    // Far away a row of this map (and of the screen) spans more pool than a ripple is long: a ripple that
    // fine cannot be shown, only flickered. So a ripple counts for less the fewer rows it has, and not at all under three.
    float row = z * z * (MAP_V1 - MAP_V0) / float(MAP_H);
    float x = (front - rho) / wave, slope = 0.0, height = 0.0;
    float life = RING_LIFE * clamp(r / 0.05, 0.55, 1.0);           // a pearl's rings are gone sooner than a bead's
    if (x > 0.0 && x < 10.0) {
        float e3 = exp(-3.0 * x), e5 = exp(-RING_CALM * x), s = sin(6.2832 * x), c = cos(6.2832 * x);
        float dW = 6.2832 * c * (1.0 - e3) * e5 + s * (3.0 * e3 * e5 - RING_CALM * (1.0 - e3) * e5);
        float steep = RING_STEEP * min(r / 0.05, 1.3) * exp(-since / RING_FADE) * smoothstep(life, life - 3.0, since)
                      * min(since / 0.12, 1.0) / sqrt(1.0 + front / 0.10) * smoothstep(3.0, 8.0, wave / row);
        slope = -steep * dW / 6.2832; height = steep * wave * s * (1.0 - e3) * e5 / 6.2832;
    }
    // the crown: where the body went in, the pool's rim stands up for a moment and runs out fast, one steep crest
    float wide = 0.30 * r, y = (rho - (r + CROWN_SPEED * since)) / wide;
    float crown = CROWN_STEEP * min(since / 0.08, 1.0) * exp(-since / CROWN_FADE) * min(vRing.z / 0.3, 1.2) * exp(-y * y)
                  * smoothstep(1.0, 3.0, wide / row);
    slope -= 2.33 * crown * y; height += 1.165 * crown * wide;
    if (slope == 0.0) discard;
    color = vec4(slope * q / max(rho, 1e-5), height, 0.0);
}
