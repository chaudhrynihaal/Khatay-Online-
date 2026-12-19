/* Booking detail - wired to app.py's booking_detail() route. Read-only:
   booking info + the full delivery history against it. */
(function () {
  const DS = window.KhatayOnlineDesignSystem_90c3f9;
  const { Card, Badge, IconButton, DataTable, EmptyState, StatCard, Button } = DS;
  const { money } = window.KhatayDS;
  const h = React.createElement;
  const P = window.__PAGE__;
  const b = P.booking;

  function urlFor(base, id) {
    return base.replace("/0/", "/" + id + "/");
  }

  const STATUS_TONE = { Open: "info", Delivered: "ok", Cancelled: "danger" };

  function Summary() {
    return h(
      Card,
      { title: b.booking_display, subtitle: (b.voucher_type === "SALE" ? "Sale" : "Purchase") + " booking with " + (b.party_name || "—"),
        actions: h("div", { style: { display: "flex", gap: 8, flexWrap: "wrap" } },
          h(Button, { variant: "secondary", icon: "printer", onClick: () => window.open(P.confirmPrintUrl, "_blank") }, b.voucher_type === "SALE" ? "Print Sale Order" : "Print PO"),
          h(Button, { icon: "printer", onClick: () => window.open(P.ledgerPrintUrl, "_blank") }, "Print ledger"),
          P.canEdit && b.status !== "Cancelled" ? h(Button, { variant: "secondary", icon: "pencil", onClick: () => (window.location.href = P.bookingsUrl + "?status=All&edit=" + b.id) }, "Edit booking") : null) },
      h(
        "div",
        { style: { display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: "16px" } },
        h(StatCard, { label: "Qty", value: b.qty }),
        h(StatCard, { label: "Rate", value: money(b.rate) }),
        h(StatCard, { label: "Delivered", value: b.delivered_qty }),
        h(StatCard, { label: "Remaining", value: b.remaining_qty })
      ),
      h(
        "div",
        { style: { display: "flex", gap: "20px", marginTop: "20px", flexWrap: "wrap" } },
        h("div", null, h("div", { style: { fontSize: "var(--text-caption-size)", color: "var(--text-subtle)" } }, "Item"), h("div", { style: { fontSize: "14px" } }, b.item_name || "—")),
        h("div", null, h("div", { style: { fontSize: "var(--text-caption-size)", color: "var(--text-subtle)" } }, "Date"), h("div", { style: { fontSize: "14px" } }, b.date)),
        h("div", null, h("div", { style: { fontSize: "var(--text-caption-size)", color: "var(--text-subtle)" } }, "Delivery Terms"), h("div", { style: { fontSize: "14px" } }, b.delivery_terms || "—")),
        h("div", null, h("div", { style: { fontSize: "var(--text-caption-size)", color: "var(--text-subtle)" } }, "Credit days"), h("div", { style: { fontSize: "14px" } }, b.credit_days || 0)),
        h("div", null, h("div", { style: { fontSize: "var(--text-caption-size)", color: "var(--text-subtle)" } }, "GST"), h("div", { style: { fontSize: "14px" } }, b.gst_amount ? money(b.gst_amount) : "No GST (cash contract)")),
        h("div", null, h("div", { style: { fontSize: "var(--text-caption-size)", color: "var(--text-subtle)" } }, "Broker"), h("div", { style: { fontSize: "14px" } }, b.broker_name || "Direct deal")),
        h("div", null, h("div", { style: { fontSize: "var(--text-caption-size)", color: "var(--text-subtle)" } }, "Status"), h(Badge, { tone: STATUS_TONE[b.status] }, b.status))
      )
    );
  }

  function Deliveries() {
    const deliveries = P.deliveries || [];
    const columns = [
      { key: "voucher_display", label: "Voucher #", emphasis: true },
      { key: "date", label: "Date" },
      { key: "do_no", label: "D.O. #", render: (r) => r.do_no || "—" },
      { key: "qty", label: "Qty", numeric: true, align: "right" },
      { key: "rate", label: "Rate", numeric: true, align: "right", render: (r) => money(r.rate) },
      { key: "gst_amount", label: "GST", numeric: true, align: "right", render: (r) => (r.gst_amount ? money(r.gst_amount) : "—") },
      { key: "amount", label: "Amount", numeric: true, align: "right", emphasis: true, render: (r) => money(r.amount) },
      { key: "balance", label: "Balance (pending)", numeric: true, align: "right", render: (r) => h("strong", null, r.balance) },
      { key: "mode", label: "Mode", render: (r) => r.mode || "Cash" },
      { key: "description", label: "Description", render: (r) => r.description || "—" },
      {
        key: "actions",
        label: "",
        align: "right",
        render: (r) => h(IconButton, { icon: "printer", label: "Print " + r.voucher_display, size: "sm", onClick: () => window.open(urlFor(P.printVoucherUrlBase, r.transaction_id), "_blank") }),
      },
    ];
    return h(
      Card,
      { title: "Delivery history", subtitle: deliveries.length + (deliveries.length === 1 ? " delivery" : " deliveries") },
      deliveries.length === 0
        ? h(EmptyState, { icon: "truck", title: "No deliveries yet", message: "Deliveries against this booking will show up here." })
        : h("div", { style: { overflowX: "auto" } }, h(DataTable, { columns: columns, rows: deliveries }))
    );
  }

  window.KhatayDS.mountShell({
    activeId: "bookings",
    topbar: { breadcrumb: "Entry · Bookings", title: b.booking_display },
    content: h(React.Fragment, null, h(Summary), h(Deliveries)),
  });
})();
