"use strict";
(() => {
  const $ = (id) => document.getElementById(id),
    all = (selector, root = document) =>
      Array.from(root.querySelectorAll(selector));
  const bar = $("bar"),
    drawer = $("drawer"),
    photo = $("photo"),
    toc = $("toc"),
    sections = all("main"),
    root = document.documentElement;
  const store = "tome.read.v1." + location.pathname,
    get = (k) => {
      try {
        return JSON.parse(localStorage.getItem(store + k));
      } catch {
        return null;
      }
    },
    set = (k, v) => {
      try {
        localStorage.setItem(store + k, JSON.stringify(v));
      } catch {}
    };
  let lastFlow,
    active = $("flow"),
    screen,
    prev = 0,
    tick = false,
    saveAfter,
    chapter = $("flow").firstElementChild;
  const marks = {},
    rows = new WeakMap(),
    works = Object.fromEntries(sections.map((s) => [s.id, all("article", s)]));
  const firstId = works.flow[0].id,
    guide = works.guide,
    essays = guide.filter((a) => /^ch\d+$/.test(a.id));
  const size = () =>
    Math.round(parseFloat(getComputedStyle(document.body).fontSize));
  function style(v) {
    if (v && v.size)
      root.style.setProperty(
        "--size",
        Math.max(16, Math.min(27, v.size)) + "px",
      );
    root.classList.toggle("night", !!v?.night);
    $("scale").textContent = size();
    $("shade").textContent = v?.night ? "日间" : "夜间";
  }
  style(get(".view"));
  if ("scrollRestoration" in history) history.scrollRestoration = "manual";
  function before(list, y) {
    let l = 0,
      r = list.length - 1;
    while (l < r) {
      let m = Math.floor((l + r + 1) / 2);
      if (list[m].getBoundingClientRect().top <= y) l = m;
      else r = m - 1;
    }
    return list[l];
  }
  function here() {
    if (active.id === "guide" && !essays.includes(screen)) return screen;
    return before(
      active.id === "guide" ? essays : works[active.id],
      Math.min(innerHeight * 0.28, 155),
    );
  }
  function getRows(a) {
    if (!rows.has(a))
      rows.set(
        a,
        all("[id]", a).filter((n) => !n.matches(".separator")),
      );
    return rows.get(a);
  }
  function capture() {
    const a = here(),
      line = before(getRows(a), Math.min(innerHeight * 0.28, 155));
    let n =
      line &&
      line.getBoundingClientRect().top <= Math.min(innerHeight * 0.28, 155)
        ? line
        : a;
    return {
      id: n.id,
      offset: n.getBoundingClientRect().top,
      page: a.id,
      dy: scrollY - a.offsetTop,
    };
  }
  function remember() {
    const pos = capture();
    marks[pos.page] = pos;
    if (active.id === "flow") {
      lastFlow = pos;
      set(".lastFlow", pos);
    }
    try {
      history.replaceState(pos, "");
    } catch {}
    if (active.id !== "guide") set(".bookmark", pos);
    return pos;
  }
  function refresh() {
    chapter = here();
    const part = active.id,
      idx = works[part].indexOf(chapter) + 1;
    $("where").textContent =
      part === "guide"
        ? idx <= essays.length
          ? "导读 " + idx + " / " + essays.length
          : "参阅"
        : (part === "source" ? "原文 " : "") +
          String(idx).padStart(2, "0") +
          " / " +
          String(works[part].length).padStart(2, "0");
    $("switch").textContent = part === "flow" ? "完整原文" : "返回连读";
  }
  function locate(id, pos) {
    const n = $(id)?.closest("article") ? $(id) : $(firstId),
      a = n.closest("article");
    active = a.closest("main");
    screen = a;
    for (const s of sections) s.hidden = s !== active;
    for (const entry of guide)
      entry.hidden =
        entry !== a && !(essays.includes(a) && essays.includes(entry));
    for (const v of all("video,audio")) v.pause();
    if (pos) {
      if (n === a && active.id === "guide") scrollTo(0, a.offsetTop + pos.dy);
      else scrollBy(0, n.getBoundingClientRect().top - pos.offset);
    } else if (
      n === a &&
      (a === works[active.id][0] ||
        (active.id === "guide" && !essays.includes(a)))
    )
      scrollTo(0, 0);
    else
      scrollBy(
        0,
        n.getBoundingClientRect().top -
          (n === a ? 80 : Math.min(142, innerHeight * 0.19)),
      );
    prev = scrollY;
    bar.classList.remove("away");
    refresh();
  }
  function go(id, pos) {
    if (drawer.open) drawer.close();
    clearTimeout(saveAfter);
    remember();
    history.pushState(null, "", "#" + id);
    locate(id, pos);
    remember();
  }
  function swap() {
    const cur = capture(),
      part = active.id;
    if (part === "guide" || !$(cur.page.replace("src-", "flow-"))) {
      const last = lastFlow || get(".lastFlow");
      return last && $(last.id) ? go(last.id, last) : go(firstId);
    }
    const prefix = part === "flow" ? "src-" : "flow-";

    let target = cur.id.replace(/^(flow-|src-)/, prefix);
    const page = cur.page.replace(/^(flow-|src-)/, prefix);
    if (target !== page && $(target)) {
      const pos = { ...cur, id: target, page };
      if ($(target).querySelector(".plate") && pos.offset < 0) pos.offset = 82;
      go(target, pos);
    } else if (target !== page && marks[page]) go(marks[page].id, marks[page]);
    else go(page);
  }
  function menu(mode) {
    for (const n of all("#tabs button"))
      n.setAttribute("aria-pressed", n.dataset.for === mode ? "true" : "false");
    for (const n of all("#toc nav")) n.hidden = n.dataset.for !== mode;
    for (const a of all("#toc a")) a.removeAttribute("aria-current");
    let target = toc.querySelector(
      'nav:not([hidden]) a[href="#' + chapter.id + '"]',
    );
    if (!target && mode !== "guide" && active.id !== "guide") {
      let other = chapter.id.replace(
        /^(src-|flow-)/,
        mode === "flow" ? "flow-" : "src-",
      );
      target = toc.querySelector('nav:not([hidden]) a[href="#' + other + '"]');
    }
    if (target) target.setAttribute("aria-current", "true");
    toc.scrollTop = 0;
    if (
      target &&
      target.getBoundingClientRect().bottom >
        toc.getBoundingClientRect().bottom - 30
    )
      toc.scrollTop =
        target.offsetTop - toc.offsetTop - toc.clientHeight * 0.42;
  }
  $("open").onclick = () => {
    refresh();
    drawer.showModal();
    menu(active.id);
  };
  $("close").onclick = () => drawer.close();
  drawer.addEventListener("click", (e) => {
    if (e.target === drawer && e.clientX < drawer.getBoundingClientRect().left)
      drawer.close();
  });
  for (const n of all("#tabs button")) n.onclick = () => menu(n.dataset.for);
  $("switch").onclick = (e) => {
    e.currentTarget.blur();
    swap();
  };
  for (const n of all("#settings button"))
    n.onclick = () => {
      const pos = capture();
      const opt = {
        size: size() + Number(n.dataset.diff || 0),
        night: root.classList.contains("night") !== (n.id === "shade"),
      };
      style(opt);
      set(".view", opt);
      locate(pos.id, pos);
    };
  document.addEventListener("click", (e) => {
    const a = e.target.closest('a[href^="#"]');
    if (a && !e.metaKey && !e.ctrlKey && !e.shiftKey) {
      e.preventDefault();
      go(a.hash.slice(1));
      return;
    }
    if (e.target.matches(".plate img")) {
      $("big").src = e.target.src;
      $("big").alt = e.target.alt;
      photo.showModal();
      return;
    }
    if (
      e.target.closest("main") &&
      !e.target.closest("video,audio,button,a") &&
      !getSelection()?.toString()
    ) {
      bar.classList.toggle("away");
    }
  });
  photo.onclick = () => photo.close();
  photo.onclose = () => $("big").removeAttribute("src");
  window.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !drawer.open && !photo.open)
      bar.classList.remove("away");
  });
  window.addEventListener(
    "scroll",
    () => {
      if (tick) return;
      tick = true;
      requestAnimationFrame(() => {
        tick = false;
        if (scrollY < 35) bar.classList.remove("away");
        else if (Math.abs(scrollY - prev) > 9) {
          bar.classList.toggle("away", scrollY > prev);
          prev = scrollY;
        }
        refresh();
        clearTimeout(saveAfter);
        saveAfter = setTimeout(remember, 250);
      });
    },
    { passive: true },
  );
  window.addEventListener("pagehide", remember);
  window.addEventListener("popstate", (e) => {
    clearTimeout(saveAfter);
    const pos = e.state;
    if (drawer.open) drawer.close();
    if (photo.open) photo.close();
    locate(pos?.id || location.hash.slice(1) || firstId, pos);
  });
  window.addEventListener("hashchange", () => {
    const n = $(location.hash.slice(1));
    if (
      n?.closest("article") &&
      (n.closest("main") !== active || n.closest("article").hidden)
    )
      locate(n.id);
  });
  const first = location.hash.slice(1);
  const saved = history.state?.id
    ? history.state
    : !first
      ? get(".bookmark")
      : null;
  locate(saved?.id || first || firstId, saved && $(saved.id) ? saved : null);
})();
