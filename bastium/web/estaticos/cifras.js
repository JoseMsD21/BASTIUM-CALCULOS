// Bastium · cifras al digitar: puntos de miles automáticos y la cifra en letras debajo,
// como en los contratos, para que un dígito de más o de menos se vea de inmediato.
// El servidor vuelve a validar todo (leer_monto): esto solo ayuda a no equivocarse.
(function () {
  "use strict";

  function agrupar(enteros) {
    return enteros.replace(/^0+(?=\d)/, "").replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  }

  function formatear(texto) {
    var limpio = texto.replace(/[^\d,]/g, "");
    var partes = limpio.split(",");
    var enteros = agrupar(partes[0] || "");
    if (partes.length > 1) {
      return enteros + "," + partes.slice(1).join("").slice(0, 2);
    }
    return enteros;
  }

  var esperas = new WeakMap();

  function mostrarLetras(campo) {
    var destino = document.getElementById(campo.id + "-letras");
    if (!destino) { return; }
    clearTimeout(esperas.get(campo));
    if (!campo.value) { destino.textContent = ""; return; }
    esperas.set(campo, setTimeout(function () {
      fetch("/api/letras?valor=" + encodeURIComponent(campo.value), { credentials: "same-origin" })
        .then(function (r) { return r.json(); })
        .then(function (d) { destino.textContent = d.letras || "Revise la cifra"; })
        .catch(function () { destino.textContent = ""; });
    }, 250));
  }

  function alDigitar(evento) {
    var campo = evento.target;
    var antes = campo.value;
    var cursorDesdeFin = antes.length - (campo.selectionStart || antes.length);
    campo.value = formatear(antes);
    var posicion = Math.max(0, campo.value.length - cursorDesdeFin);
    campo.setSelectionRange(posicion, posicion);
    mostrarLetras(campo);
  }

  document.querySelectorAll("input[data-monto]").forEach(function (campo) {
    campo.setAttribute("inputmode", "decimal");
    campo.setAttribute("autocomplete", "off");
    if (campo.value) {
      // Los valores guardados vienen en formato interno (1500000.5): se muestran en es-CO.
      campo.value = formatear(campo.value.replace(".", ","));
      mostrarLetras(campo);
    }
    campo.addEventListener("input", alDigitar);
  });

  // Confirmación antes de acciones que no se deshacen fácilmente.
  document.querySelectorAll("form[data-confirmar]").forEach(function (form) {
    form.addEventListener("submit", function (e) {
      if (!window.confirm(form.getAttribute("data-confirmar"))) { e.preventDefault(); }
    });
  });

  // Botón ocupado mientras el servidor trabaja (IA o documentos pueden tardar unos segundos).
  document.querySelectorAll("form").forEach(function (form) {
    form.addEventListener("submit", function () {
      var boton = form.querySelector("button[type=submit], button:not([type])");
      if (boton && !boton.dataset.ocupado) {
        boton.dataset.ocupado = "1";
        boton.textContent = boton.getAttribute("data-trabajando") || "Trabajando…";
        setTimeout(function () { boton.disabled = true; }, 0);
      }
    });
  });
})();
