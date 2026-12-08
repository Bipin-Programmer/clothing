from django.contrib import admin
from .models import *
# Register your models here.
admin.site.register(Brands)
admin.site.register(Categories)
admin.site.register(Products)
admin.site.register(Product_Variants)
admin.site.register(Address)
admin.site.register(Customers_Profile)
admin.site.register(Staff_Profile)
admin.site.register(Orders)
admin.site.register(Order_Items)
admin.site.register(Order_Status_History)
