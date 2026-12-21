from django import forms

from inventarios.models import Material

from .models import FotoReporteHidro, ReporteHidro
from .selectors.reportes import materiales_hidrosanitarios

OPCION_OTRO = '__otro__'

# Tamaños en pulgadas con su diámetro nominal (DN) equivalente.
TAMANOS_PULGADAS = [
    ('1/2"', 'DN15'), ('3/4"', 'DN20'), ('1"', 'DN25'), ('1 1/4"', 'DN32'),
    ('1 1/2"', 'DN40'), ('2"', 'DN50'), ('2 1/2"', 'DN65'), ('3"', 'DN80'),
    ('4"', 'DN100'), ('5"', 'DN125'), ('6"', 'DN150'), ('8"', 'DN200'),
    ('10"', 'DN250'), ('12"', 'DN300'),
]

# Campo -> (opciones del formato, obligatorio, etiqueta). Todos admiten «Otro (escribir)».
CATALOGOS = {
    'cedula': (['SCH 40', 'SCH 80'], False, 'Cédula / Schedule (SCH)'),
    'tamano': ([f'{pulg} ({dn})' for pulg, dn in TAMANOS_PULGADAS], True, 'Tamaño / Diámetro (pulgadas)'),
    'marca': (['Victaulic', 'Tyler', 'Nibco', 'Charlotte', 'Amanco'], False, 'Marca / Fabricante'),
    'material': (['Acero al Carbón', 'PVC', 'Bronce'], True, 'Material'),
    'fluido': (['Agua Potable', 'Agua Tratada', 'Agua Negra', 'Agua Pluvial'], True, 'Fluido conductor'),
}

FOTO_MAX_MB = 10


class FotosReporteForm(forms.Form):
    """Las 4 posiciones del anexo fotográfico (todas opcionales)."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for numero, titulo in FotoReporteHidro.NUMERO_CHOICES:
            self.fields[f'foto_{numero}'] = forms.ImageField(
                label=titulo, required=False,
                widget=forms.ClearableFileInput(attrs={'accept': 'image/*', 'class': 'fc'}),
            )

    def clean(self):
        data = super().clean()
        for nombre, archivo in list(data.items()):
            if archivo and archivo.size > FOTO_MAX_MB * 1024 * 1024:
                self.add_error(nombre, f'La imagen supera {FOTO_MAX_MB} MB.')
        return data

    @property
    def campos_foto(self):
        return [(n, self[f'foto_{n}']) for n, _ in FotoReporteHidro.NUMERO_CHOICES]

    def slots(self, fotos_actuales=None):
        """Posiciones del anexo para la plantilla: [{numero, campo, foto}]."""
        fotos_actuales = fotos_actuales or {}
        return [{'numero': n, 'campo': c, 'foto': fotos_actuales.get(n)} for n, c in self.campos_foto]

    def archivos(self):
        """{numero: archivo} solo de las fotos adjuntadas."""
        return {
            n: self.cleaned_data[f'foto_{n}']
            for n, _ in FotoReporteHidro.NUMERO_CHOICES
            if self.cleaned_data.get(f'foto_{n}')
        }


class ReporteContratistaForm(forms.ModelForm):
    """Secciones 2 y 3 del formato: lo que llena la contratista."""

    accesorios_inventario = forms.ModelMultipleChoiceField(
        label='Tipo de accesorio', required=False,
        queryset=Material.objects.none(),
        widget=forms.CheckboxSelectMultiple,
    )
    accesorio_otros = forms.BooleanField(label='Otros', required=False)
    accesorio_otro = forms.CharField(
        label='Especifica el accesorio', max_length=200, required=False,
        widget=forms.TextInput(attrs={'placeholder': 'Escribe el tipo de accesorio'}),
    )

    class Meta:
        model = ReporteHidro
        fields = [
            'accesorios_inventario',
            'falla_corrosion', 'falla_fisura', 'falla_empaque', 'falla_desgaste',
            'descripcion',
        ]
        widgets = {'descripcion': forms.Textarea(attrs={'rows': 4})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['accesorios_inventario'].queryset = materiales_hidrosanitarios()
        for campo, (opciones, obligatorio, etiqueta) in CATALOGOS.items():
            self.fields[f'{campo}_sel'] = forms.ChoiceField(
                label=etiqueta, required=obligatorio,
                choices=[('', 'Seleccione…')] + [(o, o) for o in opciones] + [(OPCION_OTRO, 'Otro (escribir)')],
            )
            self.fields[f'{campo}_otro'] = forms.CharField(
                label=f'Especifica: {etiqueta}', max_length=80, required=False,
            )
        for campo in self.fields.values():
            if not isinstance(campo.widget, (forms.CheckboxInput, forms.CheckboxSelectMultiple)):
                campo.widget.attrs['class'] = 'fc'
                campo.widget.attrs.setdefault('autocomplete', 'off')

    @property
    def checks_falla(self):
        """BoundFields de los 4 tipos de falla, en el orden del formato."""
        return [self[n] for n in ('falla_corrosion', 'falla_fisura', 'falla_empaque', 'falla_desgaste')]

    @property
    def campos_catalogo(self):
        """[(campo, BoundField select, BoundField otro)] en el orden del formato."""
        return [(c, self[f'{c}_sel'], self[f'{c}_otro']) for c in CATALOGOS]

    def clean(self):
        data = super().clean()

        if not any(data.get(c) for c in ('falla_corrosion', 'falla_fisura', 'falla_empaque', 'falla_desgaste')):
            raise forms.ValidationError('Marca al menos un tipo de falla.')

        # Accesorios: uno o más del inventario y/o «Otros» con texto.
        nombres = [m.nombre for m in data.get('accesorios_inventario') or []]
        if data.get('accesorio_otros'):
            texto = (data.get('accesorio_otro') or '').strip()
            if texto:
                nombres.append(texto)
            else:
                self.add_error('accesorio_otro', 'Escribe el tipo de accesorio.')
        if not nombres and not self.errors.get('accesorio_otro'):
            self.add_error('accesorios_inventario', 'Selecciona al menos un accesorio.')
        data['tipo_accesorio'] = ', '.join(nombres)

        # Campos con lista + «Otro».
        for campo, (_, obligatorio, _) in CATALOGOS.items():
            seleccion = data.get(f'{campo}_sel', '')
            if seleccion == OPCION_OTRO:
                valor = (data.get(f'{campo}_otro') or '').strip()
                if not valor:
                    self.add_error(f'{campo}_otro', 'Escribe el valor.')
            else:
                valor = seleccion
            data[campo] = valor
        return data

    def save(self, commit=True):
        self.instance.tipo_accesorio = self.cleaned_data['tipo_accesorio']
        for campo in CATALOGOS:
            setattr(self.instance, campo, self.cleaned_data.get(campo, ''))
        return super().save(commit=commit)
