// Bake, once: what each point of the bed looks like at two levels of heat (two
// outputs), in perfect focus. The live picture later only looks up, per pixel, how
// hot the fire is there now.
#include "scene.glsl"
#include "glow.glsl"
layout(location = 0) out vec4 o0;
layout(location = 1) out vec4 o1;
uniform sampler2D uGeo;
uniform float uHeat[2];
uniform int uMode;              // 0: the two heats; 1, 3: extras (see the end); 2: bare shape
uniform vec3 uFlame[3];         // where the three flames that light the bed stand (world)
uniform float uMatteDepth[3];   // how far from the lens the three flames with a baked matte stand
uniform vec2 uHeart;            // the middle of the fire on the ground (x, z)

vec3 normalAt(vec3 p, float eps) {
    const vec2 k = vec2(1.0, -1.0);
    return normalize(k.xyy * mapFine(p + k.xyy * eps) + k.yyx * mapFine(p + k.yyx * eps)
                   + k.yxy * mapFine(p + k.yxy * eps) + k.xxx * mapFine(p + k.xxx * eps));
}

vec3 coarseNormal(vec3 p) {
    const vec2 k = vec2(1.0, -1.0);
    const float eps = 0.03;
    return normalize(k.xyy * mapCoarse(p + k.xyy * eps) + k.yyx * mapCoarse(p + k.yyx * eps)
                   + k.yxy * mapCoarse(p + k.yxy * eps) + k.xxx * mapCoarse(p + k.xxx * eps));
}

