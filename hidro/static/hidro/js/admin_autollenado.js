/*
 * Reporte Hidro (admin): al elegir un ticket u OTNP, llena las secciones 1 y 4
 * con los datos que devuelve hidro:admin_datos_origen.
 */
(function () {
    'use strict';

    function $(id) { return document.getElementById(id); }

    function valorSelect(id) {
        var el = $(id);
        return el && el.value ? el.value : '';
    }

    function aviso(texto, tipo) {
        var cont = $('hidro-autollenado-msg');
        if (!cont) {
            var ancla = $('id_ticket_vinculado');
            if (!ancla) { return; }
            cont = document.createElement('div');
            cont.id = 'hidro-autollenado-msg';
            cont.setAttribute('role', 'status');
            cont.style.cssText = 'margin:8px 0;padding:8px 12px;border-radius:4px;font-size:13px;font-weight:600;';
            var fila = ancla.closest('.form-row, .row, fieldset') || ancla.parentNode;
            fila.parentNode.insertBefore(cont, fila.nextSibling);
        }
        var colores = { ok: ['#dcfce7', '#166534'], info: ['#eff6ff', '#1d4ed8'], err: ['#fee2e2', '#991b1b'] };
        var c = colores[tipo] || colores.info;
        cont.style.background = c[0];
        cont.style.color = c[1];
        cont.textContent = texto;
    }

    function aplicar(campos) {
        var n = 0;
        Object.keys(campos).forEach(function (nombre) {
            var el = $('id_' + nombre);
            if (!el) { return; }
            el.value = campos[nombre];
            el.dispatchEvent(new Event('change', { bubbles: true }));
            n += 1;
        });
        return n;
    }

    function autollenar() {
        var origen = $('id_ticket_vinculado') || $('id_otnp_vinculada');
        if (!origen) { return; }
        var url = origen.getAttribute('data-autollenado-url');
        var ticket = valorSelect('id_ticket_vinculado');
        var otnp = valorSelect('id_otnp_vinculada');
        if (!url || (!ticket && !otnp)) { return; }

        var params = new URLSearchParams();
        if (ticket) { params.set('ticket', ticket); }
        if (otnp) { params.set('otnp', otnp); }
        aviso('Cargando datos…', 'info');

        fetch(url + '?' + params.toString(), { credentials: 'same-origin', headers: { 'Accept': 'application/json' } })
            .then(function (r) { if (!r.ok) { throw new Error('HTTP ' + r.status); } return r.json(); })
            .then(function (data) {
                var n = aplicar(data.campos || {});
                aviso(n ? 'Se llenaron ' + n + ' campos con la información vinculada. Revisa las secciones 1 y 4 antes de guardar.'
                        : 'El ticket/OTNP no tiene datos para llenar los campos.', n ? 'ok' : 'info');
            })
            .catch(function () { aviso('No se pudieron cargar los datos del ticket/OTNP.', 'err'); });
    }

    var PAREJA = { id_ticket_vinculado: 'id_otnp_vinculada', id_otnp_vinculada: 'id_ticket_vinculado' };

    // Ticket y OTNP son excluyentes: el que tiene valor bloquea al otro.
    // `cambiado` es el id del campo que el usuario acaba de elegir (o null al cargar).
    function exclusividad(jq, cambiado) {
        var ticket = $('id_ticket_vinculado');
        var otnp = $('id_otnp_vinculada');
        if (!ticket || !otnp) { return; }
        if (cambiado && $(cambiado).value) {
            var otro = $(PAREJA[cambiado]);
            if (otro.value) {
                if (jq) { jq(otro).val(null).trigger('change.select2'); } else { otro.value = ''; }
            }
        }
        otnp.disabled = !!ticket.value;
        ticket.disabled = !!otnp.value;
        if (jq) { jq(ticket).trigger('change.select2'); jq(otnp).trigger('change.select2'); }
        otnp.title = otnp.disabled ? 'Quita el ticket vinculado para elegir una OTNP.' : '';
        ticket.title = ticket.disabled ? 'Quita la OTNP vinculada para elegir un ticket.' : '';
    }

    function iniciar() {
        // Los autocompletes del admin usan select2 sobre django.jQuery y disparan su evento 'change'.
        var jq = window.django && window.django.jQuery;
        Object.keys(PAREJA).forEach(function (id) {
            var el = $(id);
            if (!el) { return; }
            var alCambiar = function () { exclusividad(jq, id); autollenar(); };
            if (jq) { jq(el).on('change', alCambiar); } else { el.addEventListener('change', alCambiar); }
        });
        exclusividad(jq, null);

        // Un select deshabilitado no se envía; se rehabilita al guardar para no perder su valor vacío.
        var form = ($('id_ticket_vinculado') || {}).form;
        if (form) {
            form.addEventListener('submit', function () {
                ['id_ticket_vinculado', 'id_otnp_vinculada'].forEach(function (id) { var e = $(id); if (e) { e.disabled = false; } });
            });
        }
    }

    if (document.readyState === 'loading') { document.addEventListener('DOMContentLoaded', iniciar); } else { iniciar(); }
})();
