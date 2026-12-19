/* Daily Cash Book (S.S Brokerage format) - one day per page, sections
   top to bottom, styled like the old report (serif, navy title, teal
   labels, dark-red rules, blue detail text). All numbers come from the
   server (report_builders.get_daily_cash_book); this page only lays
   them out. */
(function () {
  const DS = window.KhatayOnlineDesignSystem_90c3f9;
  const { Button, Dialog, Input, Banner } = DS;
  const { ExportButtons, CsrfField } = window.KhatayDS;
  const h = React.createElement;
  const P = window.__PAGE__;
  const B = P.book;

  const NAVY = "#000080", TEAL = "#008080", BLUE = "#0000FF", RULE = "#8B0000";
  const serif = { fontFamily: '"Times New Roman", Times, serif' };

  function fmt(v, dec) {
    if (v === null || v === undefined || v === "") return "";
    const s = Math.abs(v).toLocaleString("en-US", { minimumFractionDigits: dec || 0, maximumFractionDigits: dec || 0 });
    return v < 0 ? "-" + s : s;
  }
  function Amount({ v, dec }) {
    if (v === null || v === undefined) return null;
    const bad = v < 0 || v === 0;
    return h("span", { style: { color: bad ? "#CC0000" : "#000" } }, fmt(v, dec), v === 0 ? h("span", { title: "Zero amount", style: { marginLeft: 3 } }, "⚠") : null);
  }
  function goto(date) { window.location.href = window.location.pathname + "?date=" + date; }

  /* Opening Cash: a small icon (Admin only) that opens the entry form. */
  function OpeningCashIcon() {
    const o = P.opening;
    const [open, setOpen] = React.useState(false);
    if (!o || !o.is_admin) return null;
    return h(React.Fragment, null,
      h("button", { type: "button", onClick: () => setOpen(true), title: "Opening Cash (Admin)", "aria-label": "Opening Cash",
        style: { width: 44, height: 44, borderRadius: "50%", border: "1px solid var(--border-default)", background: "var(--surface-card)", cursor: "pointer", display: "inline-flex", alignItems: "center", justifyContent: "center", color: "#008080" } },
        h(DS.Icon, { name: "wallet", size: 20 })),
      open ? h(Dialog, { open: true, onClose: () => setOpen(false), width: 520, title: "Opening Cash", description: o.is_set ? "Currently " + fmt(o.amount, 2) + " as of " + o.date : "Not set yet - enter the cash in hand on your starting date." },
        h("form", { method: "post", action: P.openingCashUrl, style: { display: "flex", flexDirection: "column", gap: 14 } },
          h(CsrfField, null),
          h("input", { type: "hidden", name: "return_to", value: window.location.pathname + window.location.search }),
          h(Input, { label: "Amount", name: "opening_cash_balance", type: "number", step: "0.01", inputMode: "decimal", defaultValue: o.amount, required: true }),
          h(Input, { label: "As of date", name: "opening_cash_date", type: "date", defaultValue: o.date, required: true }),
          o.code_required ? h(Input, { label: "Security code", name: "security_code", type: "password", required: true, autoComplete: "off" }) : null,
          h(Input, { label: o.code_is_set ? "Change security code (optional)" : "Set a security code (optional)", name: "new_security_code", type: "password", autoComplete: "new-password", hint: "If set, it is asked for on every later change." }),
          o.code_is_set ? h("label", { style: { display: "flex", gap: 8, alignItems: "center", fontSize: 14 } }, h("input", { type: "checkbox", name: "clear_security_code", value: "1" }), "Remove security code") : null,
          o.log && o.log.length ? h("details", null, h("summary", { style: { cursor: "pointer", fontSize: 14, color: "var(--text-muted)" } }, "Change history (" + o.log.length + ")"),
            h("div", { style: { fontSize: 13, marginTop: 6, maxHeight: 150, overflow: "auto" } }, o.log.map((r, i) => h("div", { key: i }, r.changed_at + " - " + r.changed_by + ": " + fmt(r.old_amount, 2) + " to " + fmt(r.new_amount, 2))))) : null,
          h("div", { style: { display: "flex", justifyContent: "flex-end", gap: 8 } },
            h(Button, { type: "button", variant: "secondary", onClick: () => setOpen(false) }, "Cancel"),
            h(Button, { type: "submit", icon: "check" }, "Save")))) : null);
  }

  function Toolbar() {
    return h("div", { className: "k-filter-bar", style: { display: "flex", gap: 10, alignItems: "end", flexWrap: "wrap" } },
      h(Button, { variant: "secondary", icon: "chevron-left", onClick: () => goto(B.prev_date) }, "Previous day"),
      h("div", { style: { display: "flex", flexDirection: "column", gap: 6 } },
        h("label", { style: { fontSize: "var(--text-label-size)", fontWeight: "var(--text-label-weight)" } }, "Date"),
        h("input", { type: "date", defaultValue: P.day, onChange: (e) => e.target.value && goto(e.target.value), style: { height: 40, padding: "0 10px", border: "1px solid var(--border-default)", borderRadius: "var(--radius-control)", fontSize: 16 } })),
      h(Button, { variant: "secondary", icon: "chevron-right", onClick: () => goto(B.next_date) }, "Next day"),
      h(Button, { variant: "ghost", onClick: () => goto(new Date().toISOString().slice(0, 10)) }, "Today"),
      h("div", { style: { display: "flex", gap: 0, border: "1px solid var(--border-default)", borderRadius: "var(--radius-control)", overflow: "hidden" } },
        h("span", { style: { padding: "10px 14px", background: "var(--indigo-600)", color: "#fff", fontWeight: 600 } }, "Daily Cash Book"),
        h("a", { href: P.tAccountUrl + "?from=" + P.day + "&to=" + P.day, style: { padding: "10px 14px", background: "var(--surface-card)", color: "var(--text-body)" } }, "T-Account")),
      h(OpeningCashIcon),
      h(ExportButtons, { pdfUrl: P.pdfUrl, excelUrl: P.excelUrl, params: { date: P.day } }));
  }

  const th = { color: TEAL, fontWeight: 700, textAlign: "left", padding: "4px 6px", borderBottom: "2px solid " + RULE, whiteSpace: "nowrap" };
  const num = { textAlign: "right" };
  const td = { padding: "4px 6px", verticalAlign: "top", borderBottom: "1px dotted #888" };

  function Section({ sec, sort }) {
    const entries = window.KhatayDS.sortRows(sec.entries, sort, (e) => e.name, (e) => (e.credit != null ? e.credit : e.debit));
    const title = sec.code === "EXP" ? sec.title : sec.code + "-" + sec.title;
    const money = sec.kind === "record" ? 2 : 0;
    return h(React.Fragment, null,
      h("tr", null, h("td", { colSpan: 9, style: { paddingTop: 14, paddingBottom: 4 } },
        h("span", { style: { display: "inline-block", border: "1.5px solid " + NAVY, background: "#E8EEFF", color: NAVY, fontWeight: 700, padding: "2px 14px" } }, title))),
      entries.map((e) => h("tr", { key: e.id },
        h("td", { style: td }, h("a", { href: P.voucherUrlBase.replace("/0/", "/" + e.id + "/"), target: "_blank", style: { color: "#000", textDecoration: "underline" } }, e.ref)),
        h("td", { style: td }, e.name, e.name_ur ? h("div", { className: "urdu", style: { fontSize: 13, color: "#444" } }, e.name_ur) : null),
        h("td", { className: "c-opt", style: Object.assign({}, td, { color: BLUE, fontSize: 12 }) }, e.quality),
        h("td", { className: "c-opt", style: Object.assign({}, td, num) }, e.qty ? fmt(e.qty, 2) : ""),
        h("td", { className: "c-opt", style: Object.assign({}, td, num) }, e.rate ? fmt(e.rate, 0) : ""),
        h("td", { style: Object.assign({}, td, num, { border: "1px solid #000" }) }, h(Amount, { v: e.debit })),
        h("td", { style: Object.assign({}, td, num, { border: "1px solid #000" }) }, h(Amount, { v: e.credit })),
        h("td", { className: "c-opt", style: Object.assign({}, td, { color: BLUE, fontSize: 12, textAlign: "right" }) }, e.detail),
        h("td", { className: "c-opt", style: Object.assign({}, td, num) }, e.days !== null && e.days !== undefined ? e.days : ""))),
      h("tr", null,
        h("td", { colSpan: 7, style: { borderTop: "1.5px solid " + RULE } }),
        h("td", { style: { textAlign: "right", color: TEAL, fontWeight: 700, fontSize: 16, borderTop: "1.5px solid " + RULE, padding: "4px 6px" } }, fmt(sec.total, money)),
        h("td", { style: { borderTop: "1.5px solid " + RULE } })));
  }

  function Root() {
    const s = B.summary;
    // on a phone the extra columns (Quality, Qty, Rate, Detail, Days) start hidden
    const [compact, setCompact] = React.useState(window.innerWidth < 700);
    const sort = window.KhatayDS.useReportSort();
    return h(React.Fragment, null,
      h(Toolbar),
      sort.bar,
      h("div", { className: "k-only-mobile" }, h(Button, { variant: "secondary", size: "sm", onClick: () => setCompact(!compact) }, compact ? "Show all columns" : "Hide extra columns")),
      h("div", { style: { overflowX: "auto" } },
        h("div", { className: "k-a4" + (compact ? " k-compact" : ""), style: Object.assign({ background: "#fff", color: "#000", maxWidth: 980, minWidth: 760, margin: "0 auto", padding: "22px 26px", boxShadow: "var(--shadow-md)", border: "1px solid var(--border-subtle)" }, serif) },
          h("div", { style: { display: "flex", alignItems: "baseline", gap: 18, flexWrap: "wrap" } },
            h("span", { style: { color: NAVY, fontSize: 30, fontWeight: 700 } }, "DAILY CASH BOOK"),
            h("span", { style: { fontSize: 17, fontWeight: 700 } }, B.company)),
          h("div", { style: { display: "flex", justifyContent: "space-between", alignItems: "center", marginTop: 6, fontSize: 14 } },
            h("span", null, "Print Date: " + new Date(B.print_date + "T00:00:00").toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric" }).replace(/ /g, "-")),
            h("span", { style: { border: "1.5px solid #000", padding: "2px 18px", fontWeight: 700, fontSize: 16 } },
              new Date(B.report_date + "T00:00:00").toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric" }).replace(/ /g, "-") + "---(" + B.weekday + ")"),
            h("span", null, "Page 1 of 1")),
          h("div", { style: { borderTop: "3px solid " + RULE, marginTop: 6 } }),
          h("table", { style: { width: "100%", borderCollapse: "collapse", fontSize: 14, tableLayout: "auto" } },
            h("thead", null, h("tr", null, ["D.O", "Name", "Quality", "Qty", "Rate", "Debit", "Credit", "Detail", "Days"].map((c, i) =>
              h("th", { key: c, className: [2, 3, 4, 7, 8].includes(i) ? "c-opt" : undefined, style: Object.assign({}, th, i >= 3 && i <= 6 ? num : null, i === 7 ? { textAlign: "right" } : null) }, c)))),
            h("tbody", null,
              h("tr", null, h("td", { colSpan: 9, style: { textAlign: "center", padding: "12px 0 4px", fontSize: 18 } },
                h("span", { style: { color: TEAL, fontWeight: 700 } }, "Opening Balance"), "  ", h("strong", null, fmt(B.opening_balance, 2)))),
              B.sections.length === 0 ? h("tr", null, h("td", { colSpan: 9, style: { textAlign: "center", color: "#666", padding: 24 } }, "No entries on this day.")) : null,
              B.sections.map((sec) => h(Section, { key: sec.code, sec, sort })))),
          h("div", { style: { display: "flex", border: "1.5px solid #000", marginTop: 20, fontSize: 15 } },
            h("div", { style: { flex: "0 0 18%", padding: "6px 10px", borderRight: "1px solid #000", fontWeight: 700 } }, new Date(B.report_date + "T00:00:00").toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric" }).replace(/ /g, "-")),
            h("div", { style: { flex: 1, padding: "6px 10px", borderRight: "1px solid #000" } }, "Cheque  ", h("strong", null, fmt(s.cheque || 0, 2))),
            h("div", { style: { flex: 1, padding: "6px 10px", borderRight: "1px solid #000" } }, "Net Cash  ", h("strong", null, h(Amount, { v: s.net_cash, dec: 2 }))),
            h("div", { style: { flex: 1, padding: "6px 10px" } }, h("span", { style: { color: TEAL, fontWeight: 700 } }, "Total  "), h("strong", { style: { fontSize: 17 } }, h(Amount, { v: s.total, dec: 2 }))))))
    );
  }

  window.KhatayDS.mountShell({
    activeId: "report-cashbook",
    topbar: { breadcrumb: "Reports", title: "Daily Cash Book" },
    content: h(Root),
  });
})();
