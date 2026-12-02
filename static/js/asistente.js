// Asistente virtual de EnvíoMX
(function () {
    const widget = document.getElementById("asistente");
    if (!widget) return;

    const boton = document.getElementById("asistente-boton");
    const cerrar = document.getElementById("asistente-cerrar");
    const mensajes = document.getElementById("asistente-mensajes");
    const formulario = document.getElementById("asistente-formulario");
    const entrada = document.getElementById("asistente-entrada");
    const enviar = document.getElementById("asistente-enviar");
    const sugerencias = document.getElementById("asistente-sugerencias");
    const url = widget.dataset.url;

    const historial = [];

    function abrir() {
        widget.classList.add("abierto");
        entrada.focus();
    }

    function ocultar() {
        widget.classList.remove("abierto");
    }

    // Convierte el texto de la IA a HTML seguro (negritas, listas y saltos).
    function formatear(texto) {
        const seguro = texto
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;");

        const lineas = seguro.split("\n");
        let html = "";
        let enLista = false;

        lineas.forEach(function (linea) {
            let contenido = linea.trim()
                .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");

            if (/^[-*•]\s+/.test(contenido)) {
                if (!enLista) { html += "<ul>"; enLista = true; }
                html += "<li>" + contenido.replace(/^[-*•]\s+/, "") + "</li>";
            } else {
                if (enLista) { html += "</ul>"; enLista = false; }
                if (contenido) html += "<p>" + contenido + "</p>";
            }
        });

        if (enLista) html += "</ul>";
        return html;
    }

    function agregarMensaje(texto, tipo) {
        const burbuja = document.createElement("div");
        burbuja.className = "asistente-mensaje " + tipo;

        if (tipo === "bot") {
            burbuja.innerHTML = formatear(texto);
        } else {
            burbuja.textContent = texto;
        }

        mensajes.appendChild(burbuja);
        mensajes.scrollTop = mensajes.scrollHeight;
        return burbuja;
    }

    async function preguntar(texto) {
        texto = texto.trim();
        if (!texto) return;

        sugerencias.hidden = true;
        agregarMensaje(texto, "usuario");
        entrada.value = "";
        entrada.disabled = true;
        enviar.disabled = true;

        const escribiendo = agregarMensaje("Escribiendo…", "bot escribiendo");

        try {
            const respuesta = await fetch(url, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ mensaje: texto, historial: historial })
            });

            const datos = await respuesta.json();
            escribiendo.remove();

            if (!respuesta.ok) {
                agregarMensaje(datos.error || "Ocurrió un error.", "bot error");
                return;
            }

            agregarMensaje(datos.respuesta, "bot");
            historial.push({ rol: "usuario", texto: texto });
            historial.push({ rol: "asistente", texto: datos.respuesta });

        } catch (error) {
            escribiendo.remove();
            agregarMensaje("No hay conexión con el asistente.", "bot error");

        } finally {
            entrada.disabled = false;
            enviar.disabled = false;
            entrada.focus();
        }
    }

    boton.addEventListener("click", function () {
        widget.classList.contains("abierto") ? ocultar() : abrir();
    });

    cerrar.addEventListener("click", ocultar);

    formulario.addEventListener("submit", function (evento) {
        evento.preventDefault();
        preguntar(entrada.value);
    });

    sugerencias.addEventListener("click", function (evento) {
        if (evento.target.matches("button")) {
            preguntar(evento.target.textContent);
        }
    });
})();
