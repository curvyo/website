/* Colour theme switch: follows the system until the visitor chooses; the choice is kept in localStorage. First-party, no requests. */
(function () {
  var root = document.documentElement, key = "curvyo-theme";
  function stored() { try { return localStorage.getItem(key); } catch (e) { return null; } }
  var saved = stored();
  if (saved === "light" || saved === "dark") root.setAttribute("data-theme", saved);
  function effective() {
    var t = root.getAttribute("data-theme");
    return t || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  }
  document.addEventListener("DOMContentLoaded", function () {
    var b = document.querySelector(".theme-toggle");
    if (!b) return;
    b.hidden = false;
    function sync() { var d = effective() === "dark"; b.setAttribute("aria-pressed", d ? "true" : "false"); b.title = d ? "Switch to light mode" : "Switch to dark mode"; b.setAttribute("aria-label", b.title); }
    sync();
    b.addEventListener("click", function () {
      var next = effective() === "dark" ? "light" : "dark";
      root.setAttribute("data-theme", next);
      try { localStorage.setItem(key, next); } catch (e) {}
      sync();
    });
  });
})();
