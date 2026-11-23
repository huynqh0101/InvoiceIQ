const $ = (s) => document.querySelector(s);
const main = $("main");
const escape = (v) =>
  String(v ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const num = (n) => (typeof n !== "number" ? "—" : n.toLocaleString("vi-VN"));
const labels = {
  new: "Mới nhận",
  manual: "Kiểm tra thủ công",
  processing: "Đang đối soát",
  waiting: "Chờ bổ sung",
  review: "Chờ kế toán xem",
  submitted: "Chờ duyệt",
  closed: "Đã đóng",
  returned: "Đã trả lại",
  matched: "Đã khớp",
  timeout: "Kho chưa phản hồi",
  missing_receipt: "Chưa tìm thấy phiếu",
  queued: "Đang chờ",
  running: "Đang chạy",
  failed: "Lỗi xử lý",
  done: "Hoàn thành",
  reviewer: "Người duyệt",
  accountant: "Kế toán",
};
const badge = (s) =>
  `<span class="badge ${escape(s)}">${escape(labels[s] || s)}</span>`;
let session = JSON.parse(sessionStorage.getItem("iq") || "null");
let cases = [],
  current = null,
  timer,
  notification,
  pdf,
  busy = false,
  selected = -1;
const isAccountant = () => session?.role === "accountant";
const dialog = $("#decision");

function toast(text) {
  clearTimeout(notification);
  $("#toast").textContent = text;
  $("#toast").hidden = false;
  notification = setTimeout(() => ($("#toast").hidden = true), 5000);
}
function releasePdf() {
  if (pdf) URL.revokeObjectURL(pdf);
  pdf = null;
}
function reset() {
  session = null;
  sessionStorage.removeItem("iq");
  cases = [];
  current = null;
  clearTimeout(timer);
  releasePdf();
  dialog.close();
  main.replaceChildren();
  $("#list").replaceChildren();
  $("#search").value = "";
  $("#login").hidden = false;
  $("#workspace").hidden = true;
}
async function api(path, options = {}) {
  const headers = session ? { Authorization: "Bearer " + session.token } : {};
  if (options.body && !(options.body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(options.body);
  }
  const response = await fetch("/api" + path, {
    ...options,
    headers,
    cache: "no-store",
  });
  if (!response.ok) {
    if (response.status === 401 && session) reset();
    const { detail } = await response.json().catch(() => ({}));
    const msg = Array.isArray(detail)
      ? detail.map((e) => e.msg).join(", ")
      : detail;
    throw Object.assign(
      new Error(msg || "Yêu cầu thất bại (" + response.status + ")"),
      { status: response.status },
    );
  }
  return response.headers.get("content-type")?.includes("json")
    ? response.json()
    : response.blob();
}
async function task(fn) {
  if (busy) return;
  busy = true;
  clearTimeout(timer);
  document.body.toggleAttribute("inert", true);
  try {
    await fn();
  } catch (err) {
    if (err.status === 409 && current) await select(current.id).catch(() => {});
    toast(err.message);
  } finally {
    document.body.removeAttribute("inert");
    busy = false;
    if (current?.state === "processing") {
      timer = setTimeout(() => task(() => select(current.id)), 1500);
    }
  }
}

for (const btn of document.querySelectorAll("[data-role]")) {
  btn.onclick = () => {
    $("[aria-pressed=true]").setAttribute("aria-pressed", "false");
    btn.setAttribute("aria-pressed", "true");
    $("#signin").elements.username.value = btn.dataset.role;
    $("#signin").elements.password.value = "demo-" + btn.dataset.role;
  };
}
$("#signin").onsubmit = (event) => {
  event.preventDefault();
  const body = Object.fromEntries(new FormData(event.target));
  $(".error").textContent = "";
  task(async () => {
    try {
      session = await api("/login", { method: "POST", body });
      sessionStorage.setItem("iq", JSON.stringify(session));
    } catch (err) {
      $(".error").textContent = err.message;
      return;
    }
    await start();
  });
};
$("#logout").onclick = () =>
  task(async () => {
    try {
      await api("/logout", { method: "POST" });
    } finally {
      reset();
      $("#signin").reset();
      $("[data-role=accountant]").click();
    }
  });
async function start() {
  $("#login").hidden = true;
  $("#workspace").hidden = false;
  $("#user").textContent = labels[session.role];
  $("#imports").hidden = !isAccountant();
  await load();
}
async function load() {
  cases = await api("/cases");
  const id =
    current?.id ||
    (!isAccountant() && cases.find((c) => c.state === "submitted")?.id) ||
    cases[0]?.id;
  if (id) return select(id);
  current = null;
  list();
  main.innerHTML = `<div class="empty"><svg><use href="#mark"/></svg><h2>Chưa có hồ sơ</h2>
    <p>${isAccountant() ? "Chọn “Dùng hóa đơn mẫu” để bắt đầu với INV-125 hoặc tải lên PDF có lớp văn bản." : "Đăng nhập bằng vai trò kế toán để tạo hồ sơ đầu tiên."}</p>
    <a href="/api/sample.pdf" download="INV-125.pdf">Tải PDF mẫu</a></div>`;
}
function list() {
  const query = $("#search").value.trim().toLowerCase();
  $("#count").textContent = cases.length;
  $("#list").innerHTML =
    cases
      .filter((c) =>
        [c.fields?.number, c.fields?.supplier, c.fields?.po, c.id]
          .join(" ")
          .toLowerCase()
          .includes(query),
      )
      .map(
        (c) => `
    <button data-id="${escape(c.id)}" aria-current="${current?.id === c.id}">
      <b>${escape(c.fields?.number || "Chưa rõ số hóa đơn")}</b>
      <small>${escape(c.fields?.po || "Thiếu PO")} · ${escape(c.id.slice(0, 8))}</small>
      ${badge(c.state)}
    </button>`,
      )
      .join("") || "<small>Không có hồ sơ phù hợp.</small>";
}
async function select(id) {
  const c = await api("/cases/" + encodeURIComponent(id));
  const index = cases.findIndex((x) => x.id === id);
  if (index === -1) cases.unshift(c);
  else cases[index] = c;
  if (current?.id !== c.id) releasePdf();
  selected = c.runs.length - 1;
  current = c;
  list();
  render();
}
$("#list").onclick = (e) => {
  const id = e.target.closest("[data-id]")?.dataset.id;
  if (id) task(() => select(id));
};
$("#search").oninput = list;
$("#refresh").onclick = () => task(load);
$("#upload").onclick = () => $("#file").click();
async function upload(file) {
  const body = new FormData();
  body.append("file", file, file.name || "INV-125.pdf");
  const c = await api("/cases", { method: "POST", body });
  $("#search").value = "";
  await select(c.id);
}
$("#file").onchange = (e) => {
  const file = e.target.files[0];
  e.target.value = "";
  if (file) task(() => upload(file));
};
$("#sample").onclick = () => task(async () => upload(await api("/sample.pdf")));

function field(name, label, value, type = "text") {
  return `<label>${label}<input required name="${name}" type="${type}" value="${escape(value)}" ${type === "number" ? 'min="0" step="1"' : ""}></label>`;
}
function lineEditor(l) {
  return `<div class="lines"><div class="grid">${field("sku", "Mã hàng", l.sku)}${field("quantity", "Số lượng", l.quantity, "number")}${field("unit_price", "Đơn giá (đ)", l.unit_price, "number")}${field("page", "Trang", l.page || 1, "number")}</div>
    <button type="button" class="text" data-act="remove">Bỏ dòng</button></div>`;
}
function editor() {
  const f = current.fields || {};
  return `<section class="card">
    <h2>Kiểm tra chứng từ</h2><p>Đối chiếu từng trường với bản gốc trước khi xác nhận.</p>
    <div class="split">
      <div id="preview">Đang tải PDF…</div>
      <form id="editor">
        <div class="grid">
          ${field("supplier", "Nhà cung cấp", f.supplier)}
          ${field("series", "Ký hiệu", f.series)}
          ${field("number", "Số hóa đơn", f.number)}
          ${field("date", "Ngày lập", f.date, "date")}
          ${field("po", "Đơn mua hàng", f.po)}
        </div>
        <div id="lines">${(f.lines?.length ? f.lines : [{}]).map(lineEditor).join("")}</div>
        <button type="button" class="text" data-act="add">＋ Thêm dòng</button>
        <label>Lý do sửa (nếu có)<textarea name="reason" maxlength="500"></textarea></label>
        <div class="actions"><button class="primary">Xác nhận dữ liệu</button>
        ${current.state !== "new" ? '<button type="button" data-act="cancel">Hủy</button>' : ""}</div>
      </form>
    </div></section>`;
}
async function preview() {
  const spot = $("#preview");
  try {
    if (!pdf) {
      const blob = await api("/cases/" + current.id + "/pdf");
      if (!spot.isConnected) return;
      pdf = URL.createObjectURL(blob);
    }
    spot.innerHTML = `<a href="${pdf}" target="_blank" rel="noopener">Mở PDF gốc ↗</a><iframe src="${pdf}" title="Chứng từ gốc"></iframe>`;
  } catch (err) {
    spot.textContent = err.message;
  }
}
function changes(run) {
  const previous = current.runs[selected - 1];
  if (!previous?.result || !run.result) return "";
  const differences = [];
  for (const line of run.result.lines) {
    const before = previous.result.lines.find((item) => item.sku === line.sku);
    if (!before) continue;
    const added = line.receipt_refs.filter((ref) => !before.receipt_refs.includes(ref));
    const updates = [];
    if (added.length) updates.push("Thêm " + added.map(escape).join(", "));
    if (before.received !== line.received)
      updates.push("Kho nhận " + num(before.received) + " → " + num(line.received));
    if (before.difference_vnd !== line.difference_vnd)
      updates.push("Chênh lệch " + num(before.difference_vnd) + " → " + num(line.difference_vnd) + " đ");
    if (updates.length)
      differences.push("<li>" + escape(line.sku) + " · " + updates.join(" · ") + "</li>");
  }
  return differences.length
    ? '<div id="changes"><h3>Thay đổi so với lần trước</h3><ul>' + differences.join("") + "</ul></div>"
    : "";
}

function investigationInfo(a, run) {
  const mode = {offline:"Quy tắc cục bộ",llm:"LLM chọn công cụ",offline_fallback:"Dự phòng cục bộ"}[a.mode];
  return "<p><b>Đề xuất</b> · " + escape(a.recommendation) + "</p>" +
    "<p>" + escape(a.hypothesis) + "</p>" +
    "<details><summary>" + escape(mode) + " · " + num(run.tool_count) + "/6 lượt tra cứu</summary>" +
    "<p>" + a.tools.map(escape).join(" → ") + "</p><ul>" +
    a.missing.map((item) => "<li>" + escape(item) + "</li>").join("") + "</ul></details>";
}

function report(run) {
  if (!run) return "";
  const r = run.result;
  const snapshot = run.snapshot || {};
  const choices = current.runs
    .map(
      (item, i) =>
        `<option value="${i}" ${i === selected ? "selected" : ""}>Lần ${i + 1} · ${i === current.runs.length - 1 ? "Mới nhất" : "Lịch sử"}</option>`,
    )
    .reverse()
    .join("");
  const head = `<div class="row"><h2>Đối soát từng dòng</h2><select aria-label="Lần đối soát" id="history">${choices}</select></div>`;
  if (!r)
    return `<section class="card">${head}<p>${badge(run.status)}</p></section>`;
  const detail = (r.lines || [])
    .map((l) => {
      const item = snapshot.lines?.find((x) => x.sku === l.sku) || {};
      return `<tr><td>${escape(l.sku)}</td><td>${num(item.ordered)}</td><td>${num(item.quantity)}</td><td>${num(l.received)}</td><td>${num(l.difference_qty)}</td><td>${num(l.difference_vnd)}</td></tr>`;
    })
    .join("");
  const refs = (snapshot.lines || [])
    .map(
      (
        l,
      ) => `<li>${escape(l.sku)} · Đơn giá PO ${num(l.po_price)} đ · Đơn giá hóa đơn ${num(l.unit_price)} đ
    <p>${
      Object.entries(l.receipts || {})
        .map(([ref, count]) => escape(ref) + " × " + num(count))
        .join(" · ") || "Chưa có phiếu nhập kho"
    }</p></li>`,
    )
    .join("");
  const source = [...(snapshot.emails || []), ...(snapshot.policies || [])]
    .map((s) => `<li><strong>${escape(s.id)}</strong> · ${escape(s.text)}</li>`)
    .join("");
  const a = r.investigation;
  return `<section class="card">${head}
    <div class="${r.status === "matched" ? "notice" : "alert"}">${r.status === "review" ? "Có chênh lệch cần xác minh" : escape(labels[r.status] || r.status)}</div>
    <div class="table"><table><thead><tr><th>Mã hàng</th><th>Đặt</th><th>Hóa đơn</th><th>Kho nhận</th><th>Lệch SL</th><th>Lệch tiền (đ)</th></tr></thead><tbody>${detail}</tbody></table></div>
    ${changes(run)}
    <p><small>Chênh lệch trước thuế · Dấu “—” nghĩa là chưa có dữ liệu.</small></p>
    ${
      a
        ? `<h3>Kết quả điều tra</h3><p>${escape(a.summary)}</p>${investigationInfo(a, run)}
      <ul>${(a.claims || []).map((c) => `<li>${escape(c.text)} <strong>${escape(c.source)}</strong></li>`).join("")}</ul>`
        : ""
    }
    <details open><summary>Nguồn tại lần kiểm tra này</summary><ul>${refs}${source}</ul></details>
  </section>`;
}

const verbs = {
  upload: "Tiếp nhận PDF",
  confirm: "Xác nhận dữ liệu",
  run: "Đối soát",
  receive: "Bổ sung GR-03",
  close: "Đóng hồ sơ",
  return: "Trả lại",
  submit: "Trình duyệt",
  denied: "Từ chối truy cập",
};
function render(edit = false) {
  const c = current;
  const f = c.fields || {};
  const run = c.runs[selected];
  const editing = isAccountant() && (edit || c.state === "new");
  const currentReport = run && run.id === c.current_run_id;
  const button = (act, text, primary = false) =>
    `<button data-act="${act}" class="${primary ? "primary" : ""}">${text}</button>`;
  const canEdit = ["manual", "review", "waiting", "returned"].includes(c.state);
  let actions = "";
  if (!editing && (!run || selected === c.runs.length - 1)) {
    if (isAccountant()) {
      if (canEdit && c.confirmed && !c.errors.length) {
        const matched =
          currentReport &&
          run.status === "done" &&
          run.result?.status === "matched";
        if (matched) actions += button("submit", "Trình duyệt", true);
        const receive =
          currentReport && f.po === "PO-1024" && !c.received_extra && !matched;
        if (receive)
          actions += button("receive", "Bổ sung GR-03 · 50 chiếc", true);
        actions += button(
          "run",
          currentReport ? "Đối soát lại" : "Chạy đối soát",
          !matched && !receive,
        );
      }
      if (canEdit) actions += button("edit", "Kiểm tra và sửa", !c.confirmed);
    } else if (c.state === "submitted") {
      actions +=
        button("close", "Đóng hồ sơ", true) + button("return", "Trả lại");
    }
  }
  main.innerHTML = `<div class="kicker">Hồ sơ · ${escape(c.id.slice(0, 8))} · Bản ${c.version}</div>
    <div class="row"><h1>${escape(f.number || "Chưa rõ số hóa đơn")}</h1>${badge(c.state)}</div>
    ${
      c.errors?.length
        ? `<div class="alert">${c.errors.map(escape).join("<br>")}
      ${c.duplicate_of ? button("original", "Mở hồ sơ gốc") : ""}</div>`
        : ""
    }
    ${c.reason ? `<div class="alert">${escape(c.reason)}</div>` : ""}
    ${
      editing
        ? editor()
        : `
    <section class="card">
      <div class="grid">${[
        ["Nhà cung cấp", f.supplier],
        ["Đơn mua hàng", f.po],
        ["Ngày lập", f.date],
        ["Ký hiệu", f.series],
      ]
        .map(
          ([k, v]) =>
            `<div><small>${k}</small><strong>${escape(v || "—")}</strong></div>`,
        )
        .join("")}</div>
      <div class="actions">${actions}${button("pdf", "Xem PDF")}</div>
      <div id="preview" hidden></div>
      ${c.state === "processing" ? '<p role="status">Đang chờ worker. Kết quả sẽ tự cập nhật.</p>' : ""}
      ${c.state === "submitted" && isAccountant() ? "<p>Hãy đăng xuất và chọn vai trò Người duyệt để xem xét hồ sơ.</p>" : ""}
      ${c.state === "closed" ? "<p>Đã kết thúc điều tra. Không có lệnh thanh toán nào được tạo.</p>" : ""}
      ${run && !currentReport ? '<p class="alert">Báo cáo cũ. Chỉ dùng để tra cứu lịch sử.</p>' : ""}
    </section>
    ${report(run)}
    <details><summary>Nhật ký hồ sơ (${c.audit.length})</summary>${c.audit
      .slice()
      .reverse()
      .map(
        (a) =>
          `<p><strong>${escape(verbs[a.action] || a.action)}</strong> · ${escape(labels[a.actor] || a.actor)} · ${new Date(a.created_at).toLocaleString("vi-VN")}<br>${escape(a.reason)}</p>`,
      )
      .join("")}</details>`
    }`;
  if (editing) preview();
  if ($("#history"))
    $("#history").onchange = (e) => {
      selected = Number(e.target.value);
      render();
    };
}

function update(action, body = {}) {
  task(async () => {
    const id = current.id;
    await api("/cases/" + id + "/" + action, {
      method: "POST",
      body: { version: current.version, ...body },
    });
    await select(id);
    toast(verbs[action] + " · " + labels[current.state]);
  });
}
main.onsubmit = (e) => {
  e.preventDefault();
  const form = e.target;
  const fields = {};
  for (const key of ["supplier", "series", "number", "date", "po"])
    fields[key] = form.elements[key].value.trim();
  fields.lines = Array.from(form.querySelectorAll(".lines"), (row) =>
    Object.fromEntries(
      Array.from(row.querySelectorAll("input"), (i) => [
        i.name,
        i.type === "number" ? i.valueAsNumber : i.value.trim(),
      ]),
    ),
  );
  if (!fields.lines.length) return toast("Cần ít nhất một dòng hàng");
  update("confirm", { fields, reason: form.elements.reason.value.trim() });
};
main.onclick = (e) => {
  const act = e.target.closest("button")?.dataset.act;
  if (!act) return;
  if (act === "edit" || act === "cancel") render(act === "edit");
  else if (act === "pdf") {
    const spot = $("#preview");
    spot.hidden = !spot.hidden;
    if (!spot.hidden) task(preview);
  } else if (act === "add")
    $("#lines").insertAdjacentHTML("beforeend", lineEditor({}));
  else if (act === "remove") e.target.closest(".lines").remove();
  else if (act === "original") task(() => select(current.duplicate_of));
  else if (["close", "return", "receive"].includes(act)) {
    const returning = act === "return";
    dialog.dataset.action = act;
    $("#decision h2").textContent = verbs[act];
    $("#decision p").textContent =
      act === "close"
        ? "Kết thúc điều tra hồ sơ này. Thao tác không thực hiện thanh toán."
        : returning
          ? "Nêu rõ thông tin kế toán cần xác minh."
          : "Mô phỏng kho nhận thêm 50 chiếc và tự chạy đối soát lại.";
    $("#decision label").hidden = !returning;
    $("#decision textarea").required = returning;
    $("#decision textarea").value = "";
    dialog.showModal();
  } else update(act);
};
$("#cancel").onclick = () => dialog.close();
$("#decision form").onsubmit = (e) => {
  e.preventDefault();
  dialog.close();
  update(dialog.dataset.action, {
    reason: $("#decision textarea").value.trim(),
  });
};
if (session) task(start);
