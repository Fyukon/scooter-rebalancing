"use strict";

function tr(en, ru) {
  return document.documentElement.lang === "ru" ? ru : en;
}

(() => {
  const picker = document.getElementById("language");
  const labels = [];
  for (const attr of ["", "aria-label", "title", "placeholder", "label"]) {
    const key = attr ? "data-ru-" + attr : "data-ru";
    for (const element of document.querySelectorAll("[" + key + "]")) {
      const en = attr ? element.getAttribute(attr) : element.textContent;
      const ru = element.getAttribute(key);
      labels.push(() => {
        if (attr) element.setAttribute(attr, tr(en, ru));
        else element.textContent = tr(en, ru);
      });
    }
  }
  function apply(lang) {
    document.documentElement.lang = picker.value = lang;
    for (const render of labels) render();
    for (const link of document.querySelectorAll('a[href^="/"]')) {
      const url = new URL(link.href);
      url.searchParams.set("lang", lang);
      link.setAttribute("href", url.pathname + url.search + url.hash);
    }
  }

  let saved;
  try { saved = localStorage.getItem("relay-language"); } catch { /* Storage can be disabled. */ }
  const param = new URL(location.href).searchParams.get("lang");
  apply([param, saved, navigator.language.split("-")[0]].find(lang => lang === "ru" || lang === "en") || "en");

  picker.addEventListener("change", () => {
    const lang = picker.value;
    try { localStorage.setItem("relay-language", lang); } catch { /* Keep the choice in the URL. */ }
    const url = new URL(location.href);
    url.searchParams.set("lang", lang);
    history.replaceState(history.state, "", url);
    apply(lang);
    window.refreshLanguage();
  });
})();
