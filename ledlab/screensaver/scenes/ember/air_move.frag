// Every frame, on a small grid over the whole picture: the air moves. Out: its velocity
// (picture heights a second; r through each cell's left side, g through its foot) before
// air_press.comp and air_still.frag take out of it whatever would squeeze the air or
// pull it apart.
// Hot gas is lighter than the air round it and rises; where it shears past still air it
// rolls up into curls, and the curls are kept from melting into the grid; gusts push it
// across the picture; the room's own slow eddies never let it stand.
#include "lib/noise.glsl"
#include "air.glsl"
in vec2 uv;
out vec4 color;
uniform sampler2D uVel;         // the air's velocity a moment ago
uniform sampler2D uGas;         // what the air carries: r smoke, g heat
uniform vec2 uSpan;             // the grid's width and height, picture heights
uniform float uDt;
uniform float uAirT;            // the room's clock (wrapped)
uniform vec2 uWind[5];          // the gusts at five places across the bed, left to right: push to the right, strength
const float LIFT = 5.5;         // how hard heat lifts (picture heights a second, each second, at heat 1)
const float CURL = 0.30;        // how strongly a curl holds itself together
const float PUSH = 0.45;        // a gust's push
const float ROOM = 0.020;       // the room's eddies
const float SETTLE = 2.6;       // seconds for moving air to come back to the room's own pace

float spin(vec2 at, vec2 texel) {
    return (textureLod(uVel, at + vec2(texel.x, 0.0), 0.0).g - textureLod(uVel, at - vec2(texel.x, 0.0), 0.0).g)
         - (textureLod(uVel, at + vec2(0.0, texel.y), 0.0).r - textureLod(uVel, at - vec2(0.0, texel.y), 0.0).r);
}

// the air that is at `at` now was somewhere else a moment ago (followed back round the bend):
// what it had there, it has brought here
vec2 carried(vec2 at, vec2 texel) {
    vec2 mid = airVel(uVel, at - 0.5 * uDt * airVel(uVel, at) / uSpan);
    vec2 from = at - uDt * mid / uSpan;
    return vec2(airRead(uVel, from + vec2(0.5 * texel.x, 0.0)).r, airRead(uVel, from + vec2(0.0, 0.5 * texel.y)).g);
}

void main() {
    vec2 texel = 1.0 / vec2(textureSize(uVel, 0));
    vec2 left = uv - vec2(0.5 * texel.x, 0.0), foot = uv - vec2(0.0, 0.5 * texel.y);
    vec2 v = vec2(carried(left, texel).x, carried(foot, texel).y);
    v.y += LIFT * textureLod(uGas, foot, 0.0).g * uDt;
    float w = spin(uv, texel);
    vec2 toward = vec2(abs(spin(uv + vec2(texel.x, 0.0), texel)) - abs(spin(uv - vec2(texel.x, 0.0), texel)),
                       abs(spin(uv + vec2(0.0, texel.y), texel)) - abs(spin(uv - vec2(0.0, texel.y), texel)));
    float steep = length(toward);
    if (steep > 1e-6) v += CURL * uDt * w * vec2(toward.y, -toward.x) / steep;
    vec2 p = (uv - 0.5) * uSpan;
    float across = clamp(p.x * 1.45 + 2.0, 0.0, 3.999);
    int i = int(across);
    vec2 wind = mix(uWind[i], uWind[i + 1], across - float(i));
    v.x += PUSH * wind.x * uDt;
    vec2 room = ROOM * curl(p * 2.3 + 7.0, uAirT) + (0.012 + 0.10 * wind.y) * curl(p * 6.1 - 3.0, uAirT * 2.1 + 5.0);
    v += (room - v) * (1.0 - exp(-uDt / SETTLE));
    if (gl_FragCoord.y < 1.0) v.y = 0.0;                          // the picture's foot is closed: air comes in from the sides
    color = vec4(clamp(v, -4.0, 4.0), 0.0, 1.0);
}
