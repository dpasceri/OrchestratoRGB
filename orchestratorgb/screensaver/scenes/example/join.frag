in vec2 uv;
out vec4 color;
uniform sampler2D uSoft;
uniform sampler2D uTrails;
void main() {
    color = vec4(texture(uSoft, uv).rgb + texture(uTrails, uv).rgb, 1.0);
}
