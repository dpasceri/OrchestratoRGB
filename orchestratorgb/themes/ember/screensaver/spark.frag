in vec2 vAt;
in vec2 vSize;
in vec3 vColor;
out vec4 color;
void main() {
    float d = length(vec2(max(abs(vAt.x) - vSize.x, 0.0), vAt.y));
    // along its streak a spark thins and dims toward where it came from: a tail, not a pill
    float head = vSize.x > 0.5 ? clamp(0.5 + 0.5 * vAt.x / vSize.x, 0.0, 1.0) : 1.0;
    float soft = smoothstep(1.6, 4.0, vSize.y);                 // 0 in focus .. 1 a disc
    float r = vSize.y * mix(mix(0.5, 1.0, head), 1.0, soft);      // (a disc drawn out by its motion keeps its width)
    // out of focus: a soft disc, even in its middle and melting away at its edge.
    // In focus: a point with a soft fall.
    float disc = 1.35 * smoothstep(r, 0.45 * r, d);
    float point = exp(-1.6 * d * d / (r * r));
    color = vec4(vColor * mix(mix(0.3, 1.0, head), 1.0, soft) * mix(point * 1.6, disc, soft), 1.0);
}
