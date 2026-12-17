/* Receivable Ledger - wired to app.py's report_receivable() route.
   Every unpaid sale invoice, grouped by party with a subtotal, as of a
   chosen date (aging/overdue status is computed relative to as_of
   server-side via db.get_receivable_aging - FIFO against each party's
   credit-days terms). */
(function () {
  const DS = window.KhatayOnlineDesignSystem_90c3f9;
  const { Card, Input, Button, StatCard, EmptyState } = DS;
  const { money, AgingControls, CityTotals, GroupedTable } = window.KhatayDS;
  const h = React.createElement;
  const P = window.__PAGE__;

  function DateOnly() {
    return h("form", { method: "get", action: P.nav.reportReceivable, style: { display: "flex", gap: 10, alignItems: "end" } },
      h("input", { type: "hidden", name: "view", value: "do" }), h("input", { type: "hidden", name: "hide_zero", value: P.hideZero ? "1" : "0" }),
      h(Input, { label: "Status as of", type: "date", name: "as_of", defaultValue: P.asOf }),
      h(Button, { type: "submit", variant: "secondary" }, "Refresh"));
  }

  function DateFilter() {
    return h(AgingControls, { action: P.nav.reportReceivable, asOf: P.asOf, city: P.city, sort: P.sort, cities: P.cities, pdfUrl: P.pdfUrl, excelUrl: P.excelUrl });
  }

  function statusText(r) {
    if (r.is_overdue) return "Overdue by " + r.days + "d";
    if (r.status === "Due today") return "Due today";
    return "Not due (" + r.days + "d)";
  }

  function columns() {
    return [
      { key: "voucher_display", label: "Inv # / Party", emphasis: true, render: (r) => h("span", { style: { whiteSpace: "nowrap" } }, r.voucher_display) },
      { key: "date", label: "Date" },
      { key: "do_no", label: "D.O.#", render: (r) => r.do_no || "—" },
      { key: "item_name", label: "Item", render: (r) => r.item_name || "—" },
      { key: "qty", label: "Qty", numeric: true, align: "right", render: (r) => (r.qty ? r.qty : "—") },
      { key: "rate", label: "Rate", numeric: true, align: "right", render: (r) => (r.rate ? money(r.rate) : "—") },
      { key: "full_amount", label: "Full Amount", numeric: true, align: "right", render: (r) => money(r.full_amount) },
      { key: "outstanding", label: "Remaining", numeric: true, align: "right", render: (r) => money(r.outstanding) },
      { key: "credit_days", label: "Credit Days" },
      { key: "due_date", label: "Due Date", render: (r) => r.due_date || "—" },
      {
        key: "days", label: "Days Outstanding", numeric: true, align: "right",
        render: (r) => h("span", { style: { color: r.is_overdue ? "var(--red-600)" : undefined, fontWeight: r.is_overdue ? "var(--fw-semibold)" : undefined } }, r.days),
      },
      { key: "status", label: "Status", render: (r) => h("span", { style: { color: r.is_overdue ? "var(--red-600)" : undefined, fontWeight: r.is_overdue ? "var(--fw-semibold)" : undefined } }, statusText(r)) },
    ];
  }

  function groupLabel(g) {
    return h(
      "span",
      null,
      g.party_name,
      g.party_phone ? h("span", { style: { fontWeight: "var(--fw-regular)", color: "var(--text-subtle)" } }, "  ·  " + g.party_phone) : null
    );
  }

  const NAVY = "#000080", TEAL = "#008080", BLUE = "#0000FF", RED = "#CC0000", RULE = "#8B0000";
  const fmt = (v) => (v === null || v === undefined ? "" : (v < 0 ? "-" : "") + Math.abs(Math.round(v)).toLocaleString("en-US"));
  const dmy = (iso) => (iso ? iso.slice(8, 10) + "/" + iso.slice(5, 7) + "/" + iso.slice(2, 4) : "");

  function ViewSwitch() {
    const base = P.nav.reportReceivable;
    const qs = (view) => base + "?" + new URLSearchParams({ as_of: P.asOf, city: P.city || "", sort: P.sort || "", view, hide_zero: P.hideZero ? "1" : "0" }).toString();
    const pill = (on) => ({ padding: "10px 14px", background: on ? "var(--indigo-600)" : "var(--surface-card)", color: on ? "#fff" : "var(--text-body)", fontWeight: on ? 600 : 400 });
    return h("div", { style: { display: "flex", gap: 12, alignItems: "center", flexWrap: "wrap" } },
      h("div", { style: { display: "flex", border: "1px solid var(--border-default)", borderRadius: "var(--radius-control)", overflow: "hidden" } },
        h("a", { href: qs("ledger"), style: pill(P.view !== "do") }, "Ledger view"),
        h("a", { href: qs("do"), style: pill(P.view === "do") }, "Outstanding D.O view")),
      P.view === "do" ? h("label", { style: { display: "flex", alignItems: "center", gap: 8, fontSize: 14 } },
        h("input", { type: "checkbox", checked: P.hideZero, onChange: (e) => { window.location.href = base + "?" + new URLSearchParams({ as_of: P.asOf, view: "do", hide_zero: e.target.checked ? "1" : "0" }).toString(); } }),
        "Hide parties with zero balance") : null,
      P.view === "do" ? h(Button, { icon: "printer", onClick: () => window.open(P.doPdfUrl + "?" + new URLSearchParams({ as_of: P.asOf, hide_zero: P.hideZero ? "1" : "0" }).toString(), "_blank") }, "Print / Download PDF (Outstanding D.O)") : null);
  }

  function PartyBlock({ p }) {
    const cell = { padding: "2px 6px", fontSize: 13 };
    return h("div", { style: { border: "1.5px solid " + TEAL, breakInside: "avoid", marginBottom: 10, background: "#fff", color: "#000", fontFamily: '"Times New Roman", Times, serif' } },
      h("div", { style: { display: "flex", justifyContent: "space-between", alignItems: "flex-start", padding: "4px 6px", gap: 8 } },
        h("div", { style: { color: BLUE, fontSize: 12, lineHeight: 1.4 } },
          h("div", null, "Dues From Last Item ", h("strong", null, fmt(p.dues_last_item))),
          h("div", null, "Dues From All Red ", h("strong", null, fmt(p.dues_all_red)))),
        h("div", { className: "urdu", style: { fontSize: 17 } }, p.name_ur)),
      h("table", { style: { width: "100%", borderCollapse: "collapse" } }, h("tbody", null,
        p.lines.map((l, i) => h("tr", { key: i, style: { borderTop: "1px dotted #999" } },
          h("td", { style: cell }, l.voucher_no ? h("a", { href: P.voucherUrlBase.replace("/0/", "/" + l.txn_id + "/"), target: "_blank", style: { color: "#000", textDecoration: "underline" } }, l.ref) : l.ref),
          h("td", { style: Object.assign({}, cell, { color: RED, textAlign: "right" }) }, fmt(l.amount)),
          h("td", { style: Object.assign({}, cell, { textAlign: "right" }) }, l.qty ? fmt(l.qty) : ""),
          h("td", { style: Object.assign({}, cell, { textAlign: "right" }) }, l.rate_diff !== null && l.rate_diff !== undefined ? l.rate_diff : ""),
          h("td", { style: Object.assign({}, cell, { color: RED }) }, l.quality),
          h("td", { style: Object.assign({}, cell, { textAlign: "right" }) }, l.days),
          h("td", { style: cell }, l.code),
          h("td", { style: cell }, dmy(l.date)))))),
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
          h("div", { className: "k-do-cols", style: { columnCount: 2, columnGap: 16 } }, d.parties.map((p) => h(PartyBlock, { key: p.party_id, p })))));
  }

  function Root() {
    if (P.view === "do") return h(React.Fragment, null, h(DateOnly), h(ViewSwitch), h(OutstandingDO));
    const groups = P.groups || [];
    return h(
      React.Fragment,
      null,
      h(ViewSwitch),
      h(DateFilter),
      h(CityTotals, { totals: P.cityTotals, label: "receivable", action: P.nav.reportReceivable, asOf: P.asOf, sort: P.sort, activeCity: P.city }),
      h(
        "div",
        { style: { display: "grid", gridTemplateColumns: "repeat(2, 1fr)", gap: "16px" } },
        h(StatCard, { label: "Total Outstanding", value: money(P.total) }),
        h(StatCard, { label: "Overdue", value: money(P.overdue), tone: P.overdue > 0 ? "danger" : "neutral" })
      ),
      h(
        Card,
        { padding: "none" },
        groups.length === 0
          ? h(EmptyState, { icon: "circle-check", title: "Nothing outstanding — every sale invoice is fully paid." })
          : h(
              "div",
              { style: { overflowX: "auto" } },
              h(GroupedTable, {
                columns: columns(),
                subtotalKey: "outstanding",
                groups: groups.map((g) => ({ label: groupLabel(g), subtotal: g.subtotal, rows: g.rows })),
              })
            )
      )
    );
  }

  window.KhatayDS.mountShell({
    activeId: "report-receivable",
    topbar: { breadcrumb: "Reports", title: "Receivable Ledger" },
    content: h(Root),
  });
})();
