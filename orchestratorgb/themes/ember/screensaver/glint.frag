in vec2 vAt;
in float vRadius;
in vec3 vColor;
out vec4 color;
void main() {
    float d2 = dot(vAt, vAt) / (vRadius * vRadius);
    color = vec4(vColor * exp(-1.4 * d2), 1.0);
}
