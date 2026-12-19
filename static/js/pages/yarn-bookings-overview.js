/* Pending bookings overview: one page with every party's pending bookings
   (Purchase or Sale, switchable) - number of bookings, rate and total
   pending quantity. Double-click a booking to open its ledger. */
(function () {
  const DS = window.KhatayOnlineDesignSystem_90c3f9;
  const { Card, Button, EmptyState } = DS;
  const { money } = window.KhatayDS;
  const h = React.createElement;
  const P = window.__PAGE__;
  const O = P.overview;
  const qty = (v) => (Math.round((v || 0) * 100) / 100).toLocaleString("en-US");

  function Switch() {
    const pill = (on) => ({ padding: "10px 16px", background: on ? "var(--indigo-600)" : "var(--surface-card)", color: on ? "#fff" : "var(--text-body)", fontWeight: on ? 600 : 400 });
    return h("div", { className: "k-filter-bar", style: { display: "flex", gap: 12, alignItems: "center", flexWrap: "wrap" } },
      h("div", { style: { display: "flex", border: "1px solid var(--border-default)", borderRadius: "var(--radius-control)", overflow: "hidden" } },
        h("a", { href: P.overviewUrl + "?type=SALE", style: pill(P.vtype === "SALE") }, "Sale bookings"),
        h("a", { href: P.overviewUrl + "?type=PURCHASE", style: pill(P.vtype === "PURCHASE") }, "Purchase bookings")),
      h(Button, { icon: "printer", onClick: () => window.open(P.printUrl + "?type=" + P.vtype, "_blank") }, "Print this page"),
      h(Button, { variant: "ghost", icon: "arrow-left", onClick: () => (window.location.href = P.bookingsUrl) }, "Back to bookings"));
  }

  function ledgerUrl(id) { return P.bookingLedgerUrlBase.replace("/0", "/" + id); }
  const td = (extra) => Object.assign({ padding: "7px 14px", textAlign: "right" }, extra || {});

  function BookingRow({ b }) {
    const meta = qty(b.qty) + " booked · " + qty(b.delivered_qty) + " done · " + (b.credit_days || 0) + " days credit" +
      (b.gst_amount ? " · GST " + money(b.gst_amount) : " · no GST") + " · " + (b.broker_name ? "Broker " + b.broker_name : "Direct deal");
    return h("tr", { className: "k-booking-row", title: "Double-click to open this booking's ledger", style: { cursor: "pointer", borderTop: "1px dotted #999" },
      onDoubleClick: () => (window.location.href = ledgerUrl(b.id)) },
      h("td", { style: { padding: "7px 14px 7px 28px" } },
        h("a", { href: ledgerUrl(b.id) }, b.booking_display), "  " + b.date + " · " + (b.item_name || ""),
        h("div", { style: { fontSize: 12, color: "var(--text-subtle)" } }, meta)),
      h("td", { style: td() }, ""), h("td", { style: td() }, money(b.rate)), h("td", { style: td() }, qty(b.remaining_qty)));
  }

  function PartyRows({ g }) {
    const head = h("tr", { style: { background: "var(--surface-sunken)", fontWeight: 700 } },
      h("td", { style: td({ textAlign: "left", padding: "9px 14px" }) }, g.party_name), h("td", { style: td({ padding: "9px 14px" }) }, g.count),
      h("td", { style: td({ padding: "9px 14px" }) }, g.rate_text), h("td", { style: td({ padding: "9px 14px" }) }, qty(g.pending_qty)));
    return h(React.Fragment, null, head, g.bookings.map((b) => h(BookingRow, { key: b.id, b })));
  }

  function Root() {
    const sale = P.vtype === "SALE";
    const heads = ["Party / Booking", "Bookings", "Rate", "Pending qty"].map((c, i) => h("th", { key: c, style: { textAlign: i ? "right" : "left", padding: "10px 14px" } }, c));
    const table = h("div", { style: { overflowX: "auto" } },
      h("table", { style: { width: "100%", borderCollapse: "collapse", fontSize: 14 } },
        h("thead", null, h("tr", null, heads)),
        h("tbody", null, O.parties.map((g) => h(PartyRows, { key: g.party_id, g })))));
    return h(React.Fragment, null,
      h(Switch),
      h("div", { style: { display: "grid", gridTemplateColumns: "repeat(2, 1fr)", gap: 16 } },
        h(DS.StatCard, { label: "Open bookings", value: O.total_bookings }),
        h(DS.StatCard, { label: "Total pending quantity", value: qty(O.total_pending) })),
      O.parties.length === 0
        ? h(Card, { padding: "none" }, h(EmptyState, { icon: "calendar-check", title: "No pending " + (sale ? "sale" : "purchase") + " bookings" }))
        : h(Card, { padding: "none", title: (sale ? "Sale" : "Purchase") + " bookings pending by " + (sale ? "customer" : "supplier"), subtitle: "Double-click a booking to open its ledger" }, table));
  }

  window.KhatayDS.mountShell({ activeId: "bookings", topbar: { breadcrumb: "Entry · Bookings", title: "Pending Bookings Overview" }, content: h(Root) });
})();
