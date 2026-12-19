/* Bookings - wired to app.py's bookings()/deliver_booking()/
   cancel_booking() routes. Recording a booking never touches stock or a
   party's balance; only a Deliver (full or partial, repeatable) creates
   a real Sale/Purchase transaction at the booking's locked-in rate. */
(function () {
  const DS = window.KhatayOnlineDesignSystem_90c3f9;
  const { Button, Card, Badge, Dialog, DataTable, EmptyState, Banner, Input, Tabs } = DS;
  const { SearchField, Pagination } = DS;
  const { money, CsrfField, ComboboxField, Segmented } = window.KhatayDS;
  const h = React.createElement;
  const P = window.__PAGE__;

  const partyOptions = P.parties.map((p) => ({ value: String(p.id), label: p.name, meta: p.type }));
  const itemOptions = P.items.map((i) => ({ value: String(i.id), label: i.name }));
  const brokerOptions = (P.brokers || []).map((b) => ({ value: String(b.id), label: b.name }));

  function urlFor(base, id) {
    return base.replace("/0/", "/" + id + "/").replace("/0", "/" + id);
  }

  function statusUrl(status) {
    const u = new URL(P.nav.bookings, window.location.origin);
    u.searchParams.set("status", status);
    return u.pathname + u.search;
  }

  function NewBookingForm() {
    const [type, setType] = React.useState("SALE");
    return h(
      Card,
      { title: "New booking" },
      h(
        Banner,
        { tone: "info", style: { marginBottom: "16px" } },
        "A booking is a deal struck now for delivery later — it doesn't touch stock or the party's balance until you record an actual delivery against it (in full or in parts)."
      ),
      h(
        "form",
        { method: "post", action: P.nav.bookings },
        h(CsrfField, null),
        h("input", { type: "hidden", name: "voucher_type", value: type }),
        h(
          "div",
          { style: { display: "grid", gridTemplateColumns: "repeat(4, minmax(160px, 1fr))", gap: "16px" } },
          h(
            "div",
            { style: { display: "flex", flexDirection: "column", gap: "6px" } },
            h("label", { style: { fontSize: "var(--text-label-size)", fontWeight: "var(--text-label-weight)", color: "var(--text-body)" } }, "Type"),
            h(Segmented, { value: type, onChange: setType, options: [{ value: "SALE", label: "Sale" }, { value: "PURCHASE", label: "Purchase" }] })
          ),
          h(Input, { label: "Date", type: "date", name: "date", defaultValue: P.today, required: true }),
          h(ComboboxField, {
            name: "party_id",
            label: "Party",
            options: partyOptions,
            required: true,
            placeholder: "Search…",
            quickAddUrl: P.partyQuickAddUrl,
            entityLabel: "party",
            extraCreateFields: { party_type: type === "SALE" ? "Customer" : "Supplier" },
          }),
          h(ComboboxField, {
            name: "quality_id",
            label: "Item / Quality",
            options: itemOptions,
            required: true,
            placeholder: "Search…",
            quickAddUrl: P.itemQuickAddUrl,
            entityLabel: "item",
          })
        ),
        h(
          "div",
          { style: { display: "grid", gridTemplateColumns: "repeat(3, minmax(160px, 1fr))", gap: "16px", marginTop: "16px" } },
          h(Input, { label: "Qty", name: "qty", type: "number", step: "0.01", required: true }),
          h(Input, { label: "Rate", name: "rate", type: "number", step: "0.01", required: true }),
          h(Input, { label: "Delivery Terms", name: "delivery_terms", placeholder: "e.g. within 30 days, ex-warehouse" })
        ),
        h(
          "div",
          { style: { display: "grid", gridTemplateColumns: "repeat(3, minmax(160px, 1fr))", gap: "16px", marginTop: "16px" } },
          h(Input, { label: "Credit Days", name: "credit_days", type: "number", defaultValue: 0, hint: "Carried to the Purchase / Sale made against this booking." }),
          h(Input, { label: "GST amount (empty = cash contract, no GST)", name: "gst_amount", type: "number", step: "0.01" }),
          h(ComboboxField, { name: "broker_party_id", label: "Broker (optional - blank = direct deal)", options: brokerOptions, placeholder: "None" })
        ),
        h("div", { style: { marginTop: "20px" } }, h(Button, { type: "submit", icon: "check" }, "Create Booking"))
      )
    );
  }

  function DeliverDialog({ booking, onClose }) {
    if (!booking) return null;
    return h(
      Dialog,
      { open: true, onClose: onClose, width: 520, title: "Deliver " + booking.booking_display, description: "Remaining: " + booking.remaining_qty },
      h(
        "form",
        { method: "post", action: urlFor(P.deliverBookingUrlBase, booking.id) },
        h(CsrfField, null),
        h(
          "div",
          { style: { display: "flex", flexDirection: "column", gap: "16px" } },
          h(Input, { label: "Deliver Qty (max " + booking.remaining_qty + ")", name: "deliver_qty", type: "number", step: "0.01", max: booking.remaining_qty, defaultValue: booking.remaining_qty, required: true }),
          h(Input, { label: "Delivery Date", name: "delivery_date", type: "date", defaultValue: P.today }),
          h(Input, { label: "D.O. No.", name: "do_no" }),
          h(Input, { label: "Credit Days", name: "credit_days", type: "number", defaultValue: booking.credit_days || 0, hint: "From the booking - change only if the agreed terms are different." }),
          h(DeliverModeFields)
        ),
        h(
          "div",
          { style: { display: "flex", justifyContent: "flex-end", gap: "8px", marginTop: "20px" } },
          h(Button, { type: "button", variant: "secondary", onClick: onClose }, "Cancel"),
          h(Button, { type: "submit", icon: "check" }, "Confirm Delivery")
        )
      )
    );
  }

  /* Edit a booking in place. Once deliveries exist the type, party and
     item are locked (they're already on real invoices) and the quantity
     can't go below what was delivered - the server enforces the same. */
  function EditDialog({ booking, onClose }) {
    if (!booking) return null;
    const locked = booking.delivered_qty > 0;
    const [type, setType] = React.useState(booking.voucher_type);
    const lockedNote = locked ? "Locked - this booking already has deliveries." : undefined;
    return h(
      Dialog,
      { open: true, onClose: onClose, width: 600, title: "Edit " + booking.booking_display, description: (booking.voucher_type === "SALE" ? "Sale" : "Purchase") + " booking" + (locked ? " - " + booking.delivered_qty + " already delivered" : "") },
      h(
        "form",
        { method: "post", action: urlFor(P.editBookingUrlBase, booking.id) },
        h(CsrfField, null),
        h("input", { type: "hidden", name: "voucher_type", value: type }),
        h("input", { type: "hidden", name: "status", value: P.statusFilter }),
        h(
          "div",
          { style: { display: "flex", flexDirection: "column", gap: "16px" } },
          h("div", { style: { display: "flex", flexDirection: "column", gap: "6px" } },
            h("label", { style: { fontSize: "var(--text-label-size)", fontWeight: "var(--text-label-weight)" } }, "Type"),
            locked ? h("span", { style: { fontWeight: 600 } }, (type === "SALE" ? "Sale" : "Purchase") + "  (locked)")
              : h(Segmented, { value: type, onChange: setType, options: [{ value: "SALE", label: "Sale" }, { value: "PURCHASE", label: "Purchase" }] })),
          h(Input, { label: "Date", type: "date", name: "date", defaultValue: booking.date, required: true }),
          locked
            ? h(React.Fragment, null,
                h("input", { type: "hidden", name: "party_id", value: booking.party_id }),
                h("input", { type: "hidden", name: "quality_id", value: booking.quality_id }),
                h(Input, { label: "Party", value: booking.party_name || "", readOnly: true, hint: lockedNote }),
                h(Input, { label: "Item / Quality", value: booking.item_name || "", readOnly: true, hint: lockedNote }))
            : h(React.Fragment, null,
                h(ComboboxField, { name: "party_id", label: "Party", options: partyOptions, required: true, defaultValue: booking.party_id, placeholder: "Search…" }),
                h(ComboboxField, { name: "quality_id", label: "Item / Quality", options: itemOptions, required: true, defaultValue: booking.quality_id, placeholder: "Search…" })),
          h("div", { style: { display: "grid", gridTemplateColumns: "1fr 1fr", gap: "16px" } },
            h(Input, { label: "Qty" + (locked ? " (min " + booking.delivered_qty + ")" : ""), name: "qty", type: "number", step: "0.01", min: locked ? booking.delivered_qty : "0.01", defaultValue: booking.qty, required: true }),
            h(Input, { label: "Rate", name: "rate", type: "number", step: "0.01", defaultValue: booking.rate, required: true })),
          h(Input, { label: "Delivery terms", name: "delivery_terms", defaultValue: booking.delivery_terms || "" }),
          h("div", { style: { display: "grid", gridTemplateColumns: "1fr 1fr", gap: "16px" } },
            h(Input, { label: "Credit Days", name: "credit_days", type: "number", defaultValue: booking.credit_days || 0 }),
            h(Input, { label: "GST amount (empty = no GST)", name: "gst_amount", type: "number", step: "0.01", defaultValue: booking.gst_amount || "" })),
          h(ComboboxField, { name: "broker_party_id", label: "Broker (optional - blank = direct deal)", options: brokerOptions, defaultValue: booking.broker_party_id || undefined, placeholder: "None" })
        ),
        h("div", { style: { display: "flex", justifyContent: "flex-end", gap: "8px", marginTop: "20px" } },
          h(Button, { type: "button", variant: "secondary", onClick: onClose }, "Cancel"),
          h(Button, { type: "submit", icon: "check" }, "Save Changes"))
      )
    );
  }

  function DeliverModeFields() {
    const [mode, setMode] = React.useState("Cash");
    return h(
      React.Fragment,
      null,
      h("input", { type: "hidden", name: "mode", value: mode }),
      h(
        "div",
        { style: { display: "flex", flexDirection: "column", gap: "6px" } },
        h("label", { style: { fontSize: "var(--text-label-size)", fontWeight: "var(--text-label-weight)", color: "var(--text-body)" } }, "Mode"),
        h(Segmented, { value: mode, onChange: setMode, options: [{ value: "Cash", label: "Cash" }, { value: "Cheque", label: "Cheque" }] })
      ),
      mode === "Cheque" ? h(Input, { label: "Cheque No.", name: "cheque_no" }) : null
    );
  }

  const STATUS_TONE = { Open: "info", Delivered: "ok", Cancelled: "danger" };

  function bookingColumns(setDelivering, setEditing) {
    return [
      { key: "booking_display", label: "Booking #", emphasis: true, render: (r) => h("a", { href: urlFor(P.bookingDetailUrlBase, r.id) }, r.booking_display) },
      { key: "voucher_type", label: "Type", render: (r) => (r.voucher_type === "SALE" ? "Sale" : "Purchase") },
      { key: "date", label: "Date" },
      { key: "party_name", label: "Party", render: (r) => r.party_name || "—" },
      { key: "item_name", label: "Item", render: (r) => r.item_name || "—" },
      { key: "qty", label: "Qty", numeric: true, align: "right" },
      { key: "rate", label: "Rate", numeric: true, align: "right", render: (r) => money(r.rate) },
      { key: "delivered_qty", label: "Delivered", numeric: true, align: "right" },
      { key: "remaining_qty", label: "Remaining", numeric: true, align: "right" },
      { key: "credit_days", label: "Credit days", numeric: true, align: "right" },
      { key: "gst_amount", label: "GST", numeric: true, align: "right", render: (r) => (r.gst_amount ? money(r.gst_amount) : "—") },
      { key: "broker_name", label: "Broker", render: (r) => r.broker_name || "Direct" },
      { key: "delivery_terms", label: "Terms", render: (r) => r.delivery_terms || "—" },
      { key: "status", label: "Status", render: (r) => h(Badge, { tone: STATUS_TONE[r.status] }, r.status) },
      {
        key: "actions",
        label: "",
        align: "right",
        render: (r) =>
          r.status === "Cancelled"
            ? null
            : h(
                "div",
                { style: { display: "flex", justifyContent: "flex-end", gap: "6px" } },
                h(Button, { size: "sm", variant: "secondary", icon: "printer", onClick: () => window.open(urlFor(P.printBookingUrlBase, r.id), "_blank") }, r.voucher_type === "SALE" ? "Sale Order" : "PO"),
                P.canEdit ? h(Button, { size: "sm", variant: "secondary", icon: "pencil", onClick: () => setEditing(r) }, "Edit") : null,
                r.status === "Open" ? h(Button, { size: "sm", onClick: () => setDelivering(r) }, "Deliver") : null,
                r.delivered_qty === 0
                  ? h(
                      "form",
                      {
                        method: "post",
                        action: urlFor(P.cancelBookingUrlBase, r.id),
                        onSubmit: (e) => {
                          if (!window.confirm("Cancel this booking?")) e.preventDefault();
                        },
                      },
                      h(CsrfField, null),
                      h(Button, { type: "submit", size: "sm", variant: "danger" }, "Cancel")
                    )
                  : null
              ),
      },
    ];
  }

  function SavedBanner() {
    if (P.savedBooking) {
      const b = P.savedBooking;
      return h(Banner, {
        tone: "ok",
        title: "Booking " + b.booking_display + " created.",
        action: h(Button, { size: "sm", onClick: () => window.open(urlFor(P.printBookingUrlBase, b.id), "_blank") }, "Print " + (b.voucher_type === "SALE" ? "Sale Order" : "Purchase Order")),
      });
    }
    if (!P.savedVoucher) return null;
    return h(Banner, {
      tone: "ok",
      title: "Delivery recorded as " + P.savedVoucher.voucher + ".",
      action: h(Button, { size: "sm", variant: "secondary", onClick: () => window.open(urlFor(P.printVoucherUrlBase, P.savedVoucher.id), "_blank") }, "Print This Voucher"),
    });
  }

  function SearchBar() {
    const [value, setValue] = React.useState(P.searchQ || "");
    return h(
      "form",
      { method: "get", action: P.nav.bookings, style: { display: "flex", gap: "8px" } },
      h("input", { type: "hidden", name: "status", value: P.statusFilter }),
      h(SearchField, { name: "q", value: value, onChange: (e) => setValue(e.target.value), placeholder: "Find by booking #, party, or item…", width: 320 }),
      h(Button, { type: "submit", variant: "secondary" }, "Search"),
      P.searchQ ? h(Button, { type: "button", variant: "ghost", onClick: () => (window.location.href = statusUrl(P.statusFilter)) }, "Clear") : null
    );
  }

  function Root() {
    const [delivering, setDelivering] = React.useState(null);
    const bookings = P.bookings || [];
    // arriving with ?edit=<id> (from a booking's detail page) opens that booking's edit dialog
    const [editing, setEditing] = React.useState(() => bookings.find((b) => b.id === P.editId) || null);
    return h(
      React.Fragment,
      null,
      h(SavedBanner),
      h("div", null, h(Button, { variant: "secondary", icon: "layout-list", onClick: () => (window.location.href = P.overviewUrl) }, "Pending bookings overview")),
      h(NewBookingForm),
      h(Tabs, {
        value: P.statusFilter,
        onChange: (id) => (window.location.href = statusUrl(id)),
        items: [
          { id: "Open", label: "Open" },
          { id: "Delivered", label: "Delivered" },
          { id: "Cancelled", label: "Cancelled" },
          { id: "All", label: "All" },
        ],
      }),
      h(SearchBar),
      h(
        Card,
        { padding: "none", footer: h(Pagination, { page: 1, pageCount: 1, rangeLabel: bookings.length + (bookings.length === 1 ? " booking" : " bookings") }) },
        bookings.length === 0
          ? h(EmptyState, { icon: "calendar-check", title: P.searchQ ? 'No bookings match "' + P.searchQ + '"' : "No " + P.statusFilter.toLowerCase() + " bookings" })
          : h("div", { style: { overflowX: "auto" } }, h(DataTable, { columns: bookingColumns(setDelivering, setEditing), rows: bookings }))
      ),
      h(DeliverDialog, { booking: delivering, onClose: () => setDelivering(null) }),
      h(EditDialog, { booking: editing, onClose: () => setEditing(null) })
    );
  }

  window.KhatayDS.mountShell({
    activeId: "bookings",
    topbar: { breadcrumb: "Entry", title: "Purchase & Sale Bookings" },
    content: h(Root),
  });
})();
