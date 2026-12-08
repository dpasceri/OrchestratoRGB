// The moon's ground, drawn ONCE when the scene starts, over the bake's square picture
// (moon.glsl): how high each place of the near side stands and how much light it gives
// back. Nothing here is a picture of the moon. The seas are laid where the real ones lie,
// each by its middle, its size and how dark its basalt is, their shores made ragged; the
// craters are sown in fields of every size, crowded in the old highlands and sparse on the
// seas, a few of them young and bright; the great ones that stand in a young moon's light
// are placed by name, and the brightest young ones have their rays. moon_light.frag then
// lights it.
//   r  height, in thousandths of the moon's radius     g  albedo (1: the bright highlands)
//   b  how much of a sea this is, 0..1                 a  how blue the sea's basalt is, 0..1
#include "lib/noise.glsl"
#include "moon.glsl"
in vec2 uv;
out vec4 o;
uniform int uZero;               // 0. Every loop here starts from it, so the compiler cannot count the loops and
                                 // does not unroll them (unrolled, the bake took most of a second to compile)

// --- the seas: latitude, longitude (degrees, east positive), half their extent north-south and
//     east-west (degrees of arc). The large ragged ones are laid as several overlapping parts, and
//     the seas that run into each other are joined where they do (Tranquillitatis to Serenitatis and
//     to Fecunditatis, Imbrium to Procellarum) ---
const int NSEA = 59;
const vec4 SEA[NSEA] = vec4[NSEA](
    vec4(16.2, 59.1, 7.4, 9.4),                                                        // Crisium
    vec4(-4.5, 51.5, 7.0, 6.0), vec4(-12.5, 51.0, 5.5, 4.5), vec4(-18.0, 54.0, 3.5, 3.5),
    vec4(2.5, 55.5, 4.0, 4.0), vec4(-7.0, 58.0, 4.0, 3.2), vec4(1.1, 58.5, 2.1, 2.1),       // Fecunditatis, Successus
    vec4(2.5, 44.5, 2.2, 3.2),                                                         // (its neck to Tranquillitatis)
    vec4(9.0, 25.5, 6.5, 6.5), vec4(7.5, 31.0, 7.5, 7.5), vec4(4.5, 36.5, 5.5, 5.5),
    vec4(14.0, 32.5, 5.0, 6.0), vec4(18.5, 22.0, 3.2, 3.2),                            // Tranquillitatis, and to Serenitatis
    vec4(19.9, 37.3, 3.0, 3.0), vec4(11.0, 42.5, 2.6, 2.8), vec4(-5.4, 27.5, 3.6, 3.0),     // Amoris, Concordiae, Asperitatis
    vec4(13.7, 44.7, 2.7, 2.7), vec4(23.2, 44.3, 2.0, 2.0), vec4(7.8, 61.9, 1.2, 1.2),      // Palus Somni, Bonitatis, Perseverantiae
    vec4(-15.2, 34.6, 5.4, 5.4),                                                       // Nectaris
    vec4(27.3, 18.4, 10.3, 10.8), vec4(13.2, 4.1, 4.0, 4.0),                           // Serenitatis, Vaporum
    vec4(37.6, 30.8, 4.5, 6.5), vec4(45.1, 27.3, 2.6, 2.6),                            // Somniorum, Mortis
    vec4(46.8, 56.2, 3.0, 3.6), vec4(43.5, 65.2, 1.3, 1.3),                            // Temporis, Spei
    vec4(22.4, 67.6, 2.4, 2.4), vec4(7.5, 68.7, 3.6, 2.6), vec4(1.3, 65.3, 2.4, 2.4),       // Anguis, Undarum, Spumans
    vec4(-1.7, 87.1, 6.0, 6.0), vec4(12.7, 86.5, 5.5, 5.5), vec4(56.9, 81.5, 3.6, 3.6),     // Smythii, Marginis, Humboldtianum
    vec4(-40.0, 85.0, 3.0, 3.0), vec4(-47.0, 93.0, 4.0, 4.0), vec4(-51.0, 80.0, 2.5, 2.5),
    vec4(-44.0, 100.0, 3.0, 3.0),                                                      // Australe, in patches
    vec4(56.0, 25.0, 3.0, 7.0), vec4(57.5, 8.0, 3.2, 9.0), vec4(57.0, -10.0, 3.2, 9.0),
    vec4(56.0, -28.0, 3.0, 9.0), vec4(55.0, 40.0, 2.0, 5.0),                           // Frigoris
    vec4(34.7, -14.9, 17.5, 17.5), vec4(45.0, -31.7, 4.0, 4.0),                        // Imbrium, Iridum
    vec4(25.0, -55.0, 15.0, 13.0), vec4(2.0, -52.0, 11.0, 10.0), vec4(40.0, -55.0, 9.0, 10.0),
    vec4(-8.0, -42.0, 7.0, 8.0), vec4(12.0, -40.0, 9.0, 9.0), vec4(30.0, -38.0, 8.0, 8.0),  // Procellarum
    vec4(-20.6, -17.3, 11.0, 11.0), vec4(-24.5, -38.6, 6.8, 6.8), vec4(-10.5, -22.3, 5.6, 5.6),  // Nubium, Humorum, Cognitum
    vec4(7.8, -30.6, 8.0, 8.0), vec4(12.1, -8.3, 5.0, 5.0), vec4(1.6, 1.0, 4.5, 4.5),       // Insularum, Aestuum, Medii
    vec4(27.4, 0.0, 3.0, 3.0), vec4(-32.0, -27.5, 4.0, 5.0),                           // Putredinis, Epidemiarum
    vec4(-5.2, -68.6, 2.8, 2.8), vec4(51.6, -9.4, 1.6, 1.6));                          // Grimaldi, Plato
