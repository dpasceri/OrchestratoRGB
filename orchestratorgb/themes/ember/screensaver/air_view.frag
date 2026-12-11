// EMBER_VIEW=air: the air itself. Red: smoke, green: heat, blue: how fast it moves.
in vec2 uv;
out vec4 color;
uniform sampler2D uGas;
uniform sampler2D uVel;
uniform vec2 uRes;
uniform vec2 uBakeSize;
uniform vec2 uShift;
uniform float uMargin;
void main() {
    vec2 bakeUv = (gl_FragCoord.xy + uMargin + uShift) / uBakeSize;
    vec4 gas = textureLod(uGas, bakeUv, 0.0);
    color = vec4(gas.r, gas.g, 0.6 * length(textureLod(uVel, bakeUv, 0.0).xy), 1.0);
}
