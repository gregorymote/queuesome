from django import forms
from party.forms import CreateUserForm

from utils.util_party import standard_vibes
from .models import Event


class PartyForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        available = standard_vibes().values('display').distinct().count()
        # Existing links and older clients may still submit just a party name.
        self.initial["round_count"] = max(1, min(5, available))
        self.fields["round_count"] = forms.IntegerField(
            label="Number of rounds",
            min_value=1, max_value=max(1, min(32767, available)), required=False,
            widget=forms.NumberInput(attrs={'class': 'form-control'}),
        )

    def clean_round_count(self):
        return self.cleaned_data.get('round_count') or Event._meta.get_field('round_count').default

    class Meta:
        model = Event
        fields = ['name', 'round_count']
        widgets = {'name': forms.TextInput(attrs={'class': 'form-control'})}
        labels = {'name': 'Party name'}


class TeamCodeForm(CreateUserForm):
    user_name = None

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        code = self.fields['party_code']
        code.label = 'Team code'
        code.widget.attrs['placeholder'] = 'Enter team code'


class JoinTeamForm(CreateUserForm):
    field_order = ['party_code', 'team_name', 'user_name']
    team_name = forms.CharField(
        label='Team Name', max_length=35,
        error_messages={'required': 'Name your team to join as captain.'},
        widget=forms.TextInput(attrs={'class': 'form-control'}),
    )

    def __init__(self, *args, team, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['party_code'].widget = forms.HiddenInput()
        self.fields['user_name'].label = 'Your Name'
        if team.name:
            del self.fields['team_name']