// each one's albedo (the highlands are 1) and how blue its basalt is (titanium: Tranquillitatis most)
const vec2 SEA_LOOK[NSEA] = vec2[NSEA](
    vec2(0.40, 0.30),
    vec2(0.50, 0.35), vec2(0.51, 0.30), vec2(0.53, 0.30), vec2(0.50, 0.35), vec2(0.51, 0.30), vec2(0.52, 0.30),
    vec2(0.50, 0.40),
    vec2(0.38, 0.90), vec2(0.40, 0.80), vec2(0.42, 0.60), vec2(0.43, 0.60), vec2(0.44, 0.50),
    vec2(0.48, 0.40), vec2(0.50, 0.40), vec2(0.50, 0.40),
    vec2(0.66, 0.20), vec2(0.58, 0.20), vec2(0.58, 0.20),
    vec2(0.47, 0.30),
    vec2(0.54, 0.15), vec2(0.50, 0.20),
    vec2(0.64, 0.10), vec2(0.60, 0.10),
    vec2(0.60, 0.10), vec2(0.58, 0.10),
    vec2(0.55, 0.20), vec2(0.53, 0.20), vec2(0.53, 0.20),
    vec2(0.50, 0.20), vec2(0.58, 0.10), vec2(0.53, 0.10),
    vec2(0.53, 0.10), vec2(0.53, 0.10), vec2(0.55, 0.10), vec2(0.55, 0.10),
    vec2(0.58, 0.10), vec2(0.58, 0.10), vec2(0.58, 0.10), vec2(0.58, 0.10), vec2(0.60, 0.10),
    vec2(0.48, 0.30), vec2(0.50, 0.20),
    vec2(0.44, 0.50), vec2(0.46, 0.40), vec2(0.48, 0.30), vec2(0.48, 0.30), vec2(0.45, 0.45), vec2(0.45, 0.40),
    vec2(0.52, 0.20), vec2(0.47, 0.20), vec2(0.52, 0.20),
    vec2(0.52, 0.20), vec2(0.48, 0.20), vec2(0.58, 0.10),
    vec2(0.56, 0.10), vec2(0.56, 0.10),
    vec2(0.38, 0.10), vec2(0.38, 0.10));

