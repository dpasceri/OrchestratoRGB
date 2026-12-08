// A flake of ash on the picture. It has no light of its own: it shows by the fire's
// light on it (firelight.glsl), pale and warm, and only its lit side: turning over, it
// shows broad and bright, then edge-on and thin, then its dark side. The lens spreads
// the ones out of focus.
#include "firelight.glsl"
struct Flake { vec4 pos_life; vec4 vel_turn; vec4 misc; };
layout(std430, binding = 0) readonly buffer Flakes { Flake flakes[]; };
uniform vec2 uRes;
uniform vec2 uBakeSize;
uniform vec2 uShift;
uniform float uMargin;
uniform vec3 uCamPos;
uniform float uPitch;
uniform float uFocal;
uniform vec3 uLens;             // blur at infinity, focus distance, widest blur (picture heights, lumps, picture heights)
uniform sampler2D uPos;         // a = the bed's depth
out vec2 vAt;                   // across the flake: 1 at its rim
out float vSoft;                // how soft its rim is (0 hard .. 1 all blur)
out vec3 vColor;

void main() {
    Flake s = flakes[gl_InstanceID];
    gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
    vAt = vec2(0.0); vSoft = 0.0; vColor = vec3(0.0);
    if (s.pos_life.w <= 0.0) return;
    vec3 v = s.pos_life.xyz - uCamPos;
    float c = cos(uPitch), sn = sin(uPitch);
    float depth = v.z * c - v.y * sn;
    if (depth < 0.6) return;
    float px = uRes.y;
    vec2 pic = uFocal * vec2(v.x, v.y * c + v.z * sn) / depth;          // picture heights from the centre
    vec2 bakeUv = (pic * px + 0.5 * uRes + uMargin) / uBakeSize;
    float turn = s.vel_turn.w;
    float facing = cos(turn);                                       // 1 flat to the lens .. 0 edge-on .. -1 its other side
    float blur = min(abs(uLens.x * (1.0 - uLens.y / depth)), uLens.z) * px;
    float size = s.misc.y * uFocal / depth * px;                    // its half length, pixels
    vec2 axes = vec2(size, size * (0.16 + 0.84 * abs(facing))) + blur + 0.6;
    // its light, spread by the lens; the side turned down to the bed is the lit one
    float lit = smoothstep(-0.25, 0.6, sin(turn + 0.6 + 6.2832 * s.misc.z));
    float spread = (size * size * (0.16 + 0.84 * abs(facing))) / (axes.x * axes.y);
    float age = s.misc.x - s.pos_life.w;
    float fade = smoothstep(0.0, 0.5, age) * smoothstep(0.0, 1.5, s.pos_life.w);
    float hidden = smoothstep(-0.02, 0.10, depth - textureLod(uPos, bakeUv, 0.0).a);
    float show = (0.12 + 0.88 * lit) * spread * fade * (1.0 - hidden);
    if (show < 0.02 || bakeUv.y > 1.02) return;                    // too thin to see: not drawn
    vColor = vec3(0.80, 0.74, 0.68) * fireLight(bakeUv) * show;
    float lean = 6.2832 * s.misc.z + 0.6 * turn;
    vec2 along = vec2(cos(lean), sin(lean)), across = vec2(-along.y, along.x);
    vec2 corner = vec2(gl_VertexID & 1, gl_VertexID >> 1) * 2.0 - 1.0;
    vAt = corner;
    vSoft = clamp((blur + 0.6) / axes.y, 0.0, 1.0);
    vec2 at = pic * px - uShift + along * corner.x * axes.x + across * corner.y * axes.y;
    gl_Position = vec4(at / (0.5 * uRes), 0.0, 1.0);
}
