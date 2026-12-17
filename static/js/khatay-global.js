/* Site-wide behaviour that every page gets (loaded from _v2_head.html):
   1. Enter key = next field (never submits mid-entry); Enter on the final
      Save/Receive button saves. Shift+Enter = new line in notes; Shift+Tab
      still goes back. Works with phone keyboards' Next / Done keys.
   2. F-key shortcuts (desktop) + a "Shortcuts" help dialog.
   3. Phone keyboard hints (numeric keypad for qty/amount, Next/Done label). */
(function () {
  "use strict";

  var TEXTLIKE = /^(text|number|date|time|datetime-local|month|email|tel|url|password|search|)$/i;

  function isVisible(el) {
    return !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
  }

  /* Fields Enter can land on, in DOM order: inputs/selects/textareas,
     combobox pickers, and the submit button. Plain type=button controls
     (Sale/Purchase toggles, add-row, remove-row) are skipped. */
  function entryStops(form) {
    var all = form.querySelectorAll(
      'input:not([type="hidden"]), select, textarea, button, [data-combobox-field]');
    return Array.prototype.filter.call(all, function (el) {
      if (el.disabled || el.readOnly || el.tabIndex < 0 && !el.hasAttribute("data-combobox-field")) return false;
      if (el.tagName === "BUTTON" && el.type !== "submit") return false;
      if (el.tagName === "INPUT" && /^(button|reset|image)$/i.test(el.type)) return false;
      if (el.type === "file") return false;
      return isVisible(el);
    });
  }

  /* Focus the field after `from` (in `from`'s form). `skipRoot` lets a
     combobox say "don't land inside me". Returns true if focus moved. */
  function focusNext(from, skipRoot) {
    var form = (from && from.form) || (from && from.closest && from.closest("form"));
    if (!form) return false;
    var stops = entryStops(form);
    var root = skipRoot || (from.closest && from.closest("[data-combobox-field]")) || null;
    var idx = stops.indexOf(from);
    if (idx < 0 && root) {
      idx = stops.findIndex(function (el) { return el === root || root.contains(el); });
    }
    for (var i = idx + 1; i < stops.length; i++) {
      var el = stops[i];
      if (root && (el === root || root.contains(el))) continue;
      el.focus();
      if (el.select && el.tagName !== "SELECT" && el.type !== "date") { try { el.select(); } catch (e) {} }
      return true;
    }
    return false;
  }
  window.KhatayFocusNext = focusNext;

  document.addEventListener("keydown", function (e) {
    if (e.key !== "Enter" || e.ctrlKey || e.altKey || e.metaKey || e.isComposing) return;
    var t = e.target;
    if (!t || !t.tagName) return;
    var tag = t.tagName;
    if (tag === "BUTTON" || tag === "A") return;                 // Enter on a button = press it (Save/Receive saves)
    if (t.hasAttribute("data-combobox")) return;                  // Combobox confirms its own pick, then advances
    if (tag === "INPUT" && !TEXTLIKE.test(t.type) && !/^(checkbox|radio)$/i.test(t.type)) return;  // files, ranges...
    // (Enter on a checkbox/radio never toggles it, so it just moves on like any other field)
    if (tag !== "INPUT" && tag !== "SELECT" && tag !== "TEXTAREA") return;
    var form = t.form;
    if (!form) return;
    // sign-in / reset-password screens (no app navigation) keep normal Enter-to-submit
    if (!(window.__PAGE__ && window.__PAGE__.nav)) return;
    if ((form.getAttribute("method") || "get").toLowerCase() !== "post") return; // filter/search bars still submit on Enter
    if (form.hasAttribute("data-enter-submit") || t.hasAttribute("data-enter-submit")) return;
    if (tag === "TEXTAREA" && e.shiftKey) return;                 // Shift+Enter = new line
    e.preventDefault();
    e.stopPropagation();                                          // older per-field handlers must not advance twice
    focusNext(t);
  }, true);

  /* ---------- Phone keyboard hints ---------- */
  var NUMERIC_NAME = /(qty|quantity|amount|rate|price|balance|brokerage|weight|bags|days|cost|discount)/i;
  function hint(form) {
    var stops = entryStops(form);
    stops.forEach(function (el, i) {
      if (el.tagName === "INPUT" || el.tagName === "TEXTAREA") {
        var last = !stops.slice(i + 1).some(function (n) { return n.tagName !== "BUTTON"; });
        el.setAttribute("enterkeyhint", last ? "done" : "next");
      }
      if (el.tagName === "INPUT" && !el.getAttribute("inputmode")) {
        if (el.type === "number") {
          var step = el.getAttribute("step");
          el.setAttribute("inputmode", step && step !== "1" ? "decimal" : "numeric");
        } else if (el.type === "text" && NUMERIC_NAME.test(el.name || "")) {
          el.setAttribute("inputmode", "decimal");
        } else if (el.type === "tel") {
          el.setAttribute("inputmode", "tel");
        }
      }
    });
  }
  var pending = false;
  function scheduleHints() {
    if (pending) return;
    pending = true;
    setTimeout(function () {
      pending = false;
      Array.prototype.forEach.call(document.querySelectorAll("form"), function (f) {
        if ((f.getAttribute("method") || "get").toLowerCase() === "post") hint(f);
      });
    }, 150);
  }
  document.addEventListener("DOMContentLoaded", function () {
    scheduleHints();
    new MutationObserver(scheduleHints).observe(document.body, { childList: true, subtree: true });
  });

  /* ---------- F-key shortcuts (desktop) ---------- */
  function shortcutMap() {
    var N = (window.__PAGE__ && window.__PAGE__.nav) || {};
    var map = {};
    if (N.reportLedger) {          // Khatay (Yarn) business
      map = { F2: [N.reportLedger, "Party Ledgers"], F3: [N.recovery, "Recovery Payment (Receipt & Payment)"],
              F4: [N.reportQualityLedger, "Sale / Purchase ledger"], F6: [N.reportBalanceSheet, "Balance Sheet"],
              F7: [N.reportStock, "Stock"] };
    } else if (N.ledger) {         // Kiryana / Hardware
      map = { F2: [N.ledger, "Ledger"], F3: [N.cashbook, "Cash Book"], F4: [N.sales, "Sale Book"],
              F6: [N.purchases, "Purchase List"], F7: [N.inventory, "Inventory"] };
    }
    Object.keys(map).forEach(function (k) { if (!map[k][0]) delete map[k]; });
    return map;
  }
  window.KhatayShortcuts = shortcutMap;

  document.addEventListener("keydown", function (e) {
    if (e.ctrlKey || e.altKey || e.metaKey) return;
    var map = shortcutMap();
    var hit = e.shiftKey ? null : map[e.key];
    if (hit) {                      // F5 deliberately left to the browser (refresh)
      e.preventDefault();
      if (location.pathname !== hit[0]) location.href = hit[0];
      return;
    }
    if (e.key === "?" && !/^(INPUT|TEXTAREA|SELECT)$/.test((e.target.tagName || ""))) {
      e.preventDefault();
      showShortcuts();
    }
  });

  function showShortcuts() {
    if (document.getElementById("k-shortcuts")) return;
    var map = shortcutMap();
    var rows = Object.keys(map).map(function (k) {
      return "<tr><td><kbd>" + k + "</kbd></td><td>" + map[k][1] + "</td></tr>";
    }).join("");
    rows += "<tr><td><kbd>Enter</kbd></td><td>Next field (on Save/Receive: saves)</td></tr>" +
            "<tr><td><kbd>Shift</kbd>+<kbd>Tab</kbd></td><td>Previous field</td></tr>" +
            "<tr><td><kbd>Shift</kbd>+<kbd>Enter</kbd></td><td>New line in notes</td></tr>" +
            "<tr><td><kbd>?</kbd></td><td>Show this list</td></tr>";
    var box = document.createElement("div");
    box.id = "k-shortcuts";
    box.setAttribute("role", "dialog");
    box.innerHTML = '<div class="k-sc-card"><h2>Keyboard shortcuts</h2><table>' + rows +
      '</table><p>F5 is left alone so it still refreshes the page. Shortcuts are for desktop keyboards; on a phone use the bottom bar.</p>' +
      '<button type="button" class="k-sc-close">Close</button></div>';
    function close() { box.remove(); document.removeEventListener("keydown", onEsc, true); }
    function onEsc(ev) { if (ev.key === "Escape") close(); }
    box.addEventListener("click", function (ev) { if (ev.target === box || ev.target.className === "k-sc-close") close(); });
    document.addEventListener("keydown", onEsc, true);
    document.body.appendChild(box);
    box.querySelector(".k-sc-close").focus();
  }
  window.KhatayShowShortcuts = showShortcuts;
})();
