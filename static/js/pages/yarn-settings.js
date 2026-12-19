/* Settings - wired to app.py's company_settings() route. One real
   multipart <form> covering three sections (Company, Color theme,
   Daily Email Reports; Opening Cash now lives on the Cash Book) exactly like the old
   page - the color theme still matters even though the new UI doesn't
   use it: pdf_export.py/voucher_print.py read it for every printed
   invoice/voucher's color scheme. */
(function () {
  const DS = window.KhatayOnlineDesignSystem_90c3f9;
  const { Card, Input, Button, Banner } = DS;
  const { CsrfField } = window.KhatayDS;
  const h = React.createElement;
  const P = window.__PAGE__;

  function labelStyle() {
    return { fontSize: "var(--text-label-size)", fontWeight: "var(--text-label-weight)", color: "var(--text-body)" };
  }

  function ThemeSwatches() {
    const [theme, setTheme] = React.useState(P.theme);
    return h(
      Card,
      { title: "Color theme" },
      h("input", { type: "hidden", name: "theme", value: theme }),
      h(
        "div",
        { style: { display: "flex", flexWrap: "wrap", gap: "10px" } },
        Object.entries(P.themes).map(([name, palette]) =>
          h(
            "button",
            {
              key: name,
              type: "button",
              onClick: () => setTheme(name),
              style: {
                width: 92,
                height: 60,
                borderRadius: "var(--radius-md)",
                border: theme === name ? "2px solid var(--indigo-600)" : "2px solid transparent",
                background: palette.primary,
                color: "#fff",
                fontSize: "12px",
                fontWeight: "var(--fw-semibold)",
                cursor: "pointer",
                boxShadow: theme === name ? "var(--shadow-md)" : "var(--shadow-xs)",
                display: "flex",
                alignItems: "flex-end",
                justifyContent: "flex-start",
                padding: "6px 8px",
              },
            },
            name
          )
        )
      )
    );
  }

  /* Watermark printed behind Receipt / Payment / Expense vouchers and
     Delivery Orders. Source (company name, custom words or an uploaded
     image), one of five designs, and how strong it prints. "Preview"
     opens a sample page with the options currently chosen. */
  function WatermarkCard() {
    const W = P.wm;
    const [source, setSource] = React.useState(W.source);
    const [text, setText] = React.useState(W.text);
    const [design, setDesign] = React.useState(W.design);
    const [strength, setStrength] = React.useState(W.strength);
    const sel = { height: 40, padding: "0 10px", border: "1px solid var(--border-default)", borderRadius: "var(--radius-control)", background: "var(--surface-card)", fontSize: 16 };
    const lbl = { fontSize: "var(--text-label-size)", fontWeight: "var(--text-label-weight)", color: "var(--text-body)" };
    function miniPreview(id) {
      const t = (source === "image" ? "LOGO" : (source === "text" ? (text || "TEXT") : P.settingsCompanyName || "NAME")).toUpperCase().slice(0, 12);
      const base = { fill: "#444", fillOpacity: 0.35, fontWeight: 700, fontFamily: "Helvetica, Arial, sans-serif" };
      const body = id === "diagonal" ? h("text", Object.assign({ x: 60, y: 48, fontSize: 15, textAnchor: "middle", transform: "rotate(-35 60 40)" }, base), t)
        : id === "center" ? h("text", Object.assign({ x: 60, y: 44, fontSize: 15, textAnchor: "middle" }, base), t)
        : id === "corner" ? h("text", Object.assign({ x: 96, y: 74, fontSize: 9, textAnchor: "middle" }, base), t)
        : id === "band" ? [h("text", Object.assign({ key: 1, x: 60, y: 12, fontSize: 8, textAnchor: "middle" }, base), t), h("text", Object.assign({ key: 2, x: 60, y: 76, fontSize: 8, textAnchor: "middle" }, base), t)]
        : [14, 40, 66].map((y, i) => [20, 60, 100].map((x, j) => h("text", Object.assign({ key: i + "-" + j, x: x + (i % 2 ? 20 : 0), y, fontSize: 7, textAnchor: "middle", transform: "rotate(-30 " + (x + (i % 2 ? 20 : 0)) + " " + y + ")" }, base), t)));
      return h("svg", { viewBox: "0 0 120 84", width: 120, height: 84, style: { background: "#fff", border: "1px solid var(--border-default)", borderRadius: 6 } },
        h("rect", { x: 8, y: 20, width: 60, height: 4, fill: "#ddd" }), h("rect", { x: 8, y: 30, width: 40, height: 4, fill: "#ddd" }), h("rect", { x: 8, y: 40, width: 70, height: 4, fill: "#ddd" }), body);
    }
    const previewUrl = P.wmPreviewUrl + "?" + new URLSearchParams({ source, text, design, strength }).toString();
    return h(
      Card,
      { title: "Watermark on printed documents" },
      h(Banner, { tone: "info", style: { marginBottom: "16px" } }, "Printed behind the Payment Voucher, Receipt Voucher, Expense Voucher and Delivery Order. Applied automatically once chosen."),
      h("input", { type: "hidden", name: "wm_design", value: design }),
      h("div", { style: { display: "flex", flexDirection: "column", gap: "16px" } },
        h("div", { style: { display: "flex", gap: 16, flexWrap: "wrap" } },
          h("div", { style: { display: "flex", flexDirection: "column", gap: 6 } }, h("label", { style: lbl }, "Watermark"),
            h("select", { name: "wm_source", value: source, onChange: (e) => setSource(e.target.value), style: sel }, P.wmSources.map((o) => h("option", { key: o.id, value: o.id }, o.label)))),
          h("div", { style: { display: "flex", flexDirection: "column", gap: 6 } }, h("label", { style: lbl }, "Strength"),
            h("select", { name: "wm_strength", value: strength, onChange: (e) => setStrength(e.target.value), style: sel },
              [["light", "Light"], ["medium", "Medium"], ["bold", "Bold"]].map(([v, l]) => h("option", { key: v, value: v }, l))))),
        source === "text" ? h(Input, { label: "Watermark words", name: "wm_text", value: text, onChange: (e) => setText(e.target.value), placeholder: "e.g. ORIGINAL - SS OFFICE", containerStyle: { maxWidth: 360 } }) : h("input", { type: "hidden", name: "wm_text", value: text }),
        source === "image" ? h("div", { style: { display: "flex", flexDirection: "column", gap: 6, maxWidth: 360 } },
          h("label", { style: lbl }, "Watermark image (PNG/JPG, a logo with a plain or transparent background works best)"),
          W.has_image ? h("span", { style: { fontSize: 13, color: "var(--text-muted)" } }, "An image is already uploaded - choose a file only to replace it.") : null,
          h("input", { type: "file", name: "wm_image", accept: "image/png,image/jpeg,image/gif" })) : null,
        source !== "off" ? h("div", null, h("div", { style: Object.assign({ marginBottom: 8 }, lbl) }, "Design"),
          h("div", { style: { display: "flex", flexWrap: "wrap", gap: 12 } },
            P.wmDesigns.map((d) => h("button", { key: d.id, type: "button", onClick: () => setDesign(d.id), "aria-pressed": design === d.id,
              style: { padding: 8, borderRadius: "var(--radius-md)", border: design === d.id ? "2px solid var(--indigo-600)" : "2px solid transparent", background: design === d.id ? "var(--surface-selected)" : "var(--surface-card)", cursor: "pointer", display: "flex", flexDirection: "column", alignItems: "center", gap: 4 } },
              miniPreview(d.id), h("span", { style: { fontSize: 13, fontWeight: design === d.id ? 600 : 400 } }, d.label))))) : null,
        source !== "off" ? h("div", null, h(Button, { type: "button", variant: "secondary", icon: "eye", onClick: () => window.open(previewUrl, "_blank") }, "Preview on a sample voucher")) : null
      )
    );
  }

  function Root() {
    return h(
      "form",
      { method: "post", action: P.nav.settings, encType: "multipart/form-data", style: { display: "flex", flexDirection: "column", gap: "22px" } },
      h(CsrfField, null),
      h(
        Card,
        { title: "Company" },
        h(
          "div",
          { style: { display: "flex", flexDirection: "column", gap: "16px" } },
          h(Input, { label: "Company name (shown on every report and invoice)", name: "company_name", defaultValue: P.settingsCompanyName, containerStyle: { maxWidth: 360 } }),
          h(Input, { label: "Branch name (printed on the Outstanding D.O report, e.g. FAISAL ABAD)", name: "branch_name", defaultValue: P.branchName, containerStyle: { maxWidth: 360 } }),
          h(Input, { label: "Warehouse address (printed on sale/purchase D.O. slips)", name: "warehouse_address", defaultValue: P.warehouseAddress, placeholder: "e.g. Plot 12, Industrial Area, Faisalabad", containerStyle: { maxWidth: 480 } }),
          h(
            "div",
            { style: { display: "flex", flexDirection: "column", gap: "6px", maxWidth: 360 } },
            h("label", { style: labelStyle() }, "Logo (PNG/JPG, printed on invoices and vouchers)"),
            P.logoUrl ? h("img", { src: P.logoUrl, style: { height: 48, borderRadius: 6, border: "1px solid var(--border-default)" } }) : null,
            h("input", { type: "file", name: "logo", accept: "image/png,image/jpeg,image/gif" })
          )
        )
      ),
      h(ThemeSwatches),
      h(WatermarkCard),
      h(
        Card,
        { title: "Daily Email Reports" },
        h(Banner, { tone: "info", style: { marginBottom: "16px" } }, "If set, this address gets the Receivable, Payable, Cash Book, and Stock reports emailed automatically every day. Leave blank to turn this off."),
        h(Input, { label: "Notification email", name: "notification_email", type: "email", defaultValue: P.notificationEmail, placeholder: "admin@yourcompany.com", containerStyle: { maxWidth: 360 } })
      ),
      h("div", null, h(Button, { type: "submit", icon: "check" }, "Save Settings"))
    );
  }

  window.KhatayDS.mountShell({
    activeId: "settings",
    topbar: { breadcrumb: "Account", title: "Company Settings" },
    content: h(Root),
  });
})();
