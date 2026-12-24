from django import forms
from django.core.exceptions import ValidationError

from ofc_network.models import (
    OfcCable,
    OfcEnclosure,
    OfcEnclosureCable,
    OfcFiberSplice,
    OfcPole,
    build_enclosure_code,
)
from ofc_network.services import free_cores_queryset, next_infocl_number, save_splice


class OfcPoleQuickForm(forms.ModelForm):
    class Meta:
        model = OfcPole
        fields = ('pole_number', 'location_address', 'remarks')
        widgets = {
            'location_address': forms.Textarea(attrs={'rows': 2}),
            'remarks': forms.Textarea(attrs={'rows': 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['pole_number'].required = False
        self.fields['pole_number'].help_text = 'Leave blank to auto-generate.'


class OfcEnclosureForm(forms.ModelForm):
    class Meta:
        model = OfcEnclosure
        fields = (
            'enclosure_number',
            'pole',
            'area',
            'road',
            'enclosure_type',
            'status',
            'latitude',
            'longitude',
            'landmark',
            'remarks',
        )
        labels = {
            'enclosure_number': 'Enclosure number',
            'pole': 'Pole number',
            'area': 'Area',
            'road': 'Road',
            'landmark': 'Landmark / Remarks',
            'latitude': 'GPS latitude',
            'longitude': 'GPS longitude',
        }
        widgets = {
            'landmark': forms.Textarea(attrs={'rows': 2, 'class': 'ofc-input'}),
            'remarks': forms.Textarea(attrs={'rows': 2, 'class': 'ofc-input'}),
            'area': forms.TextInput(attrs={'class': 'ofc-input', 'placeholder': 'e.g. Kaloor'}),
            'road': forms.TextInput(attrs={'class': 'ofc-input', 'placeholder': 'e.g. Banerji'}),
            'enclosure_number': forms.TextInput(attrs={'class': 'ofc-input', 'placeholder': 'INFOCL00001'}),
            'latitude': forms.NumberInput(attrs={'class': 'ofc-input', 'step': 'any'}),
            'longitude': forms.NumberInput(attrs={'class': 'ofc-input', 'step': 'any'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['enclosure_number'].required = False
        self.fields['enclosure_number'].help_text = 'Leave blank to auto-generate INFOCL00001…'
        self.fields['pole'].queryset = OfcPole.objects.exclude(status='ABANDONED').order_by('pole_number')
        self.fields['pole'].required = True
        self.fields['pole'].empty_label = '— Select pole —'
        self.fields['status'].initial = self.fields['status'].initial or 'PARTIAL'
        preview = 'INFOCL…'
        if self.is_bound:
            preview = build_enclosure_code(
                self.data.get('enclosure_number') or next_infocl_number(),
                self.data.get('area', ''),
                self.data.get('road', ''),
            )
        elif self.instance and self.instance.pk:
            preview = self.instance.enclosure_code or build_enclosure_code(
                self.instance.enclosure_number, self.instance.area, self.instance.road,
            )
        self.enclosure_code_preview = preview

    def clean_pole(self):
        pole = self.cleaned_data.get('pole')
        if not pole:
            raise ValidationError('Pole number is required.')
        return pole

    def clean_enclosure_number(self):
        value = (self.cleaned_data.get('enclosure_number') or '').strip().upper()
        if value and not value.startswith('INFOCL'):
            raise ValidationError('Enclosure number must start with INFOCL (e.g. INFOCL00001).')
        return value


class OfcCableForm(forms.ModelForm):
    class Meta:
        model = OfcCable
        fields = ('cable_number', 'fiber_count', 'label', 'remarks')
        widgets = {'remarks': forms.Textarea(attrs={'rows': 2})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['cable_number'].required = False
        self.fields['cable_number'].help_text = 'Leave blank to auto-generate OFC-######.'


class OfcEnclosureCableForm(forms.ModelForm):
    class Meta:
        model = OfcEnclosureCable
        fields = ('cable', 'notes')

    def __init__(self, *args, enclosure=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.enclosure = enclosure
        linked = set()
        if enclosure:
            linked = set(
                OfcEnclosureCable.objects.filter(enclosure=enclosure).values_list('cable_id', flat=True)
            )
        self.fields['cable'].queryset = OfcCable.objects.exclude(status='ABANDONED').exclude(
            pk__in=linked,
        ).order_by('cable_number')


class OfcFiberSpliceForm(forms.ModelForm):
    class Meta:
        model = OfcFiberSplice
        fields = ('connectivity_type', 'status', 'core_a', 'core_b', 'remarks')
        labels = {
            'connectivity_type': 'Connectivity type',
            'core_a': 'From core',
            'core_b': 'To core',
        }

    def __init__(self, *args, enclosure=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.enclosure = enclosure
        free = free_cores_queryset(enclosure) if enclosure else OfcCable.objects.none()
        if enclosure:
            free = free_cores_queryset(enclosure)
        else:
            from ofc_network.models import OfcFiberCore
            free = OfcFiberCore.objects.none()
        self.fields['core_a'].queryset = free
        self.fields['core_b'].queryset = free
        self.fields['core_b'].required = False
        self.fields['core_a'].label_from_instance = lambda obj: obj.path_label
        self.fields['core_b'].label_from_instance = lambda obj: obj.path_label

    def clean(self):
        cleaned = super().clean()
        status = cleaned.get('status')
        core_a = cleaned.get('core_a')
        core_b = cleaned.get('core_b')
        if status == OfcFiberSplice.STATUS_CONNECTED:
            if not core_b:
                self.add_error('core_b', 'Select the connected core.')
            elif core_a and core_b and core_a.pk == core_b.pk:
                self.add_error('core_b', 'Cannot connect a core to itself.')
            elif core_a and core_b and core_a.cable_id == core_b.cable_id:
                self.add_error('core_b', 'Pick a core from a different cable.')
        else:
            cleaned['core_b'] = None
        return cleaned

    def save(self, commit=True, user=None):
        splice = super().save(commit=False)
        splice.enclosure = self.enclosure
        if commit:
            save_splice(splice, user=user)
        return splice
