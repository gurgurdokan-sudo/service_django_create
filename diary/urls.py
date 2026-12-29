from django.urls import path

from diary import views
from diary import api

app_name = 'diary'

urlpatterns = [
    path('daily_report_list/', views.EntryListView.as_view(), name='list'),
    path('entry/<int:pk>/toggle-public/', views.EntryTogglePublicView.as_view(), name='toggle_public'),
    path('sync-slack/', views.SyncSlackView.as_view(), name='sync_slack'),
    path('entry/new/', views.EntryCreateView.as_view(), name='create'),
    path('entry/<int:pk>/image/', views.EntryImageView.as_view(), name='image'),
    path('entry/<int:pk>/', views.EntryDetailView.as_view(), name='detail'),
    path('entry/<int:pk>/edit/', views.EntryUpdateView.as_view(), name='update'),
    path('entry/<int:pk>/delete/', views.EntryDeleteView.as_view(), name='delete'),

    #API
    path('api/public_entries/', api.public_entries, name='public_entries'),
    path('public/<int:pk>/image/', api.public_entry_image, name='public_image'),
]

