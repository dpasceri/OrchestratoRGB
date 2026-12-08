// The moon's own frame, for its bake (moon_relief.frag, moon_light.frag). The bake draws
// the disc once, over a square picture whose middle is the disc's middle and whose edges
// lie uMoonPad radii out. On that picture x runs right, y up, z toward the eye; a point m
// of it (in radii) is the moon's surface seen there.
#ifndef FIREFLY_MOON
#define FIREFLY_MOON
uniform vec2 uMoonEast;          // on the picture, the way the moon's east lies (toward the sun: its lit limb)
uniform vec2 uMoonFace;          // libration: latitude and longitude (rad) of the moon's point that faces the eye
uniform float uMoonPad;          // the bake's picture reaches this many radii from its middle
uniform vec3 uMoonSun;           // toward the sun from the moon, in the picture's frame

vec2 bakeUV(vec2 m) { return m / (2.0 * uMoonPad) + 0.5; }
vec2 bakeM(vec2 uv) { return (uv * 2.0 - 1.0) * uMoonPad; }

// the point of the sphere seen at m (beyond the edge: the edge itself)
vec3 sphereAt(vec2 m) {
    float r2 = dot(m, m);
    if (r2 > 1.0) { m *= inversesqrt(r2); r2 = 1.0; }
    return vec3(m, sqrt(1.0 - r2));
}

// the picture's frame -> the moon's own: x toward its east limb, y its north pole, z out of
// the middle of its near side (latitude 0, longitude 0)
vec3 bodyAt(vec3 n) {
    vec2 e = uMoonEast, north = vec2(-e.y, e.x);
    vec3 b = vec3(dot(n.xy, e), dot(n.xy, north), n.z);
    float cp = cos(uMoonFace.x), sp = sin(uMoonFace.x), cl = cos(uMoonFace.y), sl = sin(uMoonFace.y);
    b = vec3(b.x, b.y * cp + b.z * sp, b.z * cp - b.y * sp);
    return vec3(b.x * cl + b.z * sl, b.y, b.z * cl - b.x * sl);
}

// a place on the moon (latitude, longitude in degrees, east positive) as a direction in its frame
vec3 selene(float lat, float lon) {
    float a = radians(lat), o = radians(lon);
    return vec3(cos(a) * sin(o), sin(a), cos(a) * cos(o));
}
#endif
