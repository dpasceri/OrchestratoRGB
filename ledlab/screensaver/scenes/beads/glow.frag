// Light in the pool, part 2: one disc's light at this place of the pool.
flat in vec4 vSpot;
flat in vec2 vAt;
in vec2 vMap;
out vec4 color;
uniform sampler2D uPal;
void main() {
    float z = 1.0 / vMap.y;
    float x = length(vec2(vMap.x * z, z) - vAt) / vSpot.x;
    // a lens's disc is brightest at its rim; a stain is brightest in its middle
    float shape = vSpot.w < 0.5 ? smoothstep(1.0, 0.82, x) * (0.55 + 0.45 * x * x) : exp(-2.2 * x * x);
    vec3 P = textureLod(uPal, vec2(clamp(vSpot.z, 0.0, 1.0) * (255.0 / 256.0) + 0.5 / 256.0, 0.5), 0.0).rgb;
    if (vSpot.w < 0.5) P = mix(P, vec3(1.0), 0.35);
    color = vec4(P * vSpot.y * shape, 0.0);
}
