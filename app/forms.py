from django import  forms
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm
from .models import Staff_Profile


class SignUpForm(UserCreationForm):
    first_name = forms.CharField(max_length=30, required=False, help_text='Optional.')
    last_name = forms.CharField(max_length=30, required=False, help_text='Optional.')
    class Meta:
        model = User
        fields = ['username', 'email', 'first_name', 'last_name', 'password1', 'password2']

class StaffProfileForm(forms.ModelForm):
    class Meta:
        model = Staff_Profile
        fields = ['position', 'phone']