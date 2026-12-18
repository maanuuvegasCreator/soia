// Cristal líquido del Dock de S.O.I.A. (sombreador de fragmentos, Qt 6 / GLSL 440).
//
// Se compila a glass.frag.qsb con la herramienta qsb de Qt (ver compilar.sh, al lado).
//
// Imita las capas del «Liquid Glass» de Apple con lo que hay detrás del Dock: una tira del
// fondo de escritorio, nítida (`sharpSource`) y desenfocada una sola vez (`source`); no se
// desenfoca en cada fotograma. En cada píxel de la barra:
// - Refracción (lensing): en el bisel del borde, el cristal curva la luz y muestra, nítido,
//   lo que queda justo fuera, comprimido hacia dentro, con una pizca de aberración
//   cromática; hacia el centro pasa a verse desenfocado, como a través de cristal grueso.
// - Viveza: más saturación y un velo claro u oscuro según el tema, para que se lea encima.
// - Tono: se mezcla con el color del cristal.
// - Luz especular: un filo brillante en el borde que mira a la luz (arriba a la izquierda),
//   otro más tenue en el lado contrario (reflejo interno) y un brillo que sigue al cursor.
// - Esmerilado: si una ventana pasa por detrás, el fondo de escritorio ya no es lo que se
//   ve, y el cristal pasa a un color esmerilado (como hace el de Apple sobre contenido).
//
// La forma es un rectángulo redondeado calculado con una función de distancia (SDF), con
// el borde suavizado. Coste: unas pocas lecturas de textura por píxel, solo en la barra y
// solo cuando el Dock ya se está redibujando.
#version 440

layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;

layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    vec2 barSize;       // tamaño de la barra (px)
    vec2 texOrigin;     // posición en la textura (px) del punto (0, 0) de la barra
    vec2 axisX;         // avance en la textura por cada px de la barra en x
    vec2 axisY;         // ídem en y (la barra puede estar girada)
    vec2 texSize;       // tamaño de la textura (px)
    vec2 lightDir;      // hacia dónde está la luz, en coordenadas de la barra
    vec2 cursorPos;     // cursor en coordenadas de la barra (px)
    vec4 tint;          // rgb: color del cristal; a: cuánto tiñe
    vec4 frostColor;    // color del esmerilado
    float radius;       // radio de las esquinas (px)
    float bevel;        // ancho del bisel que refracta (px)
    float refraction;   // 0..1
    float frost;        // 0 = fondo de escritorio, 1 = esmerilado
    float frostAlpha;   // opacidad del cristal esmerilado
    float cursorGlow;   // 0..1, intensidad del brillo del cursor
    float dark;         // 1 con tema oscuro
};

layout(binding = 1) uniform sampler2D source;        // desenfocada
layout(binding = 2) uniform sampler2D sharpSource;   // nítida (media resolución)

// Distancia con signo a un rectángulo redondeado centrado (negativa dentro).
float roundBox(vec2 p, vec2 halfSize, float r)
{
    vec2 q = abs(p) - halfSize + r;
    return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r;
}

// Normal hacia fuera del rectángulo redondeado.
vec2 roundBoxNormal(vec2 p, vec2 halfSize, float r)
{
    vec2 q = abs(p) - halfSize + r;
    vec2 n;
    if (q.x > 0.0 && q.y > 0.0) {
        n = normalize(q);
    } else {
        n = q.x > q.y ? vec2(1.0, 0.0) : vec2(0.0, 1.0);
    }
    return n * vec2(p.x < 0.0 ? -1.0 : 1.0, p.y < 0.0 ? -1.0 : 1.0);
}

vec2 texAt(vec2 barPos)
{
    return (texOrigin + axisX * barPos.x + axisY * barPos.y) / texSize;
}

void main()
{
    vec2 pos = qt_TexCoord0 * barSize;
    vec2 halfSize = barSize * 0.5;
    vec2 p = pos - halfSize;
    float r = min(radius, min(halfSize.x, halfSize.y));
    float d = roundBox(p, halfSize, r);
    float coverage = clamp(0.5 - d, 0.0, 1.0);
    if (coverage <= 0.0) {
        fragColor = vec4(0.0);
        return;
    }

    float e = max(-d, 0.0);                       // distancia al borde, hacia dentro
    vec2 n = roundBoxNormal(p, halfSize, r);
    vec2 L = normalize(lightDir);
    float facing = dot(n, L);                     // 1 en el borde que mira a la luz

    // Refracción: perfil de bisel redondeado (cuarto de círculo). Casi plano dentro y cada
    // vez más inclinado hacia el filo, donde la luz se desvía más.
    float t = clamp(1.0 - e / max(bevel, 0.001), 0.0, 1.0);
    float bend = (1.0 - sqrt(1.0 - t * t)) * bevel * 1.6 * refraction;
    vec3 back = texture(source, texAt(pos + n * bend)).rgb;
    // En el bisel, lo de fuera se ve nítido y curvado, con aberración cromática.
    float lensMix = 0.85 * pow(t, 1.5) * refraction;
    if (lensMix > 0.001) {
        vec3 lensed;
        lensed.r = texture(sharpSource, texAt(pos + n * bend * 1.15)).r;
        lensed.g = texture(sharpSource, texAt(pos + n * bend)).g;
        lensed.b = texture(sharpSource, texAt(pos + n * bend * 0.85)).b;
        back = mix(back, lensed, lensMix);
    }

    // Viveza: más saturación y un velo claro (u oscuro) para que se lea encima.
    float luma = dot(back, vec3(0.2126, 0.7152, 0.0722));
    back = mix(vec3(luma), back, 1.4);
    back = dark > 0.5 ? mix(back, vec3(0.0), 0.22) : mix(back, vec3(1.0), 0.14);

    vec3 color = mix(back, tint.rgb, tint.a);
    color = mix(color, frostColor.rgb, frost);

    // El lado que mira a la luz, un poco más claro; el contrario, una sombra interior suave.
    float side = dot(p, L) / max(abs(L.x) * halfSize.x + abs(L.y) * halfSize.y, 1.0);
    color += vec3(1.0) * (dark > 0.5 ? 0.03 : 0.06) * clamp(side * 0.5 + 0.5, 0.0, 1.0);
    color *= 1.0 - 0.10 * t * t * max(-facing, 0.0);

    // Luz especular: filo del borde (más fuerte donde mira a la luz), reflejo interno en el
    // lado contrario y el bisel iluminado.
    float rim = smoothstep(1.8, 0.0, e);
    float spec = rim * (0.18 + 0.82 * pow(max(facing, 0.0), 2.0));
    spec += rim * 0.40 * pow(max(-facing, 0.0), 3.0);
    spec += 0.20 * t * t * max(facing, 0.0) + 0.05 * t * t;

    // Brillo del cursor: se concentra en el bisel cercano y deja un velo tenue dentro.
    vec2 dc = pos - cursorPos;
    float spread = max(barSize.y, 1.0) * 0.85;
    float glow = exp(-dot(dc, dc) / (2.0 * spread * spread));
    spec += cursorGlow * glow * (0.50 * smoothstep(bevel, 0.0, e) + 0.07);

    color += vec3(spec) * (dark > 0.5 ? 0.55 : 0.85);
    color = clamp(color, 0.0, 1.0);

    float alpha = coverage * mix(1.0, frostAlpha, frost) * qt_Opacity;
    fragColor = vec4(color * alpha, alpha);
}