// --- the great craters by name: latitude, longitude, diameter (km), and what kind it is:
//     0 plain, 1 with a central peak, 2 its floor flooded dark and flat, 3 old and worn down,
//     4 young and bright, 5 young with rays (laid by `rays` below) ---
const int NCRATER = 62;
const vec4 CRATER[NCRATER] = vec4[NCRATER](
    vec4(-8.9, 61.1, 132.0, 1.0), vec4(-25.3, 60.4, 177.0, 1.0), vec4(-16.3, 61.6, 147.0, 3.0),   // Langrenus, Petavius, Vendelinus
    vec4(-36.0, 60.6, 125.0, 3.0), vec4(-32.5, 54.2, 74.0, 4.0), vec4(-29.3, 55.7, 82.0, 3.0),    // Furnerius, Stevinus, Snellius
    vec4(27.7, 55.5, 125.0, 0.0), vec4(5.6, 46.5, 56.0, 0.0), vec4(16.1, 46.8, 28.0, 5.0),       // Cleomedes, Taruntius, Proclus
    vec4(53.6, 57.0, 123.0, 2.0), vec4(46.7, 44.4, 87.0, 1.0), vec4(46.7, 39.1, 69.0, 1.0),      // Endymion, Atlas, Hercules
    vec4(31.8, 29.9, 95.0, 2.0), vec4(-11.4, 26.4, 100.0, 1.0), vec4(-13.2, 24.0, 98.0, 3.0),    // Posidonius, Theophilus, Cyrillus
    vec4(-18.0, 23.6, 100.0, 3.0), vec4(-29.7, 32.2, 88.0, 1.0), vec4(-21.5, 33.2, 124.0, 2.0),  // Catharina, Piccolomini, Fracastorius
    vec4(-45.0, 41.5, 190.0, 3.0), vec4(-37.1, 47.2, 70.0, 0.0), vec4(34.5, 56.7, 85.0, 1.0),    // Janssen, Rheita, Geminus
    vec4(39.2, 60.5, 125.0, 3.0), vec4(35.7, 79.0, 177.0, 3.0), vec4(-27.0, 80.9, 207.0, 0.0),   // Messala, Gauss, Humboldt
    vec4(-21.8, 79.4, 127.0, 3.0), vec4(8.5, 84.6, 137.0, 1.0), vec4(31.1, 56.5, 56.0, 0.0),     // Hecataeus, Neper, Burckhardt
    vec4(21.3, 46.0, 64.0, 1.0), vec4(25.4, 36.4, 40.0, 1.0), vec4(15.4, 23.7, 43.0, 1.0),       // Macrobius, Römer, Plinius
    vec4(-8.6, 41.2, 74.0, 3.0), vec4(-10.0, 45.0, 72.0, 3.0), vec4(-15.1, 45.8, 76.0, 3.0),     // Gutenberg, Goclenius, Colombo
    vec4(-20.9, 44.0, 64.0, 0.0), vec4(-42.9, 42.0, 78.0, 1.0), vec4(-40.3, 43.3, 87.0, 0.0),    // Santbech, Fabricius, Metius
    vec4(-39.0, 39.3, 97.0, 3.0), vec4(-53.3, 38.8, 89.0, 0.0), vec4(-54.6, 33.0, 125.0, 3.0),   // Brenner, Vlacq, Hommel
    vec4(-50.4, 30.9, 82.0, 1.0), vec4(-41.8, 14.0, 114.0, 1.0), vec4(-41.1, 6.0, 126.0, 2.0),   // Pitiscus, Maurolycus, Stöfler
    vec4(61.8, 50.3, 31.0, 5.0), vec4(59.1, 52.3, 134.0, 3.0), vec4(31.3, 73.6, 84.0, 1.0),      // Thales, De la Rue, Hahn
    vec4(33.5, 69.9, 74.0, 0.0), vec4(7.3, 63.4, 56.0, 2.0), vec4(4.5, 61.1, 53.0, 0.0),         // Berosus, Firmicus, Apollonius
    vec4(-0.4, 32.7, 3.8, 4.0), vec4(-1.9, 47.6, 11.0, 4.0), vec4(-2.0, 46.9, 13.0, 5.0),        // Censorinus, Messier, Messier A
    vec4(-7.5, 35.0, 49.0, 1.0), vec4(-8.0, 33.5, 42.0, 0.0), vec4(2.2, 30.1, 23.0, 4.0),        // Capella, Isidorus, Maskelyne
    vec4(16.3, 16.0, 26.0, 4.0), vec4(14.5, 9.1, 39.0, 4.0), vec4(44.3, 16.3, 67.0, 1.0),        // Menelaus, Manilius, Eudoxus
    vec4(50.2, 17.4, 87.0, 1.0), vec4(-43.3, -11.4, 85.0, 5.0), vec4(9.6, -20.1, 93.0, 5.0),     // Aristoteles, Tycho, Copernicus
    vec4(-58.4, -14.4, 225.0, 3.0), vec4(-9.3, -1.9, 153.0, 2.0));                           // Clavius, Ptolemaeus

