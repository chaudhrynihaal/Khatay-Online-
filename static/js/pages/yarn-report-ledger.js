/* Party Ledger - wired to app.py's report_ledger() route. Every entry
   for one chosen party (opening-entry-derived rows merged with real
   transactions, in date order) with a running balance.

   Laid out as a khata statement: a searchable party picker, a header
   with the party's details and four summary figures (Opening, Banam,
   Jama, Closing), then one clean table - Date, a wide Reference column
   that never truncates, a single Particulars column (type, item/qty and
   description together instead of four sparse columns), Debit/Credit,
   and a running Balance marked Dr/Cr. Opening and Total rows bookend
   the table. A quick filter narrows rows client-side without touching
   the running balance each row already carries. */
(function () {
  const DS = window.KhatayOnlineDesignSystem_90c3f9;
  const { Card, Combobox, EmptyState, Badge, SearchField } = DS;
  const { money, ExportButtons } = window.KhatayDS;
  const h = React.createElement;
  const P = window.__PAGE__;

  const TYPE_LABELS = {
    SALE: "Sale", PURCHASE: "Purchase", RECEIPT: "Receipt", PAYMENT: "Payment",
    EXPENSE: "Expense", CAPITAL_IN: "Capital In", CAPITAL_OUT: "Capital Out",
    CONTRA_DR: "Contra · Banam", CONTRA_CR: "Contra · Jama",
  };
  const TYPE_TONE = {
    SALE: "ok", PURCHASE: "info", RECEIPT: "warn", PAYMENT: "warn",
    CONTRA_DR: "neutral", CONTRA_CR: "neutral",
  };

  // positive = Dr (they owe you / receivable), negative = Cr (payable)
  function balanceText(n) {
    if (Math.abs(n || 0) < 0.005) return money(0);
    return money(Math.abs(n)) + (n > 0 ? " Dr" : " Cr");
  }

  function partyUrl(id) {
    const u = new URL(P.nav.reportLedger, window.location.origin);
    if (id) u.searchParams.set("party_id", id);
    return u.pathname + u.search;
  }

  function PartyPicker() {
    const options = P.parties.map((p) => ({ value: String(p.id), label: p.name, meta: p.type }));
    return h(
      "div",
      { style: { display: "flex", gap: "12px", alignItems: "end", flexWrap: "wrap", justifyContent: "space-between" } },
      h(
        "div",
        { style: { minWidth: 320, flex: "0 1 420px" } },
        h(Combobox, {
          label: "Party / Account",
          options: options,
          value: P.partyId ? String(P.partyId) : "",
          onChange: (v) => (window.location.href = partyUrl(v)),
          placeholder: "Search a party or account…",
        })
      ),
      P.partyId && P.party ? h(ExportButtons, { pdfUrl: P.pdfUrl, excelUrl: P.excelUrl, params: { party_id: P.partyId } }) : null
    );
  }

  function Figure({ label, value, tone, strong }) {
    return h(
      "div",
      { style: { display: "flex", flexDirection: "column", gap: "4px", padding: "12px 16px", borderLeft: "1px solid var(--border-subtle)", minWidth: 140 } },
      h("span", { style: { fontSize: "12px", color: "var(--text-subtle)", textTransform: "uppercase", letterSpacing: "0.04em" } }, label),
      h(
        "span",
        { className: "tabular", style: { fontSize: strong ? "20px" : "16px", fontWeight: strong ? "var(--fw-bold)" : "var(--fw-semibold)", color: tone || "var(--text-heading)", whiteSpace: "nowrap" } },
        value
      )
    );
  }

  function PartyHeader() {
    const party = P.party;
    const cb = P.closingBalance;
    const status = cb > 0.005 ? "Receivable" : cb < -0.005 ? "Payable" : "Settled";
    const bits = [party.city, party.phone ? "Phone " + party.phone : null, party.ntn ? "NTN " + party.ntn : null, party.stn ? "STN " + party.stn : null].filter(Boolean);
    return h(
      Card,
      { padding: "none" },
      h(
        "div",
        { style: { display: "flex", justifyContent: "space-between", alignItems: "stretch", flexWrap: "wrap" } },
        h(
          "div",
          { style: { padding: "16px 20px", display: "flex", flexDirection: "column", gap: "6px", minWidth: 240 } },
          h(
            "div",
            { style: { display: "flex", alignItems: "center", gap: "10px" } },
            h("span", { style: { fontSize: "18px", fontWeight: "var(--fw-semibold)", color: "var(--text-heading)" } }, party.name),
            party.name_ur ? h("span", { className: "urdu", style: { fontSize: "17px", color: "var(--text-muted)" } }, party.name_ur) : null,
            party.type ? h(Badge, { tone: "neutral" }, party.type) : null
          ),
          bits.length ? h("div", { style: { fontSize: "13px", color: "var(--text-subtle)" } }, bits.join(" · ")) : null,
          h("div", null, h(Badge, { tone: status === "Receivable" ? "info" : status === "Payable" ? "warn" : "ok" }, status))
        ),
        h(
          "div",
          { style: { display: "flex", flexWrap: "wrap" } },
          h(Figure, { label: "Opening", value: balanceText(party.opening_balance) }),
          h(Figure, { label: "Banam (Debit)", value: money(P.totalDebit) }),
          h(Figure, { label: "Jama (Credit)", value: money(P.totalCredit) }),
          h(Figure, { label: "Closing", value: balanceText(cb), strong: true, tone: cb < -0.005 ? "var(--red-600)" : undefined })
        )
      )
    );
  }

  const th = (align, extra) => Object.assign({
    position: "sticky", top: 0, zIndex: 1, background: "var(--surface-sunken)",
    padding: "10px 14px", textAlign: align || "left", fontSize: "var(--text-label-size)",
    fontWeight: "var(--fw-semibold)", color: "var(--text-muted)", borderBottom: "1px solid var(--border-default)", whiteSpace: "nowrap",
  }, extra || {});
  const td = (align, extra) => Object.assign({ padding: "10px 14px", textAlign: align || "left", verticalAlign: "top" }, extra || {});

  function Particulars({ r }) {
    const detail = [r.item, r.qty ? "Qty " + r.qty : null].filter(Boolean).join(" · ");
    return h(
      "div",
      { style: { display: "flex", flexDirection: "column", gap: "3px" } },
      h("div", null, h(Badge, { tone: TYPE_TONE[r.type] || "neutral" }, TYPE_LABELS[r.type] || r.type)),
      detail ? h("span", { style: { fontSize: "13px", color: "var(--text-body)" } }, detail) : null,
      r.description ? h("span", { style: { fontSize: "12.5px", color: "var(--text-subtle)" } }, r.description) : null
    );
  }

  function LedgerTable({ rows, filtered }) {
    const party = P.party;
    const bandRow = { background: "var(--surface-sunken)", fontWeight: "var(--fw-semibold)" };
    return h(
      "div",
      { style: { overflow: "auto", maxHeight: "70vh" } },
      h(
        "table",
        { style: { width: "100%", borderCollapse: "collapse", fontSize: "var(--text-body-size)", minWidth: 860 } },
        h(
          "colgroup",
          null,
          h("col", { style: { width: 104 } }),
          h("col", { style: { width: 190 } }),
          h("col", null),
          h("col", { style: { width: 120 } }),
          h("col", { style: { width: 120 } }),
          h("col", { style: { width: 150 } })
        ),
        h(
          "thead",
          null,
          h(
            "tr",
            null,
            h("th", { style: th() }, "Date"),
            h("th", { style: th() }, "Reference"),
            h("th", { style: th() }, "Particulars"),
            h("th", { style: th("right") }, "Debit (Banam)"),
            h("th", { style: th("right") }, "Credit (Jama)"),
            h("th", { style: th("right") }, "Balance")
          )
        ),
        h(
          "tbody",
          null,
          h(
            "tr",
            { style: Object.assign({ borderBottom: "1px solid var(--border-subtle)" }, bandRow) },
            h("td", { style: td() }),
            h("td", { style: td(), colSpan: 4 }, "Opening Balance"),
            h("td", { style: td("right"), className: "tabular" }, balanceText(party.opening_balance))
          ),
          rows.length === 0
            ? h("tr", null, h("td", { colSpan: 6, style: td("center", { color: "var(--text-subtle)", padding: "28px" }) }, filtered ? "No entries match this filter." : "No entries yet."))
            : rows.map((r, i) =>
                h(
                  "tr",
                  { key: i, style: { borderBottom: "1px solid var(--border-subtle)", background: i % 2 ? "var(--surface-app)" : "var(--surface-card)" } },
                  h("td", { style: td(null, { whiteSpace: "nowrap", color: "var(--text-body)" }) }, r.date),
                  // full reference, wrapped if it ever runs long - never cut off
                  h("td", { style: td(null, { fontWeight: "var(--fw-medium)", color: "var(--text-heading)", wordBreak: "break-word" }) },
                    r.ref,
                    r.do_no && r.do_no !== r.ref ? h("div", { style: { fontSize: "12px", color: "var(--text-subtle)", fontWeight: "var(--fw-regular)" } }, "D.O. " + r.do_no) : null
                  ),
                  h("td", { style: td() }, h(Particulars, { r: r })),
                  h("td", { style: td("right"), className: "tabular" }, r.debit ? money(r.debit) : ""),
                  h("td", { style: td("right"), className: "tabular" }, r.credit ? money(r.credit) : ""),
                  h("td", { style: td("right", { fontWeight: "var(--fw-semibold)", whiteSpace: "nowrap", color: r.balance < -0.005 ? "var(--red-600)" : "var(--text-heading)" }), className: "tabular" }, balanceText(r.balance))
                )
              ),
          filtered
            ? null
            : h(
                "tr",
                { style: Object.assign({ borderTop: "2px solid var(--border-default)" }, bandRow, { fontWeight: "var(--fw-bold)" }) },
                h("td", { style: td() }),
                h("td", { style: td(), colSpan: 2 }, "TOTAL"),
                h("td", { style: td("right"), className: "tabular" }, money(P.totalDebit)),
                h("td", { style: td("right"), className: "tabular" }, money(P.totalCredit)),
                h("td", { style: td("right", { whiteSpace: "nowrap" }), className: "tabular" }, balanceText(P.closingBalance))
              )
        )
      )
    );
  }

  function LedgerCard() {
    const sort = window.KhatayDS.useReportSort();
    const [q, setQ] = React.useState("");
    const all = P.rows || [];
    const needle = q.trim().toLowerCase();
    const filteredRows = needle
      ? all.filter((r) =>
          [r.ref, r.do_no, r.item, r.description, TYPE_LABELS[r.type] || r.type, r.date]
            .some((v) => v && String(v).toLowerCase().includes(needle))
        )
      : all;
    const rows = window.KhatayDS.sortRows(filteredRows, sort, (r) => r.ref, (r) => (r.debit || 0) + (r.credit || 0));
    return h(
      Card,
      {
        title: "Statement",
        subtitle: all.length + (all.length === 1 ? " entry" : " entries"),
        actions: h("div", { style: { display: "flex", gap: 12, alignItems: "end", flexWrap: "wrap" } }, sort.bar, h(SearchField, { value: q, onChange: (e) => setQ(e.target.value), placeholder: "Filter by reference, item, description…", width: 300 })),
        padding: "none",
      },
      h(LedgerTable, { rows: rows, filtered: !!needle })
    );
  }

  function Root() {
    let body;
    if (P.party) {
      body = h(React.Fragment, null, h(PartyHeader), h(LedgerCard));
    } else if (P.partyId) {
      body = h(Card, { padding: "none" }, h(EmptyState, { title: "Party not found." }));
    } else {
      body = h(Card, { padding: "none" }, h(EmptyState, { icon: "book-open", title: "Pick a party above to see their ledger", message: "Every entry in date order, with a running Dr/Cr balance." }));
    }
    return h(React.Fragment, null, h(PartyPicker), body);
  }

  window.KhatayDS.mountShell({
    activeId: "report-ledger",
    topbar: { breadcrumb: "Reports", title: "Party Ledger" },
    content: h(Root),
  });
})();
