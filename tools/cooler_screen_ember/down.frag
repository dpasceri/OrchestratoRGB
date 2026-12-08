// A smaller copy: each texel the mean of the 4 x 4 below it.
uniform sampler2D uFrom;
in vec2 uv;
out vec4 fragColor;
void main() {
    vec2 px = 1.0 / vec2(textureSize(uFrom, 0));
    vec3 sum = vec3(0.0);
    for (int y = -1; y <= 1; y += 2) for (int x = -1; x <= 1; x += 2)
        sum += texture(uFrom, uv + px * vec2(x, y)).rgb;      // four bilinear reads: sixteen texels
    fragColor = vec4(sum * 0.25, 1.0);
}