// --- rays: the craters whose rays are laid, their length (degrees of arc), and the way their
//     rays stay away from (degrees from north toward east; 999: none) ---
const int NRAY = 8;
const vec4 RAY[NRAY] = vec4[NRAY](
    vec4(16.1, 46.8, 9.0, 250.0),            // Proclus: its fan opens north, east and south, none toward the west-south-west
    vec4(61.8, 50.3, 9.0, 999.0),            // Thales
    vec4(-2.0, 46.9, 7.0, 999.0),            // Messier A: its two long rays west across Fecunditatis (laid apart, below)
    vec4(-31.8, 51.6, 10.0, 999.0),          // Stevinus A
    vec4(-33.5, 59.0, 9.0, 999.0),           // Furnerius A
    vec4(-8.9, 61.1, 6.0, 999.0),            // Langrenus, faint
    vec4(-43.3, -11.4, 28.0, 999.0),         // Tycho
    vec4(9.6, -20.1, 16.0, 999.0));          // Copernicus
const float RAY_GAIN[NRAY] = float[NRAY](1.0, 0.8, 0.5, 0.8, 0.8, 0.35, 1.0, 0.8);

const float KM = 1.0 / 1737.4;               // a kilometre, in the moon's radius

// lib/noise.glsl's fbm, layer for layer, in a loop the compiler cannot count: each place that calls it holds
// one copy of the noise instead of one per layer
float layers(vec3 p, int octaves, float gain) {
    float sum = 0.0, amp = 0.5, total = 0.0;
    for (int i = uZero; i < octaves; i++) {
        sum += amp * gnoise(p); total += amp;
        p = p * 2.02 + vec3(31.4, 47.1, 12.9); amp *= gain;
    }
    return 0.5 + 0.5 * sum / total;
}

// a crater's shape across, x in its radius from its middle; heights in its radius
//   depth: of the floor under the plain; rim: the rim's height; floorFlat: 0 a bowl .. 1 a flat floor
float craterShape(float x, float depth, float rim, float floorFlat, float peak) {
    float inside = x < 1.0 ? depth * (pow(x, mix(2.0, 5.0, floorFlat)) - 1.0) : 0.0;
    float wall = rim * (x < 1.0 ? exp(-pow((1.0 - x) / mix(0.24, 0.16, floorFlat), 2.0)) : exp(-pow((x - 1.0) / 0.42, 2.0)));
    float ejecta = x > 1.0 ? rim * 0.30 * exp(-(x - 1.0) * 1.5) : 0.0;
    float pk = peak * exp(-x * x / 0.018);
    return inside + wall + ejecta + pk;
}

