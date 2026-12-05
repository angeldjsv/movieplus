from django import forms
from .models import LibraryEntry, Watchlist


class LibraryEntryForm(forms.Form):
    status = forms.ChoiceField(
        label='Estado', required=False,
        choices=[('', 'Sin marcar')] + list(LibraryEntry.Status.choices),
        widget=forms.RadioSelect,
    )
    favorite = forms.BooleanField(label='Añadir a favoritas', required=False)
    watchlists = forms.ModelMultipleChoiceField(
        label='Mis listas', queryset=Watchlist.objects.none(), required=False,
        widget=forms.CheckboxSelectMultiple,
    )

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['watchlists'].queryset = Watchlist.objects.filter(user=user)


class WatchlistForm(forms.ModelForm):
    class Meta:
        model = Watchlist
        fields = ['name', 'description']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Por ejemplo: Noches de ciencia ficción'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'maxlength': 280}),
        }

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user

    def clean_name(self):
        name = self.cleaned_data['name'].strip()
        if Watchlist.objects.filter(user=self.user, name__iexact=name).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError('Ya tienes una lista con ese nombre.')
        return name
