/* Specs index: text search over titles and summaries. Optional; the list and the state filter work without it. */
(function () {
  var box = document.getElementById("spec-search");
  var q = document.getElementById("spec-q");
  var out = document.getElementById("spec-count");
  if (!box || !q) return;
  box.hidden = false;
  var items = Array.prototype.slice.call(document.querySelectorAll(".spec-item"));
  var groups = Array.prototype.slice.call(document.querySelectorAll(".spec-group"));
  function apply() {
    var t = q.value.trim().toLowerCase(), n = 0;
    items.forEach(function (li) {
      var ok = !t || li.getAttribute("data-text").indexOf(t) > -1;
      li.hidden = !ok;
      if (ok) n++;
    });
    groups.forEach(function (g) { g.hidden = !g.querySelector(".spec-item:not([hidden])"); });
    out.textContent = t ? n + " of " + items.length + " specs match" : "";
  }
  q.addEventListener("input", apply);
})();
