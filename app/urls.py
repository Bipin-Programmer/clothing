from django.urls import path
from . import views

app_name = 'app'
urlpatterns = [
    path('', views.home, name="home"),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('register/', views.signup_view, name='register'),
    path('admin_dashboard/', views.admin_dashboard, name='admin_dashboard'),
]