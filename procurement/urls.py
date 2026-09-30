from django.urls import path
from . import views
from .register_view import register

urlpatterns = [
    # Registration
    path('register/', register, name='register'),
    
    # Public Home / Landing Page
    path('', views.home, name='home'),
    
    # Operations Cockpit Dashboard
    path('dashboard/', views.dashboard, name='dashboard'),
    
    # Airline: Submit Volumes
    path('tender/<int:tender_id>/volumes/', views.submit_volumes, name='submit_volumes'),
    
    # Supplier: Submit Bids
    path('tender/<int:tender_id>/bids/', views.submit_bids, name='submit_bids'),
    
    # Admin: Analysis Matrix (The missing link!)
    path('tender/<int:tender_id>/analysis/', views.analysis_dashboard, name='analysis_dashboard'),

    # Supplier: Bidding Dashboard
    path('tender/<int:tender_id>/my-dashboard/', views.supplier_analysis_dashboard, name='supplier_analysis_dashboard'),

    # Airline: Bidding Dashboard
    path('tender/<int:tender_id>/airline-dashboard/', views.airline_analysis_dashboard, name='airline_analysis_dashboard'),

    # Admin: Toggle Live Ranking
    path('tender/<int:tender_id>/toggle-live-ranking/', views.toggle_live_ranking, name='toggle_live_ranking'),

    # Admin: Reports & Insights
    path('tender/<int:tender_id>/reports/', views.reports_insights, name='reports_insights'),

    # Supplier: Document Uploads
    path('supplier/documents/', views.supplier_documents, name='supplier_documents'),

    # Admin Settings Dashboard
    path('admin-console/', views.admin_console, name='admin_console'),
    path('admin-console/sample-airports-csv/', views.sample_airports_csv, name='sample_airports_csv'),
    path('admin-console/sample-currencies-csv/', views.sample_currencies_csv, name='sample_currencies_csv'),

    # User Profile & Preferences
    path('profile/', views.profile, name='profile'),
    path('settings/', views.settings_view, name='settings'),

    # Legal & Compliance
    path('terms-of-service/', views.terms_of_service, name='terms_of_service'),
    path('cookie-policy/', views.cookie_policy, name='cookie_policy'),
    path('privacy-policy/', views.privacy_policy, name='privacy_policy'),

    # Presign upload endpoint for direct-to-R2 uploads
    path('presign-upload/', views.presign_upload, name='presign_upload'),
]

