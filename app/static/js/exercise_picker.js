(() => {
  const SELECTOR = "select[data-exercise-picker]";

  // Las opciones de material salen en este orden; la clasificacion la hace el servidor.
  const EQUIPMENT_ORDER = [
    "Máquina", "Mancuernas", "Barra y peso libre", "Polea", "Peso corporal", "Banda elástica", "Otros",
  ];
  const MUSCLE_ORDER = [
    "Pecho", "Espalda", "Trapecio", "Hombros", "Bíceps", "Tríceps", "Antebrazo", "Abdomen",
    "Glúteos", "Piernas", "Gemelos", "Cuerpo completo", "Cardio", "Movilidad",
  ];

  let dialog = null;
  let current = null;

  function normalize(value) {
    return (value || "")
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase();
  }

  function list(value) {
    return (value || "").split("|").filter(Boolean);
  }

  // Pares [musculo, zona] de un ejercicio.
  function zonesOf(option) {
    return list(option.dataset.zones).map((pair) => pair.split("/"));
  }

  function fillZones(value = "") {
    const muscle = dialog.querySelector("[data-picker-muscle]").value;
    const select = dialog.querySelector("[data-picker-zone]");
    const zones = [...new Set(current.options.flatMap(zonesOf)
      .filter(([group, zone]) => group === muscle && zone)
      .map(([, zone]) => zone))].sort((a, b) => a.localeCompare(b, "es"));
    select.replaceChildren(new Option("Todas las zonas", ""), ...zones.map((zone) => new Option(zone, zone)));
    select.value = zones.includes(value) ? value : "";
    select.disabled = zones.length === 0;
  }

  function highlightMap() {
    const muscle = dialog.querySelector("[data-picker-muscle]").value;
    const zone = dialog.querySelector("[data-picker-zone]").value;
    dialog.querySelectorAll("[data-picker-map] .muscle-region").forEach((path) => {
      const target = window.ArcaMuscleMap.targetOf(path);
      const selected = Boolean(target && muscle) && target.group === muscle && (!zone || target.zone === zone);
      path.classList.toggle("is-primary", selected);
    });
  }

  function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text) node.textContent = text;
    return node;
  }

  function fillFilter(select, label, values) {
    const previous = select.value;
    select.replaceChildren(new Option(label, ""), ...values.map((value) => new Option(value, value)));
    select.value = values.includes(previous) ? previous : "";
  }

  function build() {
    dialog = element("dialog", "exercise-picker");
    dialog.setAttribute("aria-labelledby", "exercisePickerTitle");
    dialog.innerHTML = `
      <div class="exercise-picker-head">
        <div class="exercise-picker-title">
          <h2 id="exercisePickerTitle">Elegir ejercicio</h2>
          <button type="button" class="button ghost compact" data-picker-close>Cerrar</button>
        </div>
        <input type="search" data-picker-search placeholder="Buscar por nombre" aria-label="Buscar por nombre" autocomplete="off">
        <div class="exercise-picker-filters">
          <select data-picker-muscle aria-label="Músculo"></select>
          <select data-picker-zone aria-label="Zona del músculo"></select>
          <select data-picker-equipment aria-label="Material"></select>
        </div>
        <div class="exercise-picker-zone">
          <button type="button" class="button secondary compact" data-picker-body aria-pressed="false">Elegir en el cuerpo</button>
        </div>
        <div class="exercise-picker-status">
          <small data-picker-count aria-live="polite"></small>
          <button type="button" class="button ghost compact" data-picker-reset>Limpiar filtros</button>
        </div>
      </div>
      <div class="exercise-picker-body" data-picker-map hidden>
        <p class="muted">Toca el músculo que quieres trabajar.</p>
      </div>
      <div class="exercise-picker-results" data-picker-results></div>`;
    document.body.appendChild(dialog);

    const bodyButton = dialog.querySelector("[data-picker-body]");
    const bodyTemplate = document.querySelector("#bodyMapTemplate");
    bodyButton.hidden = !bodyTemplate;
    if (bodyTemplate) {
      const map = dialog.querySelector("[data-picker-map]");
      map.appendChild(bodyTemplate.content.cloneNode(true));
      map.querySelectorAll(".muscle-region").forEach((path) => {
        const target = window.ArcaMuscleMap.targetOf(path);
        if (!target) return;
        const name = target.zone || target.group;
        path.setAttribute("tabindex", "0");
        path.setAttribute("role", "button");
        path.setAttribute("aria-label", name);
        const title = document.createElementNS("http://www.w3.org/2000/svg", "title");
        title.textContent = name;
        path.appendChild(title);
        const pick = () => {
          dialog.querySelector("[data-picker-muscle]").value = target.group;
          fillZones(target.zone);
          showMap(false);
          render();
        };
        path.addEventListener("click", pick);
        path.addEventListener("keydown", (event) => {
          if (event.key === "Enter" || event.key === " ") {
            event.preventDefault();
            pick();
          }
        });
      });
      map.querySelectorAll("svg").forEach((svg) => svg.removeAttribute("aria-hidden"));
    }
    bodyButton.addEventListener("click", () => showMap(dialog.querySelector("[data-picker-map]").hidden));

    dialog.querySelector("[data-picker-close]").addEventListener("click", () => dialog.close());
    dialog.querySelector("[data-picker-reset]").addEventListener("click", () => {
      dialog.querySelectorAll("[data-picker-search], .exercise-picker-filters select").forEach((field) => {
        field.value = "";
      });
      fillZones();
      showMap(false);
      render();
    });
    dialog.querySelector("[data-picker-search]").addEventListener("input", () => {
      showMap(false);
      render();
    });
    dialog.querySelector("[data-picker-search]").addEventListener("keydown", (event) => {
      if (event.key === "Enter") event.preventDefault();
    });
    dialog.querySelectorAll(".exercise-picker-filters select").forEach((select) => {
      select.addEventListener("change", () => {
        if (select.matches("[data-picker-muscle]")) fillZones();
        showMap(false);
        render();
      });
    });
    // Un clic en el fondo oscuro tambien cierra la ventana.
    dialog.addEventListener("click", (event) => {
      if (event.target === dialog) dialog.close();
    });
  }

  function showMap(visible) {
    dialog.querySelector("[data-picker-map]").hidden = !visible;
    dialog.querySelector("[data-picker-results]").hidden = visible;
    const button = dialog.querySelector("[data-picker-body]");
    button.textContent = visible ? "Ver la lista" : "Elegir en el cuerpo";
    button.setAttribute("aria-pressed", String(visible));
  }

  function render() {
    const tokens = normalize(dialog.querySelector("[data-picker-search]").value).split(/\s+/).filter(Boolean);
    const muscle = dialog.querySelector("[data-picker-muscle]").value;
    const zone = dialog.querySelector("[data-picker-zone]").value;
    const equipment = dialog.querySelector("[data-picker-equipment]").value;
    const results = dialog.querySelector("[data-picker-results]");

    const matches = current.options.filter((option) => {
      const text = normalize(`${option.textContent} ${option.dataset.meta}`);
      const worksMuscle = !muscle
        || zonesOf(option).some(([group, sub]) => group === muscle && (!zone || sub === zone));
      return worksMuscle
        && (!equipment || list(option.dataset.equipment).includes(equipment))
        && tokens.every((token) => text.includes(token));
    });
    matches.sort((a, b) => a.textContent.localeCompare(b.textContent, "es"));

    const buttons = matches.map((option) => {
      const button = element("button", "exercise-picker-option");
      button.type = "button";
      if (option.value === current.value) button.setAttribute("aria-current", "true");
      let thumb = element("span", "exercise-picker-thumb");
      if (option.dataset.imageUrl) {
        thumb = element("img");
        thumb.loading = "lazy";
        thumb.alt = "";
        thumb.src = option.dataset.imageUrl;
      }
      const text = element("span");
      text.append(element("strong", "", option.textContent.trim()), element("small", "", option.dataset.meta));
      button.append(thumb, text);
      button.addEventListener("click", () => {
        const { onPick } = current;
        dialog.close();
        onPick(option.value);
      });
      return button;
    });

    results.replaceChildren(...(buttons.length ? buttons : [element("p", "empty", "Sin resultados")]));
    results.scrollTop = 0;
    highlightMap();
    dialog.querySelector("[data-picker-count]").textContent =
      matches.length === 1 ? "1 ejercicio" : `${matches.length} ejercicios`;
  }

  function open(select, onPick, value = "") {
    if (!dialog) build();
    const options = Array.from(select.options).filter((option) => option.value && !option.disabled);
    current = { options, onPick, value };
    const muscle = dialog.querySelector("[data-picker-muscle]");
    const previousZone = dialog.querySelector("[data-picker-zone]").value;
    fillFilter(muscle, "Todos los músculos", MUSCLE_ORDER);
    fillZones(previousZone);
    fillFilter(dialog.querySelector("[data-picker-equipment]"), "Todo el material", EQUIPMENT_ORDER);
    dialog.querySelector("[data-picker-search]").value = "";
    showMap(false);
    render();
    dialog.showModal();
  }

  function initSelect(select) {
    if (select.dataset.pickerReady === "true") return;
    select.dataset.pickerReady = "true";
    select.classList.add("searchable-native");
    select.tabIndex = -1;
    select.setAttribute("aria-hidden", "true");

    const trigger = element("button", "exercise-picker-trigger");
    trigger.type = "button";
    trigger.setAttribute("aria-haspopup", "dialog");
    const name = element("span");
    trigger.append(name, element("small", "", "Cambiar"));
    const refresh = () => {
      name.textContent = select.options[select.selectedIndex]?.textContent.trim() || "Elegir ejercicio";
    };
    trigger.addEventListener("click", () => {
      open(select, (value) => {
        select.value = value;
        select.dispatchEvent(new Event("change", { bubbles: true }));
      }, select.value);
    });
    select.addEventListener("change", refresh);
    refresh();
    select.insertAdjacentElement("afterend", trigger);
  }

  function init(root = document) {
    root.querySelectorAll(SELECTOR).forEach(initSelect);
  }

  window.ArcaExercisePicker = { init, open };
  document.addEventListener("DOMContentLoaded", () => init(document));
})();
