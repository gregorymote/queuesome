import re

from django import forms
from party.forms import CreateUserForm

from utils.util_party import standard_vibes
from .models import Event


PLAYLIST = re.compile(
    r'(?:https://open\.spotify\.com/(?:intl-[a-z-]+/)?playlist/|spotify:playlist:)'
    r'([A-Za-z0-9]{10,40})(?:[/?#].*)?')


class PartyForm(forms.ModelForm):
    # name: (label, shortest, longest)
    TIMES = {
        'song_seconds': ('Song length (seconds)', 30, 180),
        'opening_vibe_minutes': ('First round: minutes to choose a vibe', 1, 30),
        'opening_song_minutes': ('First round: minutes to pick songs', 1, 30),
    }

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

        for name, (label, low, high) in self.TIMES.items():
            self.fields[name] = forms.IntegerField(
                label=label, min_value=low, max_value=high, required=False,
                initial=Event._meta.get_field(name).default,
                widget=forms.NumberInput(attrs={'class': 'form-control'}),
            )
        self.fields['playlist_uri'] = forms.CharField(
            label='Spotify playlist for gaps (optional)', required=False, max_length=300,
            help_text='Plays between rounds if the next songs aren’t ready, and after the last round.',
            widget=forms.TextInput(attrs={
                'class': 'form-control', 'placeholder': 'https://open.spotify.com/playlist/…'}),
        )

    def clean_round_count(self):
        return self.cleaned_data.get('round_count') or Event._meta.get_field('round_count').default

    def clean(self):
        data = super().clean()
        for name in self.TIMES:
            if data.get(name) is None and name not in self.errors:
                data[name] = Event._meta.get_field(name).default
        return data

    def clean_playlist_uri(self):
        link = self.cleaned_data.get('playlist_uri', '').strip()
        if not link:
            return ''
        match = PLAYLIST.fullmatch(link)
        if not match:
            raise forms.ValidationError('Paste a Spotify playlist link.')
        return 'spotify:playlist:' + match[1]

    class Meta:
        model = Event
        fields = ['name', 'round_count', 'song_seconds', 'opening_vibe_minutes',
                  'opening_song_minutes', 'playlist_uri']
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
