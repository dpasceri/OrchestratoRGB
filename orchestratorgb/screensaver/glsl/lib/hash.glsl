// Random numbers from integers and positions. All return values in 0..1.
#ifndef LIB_HASH
#define LIB_HASH
uint pcg(uint v) {
    uint s = v * 747796405u + 2891336453u;
    uint w = ((s >> ((s >> 28u) + 4u)) ^ s) * 277803737u;
    return (w >> 22u) ^ w;
}
uvec2 pcg2(uvec2 v) {
    v = v * 1664525u + 1013904223u;
    v.x += v.y * 1664525u; v.y += v.x * 1664525u;
    v ^= v >> 16u;
    v.x += v.y * 1664525u; v.y += v.x * 1664525u;
    v ^= v >> 16u;
    return v;
}
uvec3 pcg3(uvec3 v) {
    v = v * 1664525u + 1013904223u;
    v.x += v.y * v.z; v.y += v.z * v.x; v.z += v.x * v.y;
    v ^= v >> 16u;
    v.x += v.y * v.z; v.y += v.z * v.x; v.z += v.x * v.y;
    return v;
}
float hash11(float p) { return float(pcg(floatBitsToUint(p))) * (1.0 / 4294967296.0); }
float hash1u(uint n) { return float(pcg(n)) * (1.0 / 4294967296.0); }
vec2 hash2u(uint n) { uint a = pcg(n); return vec2(a, pcg(a ^ 0x9e3779b9u)) * (1.0 / 4294967296.0); }
vec3 hash3u(uint n) { uint a = pcg(n), b = pcg(a ^ 0x9e3779b9u); return vec3(a, b, pcg(b ^ 0x85ebca6bu)) * (1.0 / 4294967296.0); }
float hash12(vec2 p) { uvec2 q = pcg2(uvec2(ivec2(floor(p)))); return float(q.x ^ q.y) * (1.0 / 4294967296.0); }
vec2 hash22(vec2 p) { return vec2(pcg2(uvec2(ivec2(floor(p))))) * (1.0 / 4294967296.0); }
vec3 hash33(vec3 p) { return vec3(pcg3(uvec3(ivec3(floor(p))))) * (1.0 / 4294967296.0); }
float hash13(vec3 p) { uvec3 q = pcg3(uvec3(ivec3(floor(p)))); return float(q.x) * (1.0 / 4294967296.0); }
#endif
