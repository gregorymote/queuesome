from django import forms
from party.forms import CreateUserForm

from .models import Event


class PartyForm(forms.ModelForm):
    class Meta:
        model = Event
        fields = ['name']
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
