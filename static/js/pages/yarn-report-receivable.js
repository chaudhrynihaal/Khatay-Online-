/* Receivable Ledger = the Outstanding D.O report (the only view). Party
   blocks in the old software's layout, with Alphabetical / Numerical,
   Ascending / Descending and City-wise options, a city filter, and a PDF
   that matches the screen. */
(function () {
  const DS = window.KhatayOnlineDesignSystem_90c3f9;
  const { Card, Input, Button } = DS;
  const { money, AgingControls, CityTotals } = window.KhatayDS;
  const h = React.createElement;
  const P = window.__PAGE__;

  const NAVY = "#000080", TEAL = "#008080", BLUE = "#0000FF", RED = "#CC0000", RULE = "#8B0000";
  const fmt = (v) => (v === null || v === undefined ? "" : (v < 0 ? "-" : "") + Math.abs(Math.round(v)).toLocaleString("en-US"));
  const dmy = (iso) => (iso ? iso.slice(8, 10) + "/" + iso.slice(5, 7) + "/" + iso.slice(2, 4) : "");

  function PartyBlock({ p }) {
    const cell = { padding: "2px 6px", fontSize: 13 };
    return h("div", { style: { border: "1.5px solid " + TEAL, breakInside: "avoid", marginBottom: 10, background: "#fff", color: "#000", fontFamily: '"Times New Roman", Times, serif' } },
      h("div", { style: { display: "flex", justifyContent: "space-between", alignItems: "flex-start", padding: "4px 6px", gap: 8 } },
        h("div", { style: { color: BLUE, fontSize: 12, lineHeight: 1.4 } },
          h("div", null, "Dues From Last Item ", h("strong", null, fmt(p.dues_last_item))),
          h("div", null, "Dues From All Red ", h("strong", null, fmt(p.dues_all_red)))),
        h("div", { className: "urdu", style: { fontSize: 17 } }, p.name_ur)),
      h("table", { style: { width: "100%", borderCollapse: "collapse" } }, h("tbody", null,
        p.lines.map((l, i) => h("tr", { key: i, title: l.is_due ? "Credit days complete - due " + l.due_date : "Credit days still running - due " + l.due_date,
          style: { borderTop: "1px dotted #999", background: l.is_due ? "#FDE3E3" : undefined, color: l.is_due ? RED : undefined, fontWeight: l.is_due ? 700 : undefined } },
          h("td", { style: cell }, l.voucher_no ? h("a", { href: P.voucherUrlBase.replace("/0/", "/" + l.txn_id + "/"), target: "_blank", style: { color: "#000", textDecoration: "underline" } }, l.ref) : l.ref),
          h("td", { style: Object.assign({}, cell, { textAlign: "right" }) }, fmt(l.amount)),
          h("td", { style: Object.assign({}, cell, { textAlign: "right" }) }, l.qty ? fmt(l.qty) : ""),
          h("td", { style: Object.assign({}, cell, { textAlign: "right" }) }, l.rate_diff !== null && l.rate_diff !== undefined ? l.rate_diff : ""),
          h("td", { style: cell }, l.quality),
          h("td", { style: Object.assign({}, cell, { textAlign: "right" }) }, l.days),
          h("td", { style: cell }, l.code),
          h("td", { style: cell }, dmy(l.date)),
          h("td", { style: Object.assign({}, cell, { whiteSpace: "nowrap" }) }, dmy(l.due_date), l.is_due ? h("div", { style: { fontSize: 11 } }, l.status === "Due today" ? "due today" : "overdue") : null))))),
      h("div", { style: { display: "flex", justifyContent: "space-between", alignItems: "center", borderTop: "1.5px solid " + RULE, padding: "3px 6px", gap: 8 } },
        h("strong", { style: { color: BLUE } }, fmt(p.total)),
        h("a", { href: P.ledgerUrlBase + "?party_id=" + p.party_id, style: { color: "#000", fontWeight: 700 } }, p.name),
        h("strong", { style: { color: BLUE } }, p.phone || "")));
  }

  function OutstandingDO() {
    const d = P.doData;
    return h("div", { style: { overflowX: "auto" } },
      h("div", { style: { background: "#fff", color: "#000", padding: "16px 18px", maxWidth: 1000, margin: "0 auto", boxShadow: "var(--shadow-md)", fontFamily: '"Times New Roman", Times, serif' } },
        h("div", { style: { display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8, flexWrap: "wrap", gap: 8 } },
          h("div", { style: { fontWeight: 700 } }, new Date(d.as_of + "T00:00:00").toLocaleDateString("en-GB", { day: "2-digit", month: "long", year: "numeric" }).replace(/ /g, "-")),
          h("div", { style: { border: "3px solid " + TEAL, color: NAVY, fontWeight: 700, fontSize: 24, padding: "2px 22px" } }, "OutStanding D.O"),
          h("div", { style: { fontWeight: 700 } }, d.branch)),
        h("div", { style: { borderTop: "2px solid " + RULE, marginBottom: 10 } }),
        d.parties.length === 0 ? h("div", { style: { textAlign: "center", padding: 24, color: "#666" } }, "Nothing outstanding.") :
          d.by_city
            ? d.cities.map((c) => h("div", { key: c.city, style: { marginBottom: 14 } },
                h("div", { style: { background: TEAL, color: "#fff", fontWeight: 700, padding: "3px 10px", marginBottom: 8, display: "flex", justifyContent: "space-between" } }, h("span", null, "City: " + c.city), h("span", null, fmt(c.total))),
                h("div", { className: "k-do-cols", style: { columnCount: 2, columnGap: 16 } }, d.parties.filter((p) => p.city === c.city).map((p) => h(PartyBlock, { key: p.party_id, p })))))
            : h("div", { className: "k-do-cols", style: { columnCount: 2, columnGap: 16 } }, d.parties.map((p) => h(PartyBlock, { key: p.party_id, p })))));
  }

  function Root() {
    const d = P.doData;
    return h(React.Fragment, null,
      h(AgingControls, { action: P.nav.reportReceivable, asOf: P.asOf, city: P.city, sort: P.sort, cities: P.cities, byCity: P.byCity, hideZero: P.hideZero,
        pdfUrl: P.doPdfUrl, excelUrl: P.excelUrl }),
      h("label", { style: { display: "flex", alignItems: "center", gap: 8, fontSize: 14 } },
        h("input", { type: "checkbox", checked: P.hideZero, onChange: (e) => { const q = new URLSearchParams(window.location.search); q.set("hide_zero", e.target.checked ? "1" : "0"); window.location.search = q.toString(); } }),
        "Hide parties with zero balance"),
      h(CityTotals, { totals: P.cityTotals, label: "receivable", action: P.nav.reportReceivable, asOf: P.asOf, sort: P.sort, activeCity: P.city }),
      h(OutstandingDO));
  }

  window.KhatayDS.mountShell({
    activeId: "report-receivable",
    topbar: { breadcrumb: "Reports", title: "Receivable Ledger - Outstanding D.O" },
    content: h(Root),
  });
})();
