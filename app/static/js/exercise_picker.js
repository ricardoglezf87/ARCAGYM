(() => {
  const SELECTOR = "select[data-exercise-picker]";

  const EQUIPMENT_GROUPS = [
    ["Máquina", /maquina|multipower/],
    ["Mancuernas", /mancuerna/],
    ["Barra y peso libre", /barra(?! de dominadas)|disco|kettlebell|carga libre/],
    ["Polea", /polea/],
    ["Peso corporal", /peso corporal|paralelas|barra de dominadas/],
    ["Banda elástica", /banda/],
  ];
  const OTHER_EQUIPMENT = "Otros";

  let dialog = null;
  let current = null;

  function normalize(value) {
    return (value || "")
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase();
  }

  function equipmentGroups(option) {
    const equipment = normalize(option.dataset.equipment);
    const groups = EQUIPMENT_GROUPS.filter(([, pattern]) => pattern.test(equipment)).map(([name]) => name);
    return groups.length ? groups : [OTHER_EQUIPMENT];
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
          <select data-picker-equipment aria-label="Tipo de ejercicio"></select>
        </div>
        <div class="exercise-picker-status">
          <small data-picker-count aria-live="polite"></small>
          <button type="button" class="button ghost compact" data-picker-reset>Limpiar filtros</button>
        </div>
      </div>
      <div class="exercise-picker-results" data-picker-results></div>`;
    document.body.appendChild(dialog);

    dialog.querySelector("[data-picker-close]").addEventListener("click", () => dialog.close());
    dialog.querySelector("[data-picker-reset]").addEventListener("click", () => {
      dialog.querySelectorAll("[data-picker-search], .exercise-picker-filters select").forEach((field) => {
        field.value = "";
      });
      render();
    });
    dialog.querySelector("[data-picker-search]").addEventListener("input", render);
    dialog.querySelector("[data-picker-search]").addEventListener("keydown", (event) => {
      if (event.key === "Enter") event.preventDefault();
    });
    dialog.querySelectorAll(".exercise-picker-filters select").forEach((select) => {
      select.addEventListener("change", render);
    });
    // Un clic en el fondo oscuro tambien cierra la ventana.
    dialog.addEventListener("click", (event) => {
      if (event.target === dialog) dialog.close();
    });
  }

  function render() {
    const tokens = normalize(dialog.querySelector("[data-picker-search]").value).split(/\s+/).filter(Boolean);
    const muscle = dialog.querySelector("[data-picker-muscle]").value;
    const equipment = dialog.querySelector("[data-picker-equipment]").value;
    const results = dialog.querySelector("[data-picker-results]");

    const matches = current.options.filter((option) => {
      const text = normalize(`${option.textContent} ${option.dataset.meta} ${option.dataset.category}`);
      return (!muscle || option.dataset.category === muscle)
        && (!equipment || equipmentGroups(option).includes(equipment))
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
    dialog.querySelector("[data-picker-count]").textContent =
      matches.length === 1 ? "1 ejercicio" : `${matches.length} ejercicios`;
  }

  function open(select, onPick, value = "") {
    if (!dialog) build();
    const options = Array.from(select.options).filter((option) => option.value && !option.disabled);
    current = { options, onPick, value };
    const muscles = [...new Set(options.map((option) => option.dataset.category))].sort((a, b) => a.localeCompare(b, "es"));
    const groups = [...EQUIPMENT_GROUPS.map(([name]) => name), OTHER_EQUIPMENT];
    fillFilter(dialog.querySelector("[data-picker-muscle]"), "Todos los músculos", muscles);
    fillFilter(dialog.querySelector("[data-picker-equipment]"), "Todos los tipos", groups);
    dialog.querySelector("[data-picker-search]").value = "";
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
