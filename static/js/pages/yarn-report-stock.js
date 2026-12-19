/* Stock Report - wired to app.py's report_stock() route. A flat list of
   every item's current stock quantity (opening + purchases - sales),
   filterable by name/area, with a StatCard summary and a With/Without
   Value toggle that now actually changes what's shown on screen (it
   previously only affected the PDF/Excel export params, leaving the
   rate/value columns always visible either way). */
(function () {
  const DS = window.KhatayOnlineDesignSystem_90c3f9;
  const { Card, DataTable, EmptyState, StatCard, SearchField, Tabs, Input, Button } = DS;
  const { money, ExportButtons, useReportSort, sortRows, Segmented } = window.KhatayDS;
  const h = React.createElement;
  const P = window.__PAGE__;

  function qty(n) {
    return (Math.round((n || 0) * 100) / 100).toLocaleString("en-PK");
  }

  function viewUrl(view) {
    const u = new URL(P.nav.reportStock, window.location.origin);
    if (view === "ledger") u.searchParams.set("view", "ledger");
    return u.pathname + u.search;
  }

  /* Stock Ledger by count - opening / in / out / closing quantity per
     item for a date range, no values. Printed via the stock_ledger PDF
     with the same from/to on screen. */
  function StockLedgerView() {
    const all = P.stockLedger || [];
    const [q, setQ] = React.useState("");
    const [hideIdle, setHideIdle] = React.useState("1");
    const sort = useReportSort();
    const rows = React.useMemo(() => {
      const needle = q.trim().toLowerCase();
      return all.filter((r) => {
        if (hideIdle === "1" && !r.opening && !r.qty_in && !r.qty_out && !r.closing) return false;
        return !needle || (r.name || "").toLowerCase().includes(needle) || (r.area || "").toLowerCase().includes(needle);
      });
    }, [all, q, hideIdle]);
    const sortedRows = sortRows(rows, sort, (r) => r.name, (r) => r.closing);
    const total = (k) => rows.reduce((s, r) => s + (r[k] || 0), 0);
    const totalRow = { id: "__total", _isTotal: true, name: "TOTAL", opening: total("opening"), qty_in: total("qty_in"), qty_out: total("qty_out"), closing: total("closing") };
    const bold = (r, v) => h("span", { style: { fontWeight: r._isTotal ? "var(--fw-bold)" : undefined } }, v);

    return h(
      React.Fragment,
      null,
      h(
        "form",
        { method: "get", action: P.nav.reportStock, style: { display: "flex", gap: "10px", alignItems: "end", flexWrap: "wrap" } },
        h("input", { type: "hidden", name: "view", value: "ledger" }),
        h(Input, { label: "From", type: "date", name: "from", defaultValue: P.dateFrom }),
        h(Input, { label: "To", type: "date", name: "to", defaultValue: P.dateTo }),
        h(Button, { type: "submit", variant: "secondary" }, "Show"),
        h("div", { style: { flex: 1 } }),
        h(ExportButtons, { pdfUrl: P.ledgerPdfUrl, params: { from: P.dateFrom, to: P.dateTo } })
      ),
      h(
        "div",
        { style: { display: "flex", alignItems: "center", justifyContent: "space-between", gap: "16px", flexWrap: "wrap" } },
        h(SearchField, { value: q, onChange: (e) => setQ(e.target.value), placeholder: "Find by item or area…", width: 280 }),
        sort.bar,
        h(Segmented, { value: hideIdle, onChange: setHideIdle, options: [{ value: "1", label: "Items with stock or movement" }, { value: "0", label: "All items" }] })
      ),
      h(
        Card,
        { title: "Stock Ledger (by count)", subtitle: P.dateFrom + " to " + P.dateTo + " · quantities only", padding: "none" },
        rows.length === 0
          ? h(EmptyState, { icon: "package", title: "No stock or movement in this period" })
          : h(
              "div",
              { style: { overflowX: "auto" } },
              h(DataTable, {
                columns: [
                  { key: "name", label: "Item / Quality", emphasis: true, render: (r) => bold(r, r.name) },
                  { key: "area", label: "Area", render: (r) => (r._isTotal ? "" : r.area || "—") },
                  { key: "opening", label: "Opening", numeric: true, align: "right", render: (r) => bold(r, qty(r.opening)) },
                  { key: "qty_in", label: "In (Purchased)", numeric: true, align: "right", render: (r) => bold(r, r.qty_in ? "+" + qty(r.qty_in) : "—") },
                  { key: "qty_out", label: "Out (Sold)", numeric: true, align: "right", render: (r) => bold(r, r.qty_out ? "−" + qty(r.qty_out) : "—") },
                  {
                    key: "closing", label: "Closing", numeric: true, align: "right", emphasis: true,
                    render: (r) => h("span", { style: { fontWeight: "var(--fw-bold)", color: r.closing < 0 ? "var(--red-600)" : undefined } }, qty(r.closing)),
                  },
                ],
                rows: sortedRows.concat([totalRow]),
              })
            )
      )
    );
  }

  function columns(withValue) {
    const cols = [
      { key: "name", label: "Item / Quality", emphasis: true },
      { key: "area", label: "Area", render: (r) => r.area || "—" },
    ];
    if (withValue) {
      cols.push(
        { key: "purchase_rate", label: "Purch. Rate", numeric: true, align: "right", render: (r) => money(r.purchase_rate) },
        { key: "sale_rate", label: "Sale Rate", numeric: true, align: "right", render: (r) => money(r.sale_rate) }
      );
    }
    cols.push({
      key: "stock",
      label: "Stock Qty",
      numeric: true,
      align: "right",
      render: (r) => h("span", { className: "tabular", style: { color: r.stock < 0 ? "var(--red-600)" : undefined, fontWeight: "var(--fw-semibold)" } }, r.stock),
    });
    if (withValue) {
      cols.push({ key: "value", label: "Value", numeric: true, align: "right", emphasis: true, render: (r) => money(r.value) });
    }
    return cols;
  }

  function Root() {
    return h(
      React.Fragment,
      null,
      h(Tabs, {
        value: P.view === "ledger" ? "ledger" : "summary",
        onChange: (v) => (window.location.href = viewUrl(v)),
        items: [{ id: "summary", label: "Stock Summary" }, { id: "ledger", label: "Stock Ledger (by count)" }],
      }),
      P.view === "ledger" ? h(StockLedgerView) : h(SummaryView)
    );
  }

  function SummaryView() {
    const allItems = P.items || [];
    const [withValue, setWithValue] = React.useState("1");
    const [q, setQ] = React.useState("");

    const sort = useReportSort();
    const filteredBase = React.useMemo(() => {
      const needle = q.trim().toLowerCase();
      if (!needle) return allItems;
      return allItems.filter((i) => (i.name || "").toLowerCase().includes(needle) || (i.area || "").toLowerCase().includes(needle));
    }, [allItems, q]);
    const filtered = sortRows(filteredBase, sort, (i) => i.name, (i) => (withValue === "1" ? i.value : i.stock));

    return h(
      React.Fragment,
      null,
      h(
        "div",
        { style: { display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: "16px", marginBottom: "16px" } },
        h(StatCard, { label: "Total Items", value: allItems.length }),
        h(StatCard, { label: "Total Stock Value", value: money(P.totalValue) }),
        h(StatCard, { label: "Negative Stock", value: P.negativeStockCount, tone: P.negativeStockCount > 0 ? "danger" : "neutral" })
      ),
      h(
        "div",
        { style: { display: "flex", alignItems: "center", justifyContent: "space-between", gap: "16px", marginBottom: "16px", flexWrap: "wrap" } },
        h(SearchField, { value: q, onChange: (e) => setQ(e.target.value), placeholder: "Find by item or area…", width: 280 }),
        sort.bar,
        h(
          "div",
          { style: { display: "flex", alignItems: "center", gap: "16px", flexWrap: "wrap" } },
          h(Segmented, {
            value: withValue,
            onChange: setWithValue,
            options: [{ value: "1", label: "With Value" }, { value: "0", label: "Without Value" }],
          }),
          h(ExportButtons, { pdfUrl: P.pdfUrl, excelUrl: P.excelUrl, params: { with_value: withValue } })
        )
      ),
      h(
        Card,
        { padding: "none" },
        filtered.length === 0
          ? h(EmptyState, { icon: "package", title: allItems.length === 0 ? "No items yet." : 'No items match "' + q + '"' })
          : h("div", { style: { overflowX: "auto" } }, h(DataTable, { columns: columns(withValue === "1"), rows: filtered }))
      )
    );
  }

  window.KhatayDS.mountShell({
    activeId: "report-stock",
    topbar: { breadcrumb: "Reports", title: "Stock Report" },
    content: h(Root),
  });
})();
