// Bake, once: a soft thing (a matte, a flame's light on the bed) kept at half size.
in vec2 uv;
out vec4 color;
uniform sampler2D uFull;
void main() { color = textureLod(uFull, uv, 1.0); }