// a crater of radius R (moon radii) at distance d from its middle; kind as CRATER's
void crater(float d, float R, float kind, float wobble, inout float h, inout float albedo, inout float young) {
    float x = d / R;
    if (x > 3.0) return;
    float big = smoothstep(0.004, 0.035, R);                             // ~7 km .. ~60 km radius: bowls become flat floors
    float depth = R * mix(0.40, 0.13, big), rim = depth * 0.30, floorFlat = big;
    float peak = kind == 1.0 ? big * depth * 0.45 : 0.0;
    if (kind == 2.0) { depth *= 0.35; floorFlat = 1.0; }                  // flooded: shallow, flat, dark
    if (kind == 3.0) { depth *= 0.55; rim *= 0.6; }                        // old: worn down
    float shape = craterShape(x * (1.0 + 0.06 * wobble), depth / R, rim / R, floorFlat, peak / R) * R;
    if (kind == 2.0 && x < 0.92) {                                         // its floor is lava: sea-dark, and the rim stands up from it
        albedo = min(albedo, mix(0.62, 1.0, smoothstep(0.75, 0.92, x)));
    }
    if (kind >= 4.0) {                                                     // young: bright walls and a bright skirt of ejecta
        float skirt = x < 1.0 ? smoothstep(0.55, 1.0, x) : exp(-(x - 1.0) * 1.3);
        young = max(young, skirt);
        albedo += 0.65 * skirt;
    }
    h += shape;
}

// one field of craters: cells `size` (moon radii) wide over the sphere, `dense` the chance one
// holds a crater; `seed` keeps the fields apart. Crowded fields overlap: a younger crater lies
// in an older one's floor or across its rim
void craterField(vec3 b, float size, float dense, float freshChance, float seed, inout float h, inout float albedo, inout float young) {
    vec3 s = b / size;
    vec3 base = floor(s - 0.5);
    for (int i = uZero; i < 8; i++) {
        vec3 cell = base + vec3(float(i & 1), float((i >> 1) & 1), float(i >> 2));
        vec3 r = hash33(cell + vec3(seed * 17.0, seed * 31.0, seed * 7.0));
        vec3 q = hash33(cell * 1.618 + vec3(seed * 5.0 + 101.0, seed * 3.0 + 57.0, 211.0));
        if (q.x > dense) continue;
        vec3 c = normalize((cell + r) * size);
        float R = size * (0.07 + 0.24 * q.y * q.y * q.y);
        float d = length(b - c);
        if (d > 3.0 * R) continue;
        float kind = q.z < freshChance ? 4.0 : q.z > 0.70 && R > 0.02 ? 3.0 : R > 0.011 ? 1.0 : 0.0;
        crater(d, R, kind, gnoise(b * (2.0 / R) + seed), h, albedo, young);
    }
}

// a young crater's rays at c, `len` radians long; `avoid` the azimuth they shun (degrees from north toward east;
// 999: none)
float rays(vec3 b, vec3 c, float len, float avoid, float seed) {
    float d = acos(clamp(dot(b, c), -1.0, 1.0));
    if (d > 1.6 * len) return 0.0;
    vec3 east = normalize(cross(vec3(0.0, 1.0, 0.0), c)), north = cross(c, east);
    vec3 u = b - c * dot(b, c);
    float az = atan(dot(u, east), dot(u, north));
    float sum = 0.0;
    for (int i = uZero; i < 16; i++) {
        vec3 k = hash3u(uint(seed) * 7919u + uint(i) * 104729u + 17u);
        float a = k.x * 6.28318, L = len * (0.3 + 0.7 * k.z);
        float da = abs(mod(az - a + 3.14159, 6.28318) - 3.14159);
        float w = (0.0025 + 0.006 * k.y) + 0.10 * d * (0.15 + 0.25 * k.y);  // it spreads as it runs
        sum += exp(-pow(da * d / w, 2.0)) * exp(-d / L) * (0.5 + 0.5 * k.y);
    }
    if (avoid < 900.0) {
        float off = abs(mod(az - radians(avoid) + 3.14159, 6.28318) - 3.14159);
        sum *= smoothstep(0.35, 1.1, off);
    }
    float near = exp(-d / (0.25 * len));                                     // and the bright splash round the crater
    float patchy = smoothstep(0.25, 0.75, layers(b * 70.0 + seed, 3, 0.6));
    return (0.6 * sum * (0.35 + 0.65 * patchy) + 0.5 * near) * smoothstep(0.0, 0.004, d);
}

