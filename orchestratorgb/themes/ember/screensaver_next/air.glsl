// The air over the bed is kept as a small picture of its own (air_*.frag, air_press.comp).
// Reading it between its cells, when the air carries something along, must not blur what
// it carries: a cubic through the sixteen cells round the point (nine reads), held inside
// what the nearest four hold so that nothing rings.
#ifndef EMBER_AIR
#define EMBER_AIR
// The air's velocity at a point of its field (0..1 across it), picture heights a second.
// Each cell keeps the flow through its left side (r) and through its foot (g), not the
// flow at its middle: kept so, air_press.comp can make what enters a cell equal what
// leaves it exactly, with no ripple from cell to cell.
vec2 airVel(sampler2D vel, vec2 at) {
    vec2 half_ = 0.5 / vec2(textureSize(vel, 0));
    return vec2(textureLod(vel, at + vec2(half_.x, 0.0), 0.0).r, textureLod(vel, at + vec2(0.0, half_.y), 0.0).g);
}
vec4 airRead(sampler2D tex, vec2 at) {
    vec2 size = vec2(textureSize(tex, 0));
    vec2 pos = at * size, c = floor(pos - 0.5) + 0.5, f = pos - c;
    vec2 w0 = f * (-0.5 + f * (1.0 - 0.5 * f)), w1 = 1.0 + f * f * (-2.5 + 1.5 * f);
    vec2 w2 = f * (0.5 + f * (2.0 - 1.5 * f)), w3 = f * f * (-0.5 + 0.5 * f);
    vec2 w12 = w1 + w2;
    vec2 t0 = (c - 1.0) / size, t3 = (c + 2.0) / size, t12 = (c + w2 / w12) / size;
    vec4 sum = textureLod(tex, vec2(t0.x, t0.y), 0.0) * (w0.x * w0.y) + textureLod(tex, vec2(t12.x, t0.y), 0.0) * (w12.x * w0.y)
             + textureLod(tex, vec2(t3.x, t0.y), 0.0) * (w3.x * w0.y) + textureLod(tex, vec2(t0.x, t12.y), 0.0) * (w0.x * w12.y)
             + textureLod(tex, vec2(t12.x, t12.y), 0.0) * (w12.x * w12.y) + textureLod(tex, vec2(t3.x, t12.y), 0.0) * (w3.x * w12.y)
             + textureLod(tex, vec2(t0.x, t3.y), 0.0) * (w0.x * w3.y) + textureLod(tex, vec2(t12.x, t3.y), 0.0) * (w12.x * w3.y)
             + textureLod(tex, vec2(t3.x, t3.y), 0.0) * (w3.x * w3.y);
    ivec2 i = ivec2(c), top = ivec2(size) - 1;
    vec4 a = texelFetch(tex, clamp(i, ivec2(0), top), 0), b = texelFetch(tex, clamp(i + ivec2(1, 0), ivec2(0), top), 0);
    vec4 d = texelFetch(tex, clamp(i + ivec2(0, 1), ivec2(0), top), 0), e = texelFetch(tex, clamp(i + ivec2(1, 1), ivec2(0), top), 0);
    return clamp(sum, min(min(a, b), min(d, e)), max(max(a, b), max(d, e)));
}

// Reading a soft thing kept small (the smoke's light) for the full picture: smooth
// between its cells (a cubic, four reads), so no grid shows in it.
vec4 softRead(sampler2D tex, vec2 at) {
    vec2 size = vec2(textureSize(tex, 0));
    vec2 st = at * size - 0.5, i = floor(st), f = st - i;
    vec2 w0 = (1.0 - f) * (1.0 - f) * (1.0 - f) / 6.0, w1 = (4.0 - 6.0 * f * f + 3.0 * f * f * f) / 6.0;
    vec2 w2 = (1.0 + 3.0 * f + 3.0 * f * f - 3.0 * f * f * f) / 6.0, w3 = f * f * f / 6.0;
    vec2 g0 = w0 + w1, g1 = w2 + w3;
    vec2 h0 = (i - 0.5 + w1 / g0 + 0.5) / size, h1 = (i + 1.5 + w3 / g1 + 0.5) / size;
    return g0.y * (g0.x * textureLod(tex, vec2(h0.x, h0.y), 0.0) + g1.x * textureLod(tex, vec2(h1.x, h0.y), 0.0))
         + g1.y * (g0.x * textureLod(tex, vec2(h0.x, h1.y), 0.0) + g1.x * textureLod(tex, vec2(h1.x, h1.y), 0.0));
}
#endif
