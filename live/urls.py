from django.urls import path

from . import spotify, views

app_name = 'live'
urlpatterns = [
    path('join/', views.join, name='join'),
    path('host/<uuid:event_id>/teams/<int:team_id>/invite/', views.team_invite, name='team_invite'),
    path('host/<uuid:event_id>/teams/<int:team_id>/', views.manage_team, name='manage_team'),
    path('lobby/<uuid:event_id>/emoji/', views.emoji, name='emoji'),
    path('lobby/<uuid:event_id>/', views.lobby, name='lobby'),
    path('', views.setup, name='setup'),
    path('host/<uuid:event_id>/', views.host, name='host'),
    path('host/<uuid:event_id>/start/', views.start, name='start'),
    path("host/<uuid:event_id>/connect/", views.live_only(spotify.connect), name="connect"),
    path("host/<uuid:event_id>/device/", views.live_only(spotify.device), name="device"),
    path('lobby/<uuid:event_id>/vibe/<int:round_id>/', views.vibe, name='vibe'),
    path('lobby/<uuid:event_id>/songs/<int:round_id>/', views.songs, name='songs'),
    path('host/<uuid:event_id>/control/', views.control, name='control'),
    path('lobby/<uuid:event_id>/like/<int:play_id>/', views.like_song, name='like'),
    path('tv/<uuid:display_id>/', views.tv, name='tv'),
]
