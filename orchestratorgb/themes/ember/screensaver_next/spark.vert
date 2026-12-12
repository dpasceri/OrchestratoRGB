// A spark on the picture: a short streak (it moves while the shutter is open),
// spread by the lens into a disc when it is out of focus: the further from the
// plane of focus, the wider and fainter.
#include "glow.glsl"
struct Spark { vec4 pos_life; vec4 vel_heat; vec4 misc; };
layout(std430, binding = 0) readonly buffer Sparks { Spark sparks[]; };
uniform vec2 uRes;
uniform vec2 uBakeSize;
uniform vec2 uShift;
uniform float uMargin;
uniform vec3 uCamPos;
uniform float uPitch;
uniform float uFocal;
uniform vec3 uLens;             // blur at infinity, focus distance, widest blur (picture heights, lumps, picture heights)
uniform float uShutter;         // seconds
uniform float uPower;           // a spark's light, in pixels of full brightness at 2160 lines
uniform sampler2D uPos;         // a = the bed's depth
out vec2 vAt;                   // pixels from the streak's middle: along it, across it
out vec2 vSize;                 // the streak's half length and its radius, pixels
out vec3 vColor;

vec3 toPicture(vec3 world) {    // x, y in picture heights from the centre; depth
    vec3 v = world - uCamPos;
    float c = cos(uPitch), s = sin(uPitch);
    float depth = v.z * c - v.y * s;
    return vec3(uFocal * v.x / depth, uFocal * (v.y * c + v.z * s) / depth, depth);
}

void main() {
    Spark s = sparks[gl_InstanceID];
    gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
    vAt = vec2(0.0); vSize = vec2(0.0, 1.0); vColor = vec3(0.0);
    if (s.pos_life.w <= 0.0) return;
    vec3 a = toPicture(s.pos_life.xyz), b = toPicture(s.pos_life.xyz - s.vel_heat.xyz * uShutter);
    if (a.z < 0.35 || b.z < 0.35) return;
    float px = uRes.y;                                           // pixels per picture height
    float blur = min(abs(uLens.x * (1.0 - uLens.y / a.z)), uLens.z) * px;
    float core = 0.55 * s.misc.w * px / 2160.0;
    float radius = sqrt(blur * blur + core * core) + 0.35;
    vec2 pa = a.xy * px, pb = b.xy * px;
    vec2 along = pa - pb;
    float len = length(along);
    along = len > 1e-3 ? along / len : vec2(1.0, 0.0);
    vec2 across = vec2(-along.y, along.x);
    vec2 corner = vec2(gl_VertexID & 1, gl_VertexID >> 1) * 2.0 - 1.0;
    float reach = radius + 1.5;
    vAt = corner * vec2(0.5 * len + reach, reach);
    vSize = vec2(0.5 * len, radius);
    vec2 centre = 0.5 * (pa + pb) - uShift;                      // the picture drifts inside the bake
    vec2 at = centre + along * vAt.x + across * vAt.y;
    // behind the coals it is hidden
    vec2 bakeUv = (0.5 * (pa + pb) + 0.5 * uRes + uMargin) / uBakeSize;
    float hidden = smoothstep(-0.02, 0.10, a.z - textureLod(uPos, bakeUv, 0.0).a);
    // its light, spread over the streak's area; it dims as it cools and in its last moment
    float heat = s.vel_heat.w;
    float area = 3.14159 * radius * radius + 4.0 * 0.5 * len * radius;
    float scale = px / 2160.0;
    // (one nearer than the plane of focus sends the lens more light, by the square of how much nearer:
    // spread into a wide disc it is still seen)
    float nearer = clamp(uLens.y / a.z, 1.0, 3.2);
    float share = min(uPower * scale * scale * s.misc.w * nearer * nearer / area, 0.9);
    if (share * (1.0 - hidden) < 0.0012) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); return; }     // too thin to see: not drawn
    float twinkle = 0.8 + 0.2 * sin(s.misc.z * 50.0 + s.pos_life.w * (14.0 + 20.0 * s.misc.z));
    vColor = emberGlow(heat) * share * twinkle * (1.0 - hidden) * smoothstep(0.0, 0.12, s.pos_life.w);
    gl_Position = vec4(at / (0.5 * uRes), 0.0, 1.0);
}
