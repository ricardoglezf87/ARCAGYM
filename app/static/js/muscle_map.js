// Relaciona nombres de musculos con las zonas del dibujo anatomico.
(() => {
  function normalizeMuscleName(value) {
    return value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  }

  function regionsForMuscle(muscle) {
    const name = normalizeMuscleName(muscle);
    const regions = new Set();
    const add = (region) => regions.add(region);

    if (/pecho|pectoral/.test(name)) {
      if (/superior|clavicular/.test(name)) add("chest-upper");
      else if (/inferior/.test(name)) add("chest-lower");
      else if (/medio|esternocostal/.test(name)) add("chest-mid");
      else ["chest-upper", "chest-mid", "chest-lower"].forEach(add);
    }
    if (/hombro|deltoide|manguito rotador/.test(name)) {
      if (/anterior/.test(name)) add("deltoid-front");
      if (/lateral|participacion lateral/.test(name)) add("deltoid-side");
      if (/posterior/.test(name)) add("deltoid-rear");
      if (/manguito rotador/.test(name) || !/anterior|lateral|posterior/.test(name)) {
        ["deltoid-front", "deltoid-side", "deltoid-rear"].forEach(add);
      }
    }
    if (/biceps(?! femoral)/.test(name)) {
      if (/cabeza larga|cabezas larga/.test(name)) add("biceps-long");
      if (/cabeza corta|cabezas larga y corta/.test(name)) add("biceps-short");
      if (!/cabeza larga|cabeza corta/.test(name)) {
        ["biceps-long", "biceps-short"].forEach(add);
      }
    }
    // "Biceps braquial" y "Triceps braquial" no son el musculo braquial.
    if (/(^|[^a-z])braquial/.test(name.replace(/(bi|tri)ceps braquial/g, ""))) add("brachialis");
    if (/braquiorradial/.test(name)) add("front-arms");
    if (/\bbrazos\b/.test(name)) {
      ["biceps-long", "biceps-short", "triceps"].forEach(add);
    }
    if (/triceps|\bbrazos\b/.test(name)) {
      add("triceps");
      if (/cabeza larga|porcion larga/.test(name)) add("triceps-long");
      if (/cabeza lateral|vasto lateral|porcion lateral/.test(name)) add("triceps-lateral");
      if (/cabeza medial|vasto medial|porcion medial/.test(name)) add("triceps-medial");
    }
    if (/antebrazo|muneca|agarre|pronadores|supinadores|flexores de dedos/.test(name)) add("forearms");
    if (/recto abdominal|transverso abdominal|core|estabilizadores/.test(name)) {
      add("abs");
      if (/superior/.test(name)) add("abs-upper");
      else if (/inferior/.test(name)) add("abs-lower");
      else if (/medio/.test(name)) add("abs-mid");
    }
    if (/oblicuo|cuadrado lumbar/.test(name)) add("obliques");
    if (/trapecio/.test(name)) {
      add("traps");
      if (/superior/.test(name)) add("traps-upper");
      if (/medio/.test(name)) add("traps-mid");
      if (/inferior/.test(name)) add("traps-lower");
      if (/medio|inferior/.test(name) || !/superior|medio|inferior/.test(name)) add("upper-back");
    }
    if (/elevador de la escapula/.test(name)) add("traps");
    if (/espalda media|espalda alta|romboides|toracica/.test(name)) add("upper-back");
    if (/dorsal ancho|redondo mayor/.test(name)) add("lats");
    if (/erectores|columna|multifidos/.test(name)) add("lower-back");
    if (/gluteo/.test(name)) {
      add("glutes");
      if (/mayor/.test(name)) add("glutes-max");
      if (/medio|menor/.test(name)) add("glutes-med");
    }
    if (/gluteo medio|gluteo menor|abductores|tensor de la fascia lata/.test(name)) add("outer-hips");
    if (/flexores de cadera/.test(name)) add("hip-flexors");
    if (/^cadera$/.test(name)) {
      ["hip-flexors", "outer-hips", "glutes"].forEach(add);
    }
    if (/aductores|pectineo|gracil/.test(name)) add("adductors");
    if (/cuadriceps/.test(name)) {
      add("quads");
      if (/recto femoral/.test(name)) add("quads-rectus");
      if (/vasto lateral|externo/.test(name)) add("quads-lateral");
      if (/vasto medial|interno/.test(name)) add("quads-medial");
    }
    if (/isquiosurales|biceps femoral|semitendinoso|semimembranoso/.test(name)) {
      add("hamstrings");
      if (/biceps femoral/.test(name)) add("hamstrings-lateral");
      if (/semitendinoso|semimembranoso/.test(name)) add("hamstrings-medial");
    }
    if (/gastrocnemio|soleo|gemelos|pantorrilla/.test(name)) {
      add("calves");
      if (/medial|interno/.test(name)) add("calves-medial");
      if (/lateral|externo/.test(name)) add("calves-lateral");
    }
    if (/tibial anterior|extensores del tobillo|tobillo/.test(name)) add("tibialis");
    if (/cuerpo completo/.test(name)) {
      [
        "deltoid-front", "deltoid-side", "deltoid-rear", "chest-upper", "chest-mid",
        "chest-lower", "biceps-long", "biceps-short", "brachialis", "front-arms", "triceps",
        "forearms", "abs", "obliques", "traps", "upper-back", "lats", "lower-back",
        "glutes", "outer-hips", "hip-flexors", "adductors", "quads", "hamstrings",
        "calves", "tibialis",
      ].forEach(add);
    }
    return regions;
  }

  // Zonas que se pueden pulsar, segun la primera clase de cada trazado.
  const ZONES = [
    ["Pecho", ["chest-upper", "chest-mid", "chest-lower"]],
    ["Hombros", ["deltoid-front", "deltoid-side", "deltoid-rear"]],
    ["Bíceps", ["biceps-long", "biceps-short", "brachialis"]],
    ["Tríceps", ["triceps"]],
    ["Antebrazo", ["forearms", "front-arms"]],
    ["Abdomen", ["abs"]],
    ["Oblicuos", ["obliques"]],
    ["Trapecio", ["traps"]],
    ["Espalda alta", ["upper-back"]],
    ["Dorsales", ["lats"]],
    ["Lumbar", ["lower-back"]],
    ["Glúteos", ["glutes", "outer-hips"]],
    ["Flexores de cadera", ["hip-flexors"]],
    ["Aductores", ["adductors"]],
    ["Cuádriceps", ["quads"]],
    ["Isquiosurales", ["hamstrings"]],
    ["Gemelos", ["calves"]],
    ["Tibial", ["tibialis"]],
  ];

  function zoneOf(path) {
    const first = path.dataset.muscle.split(/\s+/)[0];
    const zone = ZONES.find(([, keys]) => keys.includes(first));
    return zone ? zone[0] : null;
  }

  // Un ejercicio de "cuerpo completo" no cuenta para una zona concreta.
  function worksZone(primaryMuscle, zoneName) {
    const zone = ZONES.find(([name]) => name === zoneName);
    if (!zone || /cuerpo completo/i.test(primaryMuscle)) return false;
    const found = regionsForMuscle(primaryMuscle);
    return zone[1].some((key) => found.has(key));
  }

  function labels(value) {
    return (value || "").split(/[\n,;]+/).map((muscle) => muscle.trim()).filter(Boolean);
  }

  function paint(root, primaryMuscles, secondaryMuscles) {
    const primary = new Set(primaryMuscles.flatMap((muscle) => [...regionsForMuscle(muscle)]));
    const secondary = new Set(secondaryMuscles.flatMap((muscle) => [...regionsForMuscle(muscle)]));
    primary.forEach((region) => secondary.delete(region));
    root.querySelectorAll(".muscle-region").forEach((path) => {
      const keys = path.dataset.muscle.split(/\s+/);
      path.classList.toggle("is-primary", keys.some((key) => primary.has(key)));
      path.classList.toggle("is-secondary", keys.some((key) => secondary.has(key)));
    });
  }

  window.ArcaMuscleMap = {
    normalize: normalizeMuscleName,
    regions: regionsForMuscle,
    zoneOf,
    worksZone,
    labels,
    paint,
  };

  document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll("[data-muscle-profile]").forEach((root) => {
      paint(root, labels(root.dataset.primary), labels(root.dataset.secondary));
    });
  });
})();
