from django.shortcuts import redirect, render
from django.contrib.auth import login, logout
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.decorators import login_required
from .forms import SignUpForm
from django.contrib import messages
from .decorators import staff_permission_required
# Create your views here.
def home(request):
    return render(request,'app/home.html')

def login_view(request):
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        form = AuthenticationForm(data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request,user)
            messages.success(request, f"You are logged in as {user.username}.")
            return redirect('home')
    else:
        form = AuthenticationForm()
    return render(request,'app/login.html',{'form':form})

def logout_view(request):
    if request.user.is_authenticated:
        logout(request)
        messages.success(request, "You are logged out.")
    return redirect('home')

def signup_view(request):
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request,user)
            messages.success(request, "Registration successful.")
            return redirect('home')
    else:
        form = SignUpForm()
    return render(request,'app/register.html',{'form':form})


# admin views
@login_required
@staff_permission_required(permissions=('admin'))
def admin_dashboard(request):
    return render(request,'app/admin_dashboard.html')