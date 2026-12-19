/* Edit & Delete History (company admin): every edit and delete of an
   entry - who, when, which voucher, old and new values - filterable by
   date, user and entry type. Deleted entries are kept here in full. */
(function () {
  const DS = window.KhatayOnlineDesignSystem_90c3f9;
  const { Card, Input, Button, EmptyState } = DS;
  const h = React.createElement;
  const P = window.__PAGE__;
  const TYPES = ["RECEIPT", "PAYMENT", "SALE", "PURCHASE", "EXPENSE", "CAPITAL_IN", "CAPITAL_OUT", "BOOKING"];
  const LABEL = (t) => (t || "").replace(/_/g, " ").toLowerCase().replace(/^\w/, (c) => c.toUpperCase());
  const sel = { height: 40, padding: "0 10px", border: "1px solid var(--border-default)", borderRadius: "var(--radius-control)", background: "var(--surface-card)", fontSize: 16 };
  const IGNORE = new Set(["id", "created_at"]);

  function Filters() {
    const f = P.filters;
    return h("form", { method: "get", action: P.historyUrl, className: "k-filter-bar", style: { display: "flex", gap: 12, alignItems: "end", flexWrap: "wrap" } },
      h(Input, { label: "From", type: "date", name: "from", defaultValue: f.date_from }),
      h(Input, { label: "To", type: "date", name: "to", defaultValue: f.date_to }),
      h("div", { style: { display: "flex", flexDirection: "column", gap: 6 } }, h("label", { style: { fontSize: "var(--text-label-size)", fontWeight: "var(--text-label-weight)" } }, "User"),
        h("select", { name: "user", defaultValue: f.user, style: sel }, h("option", { value: "" }, "All users"), P.users.map((u) => h("option", { key: u, value: u }, u)))),
      h("div", { style: { display: "flex", flexDirection: "column", gap: 6 } }, h("label", { style: { fontSize: "var(--text-label-size)", fontWeight: "var(--text-label-weight)" } }, "Entry type"),
        h("select", { name: "type", defaultValue: f.entry_type, style: sel }, h("option", { value: "" }, "All types"), TYPES.map((t) => h("option", { key: t, value: t }, LABEL(t))))),
      h(Button, { type: "submit", variant: "secondary" }, "Filter"));
  }

  function Values({ r }) {
    const brief = (o) => ["amount", "date", "party_id", "qty", "rate", "description", "cash_or_cheque"].filter((k) => o && o[k] != null && o[k] !== "").map((k) => k + ": " + o[k]).join(" · ");
    if (r.action === "deleted") return h("div", { style: { fontSize: 13 } }, h("div", { style: { color: "var(--text-subtle)" } }, "Old"), brief(r.old));
    if (!r.changes.length) return h("span", { style: { color: "var(--text-subtle)" } }, "no field changed");
    return h("div", { style: { display: "flex", flexDirection: "column", gap: 2, fontSize: 13 } },
      r.changes.filter((c) => !IGNORE.has(c.field)).map((c) => h("div", { key: c.field }, h("strong", null, c.field), ": ",
        h("span", { style: { color: "#b00020", textDecoration: "line-through" } }, String(c.old == null ? "—" : c.old)), " → ", h("span", { style: { color: "#0a7d33" } }, String(c.new == null ? "—" : c.new)))));
  }

  function Root() {
    const rows = P.rows;
    return h(React.Fragment, null, h(Filters),
      h(Card, { padding: "none" }, rows.length === 0 ? h(EmptyState, { icon: "history", title: "No edits or deletes recorded for this filter." }) :
        h("div", { style: { overflowX: "auto" } }, h("table", { style: { width: "100%", borderCollapse: "collapse", fontSize: 14 } },
          h("thead", null, h("tr", { style: { background: "var(--surface-sunken)" } }, ["Date & time", "User", "Action", "Entry", "Old → new values"].map((c) => h("th", { key: c, style: { textAlign: "left", padding: "10px 14px", color: "var(--text-muted)", fontSize: 13 } }, c)))),
          h("tbody", null, rows.map((r) => h("tr", { key: r.id, style: { borderTop: "1px solid var(--border-subtle)", verticalAlign: "top" } },
            h("td", { style: { padding: "10px 14px", whiteSpace: "nowrap" } }, r.at.replace("T", " ").slice(0, 19)),
            h("td", { style: { padding: "10px 14px" } }, r.user),
            h("td", { style: { padding: "10px 14px", fontWeight: 600, color: r.action === "deleted" ? "#b00020" : "var(--text-body)" } }, r.action === "deleted" ? "Deleted" : "Edited"),
            h("td", { style: { padding: "10px 14px", whiteSpace: "nowrap" } }, LABEL(r.voucher_type), h("div", { style: { color: "var(--text-subtle)", fontSize: 13 } }, r.voucher + (r.entry_date ? " · " + r.entry_date : ""))),
            h("td", { style: { padding: "10px 14px" } }, h(Values, { r }))))))))
    );
  }

  window.KhatayDS.mountShell({ activeId: "entry-history", topbar: { breadcrumb: "Account", title: "Edit & Delete History" }, content: h(Root) });
})();
