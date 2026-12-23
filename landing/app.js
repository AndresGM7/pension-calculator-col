(() => {
  const API = "/api/v1/pension";
  const SEMANAS_MINIMAS = 1300;
  const EDAD = { M: 62, F: 57 };
  const $ = (id) => document.getElementById(id);
  const cop = new Intl.NumberFormat("es-CO", { maximumFractionDigits: 0 });
  const money = (n) => "$ " + cop.format(Math.round(n));
  const pct = (n) => (n * 100).toFixed(1).replace(".", ",") + " %";
  const REGIMEN = { LEY_797_2003: "Ley 797 de 2003", LEY_100_1993: "Ley 100 de 1993" };
  const VENTANA = { toda_vida_laboral: "Toda la vida laboral" };

  const tramos = $("tramos");
  let tramoId = 0;
  $("add-tramo").addEventListener("click", () => {
    const id = ++tramoId;
    const row = document.createElement("div");
    row.className = "tramo";
    row.innerHTML =
      `<div><label for="d${id}">Desde</label><input type="date" id="d${id}" data-k="fecha_inicio"></div>` +
      `<div><label for="h${id}">Hasta</label><input type="date" id="h${id}" data-k="fecha_fin"></div>` +
      `<div><label for="i${id}">Ingreso mensual</label><input type="number" id="i${id}" data-k="ibc" min="1" step="1" placeholder="3000000"></div>` +
      `<button type="button" class="btn ghost" aria-label="Quitar este tramo">×</button>`;
    row.querySelector("button").addEventListener("click", () => row.remove());
    tramos.appendChild(row);
  });

  const periodos = () =>
    [...tramos.querySelectorAll(".tramo")]
      .map((r) => Object.fromEntries([...r.querySelectorAll("input")].map((i) => [i.dataset.k, i.value])))
      .filter((p) => p.fecha_inicio && p.fecha_fin && p.ibc)
      .map((p) => ({ fecha_inicio: p.fecha_inicio, fecha_fin: p.fecha_fin, ibc: parseFloat(p.ibc) }));

  const pad = (n) => String(n).padStart(2, "0");
  const localDate = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;

  const showError = (text) => {
    const box = $("error-box");
    box.textContent = text;
    box.hidden = !text;
  };

  const meter = (kind, value, need, unit) => {
    const max = Math.max(need * 1.25, value);
    $(`m-${kind}-fill`).style.width = Math.min(100, (value / max) * 100) + "%";
    $(`m-${kind}-tick`).style.left = (need / max) * 100 + "%";
    $(`m-${kind}-val`).textContent = `${cop.format(value)} de ${cop.format(need)} ${unit}`;
  };

  const render = (r, synthetic, sexo) => {
    const ok = r.tiene_derecho;
    const status = $("r-status");
    status.className = "status" + (ok ? " ok" : "");
    status.textContent = ok ? "Cumples los requisitos" : "Aún no cumples los requisitos";
    $("r-mesada").innerHTML = `${money(r.mesada_pensional)} <small>al mes</small>`;
    $("r-caption").textContent = ok
      ? "Mesada estimada en Colpensiones con los datos que ingresaste."
      : "Cifra de referencia con tus datos de hoy, con la tasa de reemplazo de 1.300 semanas. Cuando cumplas los requisitos se aplica además el piso de un salario mínimo. No es un derecho adquirido.";

    const need = EDAD[sexo];
    meter("sem", r.semanas_cotizadas, SEMANAS_MINIMAS, "semanas");
    meter("edad", r.edad_actual, need, "años");
    $("m-sem-foot").textContent = r.semanas_faltantes > 0 ? `Te faltan ${cop.format(r.semanas_faltantes)} semanas (cerca de ${(r.semanas_faltantes / 52).toFixed(1).replace(".", ",")} años de cotización).` : "Ya completaste las semanas mínimas.";
    $("m-edad-foot").textContent = r.edad_actual >= r.edad_jubilacion ? "Ya cumples la edad." : `Te faltan ${r.edad_jubilacion - r.edad_actual} años para la edad de jubilación.`;

    $("t-ibl").textContent = money(r.ibl_calculado);
    $("t-ventana").textContent = VENTANA[r.ventana_utilizada] || r.ventana_utilizada.replace("ultimos_", "Últimos ").replace("_años", " años");
    $("t-tasa").textContent = pct(r.tasa_reemplazo);
    $("t-regimen").textContent = REGIMEN[r.regimen_aplicable === "LEY_797_2003" ? "LEY_797_2003" : "LEY_100_1993"] || r.regimen_aplicable;

    const notes = $("r-notes");
    notes.replaceChildren();
    const lines = [...(r.observaciones || [])];
    if (synthetic) lines.push("Sin tramos de historia laboral: supuse que ganaste el salario que escribiste durante los últimos 10 años.");
    lines.forEach((t) => {
      const li = document.createElement("li");
      li.textContent = t;
      notes.appendChild(li);
    });
    const section = $("resultado");
    section.hidden = false;
    section.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "start" });
  };

  $("calc-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    showError("");
    $("resultado").hidden = true;
    const nacimiento = $("fecha_nacimiento").value;
    const semanas = parseInt($("semanas_cotizadas").value, 10);
    const salario = parseFloat($("salario_promedio").value);
    let lista = periodos();
    const synthetic = lista.length === 0;
    if (!nacimiento || Number.isNaN(semanas) || (synthetic && Number.isNaN(salario))) {
      showError(synthetic ? "Completa la fecha de nacimiento, las semanas cotizadas y el salario." : "Completa la fecha de nacimiento y las semanas cotizadas.");
      return;
    }
    if (synthetic) {
      const hoy = new Date();
      const inicio = new Date(hoy);
      inicio.setFullYear(hoy.getFullYear() - 10);
      lista = [{ fecha_inicio: localDate(inicio), fecha_fin: localDate(hoy), ibc: salario }];
    }
    const sexo = $("sexo").value;
    const btn = $("submit-btn");
    btn.disabled = true;
    btn.textContent = "Calculando…";
    try {
      const res = await fetch(`${API}/calcular`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify({ fecha_nacimiento: nacimiento, sexo, semanas_cotizadas: semanas, regimen: $("regimen").value, periodos: lista }),
      });
      if (!res.ok) {
        let msg = `El servidor respondió con el error ${res.status}.`;
        try {
          const err = await res.json();
          if (typeof err.detail === "string") msg = err.detail;
          else if (Array.isArray(err.detail)) msg = err.detail.map((d) => `${(d.loc || []).slice(1).join(".")}: ${d.msg}`).join("\n");
        } catch (_) { /* respuesta sin cuerpo JSON */ }
        throw new Error(msg);
      }
      render(await res.json(), synthetic, sexo);
    } catch (err) {
      showError(err instanceof TypeError ? "No se pudo conectar con el servidor. Revisa tu conexión e inténtalo de nuevo." : err.message);
    } finally {
      btn.disabled = false;
      btn.textContent = "Calcular mi pensión";
    }
  });
})();
