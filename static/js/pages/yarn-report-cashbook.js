/* Cash Book - wired to app.py's report_cashbook() route. A classic
   two-sided T-account for the date range: Banaam (money out, debit)
   on the left, Jama (money in, credit) on the right, each already
   balanced server-side with a synthetic "b/f" opening line and a "c/d"
   carried-down line so both sides foot to the same total. */
(function () {
  const DS = window.KhatayOnlineDesignSystem_90c3f9;
  const { Card, Input, Button, StatCard, DataTable, Banner } = DS;
  const { money, ExportButtons, CsrfField } = window.KhatayDS;
  const h = React.createElement;
  const P = window.__PAGE__;

  function DateFilter() {
    return h(
      "form",
      { method: "get", action: P.nav.reportCashbook, style: { display: "flex", gap: "10px", alignItems: "end" } },
      h(Input, { label: "From", type: "date", name: "from", defaultValue: P.dateFrom }),
      h(Input, { label: "To", type: "date", name: "to", defaultValue: P.dateTo }),
      h(Button, { type: "submit", variant: "secondary" }, "Refresh"),
      h("div", { style: { display: "flex", border: "1px solid var(--border-default)", borderRadius: "var(--radius-control)", overflow: "hidden" } },
        h("a", { href: P.nav.reportDailyCashbook + "?date=" + P.dateTo, style: { padding: "10px 14px", background: "var(--surface-card)", color: "var(--text-body)" } }, "Daily Cash Book"),
        h("span", { style: { padding: "10px 14px", background: "var(--indigo-600)", color: "#fff", fontWeight: 600 } }, "T-Account")),
      h(ExportButtons, { pdfUrl: P.pdfUrl, excelUrl: P.excelUrl, params: { from: P.dateFrom, to: P.dateTo } })
    );
  }

  function Side({ title, tone, entries, total, sort }) {
    // b/f and c/d balancing lines stay at the top / bottom; only real entries are sorted
    const mid = entries.filter((e) => e.ref !== "b/f" && e.ref !== "c/d");
    const sorted = (entries.filter((e) => e.ref === "b/f")).concat(window.KhatayDS.sortRows(mid, sort, (e) => e.party, (e) => e.amount), entries.filter((e) => e.ref === "c/d"));
    const withTotal = sorted.concat([{ ref: "", date: "", party: "TOTAL", remarks: "", amount: total, _isTotal: true }]);
    return h(
      Card,
      { title: title, style: { borderTop: "3px solid " + (tone === "red" ? "var(--red-500)" : "var(--green-500)") }, padding: "none" },
      h(
        "div",
        { style: { overflowX: "auto" } },
        h(DataTable, {
          columns: [
            { key: "ref", label: "Ref #", width: 140, render: (r) => (r._isTotal ? h("strong", null, "TOTAL") : h("span", { style: { whiteSpace: "nowrap" } }, r.ref)) },
            { key: "date", label: "Date" },
            { key: "party", label: "Account", render: (r) => (r._isTotal ? "" : r.party) },
            { key: "remarks", label: "Remarks", render: (r) => (r._isTotal ? "" : r.remarks || "—") },
            { key: "amount", label: "Amount", numeric: true, align: "right", render: (r) => h("span", { style: { fontWeight: r._isTotal ? "var(--fw-bold)" : "var(--fw-medium)" } }, money(r.amount)) },
          ],
          rows: withTotal,
        })
      )
    );
  }

  /* Opening Cash lives here (moved out of Settings). Entered once; after
     that only an Admin can change it - optionally with a security code -
     and every change is logged. Everyone else sees it view-only. */
  function OpeningCash() {
    const o = P.opening;
    const [editing, setEditing] = React.useState(false);
    const form = h(
      "form",
      { method: "post", action: P.openingCashUrl, style: { display: "flex", flexDirection: "column", gap: "14px" } },
      h(CsrfField, null),
      h("div", { style: { display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))", gap: "14px" } },
        h(Input, { label: "Amount", name: "opening_cash_balance", type: "number", step: "0.01", inputMode: "decimal", defaultValue: o.amount, required: true }),
        h(Input, { label: "As of date", name: "opening_cash_date", type: "date", defaultValue: o.date, required: true }),
        o.code_required ? h(Input, { label: "Security code", name: "security_code", type: "password", required: true, autoComplete: "off" }) : null),
      o.is_admin
        ? h("div", { style: { display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))", gap: "14px", alignItems: "end" } },
            h(Input, { label: o.code_is_set ? "Change security code (optional)" : "Set a security code (optional)", name: "new_security_code", type: "password", autoComplete: "new-password", hint: "Required for future Opening Cash changes." }),
            o.code_is_set ? h("label", { style: { display: "flex", gap: 8, alignItems: "center", height: 40, fontSize: 14 } }, h("input", { type: "checkbox", name: "clear_security_code", value: "1" }), "Remove security code") : null)
        : null,
      h("div", { style: { display: "flex", gap: 10 } },
        h(Button, { type: "submit", icon: "check" }, o.is_set ? "Save change" : "Save Opening Cash"),
        o.is_set ? h(Button, { type: "button", variant: "secondary", onClick: () => setEditing(false) }, "Cancel") : null)
    );
    const log = o.is_admin && o.log.length
      ? h("details", { style: { marginTop: 10 } },
          h("summary", { style: { cursor: "pointer", fontSize: 14, color: "var(--text-muted)" } }, "Change history (" + o.log.length + ")"),
          h("div", { style: { overflowX: "auto" } },
            h("table", { style: { width: "100%", fontSize: 13, marginTop: 8, borderCollapse: "collapse" } },
              h("thead", null, h("tr", null, ["When", "Who", "Old amount", "New amount"].map((x) => h("th", { key: x, style: { textAlign: "left", padding: "4px 8px", color: "var(--text-subtle)" } }, x)))),
              h("tbody", null, o.log.map((r, i) => h("tr", { key: i },
                h("td", { style: { padding: "4px 8px" } }, r.changed_at), h("td", { style: { padding: "4px 8px" } }, r.changed_by),
                h("td", { style: { padding: "4px 8px" } }, money(r.old_amount) + (r.old_date ? " (" + r.old_date + ")" : "")),
                h("td", { style: { padding: "4px 8px" } }, money(r.new_amount) + (r.new_date ? " (" + r.new_date + ")" : "")))))))
        )
      : null;
    return h(
      Card,
      { title: "Opening Cash" },
      !o.is_set && !o.can_change
        ? h(Banner, { tone: "info" }, "Opening Cash hasn't been entered yet. Only an Admin can set it (Opening Cash icon on the Daily Cash Book).")
        : !o.can_change || (o.is_set && !editing)
          ? h("div", { style: { display: "flex", alignItems: "center", gap: 14, flexWrap: "wrap" } },
              h("span", { className: "tabular", style: { fontSize: 20, fontWeight: "var(--fw-semibold)" } }, money(o.amount)),
              h("span", { style: { color: "var(--text-muted)" } }, "as of " + (o.date || "—")),
              o.is_admin ? h(Button, { type: "button", variant: "secondary", icon: "pencil", onClick: () => setEditing(true) }, "Change") : h("span", { style: { color: "var(--text-subtle)", fontSize: 13 } }, "View only — an Admin can change it."))
          : h(React.Fragment, null,
              !o.is_set ? h(Banner, { tone: "info", style: { marginBottom: 14 } }, "Cash in hand on a starting date. Enter it once - afterwards only an Admin can change it. The Cash Book adds every transaction from that date onward.") : null,
              form),
      log
    );
  }

  function Root() {
    const t = P.t;
    const sort = window.KhatayDS.useReportSort();
    return h(
      React.Fragment,
      null,
      h(DateFilter),
      h(OpeningCash),
      sort.bar,
      h(
        "div",
        { style: { display: "grid", gridTemplateColumns: "repeat(2, 1fr)", gap: "16px" } },
        h(StatCard, { label: "Opening Balance", value: money(t.opening_balance) }),
        h(StatCard, { label: "Closing Balance", value: money(t.closing_balance) })
      ),
      h(
        "div",
        { style: { display: "grid", gridTemplateColumns: "1fr 1fr", gap: "16px" } },
        h(Side, { title: "Banaam — money out", tone: "red", entries: t.debit_entries, total: t.total_debit, sort }),
        h(Side, { title: "Jama — money in", tone: "green", entries: t.credit_entries, total: t.total_credit, sort })
      )
    );
  }

  window.KhatayDS.mountShell({
    activeId: "report-cashbook",
    topbar: { breadcrumb: "Reports", title: "Cash Book" },
    content: h(Root),
  });
})();