void main() {
    vec4 geo = texelFetch(uGeo, ivec2(gl_FragCoord.xy), 0);
    o0 = o1 = vec4(0.0);
    if (geo.a > 9000.0) return;
    if (uMode == 3) {
        // extras: 1 where the bed is nearer to the lens than each standing flame (it hides the flame)
        for (int k = 0; k < 3; k++) o0[k] = step(geo.a, uMatteDepth[k] - 0.10);
        o0.a = 1.0;
        return;
    }
    vec3 pos = geo.xyz;
    float z = geo.a;
    vec3 n = normalAt(pos, 0.0016 + 0.0003 * z);
    vec3 nBig = coarseNormal(pos);
    mapFine(pos);
    int idx = gIdx;
    vec3 loc = gLoc;
    Crack cr = gCrack;
    float d2 = gD2;

    // how open the point is: to the air (ao) and to the hot inside of the pile (below)
    float ao = 1.0;
    for (int i = 1; i <= 4; i++) {
        float h = 0.035 * float(i * i);
        ao *= clamp(0.35 + 0.65 * mapCoarse(pos + nBig * h) / h, 0.0, 1.0);
    }
    vec3 down = normalize(nBig + vec3(0.0, -1.3, 0.0) + 1e-4);
    float below = clamp(mapCoarse(pos + down * 0.22) / 0.22, 0.0, 1.0) * clamp(mapCoarse(pos + down * 0.5) / 0.5 + 0.3, 0.0, 1.0);

    float cool, ash, dark, cBottom, spillFall, envW, cEnv, hottest = 1.0;
    float faceCool, catchW = 0.0, sheenNear = 0.0, sheenFar = 0.0, cFar = 0.3, bedLight = 1.0;
    vec3 view = normalize(uCamPos - pos);
    // the fire is not even: slow hot and dead regions across the bed, and veins inside the lumps
    float zone = smoothstep(0.30, 0.70, fbm(vec3(pos.xz * 0.42, pos.y * 0.5) + 3.0, 3, 0.5));
    float vein = smoothstep(0.30, 0.70, fbm(pos * 2.1 + 17.0, 3, 0.5));
    float away = smoothstep(0.9, 5.0, length(pos.xz - uHeart));     // the fire dies down toward its edges
    away = max(away, 0.75 * smoothstep(-1.2, -3.4, pos.x));         // ... and the left of the bed lies cooler: somewhere for the eye to rest
    if (idx < 0) {
        // the deep bed under the lumps: crumbled embers, the hottest thing there is
        float grit = fbm(pos.xz * 5.0, 4, 0.55);
        vec4 knob = texture(uVoro, vec3(pos.xz * 0.62, 0.37));
        cool = 0.14 + 0.50 * grit + 0.5 * (zone - 0.5) + 0.30 * smoothstep(0.1, 0.6, d2)
             - 0.40 * (1.0 - smoothstep(0.0, 0.12, knob.r)) + 0.7 * (knob.b - 0.5) + 0.7 * smoothstep(0.72, 0.9, knob.a)
             + 0.95 * away;
        ash = 0.0; dark = 0.05; cBottom = cool; spillFall = 0.0; faceCool = cool;
        envW = 0.25; cEnv = -0.1;
    } else {
        Lump L = lumps[idx];
        float bias = L.m.w;
        float up = nBig.y;
        float bury = smoothstep(0.40, -0.35, pos.y - L.e.x);
        float close = smoothstep(0.34, 0.02, d2);
        float mottle = fbm(loc * vec3(3.0, 6.0, 6.0) + L.h_id.w * 9.0, 4, 0.55) - 0.5;
        // the wood's grain shows in the charcoal as fine striations (on a log's end: its rings)
        vec3 wood = woodFrame(L, loc);
        float stri;
        if (L.m.x < 0.5) stri = 0.6 * gnoise(vec2(loc.y * 170.0 + loc.z * 60.0, loc.x * 3.5)) + 0.4 * gnoise(vec2(loc.z * 300.0 - loc.y * 110.0, loc.x * 5.0));
        else if (abs(loc.x) > L.h_id.x - 0.12) stri = 0.6 * gnoise(vec2(wood.y * 190.0, wood.z * 4.0)) + 0.4 * gnoise(vec2(wood.y * 60.0, wood.z * 40.0));
        else stri = 0.6 * gnoise(vec2(wood.z * L.h_id.y * 180.0, loc.x * 3.5)) + 0.4 * gnoise(vec2(wood.z * L.h_id.y * 320.0, loc.x * 6.0));
        // a point is hot where it sees other hot coal instead of the cold dark: in the
        // cracks, in the nooks between lumps, down in the pile
        float body = 1.12 + bias + 0.55 * (zone - 0.5) + 0.62 * away + 0.26 * smoothstep(-0.3, 0.9, up)
                   - 0.42 * close - 0.42 * bury - 0.30 * (1.0 - ao);
        float fineMottle = fbm(loc * vec3(14.0, 30.0, 30.0) + 5.0, 3, 0.6) - 0.5;
        float face = body + 0.08 * (cr.rnd.y - 0.5) + 0.40 * mottle + 0.22 * fineMottle - 0.10 * exp(-cr.edge / 0.03)
                   + 0.16 * (fbm(loc * vec3(70.0, 150.0, 150.0) + 21.0, 3, 0.65) - 0.5) + 0.06 * stri;
        float grit = fbm(loc * vec3(40.0, 85.0, 85.0), 3, 0.6) - 0.5;
        float pores = fbm(loc * vec3(110.0, 230.0, 230.0) + 3.0, 3, 0.65) - 0.5;         // the finest grain the picture can hold
        // a wide crack shows more of the hot inside than a hairline; a hollow where a block fell out, most
        cBottom = body - 0.18 * smoothstep(-0.3, 0.9, up) - 0.62 - 0.75 * (vein - 0.5) - 0.30 * cr.gape - 0.15 * cr.hollow;
        // inside a crack the light comes from the depths: dark charcoal under the lip, hotter and hotter down the wall
        float inside = smoothstep(0.02, 0.12, cr.groove);
        float wall = cBottom + 0.80 * pow(1.0 - cr.deep, 1.5) + 0.30 * grit + 0.22 * pores;
        cool = mix(face, wall, inside) - 0.2 * cr.hair * (1.0 - inside);
        faceCool = face;
        hottest = mix(0.70 + 0.12 * mottle, 1.0, inside);      // a face in the open air never reaches the gold of a crack
        if (L.m.x > 0.5) {      // a log's burnt-out heart is a furnace
            float r = length(loc.yz);
            float heart = 1.0 - smoothstep(L.e.z * 0.9, L.e.z * 2.2, r);
            cool -= 0.75 * heart;
            cBottom -= 0.4 * heart;
        }
        // what the glow in the nearest crack does to the charcoal round it: a soft wash over the
        // face, and a bright catch on the block's edge and the top of the crack's wall
        float open = smoothstep(0.15, 0.7, cr.lipGape);            // a hairline lights nothing round it
        float core = L.m.x > 0.5 ? smoothstep(L.e.z * 1.2, L.e.z * 3.0, length(loc.yz)) : 1.0;     // 0 in a log's burnt-out heart
        spillFall = (0.7 * exp(-cr.edge / 0.05) + 0.3 * exp(-cr.edge / 0.16)) * (1.0 - inside) * (0.25 + 0.75 * open);
        catchW = (exp(-cr.edge / 0.006) * (1.0 - inside) * open + 0.7 * inside * (1.0 - cr.deep) * smoothstep(0.15, 0.7, cr.gape)) * core;
        // ash: a pale dust that grades softly, thicker on faces that look up, along the edges
        // of the blocks and where the coal is cool; it lies in the grain
        float soft = fbm(loc * vec3(5.0, 9.0, 9.0) + L.h_id.w * 3.0, 3, 0.5);
        float dust = fbm(loc * vec3(46.0, 90.0, 90.0) + 11.0, 4, 0.6) - 0.5;
        ash = clamp(0.30 + 0.35 * smoothstep(-0.2, 0.9, up) + 0.30 * open * exp(-cr.edge / 0.035) + 0.9 * (soft - 0.5)
                    + 0.30 * (face - 1.1) + 0.16 * dust + 0.09 * stri, 0.0, 1.0) * (1.0 - inside);
        ash *= core;                                               // none in the furnace of a log's heart
        dark = 0.034 * (0.8 + 0.2 * stri);
        envW = ((0.5 - 0.5 * up) * below * 0.5 + 0.4 * close) * (0.3 + 0.7 * max(bury, close)) * (1.0 - 0.6 * away);
        cEnv = -0.05 + 0.3 * bias + 0.9 * (zone - 0.5);
        // carbon's dull sheen, seen at a grazing angle: it mirrors the glow next to it and the bed beyond
        float graze = 0.03 + 0.55 * pow(1.0 - clamp(dot(n, view), 0.0, 1.0), 4.0);
        vec3 mirror = reflect(-view, n);
        float matte = (1.0 - 0.75 * ash) * (0.7 + 0.3 * stri) * (1.0 - inside) * core * ao;
        sheenNear = graze * exp(-cr.edge / 0.07) * matte * (0.2 + 0.8 * open);
        sheenFar = graze * smoothstep(-0.1, 0.5, mirror.z) * smoothstep(-0.5, 0.1, mirror.y) * ao * matte;
        cFar = 0.28 + 0.9 * (zone - 0.5) + 0.5 * away;
        bedLight = 1.0 - 0.75 * smoothstep(0.30, 0.60, bias);      // the dark lumps in front stay dark
    }

    if (uMode == 2) {
        // a look at the bare shape (EMBER_VIEW=clay)
        vec3 l = normalize(vec3(-0.5, 0.8, -0.4));
        float lit = (0.08 + 0.9 * max(dot(n, l), 0.0)) * ao;
        o0 = o1 = vec4(vec3(lit) * mix(vec3(1.0), vec3(1.0, 0.5, 0.2), cr.groove), 1.0);
    } else if (uMode == 0) {
        vec4 outs[2];
        for (int k = 0; k < 2; k++) {
            float H = uHeat[k];
            float thin = ash * (1.0 - 0.6 * smoothstep(-0.1, 0.4, H - faceCool));      // a face that glows burns its ash off
            vec3 emit = emberGlow(min(H - cool, hottest)) * (1.0 - 0.80 * thin);
            vec3 gap = emberGlow(H - cBottom - 0.04);                                  // the glow down in the nearest crack
            vec3 light = gap * ((0.30 + 0.5 * thin) * spillFall + 1.6 * catchW) + emberGlow(H - cEnv) * 0.5 * envW
                       + emberGlow(H - cFar + 0.08) * 0.15 * bedLight;                                    // and the whole bed's glow, faintly, on everything
            // ash is pale: it takes some of the white out of the fire's light back
            light = mix(light, vec3(luma(light)) * vec3(1.0, 0.84, 0.70) * 1.5, 0.6 * thin);
            light /= 1.0 + 0.9 * luma(light);                 // the camera's eye, not the coal's: lit ash never burns out
            vec3 shine = gap * (0.42 * sheenNear) + emberGlow(H - cFar) * (0.40 * sheenFar);
            shine = mix(shine, vec3(luma(shine)) * vec3(1.0, 0.90, 0.80), 0.5);        // silvery
            outs[k] = vec4(emit + mix(dark, 0.36, thin) * ao * light + shine, 1.0);
        }
        o0 = outs[0]; o1 = outs[1];
    } else {
        // extras, blurred like the picture: where on the bed (x, z, and a 1 to divide by),
        // and how much each standing flame lights this point
        o0 = vec4(pos.x, pos.z, 1.0, 1.0);
        vec3 lit = vec3(0.0);
        for (int k = 0; k < 3; k++) {
            vec3 to = uFlame[k] - pos;
            float dist2 = dot(to, to);
            vec3 l = to * inversesqrt(dist2);
            float diff = max(dot(n, l), 0.0);
            vec3 hv = normalize(l + view);
            float sheen = pow(max(dot(n, hv), 0.0), 24.0) * 0.6;
            float shadow = clamp(mapCoarse(pos + l * 0.12) / 0.12, 0.0, 1.0) * clamp(mapCoarse(pos + l * 0.35) / 0.3, 0.0, 1.0);
            lit[k] = (mix(dark, 0.30, ash) * diff + 0.02 * sheen) * ao * shadow / (0.15 + dist2);
        }
        o1 = vec4(lit, 1.0);
    }
}
