"""queue_it_up URL Configuration

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/2.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from django.conf.urls.static import static
from django.conf import settings
from queue_it_up import views
from start import views as start_views

urlpatterns = [
    path('live/', include('live.urls')),
    path('health/live', views.live, name='health_live'),
    path('health/ready', views.ready, name='health_ready'),
    path('admin/', admin.site.urls),
    path('', include('start.urls')),
    path('', start_views.start, name='app_home'),
    path('party/', include('party.urls')),
    path('sesh/', include('game.urls')),
    path('blog/', include('blog.urls')),
    path('spot/', include('spot.urls')),
]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
