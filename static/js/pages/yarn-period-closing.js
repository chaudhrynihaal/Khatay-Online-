/* Period End Closing (company admin): close a month or a year. The period's
   net profit or loss moves into the Founder & Capital party's capital (split
   by an agreed ratio when there are several founders), no cash is touched,
   and the period is locked against changes. */
(function () {
  const DS = window.KhatayOnlineDesignSystem_90c3f9;
  const { Card, Input, Button, Banner, EmptyState } = DS;
  const { money, CsrfField } = window.KhatayDS;
  const h = React.createElement;
  const P = window.__PAGE__;
  const pv = P.preview;
  const founders = P.founders || [];
  const iso = (d) => d.toISOString().slice(0, 10);

  function quick(label, from, to) {
    return h(Button, { key: label, type: "button", variant: "secondary", size: "sm", onClick: () => (window.location.href = P.pageUrl + "?from=" + from + "&to=" + to) }, label);
  }
  function Picker() {
    const t = new Date();
    const y = t.getFullYear(), m = t.getMonth();
    const lastMonthStart = new Date(y, m - 1, 2), lastMonthEnd = new Date(y, m, 1);   // (+1 day offsets keep toISOString in the same local day)
    const fmt = (yy, mm, dd) => yy + "-" + String(mm + 1).padStart(2, "0") + "-" + String(dd).padStart(2, "0");
    const lastDay = (yy, mm) => new Date(yy, mm + 1, 0).getDate();
    return h(Card, { title: "Choose the period to close" },
      h("form", { method: "get", action: P.pageUrl, className: "k-filter-bar", style: { display: "flex", gap: 12, alignItems: "end", flexWrap: "wrap" } },
        h(Input, { label: "From", type: "date", name: "from", defaultValue: P.from }),
        h(Input, { label: "To", type: "date", name: "to", defaultValue: P.to }),
        h(Button, { type: "submit" }, "Show profit / loss")),
      h("div", { style: { display: "flex", gap: 8, flexWrap: "wrap", marginTop: 12 } },
        quick("Last month", m === 0 ? fmt(y - 1, 11, 1) : fmt(y, m - 1, 1), m === 0 ? fmt(y - 1, 11, 31) : fmt(y, m - 1, lastDay(y, m - 1))),
        quick("This month so far", fmt(y, m, 1), iso(new Date(y, m, t.getDate(), 12))),
        quick("Last year", fmt(y - 1, 0, 1), fmt(y - 1, 11, 31)),
        quick("This year so far", fmt(y, 0, 1), iso(new Date(y, m, t.getDate(), 12)))));
  }

  function Preview() {
    if (P.error) return h(Banner, { tone: "danger" }, P.error);
    if (!pv) return null;
    const profit = pv.net_profit >= 0;
    const closedOverlap = (P.closed || []).find((c) => c.date_from <= pv.date_to && c.date_to >= pv.date_from);
    const canClose = founders.length > 0 && !closedOverlap && pv.date_to <= new Date().toISOString().slice(0, 10);
    return h(Card, { title: "Closing " + pv.date_from + " to " + pv.date_to },
      h("div", { style: { display: "flex", alignItems: "baseline", gap: 14, flexWrap: "wrap" } },
        h("span", { style: { color: "var(--text-muted)" } }, profit ? "Net profit for the period" : "Net loss for the period"),
        h("strong", { className: "tabular", style: { fontSize: 26, color: profit ? "#0a7d33" : "#b00020" } }, money(Math.abs(pv.net_profit)))),
      h("div", { style: { marginTop: 14 } }, h("div", { style: { fontWeight: 700, marginBottom: 6 } }, "Accounting entries behind the closing"),
        h("table", { style: { width: "100%", borderCollapse: "collapse", fontSize: 14 } },
          h("thead", null, h("tr", null, ["#", "Entry", "Debit", "Credit", "Amount"].map((c, i) => h("th", { key: c, style: { textAlign: i === 4 ? "right" : "left", padding: "6px 10px" } }, c)))),
          h("tbody", null, pv.entries.map((e) => h("tr", { key: e.step },
            h("td", { style: { padding: "6px 10px" } }, e.step), h("td", { style: { padding: "6px 10px" } }, e.text),
            h("td", { style: { padding: "6px 10px" } }, e.debit), h("td", { style: { padding: "6px 10px" } }, e.credit),
            h("td", { style: { padding: "6px 10px", textAlign: "right" } }, money(e.amount))))))),
      founders.length === 0
        ? h(Banner, { tone: "warn", style: { marginTop: 14 } }, "No Founder & Capital party yet. Add one in Parties (type: Founder & Capital) - the profit or loss is moved into that party's capital.")
        : h("form", { method: "post", action: P.closeUrl, style: { marginTop: 16 },
            onSubmit: (e) => { if (!window.confirm("Close " + pv.date_from + " to " + pv.date_to + "? The " + (profit ? "profit" : "loss") + " moves into Capital and the period is locked.")) e.preventDefault(); } },
          h(CsrfField, null),
          h("input", { type: "hidden", name: "from", value: pv.date_from }), h("input", { type: "hidden", name: "to", value: pv.date_to }),
          h("div", { style: { fontWeight: 700, marginBottom: 6 } }, founders.length > 1 ? "Split between founders (must add up to 100%)" : "Goes to"),
          h("div", { style: { display: "flex", gap: 14, flexWrap: "wrap" } },
            pv.shares.map((s) => h("div", { key: s.founder_id, style: { border: "1px solid var(--border-default)", borderRadius: 8, padding: "10px 14px", minWidth: 200 } },
              h("div", { style: { fontWeight: 600 } }, s.name),
              founders.length > 1 ? h(Input, { label: "Share %", name: "split_" + s.founder_id, type: "number", step: "0.01", defaultValue: P.split[s.founder_id] || s.percent }) : h("input", { type: "hidden", name: "split_" + s.founder_id, value: "100" }),
              h("div", { style: { fontSize: 13, color: "var(--text-muted)", marginTop: 4 } }, (s.amount >= 0 ? "+" : "-") + money(Math.abs(s.amount)) + " to capital")))),
          closedOverlap ? h(Banner, { tone: "danger", style: { marginTop: 12 } }, "This overlaps the closed period " + closedOverlap.date_from + " to " + closedOverlap.date_to + ".") : null,
          h("div", { style: { marginTop: 16 } }, h(Button, { type: "submit", icon: "lock", disabled: !canClose }, "Close period and lock it"))));
  }

  function Closed() {
    const rows = P.closed || [];
    return h(Card, { title: "Closed periods", padding: "none" }, rows.length === 0 ? h(EmptyState, { icon: "lock", title: "No period has been closed yet" }) :
      h("div", { style: { overflowX: "auto" } }, h("table", { style: { width: "100%", borderCollapse: "collapse", fontSize: 14 } },
        h("thead", null, h("tr", null, ["Period", "Net profit / (loss)", "Split", "Closed by", ""].map((c) => h("th", { key: c, style: { textAlign: "left", padding: "10px 14px" } }, c)))),
        h("tbody", null, rows.map((c) => h("tr", { key: c.id, style: { borderTop: "1px solid var(--border-subtle)" } },
          h("td", { style: { padding: "10px 14px" } }, c.date_from + " to " + c.date_to, h("div", { style: { fontSize: 12, color: "var(--text-subtle)" } }, "🔒 locked")),
          h("td", { style: { padding: "10px 14px", color: c.net_profit >= 0 ? "#0a7d33" : "#b00020", fontWeight: 600 } }, money(c.net_profit)),
          h("td", { style: { padding: "10px 14px", fontSize: 13 } }, c.split.map((s) => s.name + " " + s.percent + "% (" + money(s.amount) + ")").join(" · ")),
          h("td", { style: { padding: "10px 14px" } }, c.closed_by + " · " + (c.closed_at || "").slice(0, 16).replace("T", " ")),
          h("td", { style: { padding: "10px 14px", textAlign: "right" } },
            h("form", { method: "post", action: P.reopenUrlBase.replace("/0/", "/" + c.id + "/"), onSubmit: (e) => { if (!window.confirm("Reopen this period? Its capital entries are removed and it can be edited again.")) e.preventDefault(); } },
              h(CsrfField, null), h(Button, { type: "submit", size: "sm", variant: "secondary" }, "Reopen")))))))));
  }

  window.KhatayDS.mountShell({ activeId: "period-closing", topbar: { breadcrumb: "Account", title: "Period End Closing" },
    content: h(React.Fragment, null, h(Picker), h(Preview), h(Closed)) });
})();
