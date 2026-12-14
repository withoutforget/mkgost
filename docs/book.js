(() => {
  const root = document.documentElement;
  const theme = document.querySelector("#theme");
  const themes = ["light", "dark", "mono"];
  const labels = ["Светлая", "Тёмная", "Ч/Б"];
  const setTheme = (name) => {
    root.dataset.theme = name;
    theme.textContent = `Тема: ${labels[themes.indexOf(name)]}`;
    try {
      localStorage.setItem("mkgost-theme", name);
    } catch {}
  };
  let saved = "light";
  try {
    saved = localStorage.getItem("mkgost-theme") || saved;
  } catch {}
  setTheme(themes.includes(saved) ? saved : "light");
  theme.addEventListener("click", () => {
    const next = (themes.indexOf(root.dataset.theme) + 1) % 3;
    setTheme(themes[next]);
  });
  const menu = document.querySelector("#menu");
  const closeMenu = () => {
    document.body.classList.remove("nav-open");
    menu.setAttribute("aria-expanded", "false");
  };
  menu.addEventListener("click", () => {
    const open = document.body.classList.toggle("nav-open");
    menu.setAttribute("aria-expanded", String(open));
  });
  document
    .querySelector("#scrim")
    .addEventListener("click", closeMenu);
  const anchor = (heading) =>
    heading.id || heading.closest("section")?.id;
  const toc = document.querySelector("#toc");
  const navLinks = [];
  document.querySelectorAll(".part").forEach((part) => {
    const label = document.createElement("div");
    label.className = "nav-label";
    label.textContent = part.dataset.label;
    toc.append(label);
    part.querySelectorAll("h2").forEach((heading) => {
      const a = document.createElement("a");
      a.className = "nav-link";
      a.href = "#" + anchor(heading);
      a.textContent = heading.textContent;
      a.addEventListener("click", closeMenu);
      toc.append(a);
      navLinks.push({ heading, a });
    });
  });
  const search = document.querySelector("#search");
  const results = document.querySelector("#results");
  const headings = [
    ...document.querySelectorAll(".part h2,.part h3"),
  ];
  const index = headings.map((heading) => {
    let next = heading.nextElementSibling;
    const chunks = [];
    while (next && !/^H[123]$/.test(next.tagName)) {
      chunks.push(next.textContent);
      next = next.nextElementSibling;
    }
    if (!chunks.length) {
      const section = heading.closest("section");
      chunks.push(section ? section.textContent : "");
    }
    const text = chunks.join(" ").replace(/\s+/g, " ").trim();
    return {
      heading,
      text,
      key: (heading.textContent + text).toLowerCase(),
    };
  });
  const hideSearch = () => {
    results.classList.remove("open");
    search.setAttribute("aria-expanded", "false");
  };
  const showResults = () => {
    const query = search.value.trim().toLowerCase();
    results.replaceChildren();
    if (!query) {
      hideSearch();
      return;
    }
    const matches = index.filter((item) => item.key.includes(query));
    matches.slice(0, 15).forEach(({ heading, text }) => {
      const a = document.createElement("a");
      a.className = "search-result";
      a.href = "#" + anchor(heading);
      const title = document.createElement("b");
      title.textContent = heading.textContent;
      const snippet = document.createElement("span");
      const position = Math.max(
        0,
        text.toLowerCase().indexOf(query) - 45,
      );
      snippet.textContent =
        (position ? "…" : "") +
        text.slice(position, position + 170) +
        "…";
      a.append(title, snippet);
      a.addEventListener("click", hideSearch);
      results.append(a);
    });
    if (!matches.length) {
      const empty = document.createElement("div");
      empty.className = "search-empty";
      empty.textContent =
        "Ничего не найдено. Попробуйте другое слово.";
      results.append(empty);
    }
    results.classList.add("open");
    search.setAttribute("aria-expanded", "true");
  };
  search.addEventListener("input", showResults);
  search.addEventListener("focus", showResults);
  search.addEventListener("keydown", (event) => {
    if (event.key === "Enter") {
      const first = results.querySelector("a");
      if (first) {
        first.click();
        search.blur();
      }
    }
  });
  document.addEventListener("click", (event) => {
    if (!event.target.closest(".searchbox")) hideSearch();
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      hideSearch();
      closeMenu();
    }
    const typing = /INPUT|TEXTAREA/.test(event.target.tagName);
    if (
      (event.key === "/" && !typing) ||
      ((event.ctrlKey || event.metaKey) && event.key === "k")
    ) {
      event.preventDefault();
      search.focus();
    }
  });
  document.querySelectorAll("pre").forEach((pre) => {
    const wrapper = document.createElement("div");
    wrapper.className = "code-wrap";
    pre.before(wrapper);
    wrapper.append(pre);
    const lang = document.createElement("span");
    lang.className = "code-lang";
    const code = pre.querySelector("code");
    const names = [...(code || pre).classList];
    lang.textContent =
      names.find((name) => name !== "sourceCode") || "текст";
    const button = document.createElement("button");
    button.className = "copy";
    button.type = "button";
    button.textContent = "Копировать";
    button.setAttribute("aria-label", "Скопировать пример кода");
    button.addEventListener("click", async () => {
      const text = (code || pre).textContent;
      try {
        if (navigator.clipboard)
          await navigator.clipboard.writeText(text);
        else {
          const box = document.createElement("textarea");
          box.value = text;
          document.body.append(box);
          box.select();
          if (!document.execCommand("copy")) throw Error("copy");
          box.remove();
        }
        button.textContent = "Скопировано";
      } catch {
        button.textContent = "Выделите текст";
      }
      setTimeout(() => {
        button.textContent = "Копировать";
      }, 1800);
    });
    wrapper.append(lang, button);
  });
  document.querySelectorAll("table").forEach((table) => {
    const wrapper = document.createElement("div");
    wrapper.className = "table-wrap";
    table.before(wrapper);
    wrapper.append(table);
  });
  document
    .querySelector("#print")
    .addEventListener("click", () => window.print());
  let ticking = false;
  const updateScroll = () => {
    const height =
      document.documentElement.scrollHeight - innerHeight;
    const fraction = height ? scrollY / height : 0;
    const base =
      innerWidth <= 760 ? 0 : innerWidth <= 1000 ? 250 : 285;
    document.querySelector("#progress").style.width =
      `${Math.max(0, fraction) * (innerWidth - base)}px`;
    let active = navLinks[0];
    for (const item of navLinks) {
      if (item.heading.getBoundingClientRect().top <= 130)
        active = item;
    }
    navLinks.forEach(({ a }) => {
      a.classList.toggle("current", a === active?.a);
      if (a === active?.a)
        a.setAttribute("aria-current", "location");
      else a.removeAttribute("aria-current");
    });
    ticking = false;
  };
  addEventListener(
    "scroll",
    () => {
      if (!ticking) {
        requestAnimationFrame(updateScroll);
        ticking = true;
      }
    },
    { passive: true },
  );
  addEventListener("resize", updateScroll);
  updateScroll();
})();
