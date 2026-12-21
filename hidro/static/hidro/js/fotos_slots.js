/*
 * Anexo fotográfico en /hidro/app/: vista previa, Cambiar, Quitar (foto nueva aún sin enviar)
 * y confirmación antes de Eliminar una foto guardada.
 */
(function () {
    'use strict';

    function iniciarSlot(slot) {
        var input = slot.querySelector('[data-input]');
        var img = slot.querySelector('[data-prev]');
        var vacio = slot.querySelector('[data-vacio]');
        var nueva = slot.querySelector('[data-nueva]');
        var quitar = slot.querySelector('[data-quitar]');
        var elegirTxt = slot.querySelector('[data-elegir-txt]');
        var original = img.getAttribute('data-original') || '';
        var urlTemporal = null;

        function mostrar(src, esNueva) {
            if (src) { img.src = src; img.hidden = false; vacio.hidden = true; }
            else { img.removeAttribute('src'); img.hidden = true; vacio.hidden = false; }
            nueva.hidden = !esNueva;
            quitar.hidden = !esNueva;
            elegirTxt.textContent = src ? 'Cambiar' : 'Agregar foto';
        }

        input.addEventListener('change', function () {
            if (urlTemporal) { URL.revokeObjectURL(urlTemporal); urlTemporal = null; }
            var archivo = input.files && input.files[0];
            if (!archivo) { mostrar(original, false); return; }
            urlTemporal = URL.createObjectURL(archivo);
            mostrar(urlTemporal, true);
        });

        // Quitar: descarta la foto elegida y vuelve a la guardada (o a vacío).
        quitar.addEventListener('click', function () {
            input.value = '';
            if (urlTemporal) { URL.revokeObjectURL(urlTemporal); urlTemporal = null; }
            mostrar(original, false);
        });
    }

    function confirmarEliminar(boton) {
        boton.addEventListener('click', function (ev) {
            ev.preventDefault();
            var form = document.getElementById(boton.getAttribute('form'));
            if (!form) { return; }
            if (typeof Swal === 'undefined') {
                if (window.confirm('¿Eliminar esta foto? Esta acción no se puede deshacer.')) { form.submit(); }
                return;
            }
            Swal.fire({
                title: '¿Eliminar esta foto?',
                text: 'Esta acción no se puede deshacer.',
                icon: 'warning',
                showCancelButton: true,
                confirmButtonText: 'Eliminar',
                cancelButtonText: 'Cancelar',
                confirmButtonColor: '#bb0000',
                reverseButtons: true,
            }).then(function (r) { if (r.isConfirmed) { form.submit(); } });
        });
    }

    function iniciar() {
        document.querySelectorAll('[data-slot]').forEach(iniciarSlot);
        document.querySelectorAll('[data-eliminar]').forEach(confirmarEliminar);
    }

    if (document.readyState === 'loading') { document.addEventListener('DOMContentLoaded', iniciar); } else { iniciar(); }
})();
