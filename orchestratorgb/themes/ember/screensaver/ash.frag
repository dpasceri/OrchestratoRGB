in vec2 vAt;
in float vSoft;
in vec3 vColor;
out vec4 color;
void main() {
    float d = length(vAt);
    color = vec4(vColor * smoothstep(1.0, 1.0 - max(vSoft, 0.08), d), 1.0);
}