void main() {
    vec2 m = bakeM(uv);
    vec3 n = sphereAt(m);
    vec3 b = bodyAt(n);
    float lat = degrees(asin(clamp(b.y, -1.0, 1.0))), lon = degrees(atan(b.x, b.z));

    // the seas, their shores made ragged by warping where each place seems to lie
    vec2 wob = vec2(0.0);                                                   // (2.6 degrees, then 0.9, then 0.3, finer each time)
    for (int i = uZero; i < 3; i++) {
        float scale = 5.0 * pow(3.3, float(i));
        wob += vec2(gnoise(b * scale + 3.1 + 2.2 * float(i)), gnoise(b * scale + 17.7 + 4.4 * float(i))) * (2.6 * pow(0.345, float(i)));
    }
    float wlat = lat + wob.x, wlon = lon + wob.y / max(cos(radians(lat)), 0.2);
    float dry = 1.0, albedoSum = 0.0, blueSum = 0.0, weight = 0.0;      // parts that overlap run into one sea
    for (int i = uZero; i < NSEA; i++) {
        vec4 s = SEA[i];
        float dlat = (wlat - s.x) / s.z;
        float dlon = (mod(wlon - s.y + 180.0, 360.0) - 180.0) * cos(radians(s.x)) / s.w;
        float d = sqrt(dlat * dlat + dlon * dlon);
        float shore = clamp(0.5 / min(s.z, s.w), 0.04, 0.30);
        float in_ = 1.0 - smoothstep(1.0 - shore, 1.0 + shore, d);
        if (in_ <= 0.0) continue;
        dry *= 1.0 - in_;
        albedoSum += in_ * SEA_LOOK[i].x;
        blueSum += in_ * SEA_LOOK[i].y;
        weight += in_;
    }
    float sea = 1.0 - dry;
    float seaAlbedo = weight > 0.0 ? albedoSum / weight : 1.0, blue = weight > 0.0 ? blueSum / weight : 0.0;
    seaAlbedo *= 0.84 + 0.32 * layers(b * 9.0 + 5.0, 3, 0.55);              // its lava came in flows of different darks
    // Serenitatis' dark border, round its paler middle
    float sereD = length(vec2(wlat - 27.3, (wlon - 18.4) * cos(radians(27.3)))) / 10.5;
    seaAlbedo *= 1.0 - 0.10 * exp(-pow((sereD - 0.88) / 0.10, 2.0));

    // the ground: highlands rolling and broken, seas low and smooth with wrinkle ridges along them
    float hills = (layers(b * 9.0 + 7.0, 5, 0.55) - 0.5) * 3.0 + (layers(b * 38.0 + 1.0, 4, 0.5) - 0.5) * 1.1;
    float ridges = pow(1.0 - abs(gnoise(b * 16.0 + vec3(3.0, 8.0, 1.0))), 6.0) * smoothstep(0.4, 0.7, layers(b * 5.0 + 2.0, 3, 0.5));
    float h = mix(hills, hills * 0.12 - 1.6 + 0.35 * ridges, sea) * 1e-3;
    // basins' mountain rings: Crisium's rim, the Pyrenees beside Nectaris, Serenitatis' and Imbrium's shores
    vec4 RING[4] = vec4[4](vec4(16.2, 59.1, 11.0, 1.6), vec4(-15.2, 34.6, 8.0, 1.2), vec4(27.3, 18.4, 12.5, 1.4), vec4(34.7, -14.9, 20.0, 2.2));
    for (int i = uZero; i < 4; i++) {
        float d = degrees(acos(clamp(dot(b, selene(RING[i].x, RING[i].y)), -1.0, 1.0)));
        float ring = exp(-pow((d - RING[i].z) / RING[i].w, 2.0));
        h += ring * (1.2 + 1.6 * layers(b * 30.0 + float(i), 3, 0.55)) * 1e-3;
    }
    // Rupes Altai: Nectaris' outer rim on its south-west, a cliff some 480 km long facing the basin
    // (at sunrise it is a thin bright line along the terminator)
    vec3 nec = selene(-15.2, 34.6), necEast = normalize(cross(vec3(0.0, 1.0, 0.0), nec)), necNorth = cross(nec, necEast);
    float necD = degrees(acos(clamp(dot(b, nec), -1.0, 1.0)));
    float necAz = degrees(atan(dot(b, necEast), dot(b, necNorth)));      // from north toward east
    float altai = smoothstep(-178.0, -165.0, necAz) * smoothstep(-62.0, -78.0, necAz);
    float wavy = 0.5 * (gnoise(b * 40.0) + 0.5 * gnoise(b * 120.0));
    h += altai * 1.5e-3 * smoothstep(13.6, 14.3, necD + wavy) * exp(-max(necD + wavy - 14.3, 0.0) / 2.5);
    float albedo = 0.86 + 0.26 * layers(b * 11.0 + 21.0, 4, 0.55);              // the highlands are not all one grey
    albedo = mix(albedo, seaAlbedo * (0.92 + 0.16 * layers(b * 30.0 + 5.0, 3, 0.55)), sea);
    float young = 0.0;

    // craters sown in fields, from basins' size down to the smallest the bake still holds: each field's
    // cells half the last's, crowded on the highlands (FIELD.x), sparse on the seas (FIELD.y), a few young (FIELD.z)
    const vec3 FIELD[5] = vec3[5](vec3(0.30, 0.02, 0.00), vec3(0.55, 0.04, 0.02), vec3(0.75, 0.10, 0.04),
                                  vec3(0.85, 0.22, 0.05), vec3(0.90, 0.40, 0.06));
    float highland = 1.0 - sea, size = 0.20;
    for (int i = uZero; i < 5; i++) {
        craterField(b, size, FIELD[i].x * highland + FIELD[i].y, FIELD[i].z, float(i + 1), h, albedo, young);
        size *= 0.5;
    }

    // the great craters by name
    for (int i = uZero; i < NCRATER; i++) {
        vec4 k = CRATER[i];
        vec3 c = selene(k.x, k.y);
        float R = 0.5 * k.z * KM;
        float d = length(b - c);
        if (d < 3.0 * R) crater(d, R, k.w, gnoise(b * (2.0 / R) + float(i)), h, albedo, young);
    }

    // rays, and Messier A's two long ones running west over the sea
    float ray = 0.0;
    for (int i = uZero; i < NRAY; i++)
        ray += RAY_GAIN[i] * rays(b, selene(RAY[i].x, RAY[i].y), radians(RAY[i].z), RAY[i].w, float(i + 3));
    vec2 west = vec2(lat + 2.0, lon - 46.9);
    if (west.y < 0.0 && west.y > -11.0)
        ray += 0.5 * (exp(-pow((west.x - 0.25 + 0.03 * west.y) / 0.35, 2.0)) + exp(-pow((west.x + 0.35 - 0.02 * west.y) / 0.3, 2.0)))
                   * exp(west.y / 7.0);
    albedo += 0.55 * ray;
    young = max(young, min(ray, 1.0));

    o = vec4(h * 1000.0, albedo, sea, mix(blue, 0.0, young));
}
