/* Floating UI actualiza la posición; los controles mantienen el foco y el estado del formulario. */
if (window.FloatingUIDOM) {
  const { autoUpdate, computePosition, flip, hide, offset, shift, size } = window.FloatingUIDOM;
  const navbar = document.querySelector(".site-header");
  let activePopup = null;

  function popupFor(host, trigger, panel, { onClose, onPosition }) {
    trigger.setAttribute("aria-expanded", "false");
    trigger.setAttribute("aria-controls", panel.id);
    panel.hidden = true;

    function isOpen() {
      return activePopup?.panel === panel;
    }

    function close() {
      if (!isOpen()) return;
      const session = activePopup;
      activePopup = null;
      session.cleanup();
      panel.hidden = true;
      trigger.setAttribute("aria-expanded", "false");
      onClose?.();
    }

    function open() {
      if (isOpen()) return;
      activePopup?.close();
      panel.style.removeProperty("max-height");
      panel.style.removeProperty("max-width");
      panel.style.removeProperty("min-width");
      panel.style.visibility = "hidden";
      panel.hidden = false;
      trigger.setAttribute("aria-expanded", "true");
      const session = { host, trigger, panel, close };
      activePopup = session;
      session.cleanup = autoUpdate(trigger, panel, async () => {
        const padding = { top: Math.ceil(navbar.getBoundingClientRect().bottom) + 8, right: 8, bottom: 8, left: 8 };
        const { x, y, middlewareData } = await computePosition(trigger, panel, {
          strategy: "fixed",
          placement: "bottom-start",
          middleware: [
            offset(6),
            flip({ padding }),
            shift({ padding }),
            size({
              padding,
              apply({ availableWidth, availableHeight, rects }) {
                if (activePopup !== session) return;
                const width = Math.max(0, availableWidth);
                panel.style.maxWidth = width + "px";
                panel.style.minWidth = Math.min(width, rects.reference.width) + "px";
                panel.style.maxHeight = Math.max(0, availableHeight) + "px";
              },
            }),
            hide({ padding }),
          ],
        });
        if (activePopup !== session) return;
        panel.style.left = Math.round(x) + "px";
        panel.style.top = Math.round(y) + "px";
        panel.style.visibility = middlewareData.hide.referenceHidden ? "hidden" : "visible";
        onPosition?.();
      });
    }

    return { close, isOpen, open };
  }

  function dismissOutside(event) {
    if (activePopup && !activePopup.host.contains(event.target)) activePopup.close();
  }

  document.addEventListener("pointerdown", dismissOutside);
  document.addEventListener("focusin", dismissOutside);
  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape" || !activePopup) return;
    event.preventDefault();
    const { trigger, close } = activePopup;
    close();
    trigger.focus({ preventScroll: true });
  });

  function mountSelect(select) {
    const originalLabel = select.parentElement;
    const id = "selector-" + select.name;
    const choices = Array.from(select.options);
    const host = document.createElement("div");
    host.className = "floating-field";
    const label = document.createElement("label");
    label.id = id + "-label";
    label.htmlFor = id;
    label.textContent = originalLabel.firstChild.textContent.trim();

    const trigger = document.createElement("button");
    trigger.type = "button";
    trigger.id = id;
    trigger.className = "floating-trigger";
    trigger.setAttribute("role", "combobox");
    trigger.setAttribute("aria-labelledby", label.id);
    const display = document.createElement("span");
    trigger.append(display);

    const panel = document.createElement("div");
    panel.className = "floating-panel floating-list";
    panel.id = id + "-options";
    panel.setAttribute("role", "listbox");
    panel.setAttribute("aria-labelledby", label.id);

    const items = choices.map((choice, index) => {
      const item = document.createElement("div");
      item.id = panel.id + "-" + index;
      item.dataset.index = index;
      item.setAttribute("role", "option");
      item.textContent = choice.label;
      panel.append(item);
      return item;
    });

    let activeIndex = select.selectedIndex;
    let typed = "";
    let lastTyped = 0;

    function syncSelection() {
      display.textContent = choices[select.selectedIndex]?.label ?? "";
      items.forEach((item, index) => item.setAttribute("aria-selected", index === select.selectedIndex));
    }

    function revealActive() {
      const item = items[activeIndex];
      if (!item) return;
      const itemBounds = item.getBoundingClientRect();
      const bounds = panel.getBoundingClientRect();
      if (itemBounds.top < bounds.top) panel.scrollTop -= bounds.top - itemBounds.top;
      if (itemBounds.bottom > bounds.bottom) panel.scrollTop += itemBounds.bottom - bounds.bottom;
    }

    function setActive(index) {
      items[activeIndex]?.classList.remove("is-active");
      activeIndex = index;
      items[index].classList.add("is-active");
      trigger.setAttribute("aria-activedescendant", items[index].id);
      revealActive();
    }

    const popup = popupFor(host, trigger, panel, {
      onClose() {
        items[activeIndex]?.classList.remove("is-active");
        trigger.removeAttribute("aria-activedescendant");
        typed = "";
      },
      onPosition: revealActive,
    });

    function openAt(index) {
      popup.open();
      setActive(index);
    }

    function commit(index) {
      const changed = select.selectedIndex !== index;
      select.selectedIndex = index;
      syncSelection();
      popup.close();
      if (changed) {
        select.dispatchEvent(new Event("input", { bubbles: true }));
        select.dispatchEvent(new Event("change", { bubbles: true }));
      }
    }

    function findChoice(character) {
      const normalize = (text) => text.toLocaleLowerCase("es").normalize("NFD").replace(/\p{Mark}/gu, "");
      const key = normalize(character);
      const now = performance.now();
      typed = now - lastTyped > 500 ? key : typed + key;
      lastTyped = now;
      const repeated = typed.length > 1 && [...typed].every((letter) => letter === key);
      const term = repeated ? key : typed;
      const start = term.length === 1 ? activeIndex + 1 : activeIndex;
      for (let step = 0; step < choices.length; step++) {
        const index = (Math.max(0, start) + step) % choices.length;
        const labelText = normalize(choices[index].label);
        if (labelText.startsWith(term) || labelText.includes(" " + term)) return index;
      }
      return -1;
    }

    trigger.addEventListener("click", () => {
      if (popup.isOpen()) popup.close();
      else {
        trigger.focus({ preventScroll: true });
        openAt(Math.max(0, select.selectedIndex));
      }
    });

    trigger.addEventListener("keydown", (event) => {
      const open = popup.isOpen();
      const selected = Math.max(0, select.selectedIndex);
      const last = choices.length - 1;
      switch (event.key) {
        case "ArrowDown":
          event.preventDefault();
          if (open) setActive(Math.min(last, activeIndex + 1));
          else openAt(selected);
          break;
        case "ArrowUp":
          event.preventDefault();
          if (open && event.altKey) commit(activeIndex);
          else if (open) setActive(Math.max(0, activeIndex - 1));
          else openAt(selected);
          break;
        case "Home":
        case "End":
          event.preventDefault();
          openAt(event.key === "Home" ? 0 : last);
          break;
        case "Enter":
        case " ":
          event.preventDefault();
          if (open) commit(activeIndex);
          else openAt(selected);
          break;
        case "Tab":
          if (open) commit(activeIndex);
          break;
        default:
          if (event.key.length !== 1 || event.ctrlKey || event.altKey || event.metaKey) return;
          event.preventDefault();
          if (!open) openAt(selected);
          const match = findChoice(event.key);
          if (match >= 0) setActive(match);
      }
    });

    panel.addEventListener("click", (event) => {
      const item = event.target.closest("[data-index]");
      if (!item) return;
      commit(Number(item.dataset.index));
      trigger.focus({ preventScroll: true });
    });

    originalLabel.replaceWith(host);
    select.hidden = true;
    host.append(label, trigger, panel, select);
    select.addEventListener("change", syncSelection);
    window.addEventListener("pageshow", syncSelection);
    syncSelection();
  }

  document.querySelectorAll(".filters select").forEach(mountSelect);
}
