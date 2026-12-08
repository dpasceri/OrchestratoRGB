// Every frame: the moved air (air_move.frag) gives way to the pressure (air_press.comp):
// what is left flows round things instead of piling up, which is what rolls a rising
// plume into a mushroom and draws air in at its foot.
in vec2 uv;
out vec4 color;
uniform sampler2D uVel;
uniform sampler2D uPress;
void main() {
    ivec2 c = ivec2(gl_FragCoord.xy);
    float here = texelFetch(uPress, c, 0).r;
    float left = c.x > 0 ? texelFetch(uPress, c - ivec2(1, 0), 0).r : 0.0;
    vec2 v = texelFetch(uVel, c, 0).xy - vec2(here - left, c.y > 0 ? here - texelFetch(uPress, c - ivec2(0, 1), 0).r : 0.0);
    if (c.y == 0) v.y = 0.0;
    color = vec4(v, 0.0, 1.0);
}
