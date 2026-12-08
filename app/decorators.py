from functools import wraps
from django.http import HttpResponseForbidden

def staff_permission_required(permissions=()):
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return HttpResponseForbidden("You are not authorized to access this page.")

            user_groups = request.user.groups.values_list("name", flat=True)
            if any(group in permissions for group in user_groups):
                return view_func(request, *args, **kwargs)

            return HttpResponseForbidden("You are not authorized to access this page.")
        return wrapper
    return decorator

def admin_permission_required(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect("home")
    return staff_permission_required(permissions=('admin'))(view_func)