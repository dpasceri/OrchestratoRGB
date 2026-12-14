#include "lib/noise.glsl"
#include "lib/color.glsl"
#include "lib/room.glsl"
in vec2 uv;
out vec4 color;
uniform vec2 uRes;
uniform float uTime;
uniform vec3 uWaveWay;       // the room's wave (field.py): its way through the room,
uniform float uWaveMm;       // its length in millimetres,
uniform float uWaveTurn;     // and how far the show is through its round (frame.turn)
void main() {
    vec2 p = (uv - 0.5) * vec2(uRes.x / uRes.y, 1.0);          // centred, 1.0 = the picture's height
    float haze = fbm(vec3(p * 1.4, uTime * 0.05), 4, 0.5);
    vec2 lamp = vec2(0.9 * sin(uTime * 0.11), 0.25 * sin(uTime * 0.07));
    float light = 0.05 / (0.02 + dot(p - lamp, p - lamp));
    // field.py's wave(), asked for this pixel's place in the room: the same wave the lights ride
    float swell = 0.5 + 0.5 * sin(6.2831853 * (uWaveTurn - dot(roomAt(uv), uWaveWay) / uWaveMm));
    float lit = swell * swell;                                 // a broad band of light where the wave is high
    color = vec4(p3rgb8(20.0, 60.0, 160.0) * (0.02 * haze * haze * (0.3 + 1.7 * swell) + 0.03 * lit * (0.35 + 0.65 * haze)
                                              + 0.004 * light * haze), 1.0);
}
