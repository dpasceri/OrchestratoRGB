// The picture: the chamber, the embers and their glow, in linear light, to the screen's 8
// bits. Each channel keeps its value up to a knee and rolls off softly above it, so where
// embers crowd the light runs toward gold, as fire does, never to a flat white.
uniform sampler2D uChamber;
uniform sampler2D uEmbers;
uniform sampler2D uBloom;
uniform float uBloomGain;
in vec2 uv;
out vec4 fragColor;
vec3 shoulder(vec3 c) {
    const float knee = 0.62;
    vec3 over = max(c - knee, 0.0);
    return min(c, vec3(knee)) + (1.0 - knee) * (1.0 - exp(-over / (1.0 - knee)));
}
void main() {
    vec3 c = texture(uChamber, uv).rgb + texture(uEmbers, uv).rgb + uBloomGain * texture(uBloom, uv).rgb;
    fragColor = vec4(pow(clamp(shoulder(max(c, 0.0)), 0.0, 1.0), vec3(1.0 / 2.2)), 1.0);
}
