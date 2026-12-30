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

  // Filtro que aplica cada trazado al pulsarlo: [musculo, zona], con los
  // mismos nombres que app/services/exercise_filters.py.
  const TARGETS = {
    "chest-upper": ["Pecho", "Pecho superior"],
    "chest-mid": ["Pecho", "Pecho medio"],
    "chest-lower": ["Pecho", "Pecho inferior"],
    "lats": ["Espalda", "Dorsal ancho"],
    "upper-back": ["Espalda", "Espalda media"],
    "lower-back": ["Espalda", "Lumbar"],
    "traps": ["Trapecio", ""],
    "deltoid-front": ["Hombros", "Deltoides anterior"],
    "deltoid-side": ["Hombros", "Deltoides lateral"],
    "deltoid-rear": ["Hombros", "Deltoides posterior"],
    "biceps-long": ["Bíceps", "Bíceps, cabeza larga"],
    "biceps-short": ["Bíceps", "Bíceps, cabeza corta"],
    "brachialis": ["Bíceps", "Braquial y braquiorradial"],
    "triceps-long": ["Tríceps", "Tríceps, cabeza larga"],
    "triceps-lateral": ["Tríceps", "Tríceps, cabeza lateral"],
    "triceps-medial": ["Tríceps", "Tríceps, cabeza medial"],
    "forearms": ["Antebrazo", ""],
    "abs-upper": ["Abdomen", "Abdominal superior"],
    "abs-mid": ["Abdomen", ""],
    "abs-lower": ["Abdomen", "Abdominal inferior"],
    "obliques": ["Abdomen", "Oblicuos"],
    "glutes": ["Glúteos", "Glúteo mayor"],
    "outer-hips": ["Glúteos", "Glúteo medio"],
    "quads": ["Piernas", "Cuádriceps"],
    "hamstrings": ["Piernas", "Isquiosurales"],
    "adductors": ["Piernas", "Aductores"],
    "calves": ["Gemelos", "Gastrocnemio"],
    "tibialis": ["Gemelos", "Tibial anterior"],
  };
  // La primera clase del trazado que sea mas concreta manda.
  const PRIORITY = [
    "abs-upper", "abs-mid", "abs-lower", "triceps-long", "triceps-lateral", "triceps-medial",
  ];

  function targetOf(path) {
    const keys = path.dataset.muscle.split(/\s+/);
    const key = keys.find((item) => PRIORITY.includes(item)) || keys.find((item) => TARGETS[item]);
    if (!key) return null;
    const [group, zone] = TARGETS[key];
    return { group, zone };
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

  // Hace pulsables los musculos de un mapa: llama a onPick con {group, zone}.
  function makeSelectable(root, onPick) {
    root.querySelectorAll(".muscle-region").forEach((path) => {
      const target = targetOf(path);
      if (!target) return;
      const name = target.zone || target.group;
      path.setAttribute("tabindex", "0");
      path.setAttribute("role", "button");
      path.setAttribute("aria-label", name);
      const title = document.createElementNS("http://www.w3.org/2000/svg", "title");
      title.textContent = name;
      path.appendChild(title);
      path.addEventListener("click", () => onPick(target));
      path.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          onPick(target);
        }
      });
    });
    root.querySelectorAll("svg").forEach((svg) => svg.removeAttribute("aria-hidden"));
  }

  // Marca en el mapa el musculo o la zona que se esta filtrando.
  function highlight(root, group, zone) {
    root.querySelectorAll(".muscle-region").forEach((path) => {
      const target = targetOf(path);
      const selected = Boolean(target && group) && target.group === group && (!zone || target.zone === zone);
      path.classList.toggle("is-primary", selected);
    });
  }

  window.ArcaMuscleMap = {
    normalize: normalizeMuscleName,
    regions: regionsForMuscle,
    targetOf,
    makeSelectable,
    highlight,
    labels,
    paint,
  };

  document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll("[data-muscle-profile]").forEach((root) => {
      paint(root, labels(root.dataset.primary), labels(root.dataset.secondary));
    });
  });
})();
