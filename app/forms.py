from django import  forms
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm
from .models import Address, Orders, Staff_Profile
from .models import Brands
from .models import Categories
from .models import Products
from .models import Product_Variants


class SignUpForm(UserCreationForm):
    first_name = forms.CharField(max_length=30, required=False, help_text='Optional.')
    last_name = forms.CharField(max_length=30, required=False, help_text='Optional.')
    class Meta:
        model = User
        fields = ['username', 'email', 'first_name', 'last_name', 'password1', 'password2']

class StaffProfileForm(forms.ModelForm):
    class Meta:
        model = Staff_Profile
        fields = ['user_id', 'position', 'phone']

class BrandForm(forms.ModelForm):
    class Meta:
        model = Brands
        fields = ['name','description','image']

class CategorieForm(forms.ModelForm):
    class Meta:
        model = Categories
        fields = ['name','description','image']

class ProductForm(forms.ModelForm):
    class Meta:
        model = Products
        fields =['brand_id','category_id','name','description','price','image']

class ProductVarientForm(forms.ModelForm):
    class Meta:
        model = Product_Variants
        fields = ['product_id','size','color','price','image']


class CustomerAccountForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'email']


class OrderStatusForm(forms.Form):
    status = forms.ChoiceField(choices=Orders.Status.choices)


class ProductVariantChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, variant):
        return "{} / {} / {}".format(variant.size, variant.color, variant.price)


class AddToCartForm(forms.Form):
    variant = ProductVariantChoiceField(queryset=Product_Variants.objects.none())
    quantity = forms.IntegerField(min_value=1, max_value=99, initial=1)

    def __init__(self, *args, product, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["variant"].queryset = Product_Variants.objects.filter(
            product_id=product
        )


class CartQuantityForm(forms.Form):
    quantity = forms.IntegerField(min_value=1, max_value=99)


class CheckoutAddressForm(forms.ModelForm):
    class Meta:
        model = Address
        fields = ["address", "city", "state", "zip_code", "country"]

